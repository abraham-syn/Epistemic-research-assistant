"""
Pytest fixtures for Epistemic Research Agent tests.
"""

import os
import sys
from pathlib import Path
from typing import Generator
from uuid import uuid4

import pytest

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.config import Config, GroqConfig, RiskAllocation, DecayConfig, reset_config
from src.core.schemas import (
    Claim,
    ClaimNode,
    MethodNode,
    EvidenceType,
    UncertaintySource,
    Hypothesis,
    RiskLevel,
)
from src.memory.knowledge_graph import KnowledgeGraph
from src.memory.hypothesis_ledger import HypothesisLedger
from src.memory.feedback_memory import FeedbackMemory


@pytest.fixture(autouse=True)
def reset_config_fixture() -> Generator[None, None, None]:
    """Reset global config before each test."""
    reset_config()
    yield
    reset_config()


@pytest.fixture
def mock_config() -> Config:
    """Create a mock configuration for testing."""
    return Config(
        groq=GroqConfig(
            api_key="test-api-key",
            model="llama-3.1-70b-versatile",
            max_tokens=1024,
            temperature=0.7,
        ),
        risk_allocation=RiskAllocation(
            conservative_percent=50,
            exploratory_percent=30,
            high_risk_percent=20,
        ),
        decay=DecayConfig(
            method_failure_days=30,  # Short for testing
            data_constraint_days=30,
            cultural_assumption_days=30,
            physical_constraint_days=365,
        ),
    )


@pytest.fixture
def sample_claim() -> Claim:
    """Create a sample claim for testing."""
    return Claim(
        text="Transformer models outperform RNNs on long-range dependencies",
        confidence_estimate=0.85,
        uncertainty_sources=[UncertaintySource.SMALL_SAMPLE],
    )


@pytest.fixture
def sample_claim_node(sample_claim: Claim) -> ClaimNode:
    """Create a sample claim node for testing."""
    return ClaimNode(
        claim=sample_claim,
        paper_id="paper-001",
        section="results",
        evidence_type=EvidenceType.EXPERIMENTAL,
        sample_size=1000,
    )


@pytest.fixture
def sample_method_node() -> MethodNode:
    """Create a sample method node for testing."""
    return MethodNode(
        method_id="method-001",
        name="Fine-tuning with LoRA",
        description="Low-rank adaptation for efficient fine-tuning",
        assumptions=["Pre-trained model available", "Sufficient compute"],
        data_type="text",
        domain="NLP",
        limitations=["May not work for all architectures"],
    )


@pytest.fixture
def sample_hypothesis() -> Hypothesis:
    """Create a sample hypothesis for testing."""
    return Hypothesis(
        statement="Applying LoRA to medical NLP will reduce training costs by 50%",
        assumptions=[
            "LoRA performance transfers across domains",
            "Medical NLP has similar characteristics",
        ],
        test_design="Compare training costs with and without LoRA on MedQA",
        falsification_condition="Training cost reduction less than 30%",
        epistemic_risk_level=RiskLevel.EXPLORATORY,
    )


@pytest.fixture
def knowledge_graph(tmp_path: Path) -> KnowledgeGraph:
    """Create a knowledge graph with temporary storage."""
    storage_path = tmp_path / "knowledge_graph.json"
    return KnowledgeGraph(storage_path=storage_path)


@pytest.fixture
def hypothesis_ledger(tmp_path: Path) -> HypothesisLedger:
    """Create a hypothesis ledger with temporary storage."""
    storage_path = tmp_path / "hypothesis_ledger.json"
    return HypothesisLedger(storage_path=storage_path)


@pytest.fixture
def feedback_memory(tmp_path: Path) -> FeedbackMemory:
    """Create a feedback memory with temporary storage."""
    storage_path = tmp_path / "feedback_memory.json"
    return FeedbackMemory(storage_path=storage_path)
