"""
Integration tests for agent pipeline.

Tests agent interactions and data flow through the system.
"""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from uuid import uuid4

from src.core.schemas import (
    Hypothesis,
    RedTeamReport,
    HypothesisStatus,
    RiskLevel,
    IntersectionCandidate,
    ContradictionCluster,
    GapSignal,
)
from src.memory.knowledge_graph import KnowledgeGraph
from src.memory.hypothesis_ledger import HypothesisLedger
from src.memory.feedback_memory import FeedbackMemory
from src.engines.risk_allocation_engine import RiskAllocationEngine
from src.engines.orchestrator import Orchestrator


class TestRiskAllocationEngine:
    """Integration tests for Risk Allocation Engine."""

    def test_enforce_minimum_high_risk(self) -> None:
        """Test that at least one high-risk hypothesis is ensured."""
        engine = RiskAllocationEngine()
        
        # Create all conservative hypotheses
        hypotheses = [
            Hypothesis(
                statement=f"Conservative hypothesis {i}",
                assumptions=["Safe assumption"],
                test_design="Standard test",
                falsification_condition="Expected result not observed",
                epistemic_risk_level=RiskLevel.CONSERVATIVE,
            )
            for i in range(5)
        ]
        
        # Enforce distribution
        result = engine.enforce_distribution(hypotheses)
        
        # Should have at least 1 high-risk
        high_risk_count = sum(
            1 for h in result
            if h.epistemic_risk_level == RiskLevel.HIGH_RISK
        )
        assert high_risk_count >= 1

    def test_batch_validation(self) -> None:
        """Test batch creation with validation."""
        engine = RiskAllocationEngine()
        
        hypotheses = [
            Hypothesis(
                statement="Conservative",
                assumptions=["A"],
                test_design="T",
                falsification_condition="F",
                epistemic_risk_level=RiskLevel.CONSERVATIVE,
            ),
            Hypothesis(
                statement="Exploratory",
                assumptions=["A"],
                test_design="T",
                falsification_condition="F",
                epistemic_risk_level=RiskLevel.EXPLORATORY,
            ),
            Hypothesis(
                statement="High Risk",
                assumptions=["A"],
                test_design="T",
                falsification_condition="F",
                epistemic_risk_level=RiskLevel.HIGH_RISK,
            ),
        ]
        
        batch = engine.create_batch(hypotheses, enforce=False)
        
        assert batch.conservative_count == 1
        assert batch.exploratory_count == 1
        assert batch.high_risk_count == 1


class TestGatekeeperDecisions:
    """Integration tests for Gatekeeper decision flow."""

    def test_reject_with_fatal_flaws(self, tmp_path: Path) -> None:
        """Test that hypotheses with fatal flaws are rejected."""
        # Setup
        ledger = HypothesisLedger(storage_path=tmp_path / "ledger.json")
        memory = FeedbackMemory(storage_path=tmp_path / "feedback.json")
        
        hypothesis = Hypothesis(
            statement="Flawed hypothesis",
            assumptions=["Bad assumption"],
            test_design="Test",
            falsification_condition="Condition",
            epistemic_risk_level=RiskLevel.CONSERVATIVE,
        )
        ledger.add_hypothesis(hypothesis)
        
        # Create report with fatal flaws
        report = RedTeamReport(
            hypothesis_id=hypothesis.id,
            fatal_flaws=["Critical data unavailable", "Methodology unsound"],
            confidence_adjustment=-0.5,
            recommendation="reject",
        )
        
        # Import here to avoid issues
        from src.agents.epistemic_gatekeeper import EpistemicGatekeeper
        
        # Mock Groq client
        with patch('src.agents.epistemic_gatekeeper.GroqClient'):
            gatekeeper = EpistemicGatekeeper(
                hypothesis_ledger=ledger,
                feedback_memory=memory,
            )
            gatekeeper._groq_client = Mock()
            
            decision = gatekeeper.process(hypothesis, report)
        
        assert decision["action"] == "reject"
        assert "fatal flaws" in decision["reasoning"].lower()

    def test_protect_high_risk_from_rejection(self, tmp_path: Path) -> None:
        """Test that high-risk hypotheses cannot be rejected."""
        ledger = HypothesisLedger(storage_path=tmp_path / "ledger.json")
        memory = FeedbackMemory(storage_path=tmp_path / "feedback.json")
        
        hypothesis = Hypothesis(
            statement="High risk hypothesis",
            assumptions=["Risky assumption"],
            test_design="Experimental",
            falsification_condition="Unknown",
            epistemic_risk_level=RiskLevel.HIGH_RISK,
        )
        ledger.add_hypothesis(hypothesis)
        
        # Even with fatal flaws...
        report = RedTeamReport(
            hypothesis_id=hypothesis.id,
            fatal_flaws=["Serious flaw"],
            confidence_adjustment=-0.8,
            recommendation="reject",
        )
        
        from src.agents.epistemic_gatekeeper import EpistemicGatekeeper
        
        with patch('src.agents.epistemic_gatekeeper.GroqClient'):
            gatekeeper = EpistemicGatekeeper(
                hypothesis_ledger=ledger,
                feedback_memory=memory,
            )
            gatekeeper._groq_client = Mock()
            
            decision = gatekeeper.process(hypothesis, report)
        
        # Should NOT be rejected
        assert decision["action"] != "reject"
        assert "protected" in decision["reasoning"].lower()

    def test_human_override_logged(self, tmp_path: Path) -> None:
        """Test that human overrides are properly logged."""
        ledger = HypothesisLedger(storage_path=tmp_path / "ledger.json")
        memory = FeedbackMemory(storage_path=tmp_path / "feedback.json")
        
        hypothesis = Hypothesis(
            statement="Override test",
            assumptions=["A"],
            test_design="T",
            falsification_condition="F",
        )
        ledger.add_hypothesis(hypothesis)
        
        report = RedTeamReport(
            hypothesis_id=hypothesis.id,
            recommendation="reject",
            confidence_adjustment=-0.1,
        )
        
        from src.agents.epistemic_gatekeeper import EpistemicGatekeeper
        
        with patch('src.agents.epistemic_gatekeeper.GroqClient'):
            gatekeeper = EpistemicGatekeeper(
                hypothesis_ledger=ledger,
                feedback_memory=memory,
            )
            gatekeeper._groq_client = Mock()
            
            # Process with human override
            decision = gatekeeper.process(
                hypothesis,
                report,
                human_override={
                    "action": "approve",
                    "reasoning": "Expert judgment",
                    "overrider": "dr_expert",
                }
            )
        
        assert decision["is_override"] is True
        
        # Check override was logged
        history = memory.get_override_history(hypothesis.id)
        assert len(history) == 1
        assert history[0]["overrider"] == "dr_expert"


class TestKnowledgeDecayIntegration:
    """Integration tests for knowledge decay with feedback memory."""

    def test_decay_engine_integration(self, tmp_path: Path) -> None:
        """Test decay engine works with all memory stores."""
        kg = KnowledgeGraph(storage_path=tmp_path / "kg.json")
        fm = FeedbackMemory(storage_path=tmp_path / "fm.json")
        
        from src.engines.knowledge_decay_engine import KnowledgeDecayEngine
        
        engine = KnowledgeDecayEngine(
            knowledge_graph=kg,
            feedback_memory=fm,
        )
        
        # Run decay on empty stores
        result = engine.apply_decay()
        
        assert "claims_decayed" in result
        assert "failures_expired" in result
        assert "reevaluation_candidates" in result

    def test_decay_status_report(self, tmp_path: Path) -> None:
        """Test decay status reporting."""
        kg = KnowledgeGraph(storage_path=tmp_path / "kg.json")
        fm = FeedbackMemory(storage_path=tmp_path / "fm.json")
        
        from src.engines.knowledge_decay_engine import KnowledgeDecayEngine
        
        engine = KnowledgeDecayEngine(
            knowledge_graph=kg,
            feedback_memory=fm,
        )
        
        status = engine.get_decay_status()
        
        assert "total_claims" in status
        assert "decay_config" in status
        assert "method_failure_days" in status["decay_config"]


class TestMemoryPersistence:
    """Integration tests for memory store persistence."""

    def test_full_persistence_cycle(self, tmp_path: Path) -> None:
        """Test saving and loading all memory stores."""
        # Create stores
        kg = KnowledgeGraph(storage_path=tmp_path / "kg.json")
        ledger = HypothesisLedger(storage_path=tmp_path / "ledger.json")
        feedback = FeedbackMemory(storage_path=tmp_path / "feedback.json")
        
        # Add data
        from src.core.schemas import Claim, ClaimNode, EvidenceType
        
        claim = ClaimNode(
            claim=Claim(text="Test claim", confidence_estimate=0.8),
            paper_id="paper-1",
            section="results",
            evidence_type=EvidenceType.EXPERIMENTAL,
        )
        kg.add_claim(claim)
        
        hypothesis = Hypothesis(
            statement="Test hypothesis",
            assumptions=["A"],
            test_design="T",
            falsification_condition="F",
        )
        ledger.add_hypothesis(hypothesis)
        
        from src.core.schemas import FailureType
        feedback.record_failure(
            hypothesis_id=hypothesis.id,
            failure_type=FailureType.METHOD_TRANSFER,
            domain="test",
            notes="Test failure",
        )
        
        # Save all
        kg.save_to_disk()
        ledger.save_to_disk()
        feedback.save_to_disk()
        
        # Create new instances (simulating restart)
        kg2 = KnowledgeGraph(storage_path=tmp_path / "kg.json")
        ledger2 = HypothesisLedger(storage_path=tmp_path / "ledger.json")
        feedback2 = FeedbackMemory(storage_path=tmp_path / "feedback.json")
        
        # Verify data
        assert kg2.stats()["total_claims"] == 1
        assert ledger2.stats()["total_hypotheses"] == 1
        assert feedback2.stats()["total_failures"] == 1
