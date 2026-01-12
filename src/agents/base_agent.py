"""
Epistemic Research Agent - Base Agent

Abstract base class for all agents in the epistemic system.
"""

import logging
from abc import ABC, abstractmethod
from typing import Any, Optional

from src.core.groq_client import GroqClient
from src.core.config import get_config


class BaseAgent(ABC):
    """
    Abstract base class for all epistemic agents.
    
    Provides common functionality:
    - Groq client access
    - Logging
    - Constitutional mandate enforcement
    """

    def __init__(
        self,
        groq_client: Optional[GroqClient] = None,
        name: Optional[str] = None,
    ) -> None:
        """
        Initialize the base agent.
        
        Args:
            groq_client: Optional pre-configured Groq client
            name: Optional agent name for logging
        """
        self.name = name or self.__class__.__name__
        self.logger = logging.getLogger(self.name)
        self._groq_client = groq_client
        self._config = get_config()

    @property
    def groq(self) -> GroqClient:
        """Get or create the Groq client."""
        if self._groq_client is None:
            self._groq_client = GroqClient()
        return self._groq_client

    @property
    @abstractmethod
    def mandate(self) -> str:
        """
        Return the constitutional mandate for this agent.
        
        Each agent has a specific mandate that defines what it
        MUST do and MUST NOT do.
        """
        pass

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """
        Return the system prompt for this agent.
        
        This should encode the agent's role and constraints.
        """
        pass

    def _create_base_prompt(self, additional_context: str = "") -> str:
        """
        Create the base prompt with constitutional context.
        
        Args:
            additional_context: Additional context to include
            
        Returns:
            Formatted prompt string
        """
        base = f"""You are the {self.name}.

MANDATE:
{self.mandate}

CRITICAL CONSTRAINTS:
- You must operate within your constitutional role
- All outputs must include uncertainty when applicable
- You must not exceed your defined scope
"""
        if additional_context:
            base += f"\n{additional_context}"
        
        return base

    def _log_action(self, action: str, details: Optional[dict] = None) -> None:
        """Log an agent action."""
        msg = f"[{self.name}] {action}"
        if details:
            msg += f" | {details}"
        self.logger.info(msg)

    @abstractmethod
    def process(self, *args: Any, **kwargs: Any) -> Any:
        """
        Process input according to the agent's mandate.
        
        Each agent implements this differently based on its role.
        """
        pass
