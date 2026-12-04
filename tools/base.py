"""Base tool class that all specialized tools inherit from."""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Set
from dataclasses import dataclass, field
from enum import Enum
import structlog
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from orchestration.errors import BudgetExceeded

from config.settings import get_settings

logger = structlog.get_logger(__name__)


class ToolPermission(str, Enum):
    """Tool permission levels."""

    READ_ONLY = "read_only"
    WRITE = "write"
    DELETE = "delete"
    NETWORK = "network"
    FILESYSTEM = "filesystem"
    DATABASE = "database"
    ADMIN = "admin"


class ToolErrorType(str, Enum):
    """Types of tool errors."""

    VALIDATION = "validation"
    PERMISSION_DENIED = "permission_denied"
    TIMEOUT = "timeout"
    RATE_LIMIT = "rate_limit"
    EXTERNAL_API = "external_api"
    INTERNAL = "internal"
    UNKNOWN = "unknown"


@dataclass
class ToolError:
    """Structured tool error."""

    error_type: ToolErrorType
    message: str
    retryable: bool = False
    details: Optional[Dict[str, Any]] = None


@dataclass
class ToolMetadata:
    """Metadata about a tool with full specification."""

    name: str
    description: str
    input_schema: Dict[str, Any]  # JSON Schema for input
    output_schema: Dict[str, Any]  # JSON Schema for output
    parameters: Dict[str, Any]  # Legacy parameter spec (kept for backward compat)
    permissions: Set[ToolPermission] = field(default_factory=lambda: {ToolPermission.READ_ONLY})
    requires_auth: bool = False
    timeout_seconds: int = 60
    max_retries: int = 3
    rate_limit_per_minute: Optional[int] = None
    cost_per_call: Optional[float] = None
    retryable_errors: Set[ToolErrorType] = field(
        default_factory=lambda: {ToolErrorType.TIMEOUT, ToolErrorType.RATE_LIMIT}
    )
    requires_approval: bool = False


@dataclass
class ToolResult:
    """Result from a tool execution."""

    success: bool
    data: Optional[Any] = None
    error: Optional[str] = None
    error_type: Optional[ToolErrorType] = None
    retryable: bool = False
    metadata: Optional[Dict[str, Any]] = None


class BaseTool(ABC):
    """Base class for all tools in the Research Agent system.

    All tools must inherit from this class and implement the required methods.
    The base class provides common functionality like retry logic, logging,
    parameter validation, and metadata.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize the tool with configuration.

        Args:
            config: Optional configuration dictionary for the tool.
        """
        self.config = config or {}
        self.logger = logger.bind(tool=self.__class__.__name__)
        self.metadata = self.get_metadata()

    @abstractmethod
    def get_metadata(self) -> ToolMetadata:
        """Return metadata about this tool.

        Returns:
            ToolMetadata describing the tool's capabilities and constraints.
        """
        pass

    @abstractmethod
    def validate_params(self, params: Dict[str, Any]) -> bool:
        """Validate parameters before execution.

        Args:
            params: The parameters to validate.

        Returns:
            True if parameters are valid, False otherwise.
        """
        pass

    @abstractmethod
    async def execute(self, params: Dict[str, Any]) -> ToolResult:
        """Execute the tool's main logic.

        Args:
            params: The parameters for the tool.

        Returns:
            ToolResult containing the execution result or error.
        """
        pass

    async def execute_with_retry(
        self,
        params: Dict[str, Any],
        max_retries: Optional[int] = None,
        timeout_seconds: Optional[int] = None,
    ) -> ToolResult:
        """Execute the tool with automatic retry logic.

        This method wraps the execute method with retry logic using tenacity.
        It will retry on retryable failures with exponential backoff.

        Args:
            params: The parameters for the tool.
            max_retries: Optional override for max retries.
            timeout_seconds: Optional override for timeout.

        Returns:
            ToolResult containing the execution result or error.
        """
        # Get settings with fallback to defaults
        try:
            settings = get_settings()
            _max_retries = max_retries or self.metadata.max_retries
            _timeout = timeout_seconds or self.metadata.timeout_seconds
        except Exception:
            # Use defaults if settings fail to load
            _max_retries = max_retries or self.metadata.max_retries
            _timeout = timeout_seconds or self.metadata.timeout_seconds

        # Validate parameters before execution
        if not self.validate_params(params):
            error_msg = "Parameter validation failed"
            self.logger.error(
                "parameter_validation_failed",
                params=params,
            )
            return ToolResult(
                success=False,
                error=error_msg,
                error_type=ToolErrorType.VALIDATION,
                retryable=False,
            )

        # Retry on retryable errors only
        @retry(
            stop=stop_after_attempt(_max_retries),
            wait=wait_exponential(multiplier=1, min=1, max=10),
            retry=retry_if_exception_type((TimeoutError, ConnectionError)),
            reraise=True,
        )
        async def _execute_with_retry():
            import asyncio
            return await asyncio.wait_for(self.execute(params), timeout=_timeout)

        try:
            self.logger.info(
                "tool_execution_started",
                tool=self.metadata.name,
                params_keys=list(params.keys()),
                timeout=_timeout,
                max_retries=_max_retries,
            )

            result = await _execute_with_retry()

            if result.success:
                self.logger.info(
                    "tool_execution_succeeded",
                    tool=self.metadata.name,
                )
            else:
                self.logger.error(
                    "tool_execution_failed",
                    tool=self.metadata.name,
                    error=result.error,
                    error_type=result.error_type.value if result.error_type else None,
                )

            return result

        except TimeoutError:
            error_msg = f"Tool execution timed out after {_timeout} seconds"
            self.logger.error(
                "tool_execution_timeout",
                tool=self.metadata.name,
                timeout=_timeout,
            )
            return ToolResult(
                success=False,
                error=error_msg,
                error_type=ToolErrorType.TIMEOUT,
                retryable=True,
            )

        except BudgetExceeded:
            raise
        except Exception as e:
            self.logger.exception(
                "tool_execution_exception",
                tool=self.metadata.name,
                error=str(e),
            )
            return ToolResult(
                success=False,
                error=f"Tool execution failed: {str(e)}",
                error_type=ToolErrorType.INTERNAL,
                retryable=True,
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

    def get_permissions(self) -> Set[ToolPermission]:
        """Get the permissions required by this tool."""
        return self.metadata.permissions

    def requires_approval(self) -> bool:
        """Check if this tool requires human approval."""
        return self.metadata.requires_approval

    def is_retryable_error(self, error_type: ToolErrorType) -> bool:
        """Check if an error type is retryable."""
        return error_type in self.metadata.retryable_errors

    def to_dict(self) -> Dict[str, Any]:
        """Convert tool metadata to dictionary."""
        return {
            "name": self.metadata.name,
            "description": self.metadata.description,
            "input_schema": self.metadata.input_schema,
            "output_schema": self.metadata.output_schema,
            "permissions": [p.value for p in self.metadata.permissions],
            "requires_auth": self.metadata.requires_auth,
            "timeout_seconds": self.metadata.timeout_seconds,
            "max_retries": self.metadata.max_retries,
            "rate_limit_per_minute": self.metadata.rate_limit_per_minute,
            "cost_per_call": self.metadata.cost_per_call,
            "requires_approval": self.metadata.requires_approval,
        }


# Legacy compatibility - keep old class name
ToolResult = ToolResult  # type: ignore
ToolMetadata = ToolMetadata  # type: ignore
ToolPermission = ToolPermission  # type: ignore
ToolErrorType = ToolErrorType  # type: ignore
ToolError = ToolError  # type: ignore
BaseTool = BaseTool  # type: ignore

# Legacy aliases for backward compatibility
class BaseToolLegacy(BaseTool):
    """Legacy base tool class for backward compatibility."""
    pass

ToolResultLegacy = ToolResult  # type: ignore
ToolMetadataLegacy = ToolMetadata  # type: ignore


__all__ = [
    "BaseTool",
    "BaseToolLegacy",
    "ToolMetadata",
    "ToolMetadataLegacy",
    "ToolResult",
    "ToolResultLegacy",
    "ToolPermission",
    "ToolErrorType",
    "ToolError",
]
