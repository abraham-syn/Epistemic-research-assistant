"""
Epistemic Research Agent - Epistemic Gatekeeper

Human-in-the-loop gate for final approval and override logging.
"""

import logging
from datetime import datetime
from typing import Optional
from uuid import UUID

from src.agents.base_agent import BaseAgent
from src.core.groq_client import GroqClient
from src.core.schemas import (
    Hypothesis,
    RedTeamReport,
    HypothesisStatus,
    RiskLevel,
    PostMortem,
    LearningDelta,
)
from src.memory.hypothesis_ledger import HypothesisLedger
from src.memory.feedback_memory import FeedbackMemory


logger = logging.getLogger(__name__)


class EpistemicGatekeeper(BaseAgent):
    """
    Epistemic Gatekeeper (Human + System).
    
    MANDATE: Prevent epistemic malpractice.
    
    RESPONSIBILITIES:
    - Final approval or rejection
    - Calibration of risk appetite
    - Review of anomalies and drift
    
    Human judgment is logged, auditable, and revisable.
    """

    def __init__(
        self,
        hypothesis_ledger: HypothesisLedger,
        feedback_memory: FeedbackMemory,
        groq_client: Optional[GroqClient] = None,
    ) -> None:
        """
        Initialize the Epistemic Gatekeeper.
        
        Args:
            hypothesis_ledger: Ledger for hypothesis management
            feedback_memory: Memory for override logging
            groq_client: Optional pre-configured Groq client
        """
        super().__init__(groq_client=groq_client, name="EpistemicGatekeeper")
        self.hypothesis_ledger = hypothesis_ledger
        self.feedback_memory = feedback_memory

    @property
    def mandate(self) -> str:
        """Return the constitutional mandate."""
        return """Prevent epistemic malpractice.

RESPONSIBILITIES:
- Final approval or rejection of hypotheses
- Calibration of risk appetite
- Review of anomalies and drift

RULES:
- Human override is allowed but MUST be logged
- All decisions are auditable and revisable
- Uncertainty annotations must be preserved"""

    @property
    def system_prompt(self) -> str:
        """Return the system prompt for this agent."""
        return """You are the Epistemic Gatekeeper in an epistemic research system.

Your role is to make final decisions on hypotheses while maintaining epistemic integrity.

You must:
1. Consider Red Team findings seriously
2. Ensure hypotheses meet falsifiability standards
3. Log all decisions with reasoning
4. Respect human override authority while documenting it

You are the last line of defense against epistemic malpractice.

Always respond with valid JSON when structured output is requested."""

    def process(
        self,
        hypothesis: Hypothesis,
        red_team_report: RedTeamReport,
        human_override: Optional[dict] = None,
    ) -> dict:
        """
        Process a hypothesis through the gate.
        
        Args:
            hypothesis: The hypothesis to evaluate
            red_team_report: Red Team analysis
            human_override: Optional human override decision
            
        Returns:
            Gate decision with reasoning
        """
        self._log_action("Processing gate decision", {"hypothesis_id": str(hypothesis.id)})
        
        # Handle human override
        if human_override:
            return self._process_human_override(hypothesis, human_override)
        
        # Make automated decision based on Red Team findings
        decision = self._make_decision(hypothesis, red_team_report)
        
        # Update hypothesis status
        self._apply_decision(hypothesis, decision)
        
        self._log_action("Gate decision made", decision)
        return decision

    def _make_decision(
        self,
        hypothesis: Hypothesis,
        report: RedTeamReport,
    ) -> dict:
        """Make automated gate decision."""
        # Check for fatal flaws
        if report.fatal_flaws and hypothesis.epistemic_risk_level != RiskLevel.HIGH_RISK:
            return {
                "action": "reject",
                "hypothesis_id": str(hypothesis.id),
                "reasoning": f"Fatal flaws identified: {report.fatal_flaws}",
                "red_team_recommendation": report.recommendation,
                "decided_by": "system",
                "timestamp": datetime.utcnow().isoformat(),
            }
        
        # Follow Red Team recommendation for conservative hypotheses
        if hypothesis.epistemic_risk_level == RiskLevel.CONSERVATIVE:
            if report.recommendation == "reject":
                return {
                    "action": "reject",
                    "hypothesis_id": str(hypothesis.id),
                    "reasoning": "Red Team recommendation: reject",
                    "red_team_recommendation": report.recommendation,
                    "decided_by": "system",
                    "timestamp": datetime.utcnow().isoformat(),
                }
        
        # High-risk hypotheses protected - always proceed with caution
        if hypothesis.epistemic_risk_level == RiskLevel.HIGH_RISK:
            return {
                "action": "approve_with_caution",
                "hypothesis_id": str(hypothesis.id),
                "reasoning": "High-risk hypothesis protected per System Constitution",
                "red_team_recommendation": report.recommendation,
                "red_team_score": report.confidence_adjustment,
                "decided_by": "system",
                "timestamp": datetime.utcnow().isoformat(),
            }
        
        # Default: follow Red Team recommendation
        if report.recommendation == "proceed_with_caution":
            return {
                "action": "approve_with_caution",
                "hypothesis_id": str(hypothesis.id),
                "reasoning": "Approved with noted risks",
                "red_team_recommendation": report.recommendation,
                "soft_risks": report.soft_risks,
                "decided_by": "system",
                "timestamp": datetime.utcnow().isoformat(),
            }
        
        return {
            "action": "request_revision",
            "hypothesis_id": str(hypothesis.id),
            "reasoning": "Red Team recommendation: revise",
            "red_team_recommendation": report.recommendation,
            "decided_by": "system",
            "timestamp": datetime.utcnow().isoformat(),
        }

    def _process_human_override(
        self,
        hypothesis: Hypothesis,
        override: dict,
    ) -> dict:
        """Process a human override decision."""
        action = override.get("action", "").lower()
        reasoning = override.get("reasoning", "No reasoning provided")
        overrider = override.get("overrider", "human")
        
        # Log the override
        self.feedback_memory.log_human_override(
            hypothesis_id=hypothesis.id,
            action=action,
            reasoning=reasoning,
            overrider=overrider,
        )
        
        decision = {
            "action": action,
            "hypothesis_id": str(hypothesis.id),
            "reasoning": f"HUMAN OVERRIDE: {reasoning}",
            "decided_by": overrider,
            "is_override": True,
            "timestamp": datetime.utcnow().isoformat(),
        }
        
        self._log_action("Human override processed", decision)
        return decision

    def _apply_decision(
        self,
        hypothesis: Hypothesis,
        decision: dict,
    ) -> None:
        """Apply the gate decision to hypothesis status."""
        action = decision.get("action", "")
        
        if action in ["approve", "approve_with_caution"]:
            self.hypothesis_ledger.update_status(
                hypothesis.id,
                HypothesisStatus.APPROVED,
            )
        elif action == "reject":
            self.hypothesis_ledger.update_status(
                hypothesis.id,
                HypothesisStatus.REJECTED,
            )
        elif action == "request_revision":
            self.hypothesis_ledger.update_status(
                hypothesis.id,
                HypothesisStatus.UNDER_REVIEW,
            )

    def request_human_review(
        self,
        hypothesis: Hypothesis,
        red_team_report: RedTeamReport,
        reason: str,
    ) -> dict:
        """
        Flag a hypothesis for human review.
        
        Args:
            hypothesis: The hypothesis needing review
            red_team_report: Red Team analysis
            reason: Why human review is needed
            
        Returns:
            Review request details
        """
        self.hypothesis_ledger.update_status(
            hypothesis.id,
            HypothesisStatus.UNDER_REVIEW,
        )
        
        return {
            "action": "human_review_requested",
            "hypothesis_id": str(hypothesis.id),
            "hypothesis_statement": hypothesis.statement,
            "reason": reason,
            "red_team_summary": {
                "recommendation": red_team_report.recommendation,
                "fatal_flaws": red_team_report.fatal_flaws,
                "soft_risks": red_team_report.soft_risks,
            },
            "timestamp": datetime.utcnow().isoformat(),
        }

    def record_outcome(
        self,
        hypothesis: Hypothesis,
        outcome: str,
        what_was_learned: str,
        assumptions_invalidated: Optional[list[str]] = None,
        new_constraints: Optional[list[str]] = None,
    ) -> PostMortem:
        """
        Record the outcome of a tested hypothesis.
        
        Args:
            hypothesis: The tested hypothesis
            outcome: "success", "failure", or "inconclusive"
            what_was_learned: Summary of learnings
            assumptions_invalidated: List of invalidated assumptions
            new_constraints: List of discovered constraints
            
        Returns:
            Created post-mortem
        """
        # Update hypothesis status
        if outcome == "success":
            self.hypothesis_ledger.update_status(
                hypothesis.id,
                HypothesisStatus.VALIDATED,
            )
        elif outcome == "failure":
            self.hypothesis_ledger.update_status(
                hypothesis.id,
                HypothesisStatus.FALSIFIED,
            )
        else:
            self.hypothesis_ledger.update_status(
                hypothesis.id,
                HypothesisStatus.TESTED,
            )
        
        # Calculate insight yield
        # Higher yield for more learning, even from failure
        assumptions = assumptions_invalidated or []
        constraints = new_constraints or []
        
        learning_count = len(assumptions) + len(constraints)
        insight_yield = min(1.0, 0.3 + (learning_count * 0.15))
        
        # Determine understanding shift
        if learning_count >= 3:
            shift = "high"
        elif learning_count >= 1:
            shift = "medium"
        else:
            shift = "low"
        
        post_mortem = PostMortem(
            hypothesis_id=hypothesis.id,
            outcome=outcome,
            what_was_learned=what_was_learned,
            learning_delta=LearningDelta(
                assumptions_invalidated=assumptions,
                new_constraints_discovered=constraints,
                domain_understanding_shift=shift,
            ),
            insight_yield_score=insight_yield,
        )
        
        self.feedback_memory.add_post_mortem(post_mortem)
        
        self._log_action("Outcome recorded", {
            "hypothesis_id": str(hypothesis.id),
            "outcome": outcome,
            "insight_yield": insight_yield,
        })
        
        return post_mortem
