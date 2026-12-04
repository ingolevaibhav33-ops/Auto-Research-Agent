"""Tests for the session state machine."""
import pytest

from state_machine.states import (
    InvalidTransition,
    ResearchSessionState,
    SessionState,
)


def test_happy_path_transitions():
    s = ResearchSessionState("s1", "query")
    assert s.state == SessionState.IDLE
    s.transition(SessionState.PLANNING)
    s.transition(SessionState.RESEARCHING)
    s.transition(SessionState.CRITIQUING)
    s.transition(SessionState.SYNTHESIZING)
    s.transition(SessionState.REPORTING)
    s.transition(SessionState.COMPLETED)
    assert s.is_terminal
    assert len(s.history) == 6


def test_invalid_transition_raises():
    s = ResearchSessionState("s1", "query")
    with pytest.raises(InvalidTransition):
        s.transition(SessionState.COMPLETED)  # IDLE -> COMPLETED illegal


def test_transition_or_fail_goes_to_failed():
    s = ResearchSessionState("s1", "query")
    ok = s.transition_or_fail(SessionState.COMPLETED, "bad")
    assert not ok
    assert s.state == SessionState.FAILED


def test_approval_flow():
    s = ResearchSessionState("s1", "query")
    s.transition(SessionState.PLANNING)
    s.transition(SessionState.RESEARCHING)
    s.request_approval(SessionState.RESEARCHING, "gated tool")
    assert s.state == SessionState.AWAITING_APPROVAL
    s.resolve_approval(approved=True)
    assert s.state == SessionState.RESEARCHING


def test_approval_denied_fails():
    s = ResearchSessionState("s1", "query")
    s.transition(SessionState.PLANNING)
    s.transition(SessionState.RESEARCHING)
    s.request_approval(SessionState.RESEARCHING)
    s.resolve_approval(approved=False)
    assert s.state == SessionState.FAILED
