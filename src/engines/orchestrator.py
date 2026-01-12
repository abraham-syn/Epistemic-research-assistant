"""
Epistemic Research Agent - Orchestrator

Coordinates all agents and engines in the epistemic pipeline.
"""

import logging
from pathlib import Path
from typing import Optional

from src.core.groq_client import GroqClient
from src.core.schemas import (
    Hypothesis,
    HypothesisBatch,
    RedTeamReport,
)
from src.memory.knowledge_graph import KnowledgeGraph
from src.memory.hypothesis_ledger import HypothesisLedger
from src.memory.feedback_memory import FeedbackMemory
from src.agents.literature_cartographer import LiteratureCartographer
from src.agents.intersection_agent import IntersectionAgent
from src.agents.hypothesis_constructor import HypothesisConstructor
from src.agents.red_team_agent import RedTeamAgent
from src.agents.epistemic_gatekeeper import EpistemicGatekeeper
from src.engines.risk_allocation_engine import RiskAllocationEngine
from src.engines.knowledge_decay_engine import KnowledgeDecayEngine


logger = logging.getLogger(__name__)


class Orchestrator:
    """
    Epistemic Pipeline Orchestrator.
    
    Coordinates the flow:
    1. Literature Cartographer ingests papers
    2. Intersection Agent finds tensions
    3. Hypothesis Constructor generates hypotheses
    4. Red Team Agent analyzes risks
    5. Epistemic Gatekeeper makes decisions
    
    Also manages:
    - Risk allocation enforcement
    - Knowledge decay
    - Pipeline state
    """

    def __init__(
        self,
        data_dir: Optional[Path] = None,
        groq_client: Optional[GroqClient] = None,
    ) -> None:
        """
        Initialize the Orchestrator.
        
        Args:
            data_dir: Directory for persistent storage
            groq_client: Optional shared Groq client
        """
        self.logger = logging.getLogger(self.__class__.__name__)
        self.data_dir = data_dir or Path("data")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize Groq client
        self.groq_client = groq_client or GroqClient()
        
        # Initialize memory stores
        self.knowledge_graph = KnowledgeGraph(
            storage_path=self.data_dir / "knowledge_graph.json"
        )
        self.hypothesis_ledger = HypothesisLedger(
            storage_path=self.data_dir / "hypothesis_ledger.json"
        )
        self.feedback_memory = FeedbackMemory(
            storage_path=self.data_dir / "feedback_memory.json"
        )
        
        # Initialize agents
        self.cartographer = LiteratureCartographer(
            knowledge_graph=self.knowledge_graph,
            groq_client=self.groq_client,
        )
        self.intersection_agent = IntersectionAgent(
            knowledge_graph=self.knowledge_graph,
            groq_client=self.groq_client,
        )
        self.hypothesis_constructor = HypothesisConstructor(
            hypothesis_ledger=self.hypothesis_ledger,
            groq_client=self.groq_client,
        )
        self.red_team = RedTeamAgent(
            feedback_memory=self.feedback_memory,
            groq_client=self.groq_client,
        )
        self.gatekeeper = EpistemicGatekeeper(
            hypothesis_ledger=self.hypothesis_ledger,
            feedback_memory=self.feedback_memory,
            groq_client=self.groq_client,
        )
        
        # Initialize engines
        self.risk_engine = RiskAllocationEngine()
        self.decay_engine = KnowledgeDecayEngine(
            knowledge_graph=self.knowledge_graph,
            feedback_memory=self.feedback_memory,
        )

    def ingest_paper(
        self,
        paper_text: str,
        paper_id: str,
        paper_metadata: Optional[dict] = None,
    ) -> dict:
        """
        Ingest a research paper into the knowledge graph.
        
        Args:
            paper_text: Full text of the paper
            paper_id: Unique identifier
            paper_metadata: Optional metadata
            
        Returns:
            Ingestion result with extracted claims/methods
        """
        self.logger.info(f"Ingesting paper: {paper_id}")
        
        result = self.cartographer.process(
            paper_text=paper_text,
            paper_id=paper_id,
            paper_metadata=paper_metadata,
        )
        
        # Save after ingestion
        self.knowledge_graph.save_to_disk()
        
        return result

    def analyze_knowledge(
        self,
        domain_filter: Optional[str] = None,
    ) -> dict:
        """
        Analyze the knowledge graph for tensions.
        
        Args:
            domain_filter: Optional domain to focus on
            
        Returns:
            Analysis result with intersections, contradictions, gaps
        """
        self.logger.info("Analyzing knowledge graph...")
        
        return self.intersection_agent.process(domain_filter=domain_filter)

    def generate_hypotheses(
        self,
        analysis_result: dict,
    ) -> HypothesisBatch:
        """
        Generate hypotheses from analysis results.
        
        Args:
            analysis_result: Output from analyze_knowledge()
            
        Returns:
            Batch of generated hypotheses
        """
        self.logger.info("Generating hypotheses...")
        
        hypotheses = self.hypothesis_constructor.process(
            intersections=analysis_result.get("intersections", []),
            contradictions=analysis_result.get("contradictions", []),
            gaps=analysis_result.get("gaps", []),
        )
        
        # Create batch with risk enforcement
        batch = self.risk_engine.create_batch(hypotheses, enforce=True)
        
        # Save after generation
        self.hypothesis_ledger.save_to_disk()
        
        return batch

    def evaluate_hypotheses(
        self,
        batch: HypothesisBatch,
    ) -> list[dict]:
        """
        Evaluate hypotheses through Red Team and Gatekeeper.
        
        Args:
            batch: Batch of hypotheses to evaluate
            
        Returns:
            List of evaluation decisions
        """
        self.logger.info(f"Evaluating {len(batch.hypotheses)} hypotheses...")
        
        decisions = []
        
        for hypothesis in batch.hypotheses:
            # Red Team analysis
            report = self.red_team.process(hypothesis)
            
            # Update hypothesis with Red Team score
            self.hypothesis_ledger.update_red_team_score(
                hypothesis.id,
                abs(report.confidence_adjustment),
            )
            
            # Gatekeeper decision
            decision = self.gatekeeper.process(
                hypothesis=hypothesis,
                red_team_report=report,
            )
            
            decisions.append({
                "hypothesis_id": str(hypothesis.id),
                "statement": hypothesis.statement,
                "risk_level": hypothesis.epistemic_risk_level,
                "red_team_recommendation": report.recommendation,
                "gate_decision": decision["action"],
                "reasoning": decision["reasoning"],
            })
        
        # Save after evaluation
        self.hypothesis_ledger.save_to_disk()
        self.feedback_memory.save_to_disk()
        
        return decisions

    def run_full_pipeline(
        self,
        papers: list[dict],
        domain_filter: Optional[str] = None,
    ) -> dict:
        """
        Run the full epistemic pipeline on a set of papers.
        
        Args:
            papers: List of papers with 'id' and 'text' keys
            domain_filter: Optional domain focus
            
        Returns:
            Complete pipeline results
        """
        self.logger.info(f"Running full pipeline on {len(papers)} papers...")
        
        # Phase 1: Ingestion
        ingestion_results = []
        for paper in papers:
            result = self.ingest_paper(
                paper_text=paper["text"],
                paper_id=paper["id"],
                paper_metadata=paper.get("metadata"),
            )
            ingestion_results.append(result)
        
        # Phase 2: Analysis
        analysis = self.analyze_knowledge(domain_filter=domain_filter)
        
        # Phase 3: Hypothesis Generation
        batch = self.generate_hypotheses(analysis)
        
        # Phase 4: Evaluation
        evaluations = self.evaluate_hypotheses(batch)
        
        # Phase 5: Apply decay
        decay_result = self.decay_engine.apply_decay()
        
        return {
            "papers_ingested": len(papers),
            "ingestion_summary": {
                "total_claims": sum(r["claims_extracted"] for r in ingestion_results),
                "total_methods": sum(r["methods_extracted"] for r in ingestion_results),
            },
            "analysis": {
                "intersections": analysis["intersections_found"],
                "contradictions": analysis["contradictions_found"],
                "gaps": analysis["gaps_found"],
            },
            "hypotheses": {
                "total": len(batch.hypotheses),
                "conservative": batch.conservative_count,
                "exploratory": batch.exploratory_count,
                "high_risk": batch.high_risk_count,
                "meets_distribution": batch.meets_distribution_requirement,
            },
            "evaluations": evaluations,
            "decay_applied": decay_result,
        }

    def get_status(self) -> dict:
        """
        Get current system status.
        
        Returns:
            Status report for all components
        """
        return {
            "knowledge_graph": self.knowledge_graph.stats(),
            "hypothesis_ledger": self.hypothesis_ledger.stats(),
            "feedback_memory": self.feedback_memory.stats(),
            "decay_status": self.decay_engine.get_decay_status(),
        }

    def save_all(self) -> None:
        """Save all memory stores to disk."""
        self.logger.info("Saving all stores...")
        self.knowledge_graph.save_to_disk()
        self.hypothesis_ledger.save_to_disk()
        self.feedback_memory.save_to_disk()
        self.logger.info("All stores saved")
