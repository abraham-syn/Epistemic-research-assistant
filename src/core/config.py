"""
Epistemic Research Agent - Configuration

Loads configuration from environment variables with constitutional defaults.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv


def _load_env() -> None:
    """Load environment variables from .env file."""
    env_path = Path(__file__).parent.parent.parent / ".env"
    load_dotenv(env_path)


@dataclass
class RiskAllocation:
    """Risk allocation percentages for hypothesis batches."""

    conservative_percent: int = 50
    exploratory_percent: int = 30
    high_risk_percent: int = 20

    def __post_init__(self) -> None:
        """Validate percentages sum to 100."""
        total = (
            self.conservative_percent
            + self.exploratory_percent
            + self.high_risk_percent
        )
        if total != 100:
            raise ValueError(f"Risk percentages must sum to 100, got {total}")


@dataclass
class DecayConfig:
    """Knowledge decay half-life configuration in days."""

    method_failure_days: int = 547  # ~18 months
    data_constraint_days: int = 365  # 1 year
    cultural_assumption_days: int = 180  # 6 months
    physical_constraint_days: int = 3650  # 10 years


@dataclass
class GroqConfig:
    """Groq AI API configuration."""

    api_key: str = ""
    model: str = "llama-3.1-70b-versatile"
    max_tokens: int = 4096
    temperature: float = 0.7
    timeout_seconds: int = 60


@dataclass
class Config:
    """Main configuration container."""

    groq: GroqConfig = field(default_factory=GroqConfig)
    risk_allocation: RiskAllocation = field(default_factory=RiskAllocation)
    decay: DecayConfig = field(default_factory=DecayConfig)

    @classmethod
    def from_env(cls) -> "Config":
        """Load configuration from environment variables."""
        _load_env()

        groq = GroqConfig(
            api_key=os.getenv("GROQ_API_KEY", ""),
            model=os.getenv("GROQ_MODEL", "llama-3.1-70b-versatile"),
            max_tokens=int(os.getenv("GROQ_MAX_TOKENS", "4096")),
            temperature=float(os.getenv("GROQ_TEMPERATURE", "0.7")),
            timeout_seconds=int(os.getenv("GROQ_TIMEOUT_SECONDS", "60")),
        )

        risk = RiskAllocation(
            conservative_percent=int(os.getenv("RISK_CONSERVATIVE_PERCENT", "50")),
            exploratory_percent=int(os.getenv("RISK_EXPLORATORY_PERCENT", "30")),
            high_risk_percent=int(os.getenv("RISK_HIGH_RISK_PERCENT", "20")),
        )

        decay = DecayConfig(
            method_failure_days=int(os.getenv("DECAY_METHOD_FAILURE_DAYS", "547")),
            data_constraint_days=int(os.getenv("DECAY_DATA_CONSTRAINT_DAYS", "365")),
            cultural_assumption_days=int(
                os.getenv("DECAY_CULTURAL_ASSUMPTION_DAYS", "180")
            ),
            physical_constraint_days=int(
                os.getenv("DECAY_PHYSICAL_CONSTRAINT_DAYS", "3650")
            ),
        )

        return cls(groq=groq, risk_allocation=risk, decay=decay)

    def validate(self) -> list[str]:
        """Validate configuration and return list of issues."""
        issues = []

        if not self.groq.api_key:
            issues.append("GROQ_API_KEY is not set")

        if self.groq.temperature < 0 or self.groq.temperature > 2:
            issues.append(f"Invalid temperature: {self.groq.temperature}")

        return issues


# Global configuration instance (lazy-loaded)
_config: Optional[Config] = None


def get_config() -> Config:
    """Get or create the global configuration instance."""
    global _config
    if _config is None:
        _config = Config.from_env()
    return _config


def reset_config() -> None:
    """Reset global configuration (for testing)."""
    global _config
    _config = None
