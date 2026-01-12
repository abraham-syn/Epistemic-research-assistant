"""
Epistemic Research Agent - Hypothesis Ledger

Track all generated hypotheses with their lifecycle status.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional
from uuid import UUID

from src.core.schemas import (
    Hypothesis,
    HypothesisStatus,
    RiskLevel,
    HypothesisBatch,
)


logger = logging.getLogger(__name__)


class HypothesisLedger:
    """
    Ledger for tracking all hypotheses through their lifecycle.
    
    Tracks: proposed -> under_review -> approved/rejected -> tested -> validated/falsified
    """

    def __init__(self, storage_path: Optional[Path] = None) -> None:
        """
        Initialize the hypothesis ledger.
        
        Args:
            storage_path: Optional path for persistent storage
        """
        self._hypotheses: dict[UUID, Hypothesis] = {}
        self._batches: dict[UUID, HypothesisBatch] = {}
        self._by_status: dict[HypothesisStatus, list[UUID]] = {
            status: [] for status in HypothesisStatus
        }
        
        self.storage_path = storage_path
        if storage_path and storage_path.exists():
            self._load_from_disk()

    # =========================================================================
    # HYPOTHESIS MANAGEMENT
    # =========================================================================

    def add_hypothesis(self, hypothesis: Hypothesis) -> UUID:
        """
        Add a hypothesis to the ledger.
        
        Args:
            hypothesis: The hypothesis to add
            
        Returns:
            The hypothesis UUID
        """
        if hypothesis.id in self._hypotheses:
            logger.warning(f"Hypothesis {hypothesis.id} already exists")
            return hypothesis.id
        
        self._hypotheses[hypothesis.id] = hypothesis
        self._by_status[hypothesis.status].append(hypothesis.id)
        
        logger.debug(f"Added hypothesis {hypothesis.id} with status {hypothesis.status}")
        return hypothesis.id

    def get_hypothesis(self, hypothesis_id: UUID) -> Optional[Hypothesis]:
        """Get a hypothesis by ID."""
        return self._hypotheses.get(hypothesis_id)

    def update_status(
        self,
        hypothesis_id: UUID,
        new_status: HypothesisStatus,
    ) -> bool:
        """
        Update the status of a hypothesis.
        
        Args:
            hypothesis_id: The hypothesis to update
            new_status: The new status
            
        Returns:
            True if update succeeded
        """
        hypothesis = self._hypotheses.get(hypothesis_id)
        if not hypothesis:
            logger.error(f"Hypothesis {hypothesis_id} not found")
            return False
        
        old_status = hypothesis.status
        
        # Remove from old status list
        if hypothesis_id in self._by_status[old_status]:
            self._by_status[old_status].remove(hypothesis_id)
        
        # Update and add to new status list
        hypothesis.status = new_status
        self._by_status[new_status].append(hypothesis_id)
        
        logger.info(f"Hypothesis {hypothesis_id}: {old_status} -> {new_status}")
        return True

    def update_red_team_score(
        self,
        hypothesis_id: UUID,
        score: float,
    ) -> bool:
        """Update the Red Team score for a hypothesis."""
        hypothesis = self._hypotheses.get(hypothesis_id)
        if not hypothesis:
            return False
        
        hypothesis.red_team_score = score
        return True

    # =========================================================================
    # QUERIES
    # =========================================================================

    def get_by_status(self, status: HypothesisStatus) -> list[Hypothesis]:
        """Get all hypotheses with a specific status."""
        return [
            self._hypotheses[hid]
            for hid in self._by_status.get(status, [])
            if hid in self._hypotheses
        ]

    def get_by_risk_level(self, risk_level: RiskLevel) -> list[Hypothesis]:
        """Get all hypotheses with a specific risk level."""
        return [
            h for h in self._hypotheses.values()
            if h.epistemic_risk_level == risk_level
        ]

    def get_all(self) -> list[Hypothesis]:
        """Get all hypotheses."""
        return list(self._hypotheses.values())

    def get_pending_review(self) -> list[Hypothesis]:
        """Get all hypotheses pending review."""
        return self.get_by_status(HypothesisStatus.PROPOSED) + \
               self.get_by_status(HypothesisStatus.UNDER_REVIEW)

    # =========================================================================
    # BATCH MANAGEMENT
    # =========================================================================

    def create_batch(self, hypotheses: list[Hypothesis]) -> HypothesisBatch:
        """
        Create a batch of hypotheses with risk distribution.
        
        Args:
            hypotheses: List of hypotheses for the batch
            
        Returns:
            Created batch with distribution stats
        """
        batch = HypothesisBatch(hypotheses=hypotheses)
        
        # Calculate distribution
        for h in hypotheses:
            self.add_hypothesis(h)
            
            if h.epistemic_risk_level == RiskLevel.CONSERVATIVE:
                batch.conservative_count += 1
            elif h.epistemic_risk_level == RiskLevel.EXPLORATORY:
                batch.exploratory_count += 1
            elif h.epistemic_risk_level == RiskLevel.HIGH_RISK:
                batch.high_risk_count += 1
        
        total = len(hypotheses)
        if total > 0:
            # Check if distribution meets requirements (approx 50/30/20)
            conservative_pct = batch.conservative_count / total * 100
            exploratory_pct = batch.exploratory_count / total * 100
            high_risk_pct = batch.high_risk_count / total * 100
            
            batch.meets_distribution_requirement = (
                high_risk_pct >= 15  # At least ~15% high-risk
            )
        
        self._batches[batch.batch_id] = batch
        logger.info(
            f"Created batch {batch.batch_id} with "
            f"{batch.conservative_count}/{batch.exploratory_count}/{batch.high_risk_count} "
            f"(conservative/exploratory/high-risk)"
        )
        
        return batch

    def get_batch(self, batch_id: UUID) -> Optional[HypothesisBatch]:
        """Get a batch by ID."""
        return self._batches.get(batch_id)

    # =========================================================================
    # STATISTICS
    # =========================================================================

    def stats(self) -> dict[str, int]:
        """Get ledger statistics."""
        return {
            "total_hypotheses": len(self._hypotheses),
            "proposed": len(self._by_status[HypothesisStatus.PROPOSED]),
            "under_review": len(self._by_status[HypothesisStatus.UNDER_REVIEW]),
            "approved": len(self._by_status[HypothesisStatus.APPROVED]),
            "rejected": len(self._by_status[HypothesisStatus.REJECTED]),
            "tested": len(self._by_status[HypothesisStatus.TESTED]),
            "validated": len(self._by_status[HypothesisStatus.VALIDATED]),
            "falsified": len(self._by_status[HypothesisStatus.FALSIFIED]),
            "total_batches": len(self._batches),
        }

    # =========================================================================
    # PERSISTENCE
    # =========================================================================

    def save_to_disk(self) -> None:
        """Save the ledger to disk."""
        if not self.storage_path:
            return
        
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        
        data = {
            "hypotheses": [h.model_dump(mode="json") for h in self._hypotheses.values()],
            "batches": [b.model_dump(mode="json") for b in self._batches.values()],
            "saved_at": datetime.utcnow().isoformat(),
        }
        
        with open(self.storage_path, "w") as f:
            json.dump(data, f, indent=2, default=str)
        
        logger.info(f"Saved hypothesis ledger to {self.storage_path}")

    def _load_from_disk(self) -> None:
        """Load the ledger from disk."""
        if not self.storage_path or not self.storage_path.exists():
            return
        
        try:
            with open(self.storage_path) as f:
                data = json.load(f)
            
            for h_data in data.get("hypotheses", []):
                hypothesis = Hypothesis.model_validate(h_data)
                self._hypotheses[hypothesis.id] = hypothesis
                self._by_status[hypothesis.status].append(hypothesis.id)
            
            for b_data in data.get("batches", []):
                batch = HypothesisBatch.model_validate(b_data)
                self._batches[batch.batch_id] = batch
            
            logger.info(f"Loaded hypothesis ledger from {self.storage_path}")
            
        except Exception as e:
            logger.error(f"Failed to load hypothesis ledger: {e}")
