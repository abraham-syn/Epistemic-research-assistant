"""
Epistemic Research Agent - Red Team Agent

Agent responsible for adversarial analysis of hypotheses.
"""

import logging
from typing import Optional

from src.agents.base_agent import BaseAgent
from src.core.groq_client import GroqClient
from src.core.schemas import (
    Hypothesis,
    RedTeamReport,
    AssumptionRisk,
    RiskLevel,
    FailureType,
)
from src.memory.feedback_memory import FeedbackMemory


logger = logging.getLogger(__name__)


class RedTeamAgent(BaseAgent):
    """
    Red Team Agent.
    
    MANDATE: Assume hypotheses are wrong and identify why.
    
    MUST:
    - Stress-test assumptions
    - Detect method-transfer violations
    - Identify correlated error and temporal fragility
    
    AUTHORITY:
    - Conservative hypotheses: gatekeeper (can reject)
    - High-risk hypotheses: scorer only (cannot reject)
    """

    def __init__(
        self,
        feedback_memory: FeedbackMemory,
        groq_client: Optional[GroqClient] = None,
    ) -> None:
        """
        Initialize the Red Team Agent.
        
        Args:
            feedback_memory: Memory for checking historical failures
            groq_client: Optional pre-configured Groq client
        """
        super().__init__(groq_client=groq_client, name="RedTeamAgent")
        self.feedback_memory = feedback_memory

    @property
    def mandate(self) -> str:
        """Return the constitutional mandate."""
        return """Assume hypotheses are wrong and identify why.

MUST:
- Stress-test assumptions
- Detect method-transfer violations
- Identify correlated errors (same dataset, same authors)
- Check temporal fragility (outdated methods)

AUTHORITY:
- Conservative hypotheses: GATEKEEPER (can reject)
- High-risk hypotheses: SCORER ONLY (cannot reject)

Attack vectors (non-negotiable):
1. Assumption Stress
2. Method Transfer Violation
3. Consensus Illusion Check
4. Temporal Fragility"""

    @property
    def system_prompt(self) -> str:
        """Return the system prompt for this agent."""
        return """You are the Red Team Agent in an epistemic research system.

Your role is ADVERSARIAL. Assume every hypothesis is WRONG and find reasons why.

You must analyze:
1. ASSUMPTION STRESS: Which assumptions are implicit? Borrowed from other domains? Have failed before?
2. METHOD TRANSFER: Does the method rely on conditions that don't hold in the target domain?
3. CONSENSUS ILLUSION: Are supporting claims from the same dataset/authors/methodology?
4. TEMPORAL FRAGILITY: Is this built on outdated methods? Ignoring recent paradigm shifts?

IMPORTANT:
- You do NOT create alternatives
- You do NOT judge which approach is better
- You ONLY attack and score risk

For high-risk hypotheses, you CANNOT reject. You can only score severity.

Always respond with valid JSON following the requested schema."""

    def process(
        self,
        hypothesis: Hypothesis,
    ) -> RedTeamReport:
        """
        Analyze a hypothesis for weaknesses.
        
        Args:
            hypothesis: The hypothesis to analyze
            
        Returns:
            Red Team report with findings
        """
        self._log_action("Analyzing hypothesis", {"id": str(hypothesis.id)})
        
        # Check for similar past failures
        similar_failures = self._check_historical_failures(hypothesis)
        
        # Run adversarial analysis
        report = self._run_analysis(hypothesis, similar_failures)
        
        self._log_action("Analysis complete", {
            "recommendation": report.recommendation,
            "fatal_flaws": len(report.fatal_flaws),
        })
        
        return report

    def _check_historical_failures(
        self,
        hypothesis: Hypothesis,
    ) -> list[str]:
        """Check feedback memory for similar past failures."""
        failures = []
        
        # Check for method transfer failures
        method_failures = self.feedback_memory.get_failures_by_type(
            FailureType.METHOD_TRANSFER
        )
        for f in method_failures:
            failures.append(f"Method transfer failure in {f.domain}: {f.notes}")
        
        # Check for assumption violations
        assumption_failures = self.feedback_memory.get_failures_by_type(
            FailureType.ASSUMPTION_VIOLATION
        )
        for f in assumption_failures:
            failures.append(f"Assumption violation in {f.domain}: {f.notes}")
        
        return failures[:5]  # Limit to most relevant

    def _run_analysis(
        self,
        hypothesis: Hypothesis,
        historical_failures: list[str],
    ) -> RedTeamReport:
        """Run adversarial analysis on hypothesis."""
        failures_context = "\n".join(historical_failures) if historical_failures else "None recorded"
        
        prompt = f"""Analyze this hypothesis for weaknesses. Assume it is WRONG.

HYPOTHESIS:
Statement: {hypothesis.statement}
Assumptions: {hypothesis.assumptions}
Test Design: {hypothesis.test_design}
Falsification Condition: {hypothesis.falsification_condition}
Risk Level: {hypothesis.epistemic_risk_level}

RELEVANT HISTORICAL FAILURES:
{failures_context}

Analyze and provide:

1. ASSUMPTION STRESS
- assumption_risks: For each assumption, provide:
  - assumption: The assumption
  - failure_history: Known failures or risks
  - confidence_penalty: How much to penalize confidence (0.0-1.0)

2. METHOD TRANSFER
- method_transfer_risk: "high", "medium", or "low"
- transfer_failure_examples: List of potential failure modes

3. CONSENSUS ILLUSION
- correlated_error_risk: Score 0.0-1.0
- citation_cascade_detected: true/false

4. TEMPORAL FRAGILITY
- temporal_risk: Score 0.0-1.0
- outdated_dependencies: List of potentially outdated elements

5. OVERALL ASSESSMENT
- fatal_flaws: List of blocking issues (empty if none)
- soft_risks: List of concerning but non-fatal issues
- confidence_adjustment: Negative adjustment to apply (-1.0 to 0.0)
- recommendation: "reject", "revise", or "proceed_with_caution"

Respond with a JSON object containing all these fields."""

        try:
            response = self.groq.complete(
                prompt,
                system_prompt=self.system_prompt,
                temperature=0.3,
            )
            
            report = self._parse_report(response, hypothesis)
            
            # Enforce high-risk protection
            if hypothesis.epistemic_risk_level == RiskLevel.HIGH_RISK:
                if report.recommendation == "reject":
                    report.recommendation = "proceed_with_caution"
                    logger.info("High-risk hypothesis protected from rejection")
            
            return report
            
        except Exception as e:
            logger.error(f"Failed to run analysis: {e}")
            # Return minimal report on failure
            return RedTeamReport(
                hypothesis_id=hypothesis.id,
                confidence_adjustment=-0.1,
                recommendation="proceed_with_caution",
            )

    def _parse_report(
        self,
        response: str,
        hypothesis: Hypothesis,
    ) -> RedTeamReport:
        """Parse Red Team report from LLM response."""
        import json
        
        response = response.strip()
        if response.startswith("```"):
            lines = response.split("\n")[1:-1]
            response = "\n".join(lines)
        
        try:
            data = json.loads(response)
            
            # Parse assumption risks
            assumption_risks = []
            for ar in data.get("assumption_risks", []):
                assumption_risks.append(AssumptionRisk(
                    assumption=ar.get("assumption", ""),
                    failure_history=ar.get("failure_history", ""),
                    confidence_penalty=float(ar.get("confidence_penalty", 0.1)),
                ))
            
            report = RedTeamReport(
                hypothesis_id=hypothesis.id,
                fatal_flaws=data.get("fatal_flaws", []),
                soft_risks=data.get("soft_risks", []),
                assumption_risks=assumption_risks,
                method_transfer_risk=data.get("method_transfer_risk", "low"),
                transfer_failure_examples=data.get("transfer_failure_examples", []),
                correlated_error_risk=float(data.get("correlated_error_risk", 0.0)),
                citation_cascade_detected=data.get("citation_cascade_detected", False),
                temporal_risk=float(data.get("temporal_risk", 0.0)),
                outdated_dependencies=data.get("outdated_dependencies", []),
                confidence_adjustment=float(data.get("confidence_adjustment", -0.1)),
                recommendation=data.get("recommendation", "proceed_with_caution"),
            )
            
            return report
            
        except (json.JSONDecodeError, Exception) as e:
            logger.warning(f"Failed to parse Red Team report: {e}")
            return RedTeamReport(
                hypothesis_id=hypothesis.id,
                confidence_adjustment=-0.1,
                recommendation="proceed_with_caution",
            )

    def batch_analyze(
        self,
        hypotheses: list[Hypothesis],
    ) -> list[RedTeamReport]:
        """
        Analyze a batch of hypotheses.
        
        Args:
            hypotheses: List of hypotheses to analyze
            
        Returns:
            List of Red Team reports
        """
        reports = []
        for hypothesis in hypotheses:
            report = self.process(hypothesis)
            reports.append(report)
        
        return reports
