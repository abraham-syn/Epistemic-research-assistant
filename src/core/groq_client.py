"""
Epistemic Research Agent - Groq AI Client

Wrapper for Groq API with structured output parsing and retry logic.
"""

import json
import logging
from typing import Any, Optional, Type, TypeVar

from groq import Groq
from pydantic import BaseModel
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

from src.core.config import GroqConfig, get_config


logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class GroqClientError(Exception):
    """Base exception for Groq client errors."""

    pass


class GroqParsingError(GroqClientError):
    """Error parsing Groq response."""

    pass


class GroqClient:
    """
    Wrapper for Groq AI API with structured output support.
    
    Provides retry logic, error handling, and Pydantic model parsing.
    """

    def __init__(self, config: Optional[GroqConfig] = None) -> None:
        """
        Initialize the Groq client.
        
        Args:
            config: Optional GroqConfig, defaults to global config
        """
        self.config = config or get_config().groq
        
        if not self.config.api_key:
            raise GroqClientError("GROQ_API_KEY is not configured")
        
        self._client = Groq(api_key=self.config.api_key)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((Exception,)),
        reraise=True,
    )
    def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """
        Send a completion request to Groq.
        
        Args:
            prompt: The user prompt
            system_prompt: Optional system prompt
            temperature: Override default temperature
            max_tokens: Override default max tokens
            
        Returns:
            The completion text
        """
        messages = []
        
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        messages.append({"role": "user", "content": prompt})
        
        try:
            response = self._client.chat.completions.create(
                model=self.config.model,
                messages=messages,
                temperature=temperature or self.config.temperature,
                max_tokens=max_tokens or self.config.max_tokens,
            )
            
            content = response.choices[0].message.content
            if content is None:
                raise GroqClientError("Empty response from Groq")
            
            return content
            
        except Exception as e:
            logger.error(f"Groq API error: {e}")
            raise GroqClientError(f"Groq API error: {e}") from e

    def complete_structured(
        self,
        prompt: str,
        response_model: Type[T],
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> T:
        """
        Send a completion request and parse response into a Pydantic model.
        
        Args:
            prompt: The user prompt (should request JSON output)
            response_model: Pydantic model class to parse into
            system_prompt: Optional system prompt
            temperature: Override default temperature
            
        Returns:
            Parsed Pydantic model instance
        """
        # Add JSON schema to prompt
        schema = response_model.model_json_schema()
        enhanced_prompt = f"""{prompt}

Respond with valid JSON matching this schema:
```json
{json.dumps(schema, indent=2)}
```

Important: Return ONLY the JSON object, no additional text."""

        # Add system prompt for JSON mode
        json_system = "You are an AI assistant that always responds with valid JSON."
        if system_prompt:
            json_system = f"{system_prompt}\n\n{json_system}"
        
        response = self.complete(
            enhanced_prompt,
            system_prompt=json_system,
            temperature=temperature or 0.3,  # Lower temp for structured output
        )
        
        return self._parse_response(response, response_model)

    def _parse_response(self, response: str, model: Type[T]) -> T:
        """
        Parse a JSON response into a Pydantic model.
        
        Args:
            response: Raw response text
            model: Pydantic model class
            
        Returns:
            Parsed model instance
        """
        # Clean up response - extract JSON if wrapped
        response = response.strip()
        
        # Handle markdown code blocks
        if response.startswith("```"):
            lines = response.split("\n")
            # Remove first and last lines (code block markers)
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            response = "\n".join(lines)
        
        try:
            data = json.loads(response)
            return model.model_validate(data)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON: {e}\nResponse: {response[:500]}")
            raise GroqParsingError(f"Invalid JSON response: {e}") from e
        except Exception as e:
            logger.error(f"Failed to validate model: {e}")
            raise GroqParsingError(f"Model validation failed: {e}") from e

    def extract_claims(self, text: str) -> list[dict[str, Any]]:
        """
        Extract claims from research text.
        
        This is a convenience method for the Literature Cartographer.
        
        Args:
            text: Research paper text or abstract
            
        Returns:
            List of extracted claim dictionaries
        """
        prompt = f"""Analyze the following research text and extract all scientific claims.

For each claim, provide:
- text: The claim statement
- confidence_estimate: Your confidence this is a valid claim (0.0-1.0)
- evidence_type: One of [experimental, observational, meta_analysis, theoretical, case_study, survey, simulation]
- uncertainty_sources: List of uncertainty sources from [small_sample, observational_only, self_reported_data, domain_bias_possible]

Research text:
{text}

Return a JSON object with a "claims" array."""

        response = self.complete(
            prompt,
            system_prompt="You are a scientific claim extraction expert.",
            temperature=0.3,
        )
        
        try:
            data = json.loads(self._clean_json(response))
            return data.get("claims", [])
        except (json.JSONDecodeError, KeyError) as e:
            logger.warning(f"Failed to extract claims: {e}")
            return []

    def _clean_json(self, text: str) -> str:
        """Clean potential JSON from response text."""
        text = text.strip()
        if text.startswith("```"):
            lines = text.split("\n")[1:-1]
            text = "\n".join(lines)
        return text
