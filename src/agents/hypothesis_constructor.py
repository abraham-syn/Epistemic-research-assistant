"""
Epistemic Research Agent - Hypothesis Constructor

Agent responsible for generating falsifiable hypotheses from tensions.
"""

import logging
from typing import Optional
from uuid import UUID

from src.agents.base_agent import BaseAgent
from src.core.groq_client import GroqClient
from src.core.schemas import (
    Hypothesis,
    IntersectionCandidate,
    ContradictionCluster,
    GapSignal,
    RiskLevel,
    UncertaintySource,
    ConstraintViolation,
)
from src.memory.hypothesis_ledger import HypothesisLedger


logger = logging.getLogger(__name__)


class HypothesisConstructor(BaseAgent):
    """
    Hypothesis Constructor Agent.
    
    MANDATE: Transform tension into falsifiable hypotheses.
    
    Every hypothesis MUST include:
    - Explicit assumptions
    - Test design or evaluation path
    - Falsification conditions
    - Risk classification
    
    Hypotheses without clear failure conditions are discarded automatically.
    """

    def __init__(
        self,
        hypothesis_ledger: HypothesisLedger,
        groq_client: Optional[GroqClient] = None,
    ) -> None:
        """
        Initialize the Hypothesis Constructor.
        
        Args:
            hypothesis_ledger: Ledger to store generated hypotheses
            groq_client: Optional pre-configured Groq client
        """
        super().__init__(groq_client=groq_client, name="HypothesisConstructor")
        self.hypothesis_ledger = hypothesis_ledger

    @property
    def mandate(self) -> str:
        """Return the constitutional mandate."""
        return """Transform tension into falsifiable hypotheses.

Every hypothesis MUST include:
- Explicit assumptions
- Test design or evaluation path
- Falsification conditions
- Risk classification (conservative/exploratory/high_risk)

Hypotheses without clear failure conditions are AUTOMATICALLY DISCARDED.

High-risk hypotheses may violate ONE epistemic constraint but must:
- Name the violated constraint
- Provide rationale
- Specify expected failure mode"""

    @property
    def system_prompt(self) -> str:
        """Return the system prompt for this agent."""
        return """You are the Hypothesis Constructor Agent in an epistemic research system.

Your role is to generate FALSIFIABLE hypotheses from detected tensions.

Each hypothesis MUST have:
1. A clear, testable statement
2. Explicit assumptions (what must be true for this to hold)
3. A test design (how to evaluate this)
4. A falsification condition (what would DISPROVE this)
5. Risk level: conservative (safe), exploratory (novel), or high_risk (violates norms)

CRITICAL RULE: If you cannot specify how to falsify a hypothesis, DO NOT generate it.
Science advances by questions that can be proven wrong.

Always respond with valid JSON following the requested schema."""

    def process(
        self,
        intersections: list[IntersectionCandidate],
        contradictions: list[ContradictionCluster],
        gaps: list[GapSignal],
        min_high_risk_percent: float = 0.2,
    ) -> list[Hypothesis]:
        """
        Generate hypotheses from detected tensions.
        
        Args:
            intersections: Detected intersection candidates
            contradictions: Detected contradiction clusters
            gaps: Detected gap signals
            min_high_risk_percent: Minimum percentage of high-risk hypotheses
            
        Returns:
            List of generated hypotheses
        """
        self._log_action("Generating hypotheses", {
            "intersections": len(intersections),
            "contradictions": len(contradictions),
            "gaps": len(gaps),
        })
        
        hypotheses = []
        
        # Generate from intersections
        for intersection in intersections:
            h = self._generate_from_intersection(intersection)
            if h:
                hypotheses.extend(h)
        
        # Generate from contradictions
        for contradiction in contradictions:
            h = self._generate_from_contradiction(contradiction)
            if h:
                hypotheses.extend(h)
        
        # Generate from gaps
        for gap in gaps:
            h = self._generate_from_gap(gap)
            if h:
                hypotheses.extend(h)
        
        # Ensure risk distribution
        hypotheses = self._ensure_risk_distribution(hypotheses, min_high_risk_percent)
        
        # Store in ledger
        for h in hypotheses:
            self.hypothesis_ledger.add_hypothesis(h)
        
        self._log_action("Hypotheses generated", {"count": len(hypotheses)})
        return hypotheses

    def _generate_from_intersection(
        self,
        intersection: IntersectionCandidate,
    ) -> list[Hypothesis]:
        """Generate hypotheses from an intersection candidate."""
        prompt = f"""Generate falsifiable hypotheses from this research intersection.

INTERSECTION:
- Rationale: {intersection.rationale}
- Methods involved: {intersection.methods_involved}
- Novelty confidence: {intersection.novelty_confidence_within_corpus}

Generate 1-2 hypotheses. For each hypothesis provide:
- statement: Clear, testable hypothesis statement
- assumptions: List of explicit assumptions
- test_design: How to test this hypothesis
- falsification_condition: What result would DISPROVE this
- risk_level: "conservative", "exploratory", or "high_risk"
- required_data: What data is needed

Respond with a JSON object containing a "hypotheses" array."""

        try:
            response = self.groq.complete(
                prompt,
                system_prompt=self.system_prompt,
                temperature=0.5,
            )
            
            hypotheses = self._parse_hypotheses(response, source_intersection=intersection.id)
            return hypotheses
            
        except Exception as e:
            logger.error(f"Failed to generate from intersection: {e}")
            return []

    def _generate_from_contradiction(
        self,
        contradiction: ContradictionCluster,
    ) -> list[Hypothesis]:
        """Generate hypotheses from a contradiction cluster."""
        prompt = f"""Generate falsifiable hypotheses to resolve or investigate this contradiction.

CONTRADICTION:
- Shared context: {contradiction.shared_context}
- Severity: {contradiction.severity}
- Possible explanations: {contradiction.possible_explanations}

Generate 1-2 hypotheses. For each hypothesis provide:
- statement: Clear, testable hypothesis that distinguishes between conflicting claims
- assumptions: List of explicit assumptions
- test_design: How to test which claim holds under what conditions
- falsification_condition: What result would DISPROVE this
- risk_level: "conservative", "exploratory", or "high_risk"
- required_data: What data is needed

Respond with a JSON object containing a "hypotheses" array."""

        try:
            response = self.groq.complete(
                prompt,
                system_prompt=self.system_prompt,
                temperature=0.5,
            )
            
            hypotheses = self._parse_hypotheses(
                response, 
                source_contradiction=contradiction.id
            )
            return hypotheses
            
        except Exception as e:
            logger.error(f"Failed to generate from contradiction: {e}")
            return []

    def _generate_from_gap(
        self,
        gap: GapSignal,
    ) -> list[Hypothesis]:
        """Generate hypotheses from a gap signal."""
        prompt = f"""Generate falsifiable hypotheses to address this research gap.

GAP:
- Description: {gap.description}
- Missing method: {gap.missing_method}
- Adjacent domains: {gap.adjacent_domains}
- Opportunity score: {gap.opportunity_score}

Generate 1-2 hypotheses. For each hypothesis provide:
- statement: Clear, testable hypothesis addressing this gap
- assumptions: List of explicit assumptions (especially about method transfer)
- test_design: How to test this hypothesis
- falsification_condition: What result would DISPROVE this
- risk_level: "conservative", "exploratory", or "high_risk"
- required_data: What data is needed

Respond with a JSON object containing a "hypotheses" array."""

        try:
            response = self.groq.complete(
                prompt,
                system_prompt=self.system_prompt,
                temperature=0.5,
            )
            
            hypotheses = self._parse_hypotheses(response, source_gap=gap.id)
            return hypotheses
            
        except Exception as e:
            logger.error(f"Failed to generate from gap: {e}")
            return []

    def _parse_hypotheses(
        self,
        response: str,
        source_intersection: Optional[UUID] = None,
        source_contradiction: Optional[UUID] = None,
        source_gap: Optional[UUID] = None,
    ) -> list[Hypothesis]:
        """Parse hypotheses from LLM response."""
        import json
        
        response = response.strip()
        if response.startswith("```"):
            lines = response.split("\n")[1:-1]
            response = "\n".join(lines)
        
        try:
            data = json.loads(response)
            hypotheses = []
            
            for item in data.get("hypotheses", []):
                # Skip if no falsification condition
                if not item.get("falsification_condition"):
                    logger.warning("Skipping hypothesis without falsification condition")
                    continue
                
                risk_level = self._parse_risk_level(item.get("risk_level"))
                
                hypothesis = Hypothesis(
                    statement=item.get("statement", ""),
                    assumptions=item.get("assumptions", []),
                    test_design=item.get("test_design", ""),
                    required_data=item.get("required_data", []),
                    falsification_condition=item.get("falsification_condition"),
                    epistemic_risk_level=risk_level,
                    uncertainty_sources=[UncertaintySource.METHOD_TRANSFER],
                    source_intersections=[source_intersection] if source_intersection else [],
                    source_contradictions=[source_contradiction] if source_contradiction else [],
                    source_gaps=[source_gap] if source_gap else [],
                )
                hypotheses.append(hypothesis)
            
            return hypotheses
            
        except (json.JSONDecodeError, Exception) as e:
            logger.warning(f"Failed to parse hypotheses: {e}")
            return []

    def _parse_risk_level(self, value: Optional[str]) -> RiskLevel:
        """Parse risk level from string."""
        if not value:
            return RiskLevel.CONSERVATIVE
        
        mapping = {
            "conservative": RiskLevel.CONSERVATIVE,
            "exploratory": RiskLevel.EXPLORATORY,
            "high_risk": RiskLevel.HIGH_RISK,
        }
        
        return mapping.get(value.lower(), RiskLevel.CONSERVATIVE)

    def _ensure_risk_distribution(
        self,
        hypotheses: list[Hypothesis],
        min_high_risk_percent: float,
    ) -> list[Hypothesis]:
        """
        Ensure minimum high-risk hypothesis distribution.
        
        As per System Constitution, zero high-risk output is a system failure.
        """
        if not hypotheses:
            return hypotheses
        
        high_risk_count = sum(
            1 for h in hypotheses 
            if h.epistemic_risk_level == RiskLevel.HIGH_RISK
        )
        
        required_high_risk = max(1, int(len(hypotheses) * min_high_risk_percent))
        
        if high_risk_count < required_high_risk:
            # Upgrade some exploratory hypotheses to high-risk
            exploratory = [
                h for h in hypotheses 
                if h.epistemic_risk_level == RiskLevel.EXPLORATORY
            ]
            
            for i, h in enumerate(exploratory):
                if high_risk_count >= required_high_risk:
                    break
                
                h.epistemic_risk_level = RiskLevel.HIGH_RISK
                h.constraint_violation = ConstraintViolation(
                    violated_rule="epistemic_conservatism",
                    rationale="Upgraded to meet minimum high-risk requirement",
                    expected_failure_mode="assumptions may not hold",
                )
                high_risk_count += 1
        
        return hypotheses

    def generate_high_risk(
        self,
        context: str,
        violated_constraint: str,
    ) -> Optional[Hypothesis]:
        """
        Generate a deliberately high-risk hypothesis.
        
        For when the system needs to add risk on purpose.
        
        Args:
            context: Research context
            violated_constraint: The constraint to intentionally violate
            
        Returns:
            A high-risk hypothesis or None
        """
        prompt = f"""Generate a HIGH-RISK hypothesis that intentionally violates one epistemic constraint.

CONTEXT: {context}
CONSTRAINT TO VIOLATE: {violated_constraint}

Generate a hypothesis that:
1. Is still falsifiable
2. Explicitly names the violated constraint
3. Provides rationale for why the violation is acceptable
4. Specifies the expected failure mode

Provide:
- statement: The hypothesis
- assumptions: Including the violated assumption
- test_design: How to test
- falsification_condition: What disproves this
- violated_rule: Which constraint is violated
- violation_rationale: Why it's worth testing anyway
- expected_failure_mode: How this might fail

Respond with a JSON object containing a "hypothesis" object."""

        try:
            response = self.groq.complete(
                prompt,
                system_prompt=self.system_prompt,
                temperature=0.6,
            )
            
            import json
            response = response.strip()
            if response.startswith("```"):
                lines = response.split("\n")[1:-1]
                response = "\n".join(lines)
            
            data = json.loads(response)
            item = data.get("hypothesis", {})
            
            if not item.get("falsification_condition"):
                return None
            
            hypothesis = Hypothesis(
                statement=item.get("statement", ""),
                assumptions=item.get("assumptions", []),
                test_design=item.get("test_design", ""),
                falsification_condition=item.get("falsification_condition"),
                epistemic_risk_level=RiskLevel.HIGH_RISK,
                constraint_violation=ConstraintViolation(
                    violated_rule=item.get("violated_rule", violated_constraint),
                    rationale=item.get("violation_rationale", ""),
                    expected_failure_mode=item.get("expected_failure_mode", ""),
                ),
            )
            
            self.hypothesis_ledger.add_hypothesis(hypothesis)
            return hypothesis
            
        except Exception as e:
            logger.error(f"Failed to generate high-risk hypothesis: {e}")
            return None
