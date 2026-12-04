"""Working memory for a research session.

Holds observations, extracted findings, and a source registry during a run.
Bounded by a token budget; oldest observations are pruned first.
"""
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class Observation:
    """A single observation recorded during research."""

    kind: str  # "search_result", "page_text", "finding", "note", "error"
    content: str
    source_url: Optional[str] = None
    step: Optional[str] = None
    ts: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SourceRecord:
    """Registry entry for a consulted source."""

    id: str
    url: str
    title: Optional[str] = None
    domain: Optional[str] = None
    snippet: Optional[str] = None
    used_in_findings: bool = False


class WorkingMemory:
    """Bounded working memory for one research session."""

    def __init__(self, max_tokens: int = 16000, max_history: int = 200):
        self.max_tokens = max_tokens
        self.max_history = max_history
        self.observations: List[Observation] = []
        self.findings: List[str] = []
        self.sources: Dict[str, SourceRecord] = {}
        self.notes: List[str] = []
        self._token_estimate = 0

    # ---- recording ----

    def add_observation(self, obs: Observation) -> None:
        self.observations.append(obs)
        self._token_estimate += self._estimate_tokens(obs.content)
        self._prune()

    def add_finding(self, finding: str, source_id: Optional[str] = None) -> None:
        self.findings.append(finding)
        if source_id and source_id in self.sources:
            self.sources[source_id].used_in_findings = True
        self._token_estimate += self._estimate_tokens(finding)
        self._prune()

    def add_source(
        self, url: str, title: Optional[str] = None,
        snippet: Optional[str] = None,
    ) -> SourceRecord:
        domain = url.split("/")[2] if "://" in url else url
        rec = SourceRecord(
            id=uuid.uuid4().hex[:10],
            url=url,
            title=title,
            domain=domain,
            snippet=snippet,
        )
        self.sources[rec.id] = rec
        return rec

    def add_note(self, note: str) -> None:
        self.notes.append(note)

    # ---- retrieval ----

    def get_sources(self, limit: Optional[int] = None) -> List[SourceRecord]:
        vals = list(self.sources.values())
        return vals[:limit] if limit else vals

    def get_findings(self) -> List[str]:
        return list(self.findings)

    def get_observations(self, kind: Optional[str] = None) -> List[Observation]:
        if kind is None:
            return list(self.observations)
        return [o for o in self.observations if o.kind == kind]

    def observations_summary(self, max_items: int = 20) -> str:
        """Compact text summary of recent observations for LLM context."""
        recent = self.observations[-max_items:]
        lines = []
        for o in recent:
            snippet = o.content[:300].replace("\n", " ")
            lines.append(f"[{o.kind}] {snippet}")
        return "\n".join(lines)

    # ---- budget ----

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        # ~4 chars per token heuristic
        return max(1, len(text) // 4)

    @property
    def token_estimate(self) -> int:
        return self._token_estimate

    def _prune(self) -> None:
        """Drop oldest observations when over budget/history limit."""
        while (
            self.observations
            and (self._token_estimate > self.max_tokens
                 or len(self.observations) > self.max_history)
        ):
            dropped = self.observations.pop(0)
            self._token_estimate -= self._estimate_tokens(dropped.content)
        # Hard cap: never drop findings or sources
