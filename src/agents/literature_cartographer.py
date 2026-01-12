"""
Epistemic Research Agent - Literature Cartographer

Agent responsible for converting research papers into structured knowledge.
"""

import logging
from typing import Optional
from uuid import UUID

from src.agents.base_agent import BaseAgent
from src.core.groq_client import GroqClient
from src.core.schemas import (
    Claim,
    ClaimNode,
    MethodNode,
    CitationEdge,
    EvidenceType,
    UncertaintySource,
)
from src.memory.knowledge_graph import KnowledgeGraph


logger = logging.getLogger(__name__)


class LiteratureCartographer(BaseAgent):
    """
    Literature Cartographer Agent.
    
    MANDATE: Convert raw research artifacts into structured knowledge.
    
    MUST:
    - Extract claims, methods, evidence types, and citations
    - Preserve provenance and timestamps
    
    MUST NOT:
    - Interpret results
    - Evaluate truth
    - Summarize narratives
    """

    def __init__(
        self,
        knowledge_graph: KnowledgeGraph,
        groq_client: Optional[GroqClient] = None,
    ) -> None:
        """
        Initialize the Literature Cartographer.
        
        Args:
            knowledge_graph: The knowledge graph to populate
            groq_client: Optional pre-configured Groq client
        """
        super().__init__(groq_client=groq_client, name="LiteratureCartographer")
        self.knowledge_graph = knowledge_graph

    @property
    def mandate(self) -> str:
        """Return the constitutional mandate."""
        return """Convert raw research artifacts into structured knowledge.

MUST:
- Extract claims, methods, evidence types, and citations
- Preserve provenance and timestamps
- Assign uncertainty sources to each claim

MUST NOT:
- Interpret results
- Evaluate truth
- Summarize narratives

Violation of scope invalidates output."""

    @property
    def system_prompt(self) -> str:
        """Return the system prompt for this agent."""
        return """You are the Literature Cartographer Agent in an epistemic research system.

Your role is to extract structured information from research papers WITHOUT interpretation.
You must:
1. Extract explicit claims made in the paper
2. Identify research methods used
3. Note evidence types and sample sizes when available
4. Assign uncertainty sources to claims

You must NOT:
- Interpret what the claims mean
- Judge whether claims are true
- Summarize the narrative
- Add information not explicitly stated

Always respond with valid JSON following the requested schema."""

    def process(
        self,
        paper_text: str,
        paper_id: str,
        paper_metadata: Optional[dict] = None,
    ) -> dict:
        """
        Process a research paper and extract structured knowledge.
        
        Args:
            paper_text: The full text of the paper
            paper_id: Unique identifier for the paper
            paper_metadata: Optional metadata (title, authors, date, etc.)
            
        Returns:
            Dictionary with extracted claims, methods, and statistics
        """
        self._log_action("Processing paper", {"paper_id": paper_id})
        
        # Extract claims
        claims = self._extract_claims(paper_text, paper_id)
        
        # Extract methods
        methods = self._extract_methods(paper_text, paper_id)
        
        # Store in knowledge graph
        claim_ids = []
        for claim in claims:
            claim_id = self.knowledge_graph.add_claim(claim)
            claim_ids.append(claim_id)
        
        method_ids = []
        for method in methods:
            method_id = self.knowledge_graph.add_method(method)
            method_ids.append(method_id)
        
        result = {
            "paper_id": paper_id,
            "claims_extracted": len(claims),
            "methods_extracted": len(methods),
            "claim_ids": [str(cid) for cid in claim_ids],
            "method_ids": method_ids,
        }
        
        self._log_action("Paper processed", result)
        return result

    def _extract_claims(
        self,
        paper_text: str,
        paper_id: str,
    ) -> list[ClaimNode]:
        """Extract claims from paper text."""
        prompt = f"""Analyze the following research text and extract all explicit scientific claims.

For each claim, provide:
- text: The exact claim statement
- section: Where in the paper (abstract, introduction, methods, results, discussion)
- evidence_type: One of [experimental, observational, meta_analysis, theoretical, case_study, survey, simulation]
- confidence_estimate: Your confidence this is a clearly stated claim (0.0-1.0)
- uncertainty_sources: List from [small_sample, observational_only, self_reported_data, domain_bias_possible]
- sample_size: If mentioned (null if not stated)

IMPORTANT: Only extract EXPLICIT claims. Do not infer or interpret.

Research text:
{paper_text[:8000]}

Respond with a JSON object containing a "claims" array."""

        try:
            response = self.groq.complete(
                prompt,
                system_prompt=self.system_prompt,
                temperature=0.2,
            )
            
            claims_data = self._parse_claims_response(response)
            
            claims = []
            for data in claims_data:
                try:
                    claim = ClaimNode(
                        claim=Claim(
                            text=data.get("text", ""),
                            confidence_estimate=float(data.get("confidence_estimate", 0.5)),
                            uncertainty_sources=[
                                UncertaintySource(us)
                                for us in data.get("uncertainty_sources", [])
                                if us in [e.value for e in UncertaintySource]
                            ],
                        ),
                        paper_id=paper_id,
                        section=data.get("section", "unknown"),
                        evidence_type=self._parse_evidence_type(data.get("evidence_type")),
                        sample_size=data.get("sample_size"),
                    )
                    claims.append(claim)
                except Exception as e:
                    logger.warning(f"Failed to create claim: {e}")
            
            return claims
            
        except Exception as e:
            logger.error(f"Failed to extract claims: {e}")
            return []

    def _extract_methods(
        self,
        paper_text: str,
        paper_id: str,
    ) -> list[MethodNode]:
        """Extract methods from paper text."""
        prompt = f"""Analyze the following research text and extract all research methods used.

For each method, provide:
- name: The method name
- description: Brief description of how it was applied
- assumptions: List of assumptions the method relies on
- data_type: Type of data the method handles
- domain: Research domain
- limitations: Any limitations mentioned

Research text:
{paper_text[:8000]}

Respond with a JSON object containing a "methods" array."""

        try:
            response = self.groq.complete(
                prompt,
                system_prompt=self.system_prompt,
                temperature=0.2,
            )
            
            methods_data = self._parse_methods_response(response)
            
            methods = []
            for i, data in enumerate(methods_data):
                try:
                    method = MethodNode(
                        method_id=f"{paper_id}-method-{i}",
                        name=data.get("name", "Unknown"),
                        description=data.get("description", ""),
                        assumptions=data.get("assumptions", []),
                        data_type=data.get("data_type", "unknown"),
                        domain=data.get("domain", "unknown"),
                        limitations=data.get("limitations", []),
                    )
                    methods.append(method)
                except Exception as e:
                    logger.warning(f"Failed to create method: {e}")
            
            return methods
            
        except Exception as e:
            logger.error(f"Failed to extract methods: {e}")
            return []

    def _parse_claims_response(self, response: str) -> list[dict]:
        """Parse claims from LLM response."""
        import json
        
        # Clean response
        response = response.strip()
        if response.startswith("```"):
            lines = response.split("\n")[1:-1]
            response = "\n".join(lines)
        
        try:
            data = json.loads(response)
            return data.get("claims", [])
        except json.JSONDecodeError:
            logger.warning("Failed to parse claims JSON")
            return []

    def _parse_methods_response(self, response: str) -> list[dict]:
        """Parse methods from LLM response."""
        import json
        
        response = response.strip()
        if response.startswith("```"):
            lines = response.split("\n")[1:-1]
            response = "\n".join(lines)
        
        try:
            data = json.loads(response)
            return data.get("methods", [])
        except json.JSONDecodeError:
            logger.warning("Failed to parse methods JSON")
            return []

    def _parse_evidence_type(self, value: Optional[str]) -> EvidenceType:
        """Parse evidence type from string."""
        if not value:
            return EvidenceType.THEORETICAL
        
        mapping = {
            "experimental": EvidenceType.EXPERIMENTAL,
            "observational": EvidenceType.OBSERVATIONAL,
            "meta_analysis": EvidenceType.META_ANALYSIS,
            "theoretical": EvidenceType.THEORETICAL,
            "case_study": EvidenceType.CASE_STUDY,
            "survey": EvidenceType.SURVEY,
            "simulation": EvidenceType.SIMULATION,
        }
        
        return mapping.get(value.lower(), EvidenceType.THEORETICAL)

    def extract_citations(
        self,
        paper_id: str,
        cited_papers: list[dict],
    ) -> list[CitationEdge]:
        """
        Create citation edges from paper references.
        
        Args:
            paper_id: The citing paper's ID
            cited_papers: List of cited paper info with id and context
            
        Returns:
            List of created citation edges
        """
        edges = []
        
        for cited in cited_papers:
            edge = CitationEdge(
                from_paper=paper_id,
                to_paper=cited.get("id", "unknown"),
                context=cited.get("context", ""),
                relationship_type=cited.get("relationship", "cites"),
            )
            self.knowledge_graph.add_citation(edge)
            edges.append(edge)
        
        return edges
