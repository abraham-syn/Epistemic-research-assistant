"""
Epistemic Research Agent - Knowledge Graph

Immutable, append-only knowledge graph for claims, methods, and citations.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional
from uuid import UUID

from src.core.schemas import (
    ClaimNode,
    MethodNode,
    CitationEdge,
)


logger = logging.getLogger(__name__)


class KnowledgeGraph:
    """
    Immutable knowledge graph for scientific claims, methods, and citations.
    
    This is an append-only store as mandated by the System Constitution.
    Claims, methods, and citations can be added but never modified.
    """

    def __init__(self, storage_path: Optional[Path] = None) -> None:
        """
        Initialize the knowledge graph.
        
        Args:
            storage_path: Optional path for persistent storage
        """
        self._claims: dict[UUID, ClaimNode] = {}
        self._methods: dict[str, MethodNode] = {}
        self._citations: list[CitationEdge] = []
        self._paper_claims: dict[str, list[UUID]] = {}  # paper_id -> claim_ids
        
        self.storage_path = storage_path
        if storage_path and storage_path.exists():
            self._load_from_disk()

    # =========================================================================
    # CLAIMS
    # =========================================================================

    def add_claim(self, claim: ClaimNode) -> UUID:
        """
        Add a claim to the knowledge graph.
        
        Args:
            claim: The claim node to add
            
        Returns:
            The claim's UUID
        """
        if claim.id in self._claims:
            logger.warning(f"Claim {claim.id} already exists, skipping")
            return claim.id
        
        self._claims[claim.id] = claim
        
        # Index by paper
        if claim.paper_id not in self._paper_claims:
            self._paper_claims[claim.paper_id] = []
        self._paper_claims[claim.paper_id].append(claim.id)
        
        logger.debug(f"Added claim {claim.id} from paper {claim.paper_id}")
        return claim.id

    def get_claim(self, claim_id: UUID) -> Optional[ClaimNode]:
        """Get a claim by ID."""
        return self._claims.get(claim_id)

    def get_claims_by_paper(self, paper_id: str) -> list[ClaimNode]:
        """Get all claims from a specific paper."""
        claim_ids = self._paper_claims.get(paper_id, [])
        return [self._claims[cid] for cid in claim_ids if cid in self._claims]

    def get_all_claims(self) -> list[ClaimNode]:
        """Get all claims in the graph."""
        return list(self._claims.values())

    def search_claims(self, query: str) -> list[ClaimNode]:
        """
        Search claims by text content.
        
        Args:
            query: Search query (case-insensitive substring match)
            
        Returns:
            List of matching claims
        """
        query_lower = query.lower()
        return [
            claim
            for claim in self._claims.values()
            if query_lower in claim.claim.text.lower()
        ]

    # =========================================================================
    # METHODS
    # =========================================================================

    def add_method(self, method: MethodNode) -> str:
        """
        Add a method to the knowledge graph.
        
        Args:
            method: The method node to add
            
        Returns:
            The method's ID
        """
        if method.method_id in self._methods:
            logger.warning(f"Method {method.method_id} already exists, skipping")
            return method.method_id
        
        self._methods[method.method_id] = method
        logger.debug(f"Added method {method.method_id}")
        return method.method_id

    def get_method(self, method_id: str) -> Optional[MethodNode]:
        """Get a method by ID."""
        return self._methods.get(method_id)

    def get_all_methods(self) -> list[MethodNode]:
        """Get all methods in the graph."""
        return list(self._methods.values())

    def get_methods_by_domain(self, domain: str) -> list[MethodNode]:
        """Get all methods in a specific domain."""
        return [m for m in self._methods.values() if m.domain == domain]

    # =========================================================================
    # CITATIONS
    # =========================================================================

    def add_citation(self, citation: CitationEdge) -> None:
        """Add a citation edge to the graph."""
        self._citations.append(citation)
        logger.debug(f"Added citation {citation.from_paper} -> {citation.to_paper}")

    def get_citations_from(self, paper_id: str) -> list[CitationEdge]:
        """Get all citations from a paper."""
        return [c for c in self._citations if c.from_paper == paper_id]

    def get_citations_to(self, paper_id: str) -> list[CitationEdge]:
        """Get all citations to a paper."""
        return [c for c in self._citations if c.to_paper == paper_id]

    def get_citation_count(self, paper_id: str) -> int:
        """Get the number of citations to a paper."""
        return len(self.get_citations_to(paper_id))

    # =========================================================================
    # STATISTICS
    # =========================================================================

    def stats(self) -> dict[str, int]:
        """Get graph statistics."""
        return {
            "total_claims": len(self._claims),
            "total_methods": len(self._methods),
            "total_citations": len(self._citations),
            "total_papers": len(self._paper_claims),
        }

    # =========================================================================
    # PERSISTENCE
    # =========================================================================

    def save_to_disk(self) -> None:
        """Save the knowledge graph to disk."""
        if not self.storage_path:
            logger.warning("No storage path configured, skipping save")
            return
        
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        
        data = {
            "claims": [c.model_dump(mode="json") for c in self._claims.values()],
            "methods": [m.model_dump(mode="json") for m in self._methods.values()],
            "citations": [c.model_dump(mode="json") for c in self._citations],
            "saved_at": datetime.utcnow().isoformat(),
        }
        
        with open(self.storage_path, "w") as f:
            json.dump(data, f, indent=2, default=str)
        
        logger.info(f"Saved knowledge graph to {self.storage_path}")

    def _load_from_disk(self) -> None:
        """Load the knowledge graph from disk."""
        if not self.storage_path or not self.storage_path.exists():
            return
        
        try:
            with open(self.storage_path) as f:
                data = json.load(f)
            
            for claim_data in data.get("claims", []):
                claim = ClaimNode.model_validate(claim_data)
                self._claims[claim.id] = claim
                if claim.paper_id not in self._paper_claims:
                    self._paper_claims[claim.paper_id] = []
                self._paper_claims[claim.paper_id].append(claim.id)
            
            for method_data in data.get("methods", []):
                method = MethodNode.model_validate(method_data)
                self._methods[method.method_id] = method
            
            for citation_data in data.get("citations", []):
                citation = CitationEdge.model_validate(citation_data)
                self._citations.append(citation)
            
            logger.info(f"Loaded knowledge graph from {self.storage_path}")
            
        except Exception as e:
            logger.error(f"Failed to load knowledge graph: {e}")
