"""
Epistemic Research Agent - Risk Allocation Engine

Enforces the constitutional risk distribution requirement.
"""

import logging
from typing import Optional

from src.core.config import get_config, RiskAllocation
from src.core.schemas import (
    Hypothesis,
    HypothesisBatch,
    RiskLevel,
    ConstraintViolation,
)


logger = logging.getLogger(__name__)


class RiskAllocationEngine:
    """
    Risk Allocation Engine.
    
    Enforces the System Constitution requirement that every hypothesis
    batch must satisfy a minimum risk distribution:
    - Conservative: ~50%
    - Exploratory: ~30%
    - High-risk: ~20%
    
    Zero high-risk output is a SYSTEM FAILURE.
    """

    def __init__(
        self,
        risk_allocation: Optional[RiskAllocation] = None,
    ) -> None:
        """
        Initialize the Risk Allocation Engine.
        
        Args:
            risk_allocation: Optional custom risk allocation
        """
        self.allocation = risk_allocation or get_config().risk_allocation
        self.logger = logging.getLogger(self.__class__.__name__)

    def validate_batch(
        self,
        batch: HypothesisBatch,
    ) -> dict:
        """
        Validate a hypothesis batch against risk requirements.
        
        Args:
            batch: The hypothesis batch to validate
            
        Returns:
            Validation result with details
        """
        total = len(batch.hypotheses)
        
        if total == 0:
            return {
                "valid": False,
                "error": "Empty batch",
                "details": {},
            }
        
        # Calculate actual percentages
        conservative_pct = (batch.conservative_count / total) * 100
        exploratory_pct = (batch.exploratory_count / total) * 100
        high_risk_pct = (batch.high_risk_count / total) * 100
        
        # Minimum high-risk requirement (with tolerance)
        min_high_risk = self.allocation.high_risk_percent * 0.75  # 75% of target
        
        issues = []
        
        if high_risk_pct < min_high_risk:
            issues.append(
                f"Insufficient high-risk: {high_risk_pct:.1f}% "
                f"(minimum: {min_high_risk:.1f}%)"
            )
        
        return {
            "valid": len(issues) == 0,
            "issues": issues,
            "details": {
                "total_hypotheses": total,
                "conservative": {
                    "count": batch.conservative_count,
                    "percent": round(conservative_pct, 1),
                    "target": self.allocation.conservative_percent,
                },
                "exploratory": {
                    "count": batch.exploratory_count,
                    "percent": round(exploratory_pct, 1),
                    "target": self.allocation.exploratory_percent,
                },
                "high_risk": {
                    "count": batch.high_risk_count,
                    "percent": round(high_risk_pct, 1),
                    "target": self.allocation.high_risk_percent,
                },
            },
        }

    def enforce_distribution(
        self,
        hypotheses: list[Hypothesis],
    ) -> list[Hypothesis]:
        """
        Enforce risk distribution on a list of hypotheses.
        
        If insufficient high-risk hypotheses exist, upgrade some
        exploratory hypotheses to high-risk.
        
        Args:
            hypotheses: List of hypotheses to adjust
            
        Returns:
            Adjusted list of hypotheses
        """
        if not hypotheses:
            return hypotheses
        
        total = len(hypotheses)
        current_high_risk = sum(
            1 for h in hypotheses 
            if h.epistemic_risk_level == RiskLevel.HIGH_RISK
        )
        
        # Calculate required high-risk count
        required_high_risk = max(
            1,
            int(total * self.allocation.high_risk_percent / 100)
        )
        
        deficit = required_high_risk - current_high_risk
        
        if deficit <= 0:
            self.logger.info(
                f"Risk distribution OK: {current_high_risk}/{total} high-risk"
            )
            return hypotheses
        
        self.logger.info(
            f"Risk deficit: need {deficit} more high-risk hypotheses"
        )
        
        # Find exploratory hypotheses to upgrade
        exploratory = [
            h for h in hypotheses
            if h.epistemic_risk_level == RiskLevel.EXPLORATORY
        ]
        
        # Sort by novelty (if available) or just take first N
        upgraded_count = 0
        for hypothesis in exploratory:
            if upgraded_count >= deficit:
                break
            
            hypothesis.epistemic_risk_level = RiskLevel.HIGH_RISK
            hypothesis.constraint_violation = ConstraintViolation(
                violated_rule="risk_distribution_enforcement",
                rationale="Upgraded to meet constitutional high-risk requirement",
                expected_failure_mode="Standard exploratory failure modes apply",
            )
            upgraded_count += 1
            
            self.logger.info(
                f"Upgraded hypothesis {hypothesis.id} to HIGH_RISK"
            )
        
        # If still not enough, upgrade conservative hypotheses
        if upgraded_count < deficit:
            conservative = [
                h for h in hypotheses
                if h.epistemic_risk_level == RiskLevel.CONSERVATIVE
            ]
            
            for hypothesis in conservative:
                if upgraded_count >= deficit:
                    break
                
                hypothesis.epistemic_risk_level = RiskLevel.HIGH_RISK
                hypothesis.constraint_violation = ConstraintViolation(
                    violated_rule="risk_distribution_enforcement",
                    rationale="Upgraded from conservative to meet requirement",
                    expected_failure_mode="May fail faster than expected",
                )
                upgraded_count += 1
                
                self.logger.warning(
                    f"Upgraded CONSERVATIVE hypothesis {hypothesis.id} to HIGH_RISK"
                )
        
        return hypotheses

    def create_batch(
        self,
        hypotheses: list[Hypothesis],
        enforce: bool = True,
    ) -> HypothesisBatch:
        """
        Create a hypothesis batch with proper risk counts.
        
        Args:
            hypotheses: List of hypotheses
            enforce: Whether to enforce distribution
            
        Returns:
            Created batch with distribution stats
        """
        if enforce:
            hypotheses = self.enforce_distribution(hypotheses)
        
        # Count by risk level
        conservative = sum(
            1 for h in hypotheses
            if h.epistemic_risk_level == RiskLevel.CONSERVATIVE
        )
        exploratory = sum(
            1 for h in hypotheses
            if h.epistemic_risk_level == RiskLevel.EXPLORATORY
        )
        high_risk = sum(
            1 for h in hypotheses
            if h.epistemic_risk_level == RiskLevel.HIGH_RISK
        )
        
        batch = HypothesisBatch(
            hypotheses=hypotheses,
            conservative_count=conservative,
            exploratory_count=exploratory,
            high_risk_count=high_risk,
        )
        
        # Validate
        validation = self.validate_batch(batch)
        batch.meets_distribution_requirement = validation["valid"]
        
        if not validation["valid"]:
            self.logger.warning(
                f"Batch does not meet distribution requirement: "
                f"{validation['issues']}"
            )
        
        return batch

    def get_target_counts(
        self,
        total: int,
    ) -> dict:
        """
        Calculate target counts for each risk level.
        
        Args:
            total: Total number of hypotheses
            
        Returns:
            Dictionary with target counts
        """
        return {
            "conservative": int(total * self.allocation.conservative_percent / 100),
            "exploratory": int(total * self.allocation.exploratory_percent / 100),
            "high_risk": max(1, int(total * self.allocation.high_risk_percent / 100)),
        }
