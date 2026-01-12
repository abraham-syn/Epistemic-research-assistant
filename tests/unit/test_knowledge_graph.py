"""
Unit tests for Knowledge Graph.

Tests claim/method/citation storage, retrieval, and persistence.
"""

import pytest
from pathlib import Path
from uuid import uuid4

from src.core.schemas import (
    Claim,
    ClaimNode,
    MethodNode,
    CitationEdge,
    EvidenceType,
    UncertaintySource,
)
from src.memory.knowledge_graph import KnowledgeGraph


class TestKnowledgeGraphClaims:
    """Tests for claim operations in KnowledgeGraph."""

    def test_add_claim(
        self,
        knowledge_graph: KnowledgeGraph,
        sample_claim_node: ClaimNode,
    ) -> None:
        """Test adding a claim to the graph."""
        claim_id = knowledge_graph.add_claim(sample_claim_node)
        
        assert claim_id == sample_claim_node.id
        assert knowledge_graph.get_claim(claim_id) is not None
        assert knowledge_graph.stats()["total_claims"] == 1

    def test_add_duplicate_claim(
        self,
        knowledge_graph: KnowledgeGraph,
        sample_claim_node: ClaimNode,
    ) -> None:
        """Test that duplicate claims are skipped."""
        knowledge_graph.add_claim(sample_claim_node)
        knowledge_graph.add_claim(sample_claim_node)  # Duplicate
        
        assert knowledge_graph.stats()["total_claims"] == 1

    def test_get_claims_by_paper(
        self,
        knowledge_graph: KnowledgeGraph,
    ) -> None:
        """Test retrieving claims by paper ID."""
        # Add claims from different papers
        claim1 = ClaimNode(
            claim=Claim(text="Claim 1", confidence_estimate=0.8),
            paper_id="paper-a",
            section="results",
            evidence_type=EvidenceType.EXPERIMENTAL,
        )
        claim2 = ClaimNode(
            claim=Claim(text="Claim 2", confidence_estimate=0.7),
            paper_id="paper-a",
            section="discussion",
            evidence_type=EvidenceType.THEORETICAL,
        )
        claim3 = ClaimNode(
            claim=Claim(text="Claim 3", confidence_estimate=0.9),
            paper_id="paper-b",
            section="results",
            evidence_type=EvidenceType.META_ANALYSIS,
        )
        
        knowledge_graph.add_claim(claim1)
        knowledge_graph.add_claim(claim2)
        knowledge_graph.add_claim(claim3)
        
        paper_a_claims = knowledge_graph.get_claims_by_paper("paper-a")
        assert len(paper_a_claims) == 2
        
        paper_b_claims = knowledge_graph.get_claims_by_paper("paper-b")
        assert len(paper_b_claims) == 1

    def test_search_claims(
        self,
        knowledge_graph: KnowledgeGraph,
    ) -> None:
        """Test searching claims by text."""
        claim1 = ClaimNode(
            claim=Claim(text="Transformer models are effective", confidence_estimate=0.8),
            paper_id="paper-1",
            section="results",
            evidence_type=EvidenceType.EXPERIMENTAL,
        )
        claim2 = ClaimNode(
            claim=Claim(text="RNN models are outdated", confidence_estimate=0.7),
            paper_id="paper-2",
            section="discussion",
            evidence_type=EvidenceType.THEORETICAL,
        )
        
        knowledge_graph.add_claim(claim1)
        knowledge_graph.add_claim(claim2)
        
        # Search for "transformer"
        results = knowledge_graph.search_claims("transformer")
        assert len(results) == 1
        assert "Transformer" in results[0].claim.text
        
        # Case-insensitive search
        results = knowledge_graph.search_claims("MODELS")
        assert len(results) == 2


class TestKnowledgeGraphMethods:
    """Tests for method operations in KnowledgeGraph."""

    def test_add_method(
        self,
        knowledge_graph: KnowledgeGraph,
        sample_method_node: MethodNode,
    ) -> None:
        """Test adding a method to the graph."""
        method_id = knowledge_graph.add_method(sample_method_node)
        
        assert method_id == sample_method_node.method_id
        assert knowledge_graph.get_method(method_id) is not None
        assert knowledge_graph.stats()["total_methods"] == 1

    def test_get_methods_by_domain(
        self,
        knowledge_graph: KnowledgeGraph,
    ) -> None:
        """Test retrieving methods by domain."""
        method1 = MethodNode(
            method_id="m-001",
            name="Fine-tuning",
            description="Adapt pre-trained models",
            assumptions=[],
            data_type="text",
            domain="NLP",
        )
        method2 = MethodNode(
            method_id="m-002",
            name="Attention mechanism",
            description="Focus on relevant parts",
            assumptions=[],
            data_type="text",
            domain="NLP",
        )
        method3 = MethodNode(
            method_id="m-003",
            name="CNN",
            description="Convolutional networks",
            assumptions=[],
            data_type="images",
            domain="computer-vision",
        )
        
        knowledge_graph.add_method(method1)
        knowledge_graph.add_method(method2)
        knowledge_graph.add_method(method3)
        
        nlp_methods = knowledge_graph.get_methods_by_domain("NLP")
        assert len(nlp_methods) == 2
        
        cv_methods = knowledge_graph.get_methods_by_domain("computer-vision")
        assert len(cv_methods) == 1


class TestKnowledgeGraphCitations:
    """Tests for citation operations in KnowledgeGraph."""

    def test_add_citation(
        self,
        knowledge_graph: KnowledgeGraph,
    ) -> None:
        """Test adding citations."""
        citation = CitationEdge(
            from_paper="paper-a",
            to_paper="paper-b",
            context="Builds on previous work",
            relationship_type="extends",
        )
        
        knowledge_graph.add_citation(citation)
        
        assert knowledge_graph.stats()["total_citations"] == 1

    def test_get_citations_from_paper(
        self,
        knowledge_graph: KnowledgeGraph,
    ) -> None:
        """Test getting outgoing citations."""
        knowledge_graph.add_citation(CitationEdge(
            from_paper="paper-a",
            to_paper="paper-b",
            context="Context 1",
        ))
        knowledge_graph.add_citation(CitationEdge(
            from_paper="paper-a",
            to_paper="paper-c",
            context="Context 2",
        ))
        knowledge_graph.add_citation(CitationEdge(
            from_paper="paper-b",
            to_paper="paper-c",
            context="Context 3",
        ))
        
        citations_from_a = knowledge_graph.get_citations_from("paper-a")
        assert len(citations_from_a) == 2

    def test_get_citation_count(
        self,
        knowledge_graph: KnowledgeGraph,
    ) -> None:
        """Test getting citation count for a paper."""
        knowledge_graph.add_citation(CitationEdge(
            from_paper="paper-a",
            to_paper="paper-x",
            context="Cite 1",
        ))
        knowledge_graph.add_citation(CitationEdge(
            from_paper="paper-b",
            to_paper="paper-x",
            context="Cite 2",
        ))
        knowledge_graph.add_citation(CitationEdge(
            from_paper="paper-c",
            to_paper="paper-x",
            context="Cite 3",
        ))
        
        count = knowledge_graph.get_citation_count("paper-x")
        assert count == 3


class TestKnowledgeGraphPersistence:
    """Tests for knowledge graph persistence."""

    def test_save_and_load(
        self,
        tmp_path: Path,
    ) -> None:
        """Test saving and loading the knowledge graph."""
        storage_path = tmp_path / "kg.json"
        
        # Create and populate graph
        kg1 = KnowledgeGraph(storage_path=storage_path)
        kg1.add_claim(ClaimNode(
            claim=Claim(text="Test claim", confidence_estimate=0.8),
            paper_id="paper-1",
            section="results",
            evidence_type=EvidenceType.EXPERIMENTAL,
        ))
        kg1.add_method(MethodNode(
            method_id="m-001",
            name="Test method",
            description="Description",
            assumptions=[],
            data_type="text",
            domain="test",
        ))
        kg1.add_citation(CitationEdge(
            from_paper="paper-1",
            to_paper="paper-2",
            context="Test context",
        ))
        kg1.save_to_disk()
        
        # Load into new graph
        kg2 = KnowledgeGraph(storage_path=storage_path)
        
        assert kg2.stats()["total_claims"] == 1
        assert kg2.stats()["total_methods"] == 1
        assert kg2.stats()["total_citations"] == 1


class TestKnowledgeGraphStats:
    """Tests for knowledge graph statistics."""

    def test_empty_stats(
        self,
        knowledge_graph: KnowledgeGraph,
    ) -> None:
        """Test stats for empty graph."""
        stats = knowledge_graph.stats()
        
        assert stats["total_claims"] == 0
        assert stats["total_methods"] == 0
        assert stats["total_citations"] == 0
        assert stats["total_papers"] == 0

    def test_stats_after_additions(
        self,
        knowledge_graph: KnowledgeGraph,
        sample_claim_node: ClaimNode,
        sample_method_node: MethodNode,
    ) -> None:
        """Test stats after adding items."""
        knowledge_graph.add_claim(sample_claim_node)
        knowledge_graph.add_method(sample_method_node)
        knowledge_graph.add_citation(CitationEdge(
            from_paper="a",
            to_paper="b",
            context="test",
        ))
        
        stats = knowledge_graph.stats()
        
        assert stats["total_claims"] == 1
        assert stats["total_methods"] == 1
        assert stats["total_citations"] == 1
        assert stats["total_papers"] == 1
