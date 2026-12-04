"""Evaluation report serialization."""
import json
from pathlib import Path
from typing import Any, Dict

from evaluation.types import EvaluationReport


def _case_result_to_dict(cr) -> Dict[str, Any]:
    return {
        "case_id": cr.case_id,
        "category": cr.category.value,
        "passed": cr.passed,
        "scores": cr.scores,
        "failures": cr.failures,
        "output": {
            "answer": cr.output.answer[:2000] if cr.output else "",
            "success": cr.output.success if cr.output else False,
            "latency_seconds": cr.output.latency_seconds if cr.output else 0.0,
            "cost_usd": cr.output.cost_usd if cr.output else 0.0,
            "steps_taken": cr.output.steps_taken if cr.output else 0,
            "citation_count": len(cr.output.citations) if cr.output else 0,
            "tool_call_count": len(cr.output.tool_calls) if cr.output else 0,
        } if cr.output else None,
        "evaluator_notes": cr.evaluator_notes,
    }


def report_to_dict(report: EvaluationReport) -> Dict[str, Any]:
    """Serialize an EvaluationReport to a plain dict."""
    return {
        "run_id": report.run_id,
        "total_cases": report.total_cases,
        "passed_cases": report.passed_cases,
        "failed_cases": report.failed_cases,
        "pass_rate": report.pass_rate,
        "quality_gate_passed": report.quality_gate_passed,
        "duration_seconds": report.duration_seconds,
        "metrics": [
            {
                "name": m.name,
                "value": m.value,
                "threshold": m.threshold,
                "passed": m.passed,
                "sample_size": m.sample_size,
                "details": m.details,
            }
            for m in report.metrics
        ],
        "case_results": [_case_result_to_dict(cr) for cr in report.case_results],
        "metadata": report.metadata,
    }


def report_to_json(report: EvaluationReport) -> str:
    return json.dumps(report_to_dict(report), indent=2)


def save_report(report: EvaluationReport, path: str) -> None:
    """Save report JSON to disk, creating parent directories."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report_to_json(report), encoding="utf-8")


def format_report_table(report: EvaluationReport) -> str:
    """Human-readable summary table."""
    lines = [
        f"Evaluation Report {report.run_id}",
        "=" * 60,
        f"Cases: {report.passed_cases}/{report.total_cases} passed "
        f"({report.pass_rate:.1%}) in {report.duration_seconds:.1f}s",
        f"Quality gate: {'PASS' if report.quality_gate_passed else 'FAIL'}",
        "",
        f"{'Metric':<28} {'Value':>10} {'Threshold':>10} {'Status':>8}",
        "-" * 60,
    ]
    for m in report.metrics:
        status = "PASS" if m.passed else "FAIL"
        lines.append(
            f"{m.name:<28} {m.value:>10.3f} {m.threshold:>10.3f} {status:>8}"
        )
    lines.append("")
    lines.append("Failed cases:")
    for cr in report.case_results:
        if not cr.passed:
            lines.append(
                f"  - {cr.case_id} ({cr.category.value}): "
                f"{', '.join(cr.failures[:2])}"
            )
    return "\n".join(lines)
