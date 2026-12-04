"""CLI entrypoint: run an autonomous deep-research query.

Usage:
    python scripts/run_research.py "Your research question"
    python scripts/run_research.py "query" --max-steps 10 --max-cost 1.0
    python scripts/run_research.py "query" --approve   # prompt for gated tools
"""
import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from orchestration.loop import LoopLimits  # noqa: E402
from researcher.pipeline import DeepResearchPipeline  # noqa: E402


async def _approval_prompt(tool_name: str, params: dict) -> bool:
    """Interactive approval for gated tools (CLI)."""
    print(f"\n[APPROVAL REQUIRED] Tool '{tool_name}' wants to run:")
    print(f"  params: {params}")
    try:
        answer = input("Allow? [y/N]: ").strip().lower()
    except EOFError:
        return False
    return answer in ("y", "yes")


async def _main() -> int:
    parser = argparse.ArgumentParser(description="Run deep research")
    parser.add_argument("query", help="Research question")
    parser.add_argument("--max-steps", type=int, default=None)
    parser.add_argument("--max-cost", type=float, default=None)
    parser.add_argument("--timeout", type=float, default=None)
    parser.add_argument("--approve", action="store_true",
                        help="Prompt before gated tool calls")
    args = parser.parse_args()

    limits = LoopLimits(
        max_steps=args.max_steps or 25,
        max_cost_usd=args.max_cost or 2.0,
        timeout_seconds=args.timeout or 1800,
    )
    pipeline = DeepResearchPipeline(
        limits=limits,
        human_approval_enabled=args.approve,
        approval_callback=_approval_prompt if args.approve else None,
    )

    print(f"Researching: {args.query}\n")
    out = await pipeline.run(args.query)

    print("=" * 70)
    print(out.answer)
    print("=" * 70)
    print(f"\nSources: {len(out.citations)} | Steps: {out.steps_taken} | "
          f"Latency: {out.latency_seconds:.1f}s | Cost: ${out.cost_usd:.4f}")
    if out.citations:
        print("\nCitations:")
        for c in out.citations[:20]:
            print(f"  [{c.source_id}] {c.title or c.url}")
            if c.url:
                print(f"      {c.url}")
    if out.tool_calls:
        print(f"\nTool calls: {len(out.tool_calls)}")
        for t in out.tool_calls:
            status = "ok" if t.success else f"FAIL ({t.error})"
            print(f"  {t.tool_name}: {status} ({t.latency_ms:.0f}ms)")
    if out.error:
        print(f"\nError: {out.error}")
    print(f"Metadata: {out.metadata}")
    return 0 if out.success else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(_main()))
