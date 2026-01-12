"""
Unit tests for Pydantic schemas.

Tests schema validation, defaults, and constraints.
"""

import pytest
from datetime import datetime
from uuid import UUID

from src.core.schemas import (
    Claim,
    ClaimNode,
    MethodNode,
    CitationEdge,
    IntersectionCandidate,
    ContradictionCluster,
    GapSignal,
    Hypothesis,
    RedTeamReport,
    PostMortem,
    FailureRecord,
    HypothesisBatch,
    RiskLevel,
    HypothesisStatus,
    UncertaintySource,
    EvidenceType,
    FailureType,
    ConstraintViolation,
    LearningDelta,
    AssumptionRisk,
)


class TestClaim:
    """Tests for Claim schema."""

    def test_claim_creation(self) -> None:
        """Test basic claim creation."""
        claim = Claim(
            text="Neural networks can approximate any function",
            confidence_estimate=0.9,
        )
        assert claim.text == "Neural networks can approximate any function"
        assert claim.confidence_estimate == 0.9
        assert claim.uncertainty_sources == []

    def test_claim_with_uncertainty(self) -> None:
        """Test claim with uncertainty sources."""
        claim = Claim(
            text="Treatment X is effective",
            confidence_estimate=0.6,
            uncertainty_sources=[
                UncertaintySource.SMALL_SAMPLE,
                UncertaintySource.OBSERVATIONAL_ONLY,
            ],
        )
        assert len(claim.uncertainty_sources) == 2
        assert UncertaintySource.SMALL_SAMPLE in claim.uncertainty_sources

    def test_claim_confidence_bounds(self) -> None:
        """Test confidence estimate bounds."""
        # Valid bounds
        Claim(text="Test", confidence_estimate=0.0)
        Claim(text="Test", confidence_estimate=1.0)
        
        # Invalid bounds
        with pytest.raises(ValueError):
            Claim(text="Test", confidence_estimate=-0.1)
        
        with pytest.raises(ValueError):
            Claim(text="Test", confidence_estimate=1.1)


class TestClaimNode:
    """Tests for ClaimNode schema."""

    def test_claim_node_creation(self, sample_claim: Claim) -> None:
        """Test claim node creation."""
        node = ClaimNode(
            claim=sample_claim,
            paper_id="paper-123",
            section="methods",
            evidence_type=EvidenceType.EXPERIMENTAL,
        )
        assert isinstance(node.id, UUID)
        assert node.paper_id == "paper-123"
        assert node.evidence_type == EvidenceType.EXPERIMENTAL
        assert node.confidence_half_life_days == 365  # Default

    def test_claim_node_with_sample_size(self, sample_claim: Claim) -> None:
        """Test claim node with sample size."""
        node = ClaimNode(
            claim=sample_claim,
            paper_id="paper-456",
            section="results",
            evidence_type=EvidenceType.META_ANALYSIS,
            sample_size=5000,
            replication_status="replicated",
        )
        assert node.sample_size == 5000
        assert node.replication_status == "replicated"


class TestMethodNode:
    """Tests for MethodNode schema."""

    def test_method_node_creation(self) -> None:
        """Test method node creation."""
        method = MethodNode(
            method_id="m-001",
            name="Randomized Controlled Trial",
            description="Gold standard for causal inference",
            assumptions=["Random assignment", "No confounders"],
            data_type="clinical",
            domain="medicine",
        )
        assert method.method_id == "m-001"
        assert len(method.assumptions) == 2
        assert method.confidence_half_life_days == 547  # Default


class TestHypothesis:
    """Tests for Hypothesis schema."""

    def test_hypothesis_creation(self) -> None:
        """Test basic hypothesis creation."""
        hypothesis = Hypothesis(
            statement="If X then Y",
            assumptions=["A1", "A2"],
            test_design="Compare X and Y groups",
            falsification_condition="Y not observed when X present",
        )
        assert hypothesis.status == HypothesisStatus.PROPOSED
        assert hypothesis.epistemic_risk_level == RiskLevel.CONSERVATIVE
        assert hypothesis.red_team_score is None

    def test_hypothesis_with_risk_level(self) -> None:
        """Test hypothesis with specific risk level."""
        hypothesis = Hypothesis(
            statement="Novel cross-domain application",
            assumptions=["Domain transfer works"],
            test_design="Apply method from A to B",
            falsification_condition="Performance drops >50%",
            epistemic_risk_level=RiskLevel.HIGH_RISK,
            constraint_violation=ConstraintViolation(
                violated_rule="method_transfer_conservatism",
                rationale="No alternative methods exist",
                expected_failure_mode="dataset mismatch",
            ),
        )
        assert hypothesis.epistemic_risk_level == RiskLevel.HIGH_RISK
        assert hypothesis.constraint_violation is not None
        assert hypothesis.constraint_violation.violated_rule == "method_transfer_conservatism"

    def test_hypothesis_requires_falsification(self) -> None:
        """Test that hypothesis requires falsification condition."""
        with pytest.raises(ValueError):
            Hypothesis(
                statement="If X then Y",
                assumptions=["A1"],
                test_design="Test X",
                # Missing falsification_condition
            )


class TestRedTeamReport:
    """Tests for RedTeamReport schema."""

    def test_red_team_report_creation(self, sample_hypothesis: Hypothesis) -> None:
        """Test red team report creation."""
        report = RedTeamReport(
            hypothesis_id=sample_hypothesis.id,
            fatal_flaws=["Dataset not available"],
            soft_risks=["Limited expertise in target domain"],
            assumption_risks=[
                AssumptionRisk(
                    assumption="LoRA transfers across domains",
                    failure_history="Failed in vision tasks",
                    confidence_penalty=0.3,
                ),
            ],
            method_transfer_risk="high",
            correlated_error_risk=0.4,
            confidence_adjustment=-0.3,
            recommendation="revise",
        )
        assert len(report.fatal_flaws) == 1
        assert len(report.assumption_risks) == 1
        assert report.recommendation == "revise"

    def test_confidence_adjustment_bounds(self, sample_hypothesis: Hypothesis) -> None:
        """Test confidence adjustment bounds."""
        # Valid adjustment
        RedTeamReport(
            hypothesis_id=sample_hypothesis.id,
            confidence_adjustment=-0.5,
            recommendation="proceed_with_caution",
        )
        
        # Invalid adjustment (positive)
        with pytest.raises(ValueError):
            RedTeamReport(
                hypothesis_id=sample_hypothesis.id,
                confidence_adjustment=0.1,
                recommendation="proceed",
            )


class TestPostMortem:
    """Tests for PostMortem schema."""

    def test_post_mortem_creation(self, sample_hypothesis: Hypothesis) -> None:
        """Test post-mortem creation."""
        pm = PostMortem(
            hypothesis_id=sample_hypothesis.id,
            outcome="failure",
            what_was_learned="Domain transfer requires adaptation",
            learning_delta=LearningDelta(
                assumptions_invalidated=["Direct transfer works"],
                new_constraints_discovered=["Need domain-specific tuning"],
                domain_understanding_shift="high",
            ),
            which_checks_helped=["Red Team method transfer check"],
            insight_yield_score=0.8,
        )
        assert pm.outcome == "failure"
        assert pm.insight_yield_score == 0.8
        assert len(pm.learning_delta.assumptions_invalidated) == 1


class TestFailureRecord:
    """Tests for FailureRecord schema."""

    def test_failure_record_creation(self, sample_hypothesis: Hypothesis) -> None:
        """Test failure record creation."""
        failure = FailureRecord(
            hypothesis_id=sample_hypothesis.id,
            failure_type=FailureType.METHOD_TRANSFER,
            domain="medical-nlp",
            notes="Method did not transfer due to domain-specific terminology",
        )
        assert failure.failure_type == FailureType.METHOD_TRANSFER
        assert failure.confidence == 1.0  # Default
        assert failure.is_expired is False

    def test_failure_with_expiration(self, sample_hypothesis: Hypothesis) -> None:
        """Test failure record with expiration."""
        failure = FailureRecord(
            hypothesis_id=sample_hypothesis.id,
            failure_type=FailureType.DATA_MISMATCH,
            domain="climate-science",
            notes="Data format incompatibility",
            expires_at=datetime(2025, 12, 31),
        )
        assert failure.expires_at is not None


class TestHypothesisBatch:
    """Tests for HypothesisBatch schema."""

    def test_batch_creation(self, sample_hypothesis: Hypothesis) -> None:
        """Test hypothesis batch creation."""
        batch = HypothesisBatch(
            hypotheses=[sample_hypothesis],
            conservative_count=0,
            exploratory_count=1,
            high_risk_count=0,
        )
        assert len(batch.hypotheses) == 1
        assert batch.exploratory_count == 1
        assert batch.meets_distribution_requirement is False  # No high-risk

    def test_empty_batch(self) -> None:
        """Test empty batch creation."""
        batch = HypothesisBatch()
        assert len(batch.hypotheses) == 0
        assert batch.conservative_count == 0


class TestIntersectionCandidate:
    """Tests for IntersectionCandidate schema."""

    def test_intersection_candidate_creation(self) -> None:
        """Test intersection candidate creation."""
        intersection = IntersectionCandidate(
            claims_involved=[],
            methods_involved=["method-001", "method-002"],
            rationale="Both methods address similar problems but are never combined",
            novelty_confidence_within_corpus=0.75,
        )
        assert len(intersection.methods_involved) == 2
        assert intersection.novelty_confidence_within_corpus == 0.75


class TestContradictionCluster:
    """Tests for ContradictionCluster schema."""

    def test_contradiction_cluster_creation(self) -> None:
        """Test contradiction cluster creation."""
        cluster = ContradictionCluster(
            conflicting_claim_ids=[],
            shared_context="Effect of treatment X on outcome Y",
            severity="medium",
            possible_explanations=["Different populations", "Measurement differences"],
        )
        assert cluster.severity == "medium"
        assert len(cluster.possible_explanations) == 2


class TestGapSignal:
    """Tests for GapSignal schema."""

    def test_gap_signal_creation(self) -> None:
        """Test gap signal creation."""
        gap = GapSignal(
            description="No studies apply deep learning to traditional medicine",
            missing_method="transformer-based analysis",
            adjacent_domains=["NLP", "ethnobotany"],
            opportunity_score=0.9,
        )
        assert gap.opportunity_score == 0.9
        assert len(gap.adjacent_domains) == 2
