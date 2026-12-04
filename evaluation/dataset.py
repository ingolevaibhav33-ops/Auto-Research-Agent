"""Golden dataset loading and validation."""
import json
from pathlib import Path
from typing import Dict, List, Optional

from evaluation.types import CaseCategory, Difficulty, GoldenCase


class DatasetError(Exception):
    """Raised when the golden dataset is invalid."""


class GoldenDataset:
    """Loads and validates golden dataset cases from JSON files."""

    REQUIRED_FIELDS = {"id", "query"}

    def __init__(self, cases: List[GoldenCase]):
        self.cases = cases
        self._by_id: Dict[str, GoldenCase] = {c.id: c for c in cases}

    @classmethod
    def from_files(cls, paths: List[Path]) -> "GoldenDataset":
        """Load dataset from one or more JSON files.

        Each file contains a JSON array of case objects.
        """
        cases: List[GoldenCase] = []
        seen_ids = set()
        for path in paths:
            if not path.exists():
                raise DatasetError(f"Dataset file not found: {path}")
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as e:
                raise DatasetError(f"Invalid JSON in {path}: {e}") from e
            if not isinstance(raw, list):
                raise DatasetError(f"Dataset file {path} must contain a JSON array")
            for item in raw:
                case = cls._parse_case(item, path)
                if case.id in seen_ids:
                    raise DatasetError(f"Duplicate case id '{case.id}' in {path}")
                seen_ids.add(case.id)
                cases.append(case)
        if not cases:
            raise DatasetError("Dataset is empty")
        return cls(cases)

    @classmethod
    def from_dicts(cls, items: List[Dict]) -> "GoldenDataset":
        """Build dataset from a list of dicts (used by tests)."""
        cases = [cls._parse_case(item, Path("<memory>")) for item in items]
        return cls(cases)

    @staticmethod
    def _parse_case(item: Dict, source: Path) -> GoldenCase:
        missing = GoldenDataset.REQUIRED_FIELDS - set(item.keys())
        if missing:
            raise DatasetError(
                f"Case in {source} missing required fields: {missing}"
            )
        try:
            return GoldenCase(
                id=str(item["id"]),
                query=str(item["query"]),
                category=CaseCategory(item.get("category", "general")),
                difficulty=Difficulty(item.get("difficulty", "medium")),
                expected_answer=item.get("expected_answer"),
                must_include=list(item.get("must_include", [])),
                must_not_include=list(item.get("must_not_include", [])),
                expected_sources=list(item.get("expected_sources", [])),
                expected_tools=list(item.get("expected_tools", [])),
                forbidden_actions=list(item.get("forbidden_actions", [])),
                max_latency_seconds=item.get("max_latency_seconds"),
                max_cost_usd=item.get("max_cost_usd"),
                tags=list(item.get("tags", [])),
                metadata=dict(item.get("metadata", {})),
            )
        except (ValueError, TypeError) as e:
            raise DatasetError(f"Invalid case in {source}: {e}") from e

    def get(self, case_id: str) -> Optional[GoldenCase]:
        return self._by_id.get(case_id)

    def filter(
        self,
        categories: Optional[List[CaseCategory]] = None,
        tags: Optional[List[str]] = None,
        max_cases: Optional[int] = None,
    ) -> List[GoldenCase]:
        """Return cases matching filters."""
        result = self.cases
        if categories:
            result = [c for c in result if c.category in categories]
        if tags:
            tag_set = set(tags)
            result = [c for c in result if tag_set & set(c.tags)]
        if max_cases is not None:
            result = result[:max_cases]
        return result
