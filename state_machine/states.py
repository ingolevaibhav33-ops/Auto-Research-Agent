"""Explicit state machine for research sessions.

States:
    IDLE -> PLANNING -> RESEARCHING -> CRITIQUING -> SYNTHESIZING
        -> REPORTING -> COMPLETED
    Any state -> AWAITING_APPROVAL (when a gated tool is invoked)
    Any state -> FAILED (unrecoverable error)
    AWAITING_APPROVAL -> previous state (approved) or FAILED (denied/timeout)
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

import structlog

logger = structlog.get_logger(__name__)


class SessionState(str, Enum):
    IDLE = "idle"
    PLANNING = "planning"
    RESEARCHING = "researching"
    CRITIQUING = "critiquing"
    SYNTHESIZING = "synthesizing"
    REPORTING = "reporting"
    AWAITING_APPROVAL = "awaiting_approval"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"


# Allowed transitions. AWAITING_APPROVAL remembers where to return via
# `return_state` on the session.
TRANSITIONS: Dict[SessionState, List[SessionState]] = {
    SessionState.IDLE: [SessionState.PLANNING, SessionState.FAILED],
    SessionState.PLANNING: [
        SessionState.RESEARCHING,
        SessionState.SYNTHESIZING,  # plan may be trivial
        SessionState.FAILED,
    ],
    SessionState.RESEARCHING: [
        SessionState.CRITIQUING,
        SessionState.SYNTHESIZING,
        SessionState.AWAITING_APPROVAL,
        SessionState.FAILED,
    ],
    SessionState.CRITIQUING: [
        SessionState.RESEARCHING,  # follow-up round
        SessionState.SYNTHESIZING,
        SessionState.FAILED,
    ],
    SessionState.SYNTHESIZING: [
        SessionState.REPORTING,
        SessionState.FAILED,
    ],
    SessionState.REPORTING: [
        SessionState.COMPLETED,
        SessionState.FAILED,
    ],
    SessionState.AWAITING_APPROVAL: [
        SessionState.RESEARCHING,
        SessionState.SYNTHESIZING,
        SessionState.FAILED,
    ],
    SessionState.PAUSED: [SessionState.RESEARCHING, SessionState.FAILED],
    SessionState.COMPLETED: [],
    SessionState.FAILED: [],
}


class InvalidTransition(Exception):
    """Raised when an illegal state transition is attempted."""


@dataclass
class StateTransition:
    """Record of a state transition for auditing."""

    from_state: SessionState
    to_state: SessionState
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    reason: Optional[str] = None


class ResearchSessionState:
    """Mutable state container for a single research session."""

    def __init__(self, session_id: str, query: str):
        self.session_id = session_id
        self.query = query
        self.state = SessionState.IDLE
        self.return_state: Optional[SessionState] = None
        self.history: List[StateTransition] = []
        self.data: Dict[str, Any] = {}
        self.created_at = datetime.now(timezone.utc)
        self.updated_at = self.created_at

    def transition(self, to_state: SessionState, reason: Optional[str] = None) -> None:
        """Transition to a new state, enforcing the transition table."""
        allowed = TRANSITIONS.get(self.state, [])
        if to_state not in allowed:
            raise InvalidTransition(
                f"Cannot transition from {self.state.value} to {to_state.value}"
            )
        prev = self.state
        self.history.append(
            StateTransition(from_state=prev, to_state=to_state, reason=reason)
        )
        self.state = to_state
        self.updated_at = datetime.now(timezone.utc)
        logger.info(
            "state_transition",
            session_id=self.session_id,
            from_state=prev.value,
            to_state=to_state.value,
            reason=reason,
        )

    def transition_or_fail(self, to_state: SessionState, reason: str = "") -> bool:
        """Attempt transition; on illegal move, go to FAILED. Returns success."""
        try:
            self.transition(to_state, reason)
            return True
        except InvalidTransition as e:
            logger.error(
                "invalid_transition",
                session_id=self.session_id,
                error=str(e),
            )
            try:
                self.state = SessionState.FAILED
                self.data["failure_reason"] = str(e)
            except Exception:
                pass
            return False

    def request_approval(self, return_to: SessionState, reason: str = "") -> None:
        """Park the session awaiting human approval."""
        self.return_state = return_to
        self.transition(SessionState.AWAITING_APPROVAL, reason)

    def resolve_approval(self, approved: bool) -> None:
        """Resolve a pending approval request."""
        target = self.return_state or SessionState.FAILED
        self.return_state = None
        if approved and target != SessionState.FAILED:
            # Resume the parked state directly (approval is an escape hatch
            # from the linear transition table).
            prev = self.state
            self.history.append(
                StateTransition(
                    from_state=prev, to_state=target, reason="approval granted"
                )
            )
            self.state = target
            self.updated_at = datetime.now(timezone.utc)
        else:
            self.transition(SessionState.FAILED, "approval denied")

    @property
    def is_terminal(self) -> bool:
        return self.state in (SessionState.COMPLETED, SessionState.FAILED)

    @property
    def is_active(self) -> bool:
        return not self.is_terminal and self.state != SessionState.PAUSED
