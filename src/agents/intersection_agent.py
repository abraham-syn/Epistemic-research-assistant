"""
Epistemic Research Agent - Intersection & Tension Agent

Agent responsible for detecting structural patterns in the knowledge graph.
"""

import logging
from typing import Optional
from uuid import UUID

from src.agents.base_agent import BaseAgent
from src.core.groq_client import GroqClient
from src.core.schemas import (
    IntersectionCandidate,
    ContradictionCluster,
    GapSignal,
    ClaimNode,
    MethodNode,
    UncertaintySource,
)
from src.memory.knowledge_graph import KnowledgeGraph


logger = logging.getLogger(__name__)


class IntersectionAgent(BaseAgent):
    """
    Intersection & Tension Agent.
    
    MANDATE: Identify overlaps, absences, contradictions, and adjacency across domains.
    
    MUST:
    - Operate purely on structure
    - Surface tensions without resolution
    
    MUST NOT:
    - Propose hypotheses
    - Infer intent or meaning
    """

    def __init__(
        self,
        knowledge_graph: KnowledgeGraph,
        groq_client: Optional[GroqClient] = None,
    ) -> None:
        """
        Initialize the Intersection Agent.
        
        Args:
            knowledge_graph: The knowledge graph to analyze
            groq_client: Optional pre-configured Groq client
        """
        super().__init__(groq_client=groq_client, name="IntersectionAgent")
        self.knowledge_graph = knowledge_graph

    @property
    def mandate(self) -> str:
        """Return the constitutional mandate."""
        return """Identify overlaps, absences, contradictions, and adjacency across domains.

MUST:
- Operate purely on structure
- Surface tensions without resolution
- Detect negative space (what's missing)

MUST NOT:
- Propose hypotheses
- Infer intent or meaning
- Make value judgments about claims"""

    @property
    def system_prompt(self) -> str:
        """Return the system prompt for this agent."""
        return """You are the Intersection & Tension Agent in an epistemic research system.

Your role is to detect STRUCTURAL patterns in scientific knowledge:
1. Intersections: Claims or methods that relate across domains but aren't connected
2. Contradictions: Claims that conflict under similar conditions
3. Gaps: Methods used in one domain but never applied to another

You must NOT:
- Propose new ideas or hypotheses
- Interpret what findings mean
- Judge which claims are correct

Your output is raw material for hypothesis generation, not ideas themselves.
Always respond with valid JSON following the requested schema."""

    def process(
        self,
        domain_filter: Optional[str] = None,
    ) -> dict:
        """
        Analyze the knowledge graph for structural patterns.
        
        Args:
            domain_filter: Optional domain to focus on
            
        Returns:
            Dictionary with intersections, contradictions, and gaps
        """
        self._log_action("Analyzing knowledge graph", {"domain": domain_filter})
        
        # Get all claims and methods
        claims = self.knowledge_graph.get_all_claims()
        methods = self.knowledge_graph.get_all_methods()
        
        if domain_filter:
            methods = [m for m in methods if m.domain == domain_filter]
        
        # Detect patterns
        intersections = self._find_intersections(claims, methods)
        contradictions = self._find_contradictions(claims)
        gaps = self._find_gaps(claims, methods)
        
        result = {
            "intersections_found": len(intersections),
            "contradictions_found": len(contradictions),
            "gaps_found": len(gaps),
            "intersections": intersections,
            "contradictions": contradictions,
            "gaps": gaps,
        }
        
        self._log_action("Analysis complete", {
            "intersections": len(intersections),
            "contradictions": len(contradictions),
            "gaps": len(gaps),
        })
        
        return result

    def _find_intersections(
        self,
        claims: list[ClaimNode],
        methods: list[MethodNode],
    ) -> list[IntersectionCandidate]:
        """Find potential intersections between claims and methods."""
        if len(claims) < 2:
            return []
        
        # Use LLM to find semantic intersections
        claims_text = "\n".join([
            f"[{i}] ({c.paper_id}, {c.section}): {c.claim.text}"
            for i, c in enumerate(claims[:20])  # Limit for context
        ])
        
        methods_text = "\n".join([
            f"[{m.method_id}] {m.name} ({m.domain}): {m.description}"
            for m in methods[:10]
        ])
        
        prompt = f"""Analyze these claims and methods for potential INTERSECTIONS.

An intersection is where:
- Claims from different domains address similar phenomena
- Methods from one domain could apply to claims in another
- Concepts appear in multiple contexts but aren't explicitly linked

CLAIMS:
{claims_text}

METHODS:
{methods_text}

Find intersections and for each provide:
- claim_indices: List of claim indices that intersect
- method_ids: List of relevant method IDs
- rationale: Why this is an intersection (not an interpretation!)
- novelty_confidence: How novel this connection is (0.0-1.0)

Respond with a JSON object containing an "intersections" array."""

        try:
            response = self.groq.complete(
                prompt,
                system_prompt=self.system_prompt,
                temperature=0.3,
            )
            
            intersections = self._parse_intersections(response, claims)
            return intersections
            
        except Exception as e:
            logger.error(f"Failed to find intersections: {e}")
            return []

    def _find_contradictions(
        self,
        claims: list[ClaimNode],
    ) -> list[ContradictionCluster]:
        """Find contradicting claims."""
        if len(claims) < 2:
            return []
        
        claims_text = "\n".join([
            f"[{i}] ({c.paper_id}): {c.claim.text}"
            for i, c in enumerate(claims[:20])
        ])
        
        prompt = f"""Analyze these claims for CONTRADICTIONS.

A contradiction is where:
- Claims make opposing statements about the same phenomenon
- Results conflict under similar conditions
- Findings are mutually exclusive

CLAIMS:
{claims_text}

Find contradictions and for each provide:
- claim_indices: List of conflicting claim indices
- shared_context: What context/phenomenon they share
- severity: low, medium, or high
- possible_explanations: Why might they conflict (methodological, contextual, etc.)

Do NOT judge which claim is correct. Just surface the tension.

Respond with a JSON object containing a "contradictions" array."""

        try:
            response = self.groq.complete(
                prompt,
                system_prompt=self.system_prompt,
                temperature=0.3,
            )
            
            contradictions = self._parse_contradictions(response, claims)
            return contradictions
            
        except Exception as e:
            logger.error(f"Failed to find contradictions: {e}")
            return []

    def _find_gaps(
        self,
        claims: list[ClaimNode],
        methods: list[MethodNode],
    ) -> list[GapSignal]:
        """Find research gaps."""
        if not methods:
            return []
        
        methods_text = "\n".join([
            f"[{m.method_id}] {m.name} ({m.domain}): {m.description}"
            for m in methods[:10]
        ])
        
        # Get domains present in claims
        claim_domains = set()
        for c in claims:
            # Extract domain from paper or section
            claim_domains.add(c.section)
        
        prompt = f"""Analyze for GAPS in research coverage.

A gap is where:
- A method exists in one domain but is never applied to adjacent domains
- A research question is raised but never addressed
- Methods that could be combined aren't

METHODS (and their domains):
{methods_text}

DOMAINS WITH CLAIMS: {', '.join(claim_domains) if claim_domains else 'various'}

Find gaps and for each provide:
- description: What's missing
- missing_method: What method could be applied (null if not method-related)
- adjacent_domains: Which domains could benefit
- opportunity_score: Research opportunity potential (0.0-1.0)

Respond with a JSON object containing a "gaps" array."""

        try:
            response = self.groq.complete(
                prompt,
                system_prompt=self.system_prompt,
                temperature=0.4,
            )
            
            gaps = self._parse_gaps(response)
            return gaps
            
        except Exception as e:
            logger.error(f"Failed to find gaps: {e}")
            return []

    def _parse_intersections(
        self,
        response: str,
        claims: list[ClaimNode],
    ) -> list[IntersectionCandidate]:
        """Parse intersections from LLM response."""
        import json
        
        response = response.strip()
        if response.startswith("```"):
            lines = response.split("\n")[1:-1]
            response = "\n".join(lines)
        
        try:
            data = json.loads(response)
            intersections = []
            
            for item in data.get("intersections", []):
                claim_indices = item.get("claim_indices", [])
                claim_ids = [
                    claims[i].id
                    for i in claim_indices
                    if i < len(claims)
                ]
                
                intersection = IntersectionCandidate(
                    claims_involved=claim_ids,
                    methods_involved=item.get("method_ids", []),
                    rationale=item.get("rationale", ""),
                    novelty_confidence_within_corpus=float(
                        item.get("novelty_confidence", 0.5)
                    ),
                    uncertainty_sources=[UncertaintySource.ADJACENT_DOMAIN_UNKNOWNS],
                )
                intersections.append(intersection)
            
            return intersections
            
        except (json.JSONDecodeError, Exception) as e:
            logger.warning(f"Failed to parse intersections: {e}")
            return []

    def _parse_contradictions(
        self,
        response: str,
        claims: list[ClaimNode],
    ) -> list[ContradictionCluster]:
        """Parse contradictions from LLM response."""
        import json
        
        response = response.strip()
        if response.startswith("```"):
            lines = response.split("\n")[1:-1]
            response = "\n".join(lines)
        
        try:
            data = json.loads(response)
            contradictions = []
            
            for item in data.get("contradictions", []):
                claim_indices = item.get("claim_indices", [])
                claim_ids = [
                    claims[i].id
                    for i in claim_indices
                    if i < len(claims)
                ]
                
                contradiction = ContradictionCluster(
                    conflicting_claim_ids=claim_ids,
                    shared_context=item.get("shared_context", ""),
                    severity=item.get("severity", "medium"),
                    possible_explanations=item.get("possible_explanations", []),
                )
                contradictions.append(contradiction)
            
            return contradictions
            
        except (json.JSONDecodeError, Exception) as e:
            logger.warning(f"Failed to parse contradictions: {e}")
            return []

    def _parse_gaps(self, response: str) -> list[GapSignal]:
        """Parse gaps from LLM response."""
        import json
        
        response = response.strip()
        if response.startswith("```"):
            lines = response.split("\n")[1:-1]
            response = "\n".join(lines)
        
        try:
            data = json.loads(response)
            gaps = []
            
            for item in data.get("gaps", []):
                gap = GapSignal(
                    description=item.get("description", ""),
                    missing_method=item.get("missing_method"),
                    adjacent_domains=item.get("adjacent_domains", []),
                    opportunity_score=float(item.get("opportunity_score", 0.5)),
                )
                gaps.append(gap)
            
            return gaps
            
        except (json.JSONDecodeError, Exception) as e:
            logger.warning(f"Failed to parse gaps: {e}")
            return []
