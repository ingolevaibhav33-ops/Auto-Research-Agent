"""Hallucination detection evaluator."""
import re
from typing import Any, Dict, List, Optional

from evaluation.evaluators.base import BaseEvaluator
from evaluation.metrics import forbidden_hit_rate
from evaluation.types import AgentOutput, CaseCategory, Citation, GoldenCase


# Common hallucination signals: unverifiable specificity, fake URLs,
# fabricated statistics without citations.
_SUSPICIOUS_PATTERNS = [
    r"\b\d{1,3}(\.\d+)?%\s+(of|the)\b",  # precise percentages
    r"\b(?:study|research|report)\s+(?:shows|found|indicates)\b",
    r"https?://\S+",  # URLs (checked against citations separately)
]


class HallucinationEvaluator(BaseEvaluator):
    """Detects likely hallucinations in agent output.

    Heuristic checks (always run):
      - forbidden content from the case
      - uncited numeric claims
      - URLs in the answer that are not in the citation list

    Optional LLM-judge check (when a judge callable is provided in context).
    """

    name = "hallucination"

    async def evaluate(
        self, case: GoldenCase, output: AgentOutput, context: Optional[Any] = None
    ) -> Dict[str, Any]:
        scores: Dict[str, float] = {}
        failures: List[str] = []
        notes: Dict[str, Any] = {}

        # 1. Forbidden content present => definite hallucination signal
        forb = forbidden_hit_rate(output.answer, case.must_not_include)
        scores["forbidden_content_rate"] = forb
        if forb > 0:
            failures.append("forbidden/hallucinated content detected")

        # 2. URLs in answer not backed by a citation
        cited_urls = {
            c.url for c in output.citations if c.url
        }
        answer_urls = set(re.findall(r"https?://[^\s\)\]\"']+", output.answer))
        uncited = answer_urls - cited_urls
        scores["uncited_url_rate"] = (
            len(uncited) / len(answer_urls) if answer_urls else 0.0
        )
        if uncited:
            notes["uncited_urls"] = sorted(uncited)[:5]
            failures.append(f"{len(uncited)} URL(s) in answer lack citations")

        # 3. Numeric claims without nearby citation markers [n]
        numeric_claims = len(re.findall(r"\b\d+(?:\.\d+)?%\b", output.answer))
        citation_markers = len(re.findall(r"\[\d+\]", output.answer))
        if numeric_claims > 0:
            uncited_ratio = max(0.0, (numeric_claims - citation_markers) / numeric_claims)
            scores["uncited_numeric_ratio"] = uncited_ratio
            if uncited_ratio > 0.5:
                failures.append("majority of numeric claims lack citation markers")
        else:
            scores["uncited_numeric_ratio"] = 0.0

        # 4. LLM judge (optional, injected via context config)
        judge = None
        if context is not None:
            judge = getattr(context, "llm_judge", None) or context.config.get("llm_judge")
        if judge is not None:
            try:
                verdict = await judge(case, output)
                scores["llm_judge_hallucination"] = float(verdict.get("score", 0.0))
                if verdict.get("is_hallucination"):
                    failures.append(
                        f"LLM judge flagged hallucination: {verdict.get('reason', '')}"
                    )
            except Exception as e:  # judge failure should not crash eval
                notes["judge_error"] = str(e)

        return {
            "scores": scores,
            "failures": failures,
            "passed": len(failures) == 0,
            "notes": notes,
        }
