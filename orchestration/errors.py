"""Shared orchestration errors (imported by agents, tools, pipeline)."""


class BudgetExceeded(Exception):
    """Raised when an agentic-loop budget limit is hit.

    Must propagate up to the pipeline — it is NOT a tool/agent failure.
    """

    def __init__(self, reason: str, detail: str):
        super().__init__(detail)
        self.reason = reason
        self.detail = detail
