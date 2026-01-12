"""
Unit tests for Feedback Memory.

Tests failure records, post-mortems, decay, and human overrides.
"""

import pytest
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

from src.core.schemas import (
    Hypothesis,
    FailureRecord,
    FailureType,
    PostMortem,
    LearningDelta,
)
from src.memory.feedback_memory import FeedbackMemory


class TestFailureRecords:
    """Tests for failure record management."""

    def test_record_failure(
        self,
        feedback_memory: FeedbackMemory,
        sample_hypothesis: Hypothesis,
    ) -> None:
        """Test recording a failure."""
        failure = feedback_memory.record_failure(
            hypothesis_id=sample_hypothesis.id,
            failure_type=FailureType.METHOD_TRANSFER,
            domain="medical-nlp",
            notes="Method did not transfer to medical domain",
        )
        
        assert failure.hypothesis_id == sample_hypothesis.id
        assert failure.failure_type == FailureType.METHOD_TRANSFER
        assert failure.confidence == 1.0
        assert failure.expires_at is not None
        assert feedback_memory.stats()["total_failures"] == 1

    def test_get_failure(
        self,
        feedback_memory: FeedbackMemory,
        sample_hypothesis: Hypothesis,
    ) -> None:
        """Test retrieving a failure."""
        failure = feedback_memory.record_failure(
            hypothesis_id=sample_hypothesis.id,
            failure_type=FailureType.DATA_MISMATCH,
            domain="finance",
            notes="Data format incompatible",
        )
        
        retrieved = feedback_memory.get_failure(failure.id)
        assert retrieved is not None
        assert retrieved.domain == "finance"

    def test_get_failures_by_type(
        self,
        feedback_memory: FeedbackMemory,
    ) -> None:
        """Test getting failures by type."""
        for i, ftype in enumerate([
            FailureType.METHOD_TRANSFER,
            FailureType.METHOD_TRANSFER,
            FailureType.DATA_MISMATCH,
        ]):
            feedback_memory.record_failure(
                hypothesis_id=uuid4(),
                failure_type=ftype,
                domain=f"domain-{i}",
                notes=f"Notes {i}",
            )
        
        method_failures = feedback_memory.get_failures_by_type(
            FailureType.METHOD_TRANSFER
        )
        assert len(method_failures) == 2

    def test_get_failures_by_domain(
        self,
        feedback_memory: FeedbackMemory,
    ) -> None:
        """Test getting failures by domain."""
        for i in range(3):
            feedback_memory.record_failure(
                hypothesis_id=uuid4(),
                failure_type=FailureType.ASSUMPTION_VIOLATION,
                domain="nlp" if i < 2 else "cv",
                notes=f"Notes {i}",
            )
        
        nlp_failures = feedback_memory.get_failures_by_domain("nlp")
        assert len(nlp_failures) == 2

    def test_check_similar_failures(
        self,
        feedback_memory: FeedbackMemory,
    ) -> None:
        """Test checking for similar failures."""
        feedback_memory.record_failure(
            hypothesis_id=uuid4(),
            failure_type=FailureType.METHOD_TRANSFER,
            domain="medical",
            notes="Medical domain failure",
        )
        feedback_memory.record_failure(
            hypothesis_id=uuid4(),
            failure_type=FailureType.METHOD_TRANSFER,
            domain="legal",
            notes="Legal domain failure",
        )
        feedback_memory.record_failure(
            hypothesis_id=uuid4(),
            failure_type=FailureType.DATA_MISMATCH,
            domain="medical",
            notes="Data issue in medical",
        )
        
        similar = feedback_memory.check_similar_failures(
            domain="medical",
            failure_type=FailureType.METHOD_TRANSFER,
        )
        assert len(similar) == 1


class TestKnowledgeDecay:
    """Tests for knowledge decay mechanism."""

    def test_apply_decay_expires_old_records(
        self,
        feedback_memory: FeedbackMemory,
    ) -> None:
        """Test that decay expires old records."""
        # Create a failure with past expiration
        failure = feedback_memory.record_failure(
            hypothesis_id=uuid4(),
            failure_type=FailureType.METHOD_TRANSFER,
            domain="test",
            notes="Old failure",
        )
        # Manually set expiration to past
        failure.expires_at = datetime.utcnow() - timedelta(days=1)
        
        expired_count = feedback_memory.apply_decay()
        
        assert expired_count == 1
        assert failure.is_expired is True

    def test_expired_failures_excluded_by_default(
        self,
        feedback_memory: FeedbackMemory,
    ) -> None:
        """Test that expired failures are excluded by default."""
        failure = feedback_memory.record_failure(
            hypothesis_id=uuid4(),
            failure_type=FailureType.METHOD_TRANSFER,
            domain="test",
            notes="Test failure",
        )
        failure.is_expired = True
        
        active = feedback_memory.get_failures_by_type(FailureType.METHOD_TRANSFER)
        all_failures = feedback_memory.get_failures_by_type(
            FailureType.METHOD_TRANSFER,
            include_expired=True,
        )
        
        assert len(active) == 0
        assert len(all_failures) == 1

    def test_get_reevaluation_candidates(
        self,
        feedback_memory: FeedbackMemory,
    ) -> None:
        """Test getting reevaluation candidates from expired failures."""
        failure = feedback_memory.record_failure(
            hypothesis_id=uuid4(),
            failure_type=FailureType.ASSUMPTION_VIOLATION,
            domain="test",
            notes="Should be reconsidered",
        )
        failure.is_expired = True
        
        candidates = feedback_memory.get_reevaluation_candidates()
        
        assert len(candidates) == 1
        assert candidates[0].original_hypothesis_id == failure.hypothesis_id


class TestPostMortems:
    """Tests for post-mortem management."""

    def test_add_post_mortem(
        self,
        feedback_memory: FeedbackMemory,
        sample_hypothesis: Hypothesis,
    ) -> None:
        """Test adding a post-mortem."""
        pm = PostMortem(
            hypothesis_id=sample_hypothesis.id,
            outcome="failure",
            what_was_learned="Domain transfer requires adaptation",
            learning_delta=LearningDelta(
                assumptions_invalidated=["Direct transfer works"],
                new_constraints_discovered=["Need domain tuning"],
                domain_understanding_shift="high",
            ),
            insight_yield_score=0.8,
        )
        
        pm_id = feedback_memory.add_post_mortem(pm)
        
        assert pm_id == pm.id
        assert feedback_memory.stats()["total_post_mortems"] == 1

    def test_get_post_mortem_for_hypothesis(
        self,
        feedback_memory: FeedbackMemory,
        sample_hypothesis: Hypothesis,
    ) -> None:
        """Test getting post-mortem for a hypothesis."""
        pm = PostMortem(
            hypothesis_id=sample_hypothesis.id,
            outcome="success",
            what_was_learned="Approach validated",
            learning_delta=LearningDelta(),
            insight_yield_score=0.5,
        )
        feedback_memory.add_post_mortem(pm)
        
        retrieved = feedback_memory.get_post_mortem_for_hypothesis(sample_hypothesis.id)
        
        assert retrieved is not None
        assert retrieved.outcome == "success"

    def test_get_all_post_mortems(
        self,
        feedback_memory: FeedbackMemory,
    ) -> None:
        """Test getting all post-mortems."""
        for i in range(3):
            pm = PostMortem(
                hypothesis_id=uuid4(),
                outcome=["success", "failure", "inconclusive"][i],
                what_was_learned=f"Learning {i}",
                learning_delta=LearningDelta(),
                insight_yield_score=0.5,
            )
            feedback_memory.add_post_mortem(pm)
        
        all_pms = feedback_memory.get_all_post_mortems()
        assert len(all_pms) == 3


class TestHumanOverrides:
    """Tests for human override logging."""

    def test_log_human_override(
        self,
        feedback_memory: FeedbackMemory,
        sample_hypothesis: Hypothesis,
    ) -> None:
        """Test logging a human override."""
        feedback_memory.log_human_override(
            hypothesis_id=sample_hypothesis.id,
            action="approved",
            reasoning="Expert judgment overrides Red Team concerns",
            overrider="dr_smith",
        )
        
        assert feedback_memory.stats()["total_human_overrides"] == 1

    def test_get_override_history(
        self,
        feedback_memory: FeedbackMemory,
        sample_hypothesis: Hypothesis,
    ) -> None:
        """Test getting override history."""
        feedback_memory.log_human_override(
            hypothesis_id=sample_hypothesis.id,
            action="approved",
            reasoning="Reason 1",
        )
        feedback_memory.log_human_override(
            hypothesis_id=uuid4(),
            action="rejected",
            reasoning="Reason 2",
        )
        
        # All history
        all_overrides = feedback_memory.get_override_history()
        assert len(all_overrides) == 2
        
        # Filtered by hypothesis
        filtered = feedback_memory.get_override_history(sample_hypothesis.id)
        assert len(filtered) == 1


class TestFeedbackMemoryPersistence:
    """Tests for feedback memory persistence."""

    def test_save_and_load(
        self,
        tmp_path: Path,
    ) -> None:
        """Test saving and loading feedback memory."""
        storage_path = tmp_path / "feedback.json"
        
        # Create and populate memory
        fm1 = FeedbackMemory(storage_path=storage_path)
        h_id = uuid4()
        
        fm1.record_failure(
            hypothesis_id=h_id,
            failure_type=FailureType.METHOD_TRANSFER,
            domain="test",
            notes="Test failure",
        )
        fm1.add_post_mortem(PostMortem(
            hypothesis_id=h_id,
            outcome="failure",
            what_was_learned="Test learning",
            learning_delta=LearningDelta(),
            insight_yield_score=0.5,
        ))
        fm1.log_human_override(
            hypothesis_id=h_id,
            action="reviewed",
            reasoning="Test review",
        )
        fm1.save_to_disk()
        
        # Load into new memory
        fm2 = FeedbackMemory(storage_path=storage_path)
        
        assert fm2.stats()["total_failures"] == 1
        assert fm2.stats()["total_post_mortems"] == 1
        assert fm2.stats()["total_human_overrides"] == 1


class TestFeedbackMemoryStats:
    """Tests for feedback memory statistics."""

    def test_comprehensive_stats(
        self,
        feedback_memory: FeedbackMemory,
    ) -> None:
        """Test comprehensive statistics."""
        # Add active failure
        feedback_memory.record_failure(
            hypothesis_id=uuid4(),
            failure_type=FailureType.METHOD_TRANSFER,
            domain="test1",
            notes="Active",
        )
        
        # Add expired failure
        failure = feedback_memory.record_failure(
            hypothesis_id=uuid4(),
            failure_type=FailureType.DATA_MISMATCH,
            domain="test2",
            notes="Expired",
        )
        failure.is_expired = True
        
        # Add post-mortem
        feedback_memory.add_post_mortem(PostMortem(
            hypothesis_id=uuid4(),
            outcome="success",
            what_was_learned="Test",
            learning_delta=LearningDelta(),
            insight_yield_score=0.5,
        ))
        
        stats = feedback_memory.stats()
        
        assert stats["total_failures"] == 2
        assert stats["active_failures"] == 1
        assert stats["expired_failures"] == 1
        assert stats["total_post_mortems"] == 1
        assert stats["reevaluation_candidates"] == 1
