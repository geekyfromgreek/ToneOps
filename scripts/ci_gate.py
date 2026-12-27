"""CI regression gate for ToneOps voice evaluation benchmarks.

Evaluates a benchmark or showcase JSON file with PRAMA-5L (`evaluate_multilayer`),
prints a summary table, writes Markdown to `$GITHUB_STEP_SUMMARY` when set, and
exits non-zero if any non-allowlisted case triggers a `block` verdict or falls
below the minimum Trust Score threshold.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from toneops.multilayer_eval import MultiLayerReport, evaluate_multilayer

DEFAULT_BENCHMARK_PATH = Path("frontend/src/lib/realShowcase.json")


def _extract_items(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict) and isinstance(payload.get("items"), list):
        return [item for item in payload["items"] if isinstance(item, dict)]
    raise ValueError("Input JSON must contain an 'items' list or be a JSON array of cases.")


def _evaluate_item(item: dict[str, Any]) -> tuple[str, MultiLayerReport]:
    case_id = str(item.get("caseId") or item.get("case_id") or item.get("id") or "unknown")
    report = evaluate_multilayer(
        str(item.get("inputText") or item.get("input_text") or ""),
        verbatim_transcript=str(
            item.get("verbatimTranscript") or item.get("verbatim_transcript") or ""
        ),
        codemix_transcript=str(
            item.get("codemixTranscript") or item.get("codemix_transcript") or ""
        ),
        ttfa_ms=item.get("ttfaMs", item.get("ttfa_ms")),
        duration_sec=item.get("durationSec", item.get("duration_sec")),
        language=str(item.get("language") or "hi-IN"),
        pack=str(item.get("pack") or "banking"),
    )
    return case_id, report


def _render_markdown(
    results: list[tuple[str, dict[str, Any], MultiLayerReport, bool]],
    *,
    min_trust: float,
    failed_count: int,
) -> str:
    status_label = "FAILED" if failed_count > 0 else "PASSED"
    lines = [
        f"## ToneOps PRAMA-5L CI Gate ({status_label})",
        "",
        f"- Cases evaluated: **{len(results)}**",
        f"- Minimum Trust Score: **{min_trust:.1f}**",
        f"- Gate violations: **{failed_count}**",
        "",
        "| Case ID | Locale | Verdict | Trust Score | Attribution | Gate |",
        "| --- | --- | --- | ---: | --- | --- |",
    ]
    for case_id, item, report, allowed in results:
        locale = str(item.get("language") or "")
        gate_cell = "ALLOWED" if allowed else ("BLOCKED" if report.verdict == "block" else "PASS")
        if not allowed and report.trust_score < min_trust and gate_cell == "PASS":
            gate_cell = "BELOW_THRESHOLD"
        lines.append(
            f"| `{case_id}` | `{locale}` | `{report.verdict}` | {report.trust_score:.1f} "
            f"| `{report.primary_attribution}` | {gate_cell} |"
        )
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run ToneOps PRAMA-5L CI regression gate over a benchmark JSON file."
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=str(DEFAULT_BENCHMARK_PATH),
        help="Path to benchmark/showcase JSON (default: frontend/src/lib/realShowcase.json).",
    )
    parser.add_argument(
        "--min-trust",
        type=float,
        default=0.0,
        help="Minimum Trust Score (0-100) required for non-allowlisted cases (default: 0.0).",
    )
    parser.add_argument(
        "--allow-ids",
        default="",
        help="Comma-separated case IDs allowed to fail or score below threshold.",
    )
    parser.add_argument(
        "--fail-on-block",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Exit 1 when any non-allowlisted case receives verdict='block' (default: true).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    target_path = Path(args.path)
    if not target_path.is_file():
        print(f"error: benchmark file not found: {target_path}", file=sys.stderr)
        return 1

    try:
        payload = json.loads(target_path.read_text(encoding="utf-8"))
        items = _extract_items(payload)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"error: failed to load benchmark JSON: {exc}", file=sys.stderr)
        return 1

    if not items:
        print("error: benchmark JSON contains no items to evaluate.", file=sys.stderr)
        return 1

    allow_ids = {tok.strip() for tok in str(args.allow_ids).split(",") if tok.strip()}
    results: list[tuple[str, dict[str, Any], MultiLayerReport, bool]] = []
    violations: list[str] = []

    for item in items:
        case_id, report = _evaluate_item(item)
        allowed = case_id in allow_ids
        results.append((case_id, item, report, allowed))
        if allowed:
            continue
        if args.fail_on_block and report.verdict == "block":
            violations.append(f"{case_id}: verdict=block (trust={report.trust_score:.1f})")
        elif report.trust_score < args.min_trust:
            violations.append(
                f"{case_id}: trust={report.trust_score:.1f} < min_trust={args.min_trust:.1f}"
            )

    markdown = _render_markdown(results, min_trust=args.min_trust, failed_count=len(violations))
    print(markdown)

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if summary_path:
        with Path(summary_path).open("a", encoding="utf-8") as fh:
            fh.write(markdown + "\n")

    if violations:
        print("CI gate failed:", file=sys.stderr)
        for v in violations:
            print(f"  - {v}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
