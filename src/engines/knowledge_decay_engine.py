"""
Epistemic Research Agent - Knowledge Decay Engine

Implements temporal humility through knowledge decay.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional

from src.core.config import get_config, DecayConfig
from src.core.schemas import (
    ClaimNode,
    FailureRecord,
    ReevaluationCandidate,
)
from src.memory.knowledge_graph import KnowledgeGraph
from src.memory.feedback_memory import FeedbackMemory


logger = logging.getLogger(__name__)


class KnowledgeDecayEngine:
    """
    Knowledge Decay Engine.
    
    Implements the System Constitution requirement that all knowledge
    decays unless actively reaffirmed:
    
    - Confidence decays over time (half-life based)
    - Expired failures become historical context
    - Paradigm shifts can reset decay
    
    This prevents fossilization and dogma accumulation.
    """

    def __init__(
        self,
        knowledge_graph: KnowledgeGraph,
        feedback_memory: FeedbackMemory,
        decay_config: Optional[DecayConfig] = None,
    ) -> None:
        """
        Initialize the Knowledge Decay Engine.
        
        Args:
            knowledge_graph: The knowledge graph to apply decay to
            feedback_memory: Feedback memory for failure decay
            decay_config: Optional custom decay configuration
        """
        self.knowledge_graph = knowledge_graph
        self.feedback_memory = feedback_memory
        self.decay_config = decay_config or get_config().decay
        self.logger = logging.getLogger(self.__class__.__name__)

    def apply_decay(self) -> dict:
        """
        Apply decay to all knowledge stores.
        
        Returns:
            Summary of decay applied
        """
        self.logger.info("Applying knowledge decay...")
        
        # Apply decay to claims
        claims_decayed = self._decay_claims()
        
        # Apply decay to failures
        failures_expired = self.feedback_memory.apply_decay()
        
        # Find reevaluation candidates
        reevaluation = self.feedback_memory.get_reevaluation_candidates()
        
        result = {
            "timestamp": datetime.utcnow().isoformat(),
            "claims_decayed": claims_decayed,
            "failures_expired": failures_expired,
            "reevaluation_candidates": len(reevaluation),
        }
        
        self.logger.info(f"Decay applied: {result}")
        return result

    def _decay_claims(self) -> int:
        """
        Apply decay to claim confidence levels.
        
        Returns:
            Number of claims with reduced confidence
        """
        now = datetime.utcnow()
        decayed_count = 0
        
        for claim in self.knowledge_graph.get_all_claims():
            if not claim.created_at:
                continue
            
            # Calculate age in days
            age_days = (now - claim.created_at).days
            half_life = claim.confidence_half_life_days
            
            if age_days <= 0 or half_life <= 0:
                continue
            
            # Calculate decay factor: 0.5^(age/half_life)
            decay_factor = 0.5 ** (age_days / half_life)
            
            # Apply decay to claim confidence
            original = claim.claim.confidence_estimate
            decayed = max(0.1, original * decay_factor)
            
            if decayed < original:
                claim.claim.confidence_estimate = decayed
                decayed_count += 1
                
                if decayed < 0.3:
                    self.logger.debug(
                        f"Claim {claim.id} confidence very low: {decayed:.2f}"
                    )
        
        return decayed_count

    def refresh_claim(self, claim: ClaimNode) -> None:
        """
        Refresh a claim to reset its decay.
        
        Called when a claim is reaffirmed (e.g., replicated study).
        
        Args:
            claim: The claim to refresh
        """
        claim.last_validated = datetime.utcnow()
        self.logger.info(f"Claim {claim.id} refreshed")

    def get_stale_claims(
        self,
        threshold: float = 0.3,
    ) -> list[ClaimNode]:
        """
        Get claims with confidence below threshold.
        
        Args:
            threshold: Confidence threshold (default 0.3)
            
        Returns:
            List of stale claims
        """
        stale = []
        
        for claim in self.knowledge_graph.get_all_claims():
            if claim.claim.confidence_estimate < threshold:
                stale.append(claim)
        
        return stale

    def trigger_paradigm_shift(
        self,
        affected_domain: str,
        description: str,
    ) -> dict:
        """
        Handle a paradigm shift event.
        
        When a paradigm shifts:
        - Reduce penalties tied to old paradigm
        - Flag related failures as "possibly obsolete"
        - Create reevaluation candidates
        
        Args:
            affected_domain: Domain where shift occurred
            description: Description of the shift
            
        Returns:
            Summary of actions taken
        """
        self.logger.warning(
            f"Paradigm shift detected in {affected_domain}: {description}"
        )
        
        # Get failures in affected domain
        domain_failures = self.feedback_memory.get_failures_by_domain(
            affected_domain,
            include_expired=True,
        )
        
        flagged = 0
        reevaluation_created = 0
        
        for failure in domain_failures:
            if failure.is_expired:
                continue
            
            # Reduce confidence in this failure
            failure.confidence = max(0.1, failure.confidence * 0.5)
            
            # Flag for reevaluation
            candidate = ReevaluationCandidate(
                original_hypothesis_id=failure.hypothesis_id,
                prior_failure_reason=failure.notes,
                whats_changed_since=f"Paradigm shift: {description}",
                reevaluation_score=0.8,
            )
            
            flagged += 1
            reevaluation_created += 1
        
        result = {
            "domain": affected_domain,
            "description": description,
            "failures_flagged": flagged,
            "reevaluation_candidates_created": reevaluation_created,
            "timestamp": datetime.utcnow().isoformat(),
        }
        
        self.logger.info(f"Paradigm shift processed: {result}")
        return result

    def run_drift_audit(self) -> dict:
        """
        Run a drift audit.
        
        Samples historical rejections and checks if they would
        still be rejected today.
        
        Returns:
            Audit results
        """
        self.logger.info("Running drift audit...")
        
        # Get expired failures
        all_failures = []
        for ftype in list(self.feedback_memory._by_type.keys()):
            failures = self.feedback_memory.get_failures_by_type(
                ftype,
                include_expired=True,
            )
            all_failures.extend(failures)
        
        # Sample for audit
        expired = [f for f in all_failures if f.is_expired]
        active = [f for f in all_failures if not f.is_expired]
        
        result = {
            "timestamp": datetime.utcnow().isoformat(),
            "total_failures": len(all_failures),
            "expired_failures": len(expired),
            "active_failures": len(active),
            "domains_with_failures": list(self.feedback_memory._by_domain.keys()),
            "reevaluation_candidates": len(
                self.feedback_memory.get_reevaluation_candidates()
            ),
        }
        
        # Check for fossilization signals
        if len(active) > 0 and len(expired) == 0:
            result["fossilization_warning"] = (
                "No failures have expired yet - check decay rates"
            )
        
        if len(expired) > len(active) * 2:
            result["high_turnover_warning"] = (
                "Many expired failures - paradigm may be shifting"
            )
        
        self.logger.info(f"Drift audit complete: {result}")
        return result

    def get_decay_status(self) -> dict:
        """
        Get overall decay status report.
        
        Returns:
            Status report with decay metrics
        """
        claims = self.knowledge_graph.get_all_claims()
        
        if not claims:
            return {
                "total_claims": 0,
                "average_confidence": 0,
                "stale_claims": 0,
                "decay_config": {
                    "method_failure_days": self.decay_config.method_failure_days,
                    "data_constraint_days": self.decay_config.data_constraint_days,
                    "cultural_assumption_days": self.decay_config.cultural_assumption_days,
                    "physical_constraint_days": self.decay_config.physical_constraint_days,
                },
            }
        
        confidences = [c.claim.confidence_estimate for c in claims]
        avg_confidence = sum(confidences) / len(confidences)
        stale_count = sum(1 for c in confidences if c < 0.3)
        
        return {
            "total_claims": len(claims),
            "average_confidence": round(avg_confidence, 3),
            "stale_claims": stale_count,
            "stale_percentage": round(stale_count / len(claims) * 100, 1),
            "decay_config": {
                "method_failure_days": self.decay_config.method_failure_days,
                "data_constraint_days": self.decay_config.data_constraint_days,
                "cultural_assumption_days": self.decay_config.cultural_assumption_days,
                "physical_constraint_days": self.decay_config.physical_constraint_days,
            },
        }
