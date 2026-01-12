"""
Epistemic Research Agent - Feedback Memory

Store negative knowledge, human corrections, and learning from failures.
"""

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
from uuid import UUID

from src.core.schemas import (
    FailureRecord,
    FailureType,
    PostMortem,
    ReevaluationCandidate,
)
from src.core.config import get_config


logger = logging.getLogger(__name__)


class FeedbackMemory:
    """
    Memory store for epistemic feedback and negative knowledge.
    
    Stores failures, post-mortems, and human corrections.
    Implements knowledge decay as per System Constitution.
    """

    def __init__(self, storage_path: Optional[Path] = None) -> None:
        """
        Initialize feedback memory.
        
        Args:
            storage_path: Optional path for persistent storage
        """
        self._failures: dict[UUID, FailureRecord] = {}
        self._post_mortems: dict[UUID, PostMortem] = {}
        self._reevaluation_candidates: dict[UUID, ReevaluationCandidate] = {}
        self._human_overrides: list[dict] = []
        
        # Index failures by type and domain
        self._by_type: dict[FailureType, list[UUID]] = {
            t: [] for t in FailureType
        }
        self._by_domain: dict[str, list[UUID]] = {}
        
        self.storage_path = storage_path
        if storage_path and storage_path.exists():
            self._load_from_disk()

    # =========================================================================
    # FAILURE RECORDS
    # =========================================================================

    def record_failure(
        self,
        hypothesis_id: UUID,
        failure_type: FailureType,
        domain: str,
        notes: str,
        confidence: float = 1.0,
    ) -> FailureRecord:
        """
        Record a hypothesis failure.
        
        Args:
            hypothesis_id: The failed hypothesis ID
            failure_type: Type of failure
            domain: Domain where failure occurred
            notes: Explanation of failure
            confidence: Confidence this is a real failure
            
        Returns:
            Created failure record
        """
        config = get_config()
        
        # Calculate expiration based on failure type
        half_life_days = {
            FailureType.METHOD_TRANSFER: config.decay.method_failure_days,
            FailureType.ASSUMPTION_VIOLATION: config.decay.data_constraint_days,
            FailureType.DATA_MISMATCH: config.decay.data_constraint_days,
            FailureType.THEORETICAL_FLAW: config.decay.physical_constraint_days,
            FailureType.PRACTICAL_CONSTRAINT: config.decay.cultural_assumption_days,
            FailureType.SOCIAL_REJECTION: config.decay.cultural_assumption_days,
        }.get(failure_type, 365)
        
        expires_at = datetime.utcnow() + timedelta(days=half_life_days * 2)
        
        failure = FailureRecord(
            hypothesis_id=hypothesis_id,
            failure_type=failure_type,
            domain=domain,
            notes=notes,
            confidence=confidence,
            expires_at=expires_at,
        )
        
        self._failures[failure.id] = failure
        self._by_type[failure_type].append(failure.id)
        
        if domain not in self._by_domain:
            self._by_domain[domain] = []
        self._by_domain[domain].append(failure.id)
        
        logger.info(f"Recorded failure {failure.id} for hypothesis {hypothesis_id}")
        return failure

    def get_failure(self, failure_id: UUID) -> Optional[FailureRecord]:
        """Get a failure record by ID."""
        return self._failures.get(failure_id)

    def get_failures_by_type(
        self,
        failure_type: FailureType,
        include_expired: bool = False,
    ) -> list[FailureRecord]:
        """Get all failures of a specific type."""
        failures = [
            self._failures[fid]
            for fid in self._by_type.get(failure_type, [])
            if fid in self._failures
        ]
        
        if not include_expired:
            failures = [f for f in failures if not f.is_expired]
        
        return failures

    def get_failures_by_domain(
        self,
        domain: str,
        include_expired: bool = False,
    ) -> list[FailureRecord]:
        """Get all failures in a specific domain."""
        failures = [
            self._failures[fid]
            for fid in self._by_domain.get(domain, [])
            if fid in self._failures
        ]
        
        if not include_expired:
            failures = [f for f in failures if not f.is_expired]
        
        return failures

    def check_similar_failures(
        self,
        domain: str,
        failure_type: FailureType,
    ) -> list[FailureRecord]:
        """
        Check for similar past failures.
        
        Used by Red Team to find historical precedents.
        """
        domain_failures = self.get_failures_by_domain(domain)
        type_failures = self.get_failures_by_type(failure_type)
        
        # Return intersection
        domain_ids = {f.id for f in domain_failures}
        return [f for f in type_failures if f.id in domain_ids]

    # =========================================================================
    # KNOWLEDGE DECAY
    # =========================================================================

    def apply_decay(self) -> int:
        """
        Apply knowledge decay to all failure records.
        
        Returns:
            Number of records that expired
        """
        now = datetime.utcnow()
        expired_count = 0
        
        for failure in self._failures.values():
            if failure.is_expired:
                continue
            
            # Check if expired
            if failure.expires_at and failure.expires_at <= now:
                failure.is_expired = True
                expired_count += 1
                logger.debug(f"Failure {failure.id} has expired")
                continue
            
            # Apply confidence decay
            if failure.created_at and failure.expires_at:
                total_days = (failure.expires_at - failure.created_at).days
                elapsed_days = (now - failure.created_at).days
                
                if total_days > 0:
                    # Exponential decay
                    decay_factor = 0.5 ** (elapsed_days / (total_days / 2))
                    failure.confidence = max(0.1, failure.confidence * decay_factor)
        
        if expired_count > 0:
            logger.info(f"Applied decay: {expired_count} records expired")
        
        return expired_count

    def get_reevaluation_candidates(self) -> list[ReevaluationCandidate]:
        """
        Get failures ready for reevaluation.
        
        Returns expired failures that should be reconsidered.
        """
        expired = [f for f in self._failures.values() if f.is_expired]
        
        candidates = []
        for failure in expired:
            # Check if already has a reevaluation candidate
            existing = [
                r for r in self._reevaluation_candidates.values()
                if r.original_hypothesis_id == failure.hypothesis_id
            ]
            if existing:
                continue
            
            candidate = ReevaluationCandidate(
                original_hypothesis_id=failure.hypothesis_id,
                prior_failure_reason=failure.notes,
                whats_changed_since="Failure record has expired - conditions may have changed",
                reevaluation_score=1.0 - failure.confidence,
            )
            candidates.append(candidate)
        
        return candidates

    # =========================================================================
    # POST-MORTEMS
    # =========================================================================

    def add_post_mortem(self, post_mortem: PostMortem) -> UUID:
        """Add a post-mortem analysis."""
        self._post_mortems[post_mortem.id] = post_mortem
        logger.info(f"Added post-mortem {post_mortem.id} for hypothesis {post_mortem.hypothesis_id}")
        return post_mortem.id

    def get_post_mortem(self, pm_id: UUID) -> Optional[PostMortem]:
        """Get a post-mortem by ID."""
        return self._post_mortems.get(pm_id)

    def get_post_mortem_for_hypothesis(self, hypothesis_id: UUID) -> Optional[PostMortem]:
        """Get the post-mortem for a specific hypothesis."""
        for pm in self._post_mortems.values():
            if pm.hypothesis_id == hypothesis_id:
                return pm
        return None

    def get_all_post_mortems(self) -> list[PostMortem]:
        """Get all post-mortems."""
        return list(self._post_mortems.values())

    # =========================================================================
    # HUMAN OVERRIDES
    # =========================================================================

    def log_human_override(
        self,
        hypothesis_id: UUID,
        action: str,
        reasoning: str,
        overrider: str = "human",
    ) -> None:
        """
        Log a human override action.
        
        Human authority is real but accountable - all overrides are logged.
        """
        override = {
            "hypothesis_id": str(hypothesis_id),
            "action": action,
            "reasoning": reasoning,
            "overrider": overrider,
            "timestamp": datetime.utcnow().isoformat(),
        }
        self._human_overrides.append(override)
        logger.info(f"Human override logged: {action} on {hypothesis_id}")

    def get_override_history(
        self,
        hypothesis_id: Optional[UUID] = None,
    ) -> list[dict]:
        """Get human override history, optionally filtered by hypothesis."""
        if hypothesis_id is None:
            return self._human_overrides
        
        return [
            o for o in self._human_overrides
            if o["hypothesis_id"] == str(hypothesis_id)
        ]

    # =========================================================================
    # STATISTICS
    # =========================================================================

    def stats(self) -> dict[str, int]:
        """Get feedback memory statistics."""
        active_failures = sum(1 for f in self._failures.values() if not f.is_expired)
        expired_failures = sum(1 for f in self._failures.values() if f.is_expired)
        
        return {
            "total_failures": len(self._failures),
            "active_failures": active_failures,
            "expired_failures": expired_failures,
            "total_post_mortems": len(self._post_mortems),
            "total_human_overrides": len(self._human_overrides),
            "reevaluation_candidates": len(self.get_reevaluation_candidates()),
        }

    # =========================================================================
    # PERSISTENCE
    # =========================================================================

    def save_to_disk(self) -> None:
        """Save feedback memory to disk."""
        if not self.storage_path:
            return
        
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        
        data = {
            "failures": [f.model_dump(mode="json") for f in self._failures.values()],
            "post_mortems": [pm.model_dump(mode="json") for pm in self._post_mortems.values()],
            "human_overrides": self._human_overrides,
            "saved_at": datetime.utcnow().isoformat(),
        }
        
        with open(self.storage_path, "w") as f:
            json.dump(data, f, indent=2, default=str)
        
        logger.info(f"Saved feedback memory to {self.storage_path}")

    def _load_from_disk(self) -> None:
        """Load feedback memory from disk."""
        if not self.storage_path or not self.storage_path.exists():
            return
        
        try:
            with open(self.storage_path) as f:
                data = json.load(f)
            
            for f_data in data.get("failures", []):
                failure = FailureRecord.model_validate(f_data)
                self._failures[failure.id] = failure
                self._by_type[failure.failure_type].append(failure.id)
                if failure.domain not in self._by_domain:
                    self._by_domain[failure.domain] = []
                self._by_domain[failure.domain].append(failure.id)
            
            for pm_data in data.get("post_mortems", []):
                pm = PostMortem.model_validate(pm_data)
                self._post_mortems[pm.id] = pm
            
            self._human_overrides = data.get("human_overrides", [])
            
            logger.info(f"Loaded feedback memory from {self.storage_path}")
            
        except Exception as e:
            logger.error(f"Failed to load feedback memory: {e}")
