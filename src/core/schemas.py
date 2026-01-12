"""
Epistemic Research Agent - Data Schemas

All Pydantic models for the epistemic system. Every artifact carries
explicit uncertainty as mandated by the System Constitution.
"""

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


# =============================================================================
# ENUMS
# =============================================================================


class RiskLevel(str, Enum):
    """Risk classification for hypotheses."""

    CONSERVATIVE = "conservative"
    EXPLORATORY = "exploratory"
    HIGH_RISK = "high_risk"


class HypothesisStatus(str, Enum):
    """Lifecycle status of a hypothesis."""

    PROPOSED = "proposed"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    TESTED = "tested"
    FALSIFIED = "falsified"
    VALIDATED = "validated"


class UncertaintySource(str, Enum):
    """Categorized sources of epistemic uncertainty."""

    SMALL_SAMPLE = "small_sample"
    OBSERVATIONAL_ONLY = "observational_only"
    SELF_REPORTED_DATA = "self_reported_data"
    DOMAIN_BIAS_POSSIBLE = "domain_bias_possible"
    METHOD_ASSUMPTION_MISMATCH = "method_assumption_mismatch"
    ADJACENT_DOMAIN_UNKNOWNS = "adjacent_domain_unknowns"
    NEGATIVE_RESULTS_UNOBSERVED = "negative_results_unobserved"
    METHOD_TRANSFER = "method_transfer"
    DATA_AVAILABILITY = "data_availability"
    INSTITUTIONAL_CONSTRAINTS = "institutional_constraints"
    TACIT_DOMAIN_KNOWLEDGE_MISSING = "tacit_domain_knowledge_missing"
    CULTURAL_BIAS = "cultural_bias"
    TEMPORAL_FRAGILITY = "temporal_fragility"
    CORRELATED_ERROR = "correlated_error"


class EvidenceType(str, Enum):
    """Type of evidence supporting a claim."""

    EXPERIMENTAL = "experimental"
    OBSERVATIONAL = "observational"
    META_ANALYSIS = "meta_analysis"
    THEORETICAL = "theoretical"
    CASE_STUDY = "case_study"
    SURVEY = "survey"
    SIMULATION = "simulation"


class FailureType(str, Enum):
    """Classification of hypothesis failure."""

    METHOD_TRANSFER = "method_transfer"
    ASSUMPTION_VIOLATION = "assumption_violation"
    DATA_MISMATCH = "data_mismatch"
    THEORETICAL_FLAW = "theoretical_flaw"
    PRACTICAL_CONSTRAINT = "practical_constraint"
    SOCIAL_REJECTION = "social_rejection"


# =============================================================================
# BASE MODELS
# =============================================================================


class EpistemicBase(BaseModel):
    """Base model with ID and timestamps for all epistemic objects."""

    id: UUID = Field(default_factory=uuid4)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_validated: Optional[datetime] = None

    class Config:
        """Pydantic configuration."""

        use_enum_values = True


# =============================================================================
# LITERATURE CARTOGRAPHER OUTPUTS
# =============================================================================


class Claim(BaseModel):
    """A single extracted claim from a paper."""

    text: str = Field(..., description="The claim statement")
    confidence_estimate: float = Field(
        ..., ge=0.0, le=1.0, description="Confidence in claim (0-1)"
    )
    uncertainty_sources: list[UncertaintySource] = Field(
        default_factory=list, description="Sources of uncertainty"
    )


class ClaimNode(EpistemicBase):
    """A claim node in the knowledge graph."""

    claim: Claim
    paper_id: str = Field(..., description="Source paper identifier")
    section: str = Field(..., description="Paper section (intro, methods, results)")
    evidence_type: EvidenceType
    sample_size: Optional[int] = None
    replication_status: Optional[str] = None
    confidence_half_life_days: int = Field(
        default=365, description="Days until confidence halves"
    )


class MethodNode(EpistemicBase):
    """A research method extracted from literature."""

    method_id: str = Field(..., description="Unique method identifier")
    name: str = Field(..., description="Method name")
    description: str = Field(..., description="Method description")
    assumptions: list[str] = Field(
        default_factory=list, description="Underlying assumptions"
    )
    data_type: str = Field(..., description="Type of data the method handles")
    domain: str = Field(..., description="Primary domain of application")
    limitations: list[str] = Field(default_factory=list)
    confidence_half_life_days: int = Field(default=547)


class CitationEdge(BaseModel):
    """A citation relationship between papers."""

    from_paper: str = Field(..., description="Citing paper ID")
    to_paper: str = Field(..., description="Cited paper ID")
    context: str = Field(..., description="Context of citation")
    relationship_type: str = Field(
        default="cites", description="Type: supports, contradicts, extends"
    )


# =============================================================================
# INTERSECTION & TENSION AGENT OUTPUTS
# =============================================================================


class IntersectionCandidate(EpistemicBase):
    """A detected intersection between claims/methods across domains."""

    claims_involved: list[UUID] = Field(..., description="IDs of involved claims")
    methods_involved: list[str] = Field(..., description="IDs of involved methods")
    rationale: str = Field(..., description="Why this intersection is notable")
    uncertainty_sources: list[UncertaintySource] = Field(default_factory=list)
    novelty_confidence_within_corpus: float = Field(
        ..., ge=0.0, le=1.0, description="Novelty confidence scoped to corpus"
    )


class ContradictionCluster(EpistemicBase):
    """A set of conflicting claims detected in the literature."""

    conflicting_claim_ids: list[UUID] = Field(..., description="IDs of claims")
    shared_context: str = Field(..., description="Context where contradiction occurs")
    severity: str = Field(..., description="low, medium, high")
    possible_explanations: list[str] = Field(default_factory=list)


class GapSignal(EpistemicBase):
    """A detected gap in the research landscape."""

    description: str = Field(..., description="Description of the gap")
    missing_method: Optional[str] = Field(
        None, description="Method that hasn't been applied"
    )
    adjacent_domains: list[str] = Field(
        default_factory=list, description="Related domains"
    )
    opportunity_score: float = Field(
        ..., ge=0.0, le=1.0, description="Estimated research opportunity"
    )


# =============================================================================
# HYPOTHESIS CONSTRUCTOR OUTPUTS
# =============================================================================


class ConstraintViolation(BaseModel):
    """Record of an intentionally violated epistemic constraint."""

    violated_rule: str = Field(..., description="The rule being violated")
    rationale: str = Field(..., description="Why violation is acceptable")
    expected_failure_mode: str = Field(..., description="How this might fail")


class Hypothesis(EpistemicBase):
    """A generated research hypothesis with full epistemic metadata."""

    statement: str = Field(..., description="The hypothesis statement")
    assumptions: list[str] = Field(..., description="Explicit assumptions")
    test_design: str = Field(..., description="How to test this hypothesis")
    required_data: list[str] = Field(
        default_factory=list, description="Data needed for testing"
    )
    falsification_condition: str = Field(
        ..., description="What would falsify this hypothesis"
    )
    uncertainty_sources: list[UncertaintySource] = Field(default_factory=list)
    epistemic_risk_level: RiskLevel = Field(default=RiskLevel.CONSERVATIVE)
    status: HypothesisStatus = Field(default=HypothesisStatus.PROPOSED)
    source_intersections: list[UUID] = Field(
        default_factory=list, description="IDs of source intersections"
    )
    source_contradictions: list[UUID] = Field(default_factory=list)
    source_gaps: list[UUID] = Field(default_factory=list)
    constraint_violation: Optional[ConstraintViolation] = Field(
        None, description="For high-risk hypotheses only"
    )
    red_team_score: Optional[float] = Field(None, ge=0.0, le=1.0)


# =============================================================================
# RED TEAM AGENT OUTPUTS
# =============================================================================


class AssumptionRisk(BaseModel):
    """Risk assessment for a hypothesis assumption."""

    assumption: str
    failure_history: str = Field(..., description="Known failures of this assumption")
    confidence_penalty: float = Field(
        ..., ge=0.0, le=1.0, description="Penalty to confidence"
    )


class RedTeamReport(EpistemicBase):
    """Adversarial analysis of a hypothesis."""

    hypothesis_id: UUID
    fatal_flaws: list[str] = Field(
        default_factory=list, description="Blocking issues"
    )
    soft_risks: list[str] = Field(
        default_factory=list, description="Concerning but not fatal issues"
    )
    assumption_risks: list[AssumptionRisk] = Field(default_factory=list)
    method_transfer_risk: str = Field(
        default="low", description="high, medium, low"
    )
    transfer_failure_examples: list[str] = Field(default_factory=list)
    correlated_error_risk: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Risk of correlated errors"
    )
    citation_cascade_detected: bool = Field(default=False)
    temporal_risk: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Risk due to temporal factors"
    )
    outdated_dependencies: list[str] = Field(default_factory=list)
    confidence_adjustment: float = Field(
        ..., ge=-1.0, le=0.0, description="Adjustment to hypothesis confidence"
    )
    recommendation: str = Field(
        ..., description="reject, revise, proceed_with_caution"
    )


# =============================================================================
# POST-MORTEM & LEARNING
# =============================================================================


class LearningDelta(BaseModel):
    """What was learned from a hypothesis outcome."""

    assumptions_invalidated: list[str] = Field(default_factory=list)
    new_constraints_discovered: list[str] = Field(default_factory=list)
    domain_understanding_shift: str = Field(
        default="low", description="low, medium, high"
    )


class PostMortem(EpistemicBase):
    """Post-mortem analysis of a pursued hypothesis."""

    hypothesis_id: UUID
    outcome: str = Field(..., description="success, failure, inconclusive")
    what_was_learned: str
    learning_delta: LearningDelta
    which_checks_helped: list[str] = Field(default_factory=list)
    which_checks_overreached: list[str] = Field(default_factory=list)
    insight_yield_score: float = Field(
        ..., ge=0.0, le=1.0, description="Value of insights gained"
    )


# =============================================================================
# FAILURE & DECAY
# =============================================================================


class FailureRecord(EpistemicBase):
    """Record of a failed hypothesis for learning."""

    hypothesis_id: UUID
    failure_type: FailureType
    domain: str
    notes: str
    confidence: float = Field(
        default=1.0, ge=0.0, le=1.0, description="Confidence this is a real failure"
    )
    expires_at: Optional[datetime] = Field(
        None, description="When this failure becomes historical context"
    )
    is_expired: bool = Field(default=False)


class ReevaluationCandidate(EpistemicBase):
    """A previously rejected idea eligible for reconsideration."""

    original_hypothesis_id: UUID
    prior_failure_reason: str
    whats_changed_since: str
    updated_assumptions: list[str] = Field(default_factory=list)
    reevaluation_score: float = Field(
        ..., ge=0.0, le=1.0, description="Priority for reevaluation"
    )


# =============================================================================
# BATCH & ORCHESTRATION
# =============================================================================


class HypothesisBatch(BaseModel):
    """A batch of hypotheses with risk distribution."""

    batch_id: UUID = Field(default_factory=uuid4)
    hypotheses: list[Hypothesis] = Field(default_factory=list)
    conservative_count: int = Field(default=0)
    exploratory_count: int = Field(default=0)
    high_risk_count: int = Field(default=0)
    meets_distribution_requirement: bool = Field(default=False)


class AnomalyFlag(BaseModel):
    """A flag indicating something unexpected in the system."""

    description: str
    category: str = Field(..., description="repeated_rejection, persistent_gap, etc.")
    related_ids: list[UUID] = Field(default_factory=list)
    flagged_at: datetime = Field(default_factory=datetime.utcnow)
