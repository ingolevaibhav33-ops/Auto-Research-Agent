"""Base agent class that all specialized agents inherit from."""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from dataclasses import dataclass
import structlog
from tenacity import (
    retry,
    retry_if_not_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from orchestration.errors import BudgetExceeded

from config.settings import get_settings

logger = structlog.get_logger(__name__)


@dataclass
class AgentCapabilities:
    """Capabilities that an agent provides."""

    name: str
    description: str
    input_types: List[str]
    output_types: List[str]
    max_retries: int = 3
    timeout_seconds: int = 300


@dataclass
class AgentResult:
    """Result from an agent execution."""

    success: bool
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class BaseAgent(ABC):
    """Base class for all agents in the Research Agent system.

    All agents must inherit from this class and implement the required methods.
    The base class provides common functionality like retry logic, logging,
    and input validation.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize the agent with configuration.

        Args:
            config: Optional configuration dictionary for the agent.
        """
        self.config = config or {}
        self.logger = logger.bind(agent=self.__class__.__name__)
        self.capabilities = self.get_capabilities()

    @abstractmethod
    def get_capabilities(self) -> AgentCapabilities:
        """Return the capabilities of this agent.

        Returns:
            AgentCapabilities describing what this agent can do.
        """
        pass

    @abstractmethod
    def validate_input(self, input_data: Dict[str, Any]) -> bool:
        """Validate input data before execution.

        Args:
            input_data: The input data to validate.

        Returns:
            True if input is valid, False otherwise.
        """
        pass

    @abstractmethod
    async def execute(self, input_data: Dict[str, Any]) -> AgentResult:
        """Execute the agent's main logic.

        Args:
            input_data: The input data for the agent.

        Returns:
            AgentResult containing the execution result or error.
        """
        pass

    async def execute_with_retry(
        self,
        input_data: Dict[str, Any],
        max_retries: Optional[int] = None,
        retry_backoff_seconds: Optional[int] = None,
    ) -> AgentResult:
        """Execute the agent with automatic retry logic.

        This method wraps the execute method with retry logic using tenacity.
        It will retry on failures with exponential backoff.

        Args:
            input_data: The input data for the agent.
            max_retries: Optional override for max retries.
            retry_backoff_seconds: Optional override for backoff seconds.

        Returns:
            AgentResult containing the execution result or error.
        """
        # Get settings with fallback to defaults
        try:
            settings = get_settings()
            _max_retries = max_retries or settings.agent_max_retries
            _backoff = retry_backoff_seconds or settings.agent_retry_backoff_seconds
        except Exception:
            # Use defaults if settings fail to load
            _max_retries = max_retries or 3
            _backoff = retry_backoff_seconds or 1

        # Validate input before execution
        if not self.validate_input(input_data):
            error_msg = "Input validation failed"
            self.logger.error(
                "input_validation_failed",
                input_data=input_data,
            )
            return AgentResult(success=False, error=error_msg)

        @retry(
            stop=stop_after_attempt(_max_retries),
            wait=wait_exponential(multiplier=_backoff, min=1, max=30),
            retry=retry_if_not_exception_type(BudgetExceeded),
            reraise=True,
        )
        async def _execute_with_retry():
            return await self.execute(input_data)

        try:
            self.logger.info(
                "agent_execution_started",
                agent=self.capabilities.name,
                input_keys=list(input_data.keys()),
            )

            result = await _execute_with_retry()

            if result.success:
                self.logger.info(
                    "agent_execution_succeeded",
                    agent=self.capabilities.name,
                )
            else:
                self.logger.error(
                    "agent_execution_failed",
                    agent=self.capabilities.name,
                    error=result.error,
                )

            return result

        except BudgetExceeded:
            raise
        except Exception as e:
            self.logger.exception(
                "agent_execution_exception",
                agent=self.capabilities.name,
                error=str(e),
            )
            return AgentResult(
                success=False,
                error=f"Agent execution failed: {str(e)}",
            )

    def get_config(self, key: str, default: Any = None) -> Any:
        """Get a configuration value.

        Args:
            key: The configuration key.
            default: Default value if key not found.

        Returns:
            The configuration value or default.
        """
        return self.config.get(key, default)

    def set_config(self, key: str, value: Any) -> None:
        """Set a configuration value.

        Args:
            key: The configuration key.
            value: The value to set.
        """
        self.config[key] = value
