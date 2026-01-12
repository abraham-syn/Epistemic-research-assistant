"""
Unit tests for Hypothesis Ledger.

Tests hypothesis lifecycle, batch management, and persistence.
"""

import pytest
from pathlib import Path
from uuid import uuid4

from src.core.schemas import (
    Hypothesis,
    HypothesisStatus,
    RiskLevel,
)
from src.memory.hypothesis_ledger import HypothesisLedger


class TestHypothesisLedgerBasic:
    """Basic tests for HypothesisLedger."""

    def test_add_hypothesis(
        self,
        hypothesis_ledger: HypothesisLedger,
        sample_hypothesis: Hypothesis,
    ) -> None:
        """Test adding a hypothesis."""
        h_id = hypothesis_ledger.add_hypothesis(sample_hypothesis)
        
        assert h_id == sample_hypothesis.id
        assert hypothesis_ledger.get_hypothesis(h_id) is not None
        assert hypothesis_ledger.stats()["total_hypotheses"] == 1

    def test_add_duplicate_hypothesis(
        self,
        hypothesis_ledger: HypothesisLedger,
        sample_hypothesis: Hypothesis,
    ) -> None:
        """Test that duplicate hypotheses are skipped."""
        hypothesis_ledger.add_hypothesis(sample_hypothesis)
        hypothesis_ledger.add_hypothesis(sample_hypothesis)
        
        assert hypothesis_ledger.stats()["total_hypotheses"] == 1


class TestHypothesisStatusManagement:
    """Tests for hypothesis status management."""

    def test_update_status(
        self,
        hypothesis_ledger: HypothesisLedger,
        sample_hypothesis: Hypothesis,
    ) -> None:
        """Test updating hypothesis status."""
        hypothesis_ledger.add_hypothesis(sample_hypothesis)
        
        # Initial status should be PROPOSED
        assert sample_hypothesis.status == HypothesisStatus.PROPOSED
        
        # Update to UNDER_REVIEW
        success = hypothesis_ledger.update_status(
            sample_hypothesis.id,
            HypothesisStatus.UNDER_REVIEW,
        )
        
        assert success is True
        updated = hypothesis_ledger.get_hypothesis(sample_hypothesis.id)
        assert updated.status == HypothesisStatus.UNDER_REVIEW

    def test_update_status_nonexistent(
        self,
        hypothesis_ledger: HypothesisLedger,
    ) -> None:
        """Test updating status of non-existent hypothesis."""
        success = hypothesis_ledger.update_status(
            uuid4(),
            HypothesisStatus.APPROVED,
        )
        
        assert success is False

    def test_get_by_status(
        self,
        hypothesis_ledger: HypothesisLedger,
    ) -> None:
        """Test getting hypotheses by status."""
        # Add hypotheses with different statuses
        h1 = Hypothesis(
            statement="H1",
            assumptions=["A1"],
            test_design="Test 1",
            falsification_condition="F1",
        )
        h2 = Hypothesis(
            statement="H2",
            assumptions=["A2"],
            test_design="Test 2",
            falsification_condition="F2",
        )
        h3 = Hypothesis(
            statement="H3",
            assumptions=["A3"],
            test_design="Test 3",
            falsification_condition="F3",
        )
        
        hypothesis_ledger.add_hypothesis(h1)
        hypothesis_ledger.add_hypothesis(h2)
        hypothesis_ledger.add_hypothesis(h3)
        
        # Update some statuses
        hypothesis_ledger.update_status(h2.id, HypothesisStatus.APPROVED)
        hypothesis_ledger.update_status(h3.id, HypothesisStatus.REJECTED)
        
        proposed = hypothesis_ledger.get_by_status(HypothesisStatus.PROPOSED)
        approved = hypothesis_ledger.get_by_status(HypothesisStatus.APPROVED)
        rejected = hypothesis_ledger.get_by_status(HypothesisStatus.REJECTED)
        
        assert len(proposed) == 1
        assert len(approved) == 1
        assert len(rejected) == 1

    def test_get_pending_review(
        self,
        hypothesis_ledger: HypothesisLedger,
    ) -> None:
        """Test getting hypotheses pending review."""
        h1 = Hypothesis(
            statement="H1",
            assumptions=["A1"],
            test_design="T1",
            falsification_condition="F1",
        )
        h2 = Hypothesis(
            statement="H2",
            assumptions=["A2"],
            test_design="T2",
            falsification_condition="F2",
        )
        
        hypothesis_ledger.add_hypothesis(h1)
        hypothesis_ledger.add_hypothesis(h2)
        hypothesis_ledger.update_status(h2.id, HypothesisStatus.UNDER_REVIEW)
        
        pending = hypothesis_ledger.get_pending_review()
        assert len(pending) == 2  # PROPOSED + UNDER_REVIEW


class TestHypothesisRiskLevel:
    """Tests for hypothesis risk level queries."""

    def test_get_by_risk_level(
        self,
        hypothesis_ledger: HypothesisLedger,
    ) -> None:
        """Test getting hypotheses by risk level."""
        conservative = Hypothesis(
            statement="Safe hypothesis",
            assumptions=["Well-established"],
            test_design="Standard test",
            falsification_condition="Expected range",
            epistemic_risk_level=RiskLevel.CONSERVATIVE,
        )
        exploratory = Hypothesis(
            statement="Novel hypothesis",
            assumptions=["New approach"],
            test_design="Exploratory test",
            falsification_condition="Not validated",
            epistemic_risk_level=RiskLevel.EXPLORATORY,
        )
        high_risk = Hypothesis(
            statement="Risky hypothesis",
            assumptions=["Untested domain"],
            test_design="Experimental test",
            falsification_condition="Unknown",
            epistemic_risk_level=RiskLevel.HIGH_RISK,
        )
        
        hypothesis_ledger.add_hypothesis(conservative)
        hypothesis_ledger.add_hypothesis(exploratory)
        hypothesis_ledger.add_hypothesis(high_risk)
        
        by_risk = hypothesis_ledger.get_by_risk_level(RiskLevel.HIGH_RISK)
        assert len(by_risk) == 1
        assert by_risk[0].statement == "Risky hypothesis"


class TestHypothesisBatchManagement:
    """Tests for hypothesis batch management."""

    def test_create_batch(
        self,
        hypothesis_ledger: HypothesisLedger,
    ) -> None:
        """Test creating a hypothesis batch."""
        hypotheses = [
            Hypothesis(
                statement=f"H{i}",
                assumptions=["A"],
                test_design="T",
                falsification_condition="F",
                epistemic_risk_level=risk,
            )
            for i, risk in enumerate([
                RiskLevel.CONSERVATIVE,
                RiskLevel.CONSERVATIVE,
                RiskLevel.EXPLORATORY,
                RiskLevel.HIGH_RISK,
            ])
        ]
        
        batch = hypothesis_ledger.create_batch(hypotheses)
        
        assert batch.conservative_count == 2
        assert batch.exploratory_count == 1
        assert batch.high_risk_count == 1
        assert batch.meets_distribution_requirement is True  # 25% high-risk

    def test_batch_without_high_risk_fails_requirement(
        self,
        hypothesis_ledger: HypothesisLedger,
    ) -> None:
        """Test that batch without high-risk fails requirement."""
        hypotheses = [
            Hypothesis(
                statement=f"H{i}",
                assumptions=["A"],
                test_design="T",
                falsification_condition="F",
                epistemic_risk_level=RiskLevel.CONSERVATIVE,
            )
            for i in range(3)
        ]
        
        batch = hypothesis_ledger.create_batch(hypotheses)
        
        assert batch.high_risk_count == 0
        assert batch.meets_distribution_requirement is False

    def test_get_batch(
        self,
        hypothesis_ledger: HypothesisLedger,
        sample_hypothesis: Hypothesis,
    ) -> None:
        """Test retrieving a batch."""
        batch = hypothesis_ledger.create_batch([sample_hypothesis])
        
        retrieved = hypothesis_ledger.get_batch(batch.batch_id)
        assert retrieved is not None
        assert len(retrieved.hypotheses) == 1


class TestHypothesisRedTeamScore:
    """Tests for Red Team score management."""

    def test_update_red_team_score(
        self,
        hypothesis_ledger: HypothesisLedger,
        sample_hypothesis: Hypothesis,
    ) -> None:
        """Test updating Red Team score."""
        hypothesis_ledger.add_hypothesis(sample_hypothesis)
        
        success = hypothesis_ledger.update_red_team_score(sample_hypothesis.id, 0.75)
        
        assert success is True
        updated = hypothesis_ledger.get_hypothesis(sample_hypothesis.id)
        assert updated.red_team_score == 0.75

    def test_update_red_team_score_nonexistent(
        self,
        hypothesis_ledger: HypothesisLedger,
    ) -> None:
        """Test updating score of non-existent hypothesis."""
        success = hypothesis_ledger.update_red_team_score(uuid4(), 0.5)
        assert success is False


class TestHypothesisLedgerPersistence:
    """Tests for hypothesis ledger persistence."""

    def test_save_and_load(
        self,
        tmp_path: Path,
    ) -> None:
        """Test saving and loading the ledger."""
        storage_path = tmp_path / "ledger.json"
        
        # Create and populate ledger
        ledger1 = HypothesisLedger(storage_path=storage_path)
        h = Hypothesis(
            statement="Test hypothesis",
            assumptions=["Test"],
            test_design="Test",
            falsification_condition="Test",
        )
        ledger1.add_hypothesis(h)
        ledger1.update_status(h.id, HypothesisStatus.APPROVED)
        ledger1.save_to_disk()
        
        # Load into new ledger
        ledger2 = HypothesisLedger(storage_path=storage_path)
        
        assert ledger2.stats()["total_hypotheses"] == 1
        assert ledger2.stats()["approved"] == 1


class TestHypothesisLedgerStats:
    """Tests for hypothesis ledger statistics."""

    def test_comprehensive_stats(
        self,
        hypothesis_ledger: HypothesisLedger,
    ) -> None:
        """Test comprehensive statistics."""
        # Add hypotheses with various statuses
        for i, status in enumerate([
            HypothesisStatus.PROPOSED,
            HypothesisStatus.UNDER_REVIEW,
            HypothesisStatus.APPROVED,
            HypothesisStatus.REJECTED,
            HypothesisStatus.TESTED,
        ]):
            h = Hypothesis(
                statement=f"H{i}",
                assumptions=["A"],
                test_design="T",
                falsification_condition="F",
            )
            hypothesis_ledger.add_hypothesis(h)
            if status != HypothesisStatus.PROPOSED:
                hypothesis_ledger.update_status(h.id, status)
        
        stats = hypothesis_ledger.stats()
        
        assert stats["total_hypotheses"] == 5
        assert stats["proposed"] == 1
        assert stats["under_review"] == 1
        assert stats["approved"] == 1
        assert stats["rejected"] == 1
        assert stats["tested"] == 1
