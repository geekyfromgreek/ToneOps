"""ToneOps CLI: audit any voice-agent clip or script through PRAMA-5L in CI or locally.

Examples:
    python scripts/toneops_cli.py lint "Your EMI on 3/11 is ₹1,840 <hapyp>"
    python scripts/toneops_cli.py audit --expect "Your EMI is ₹1,840" --heard "Your EMI is 1840"
    python scripts/toneops_cli.py audit --file clip.wav --expect "Due on 3/11" --lang en-IN
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from toneops.multilayer_eval import evaluate_multilayer, lint_input
from toneops.pipeline import deterministic_rewrite_fallback


def _cmd_lint(args: argparse.Namespace) -> int:
    layer1 = lint_input(args.text, language=args.lang)
    suggestion = deterministic_rewrite_fallback(args.text)
    if args.json:
        print(
            json.dumps(
                {
                    "status": layer1.status,
                    "score": layer1.score,
                    "findings": layer1.findings,
                    "attribution": layer1.attribution,
                    "suggestedRewrite": suggestion,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(f"L1 Status: {layer1.status.upper()} | Score: {layer1.score:.0f}/100")
        for f in layer1.findings:
            print(f"  - {f}")
        print(f"Suggested Rewrite: {suggestion}")
    return 1 if layer1.status == "fail" else 0


def _cmd_audit(args: argparse.Namespace) -> int:
    verbatim = args.heard or ""
    codemix = args.codemix or verbatim

    if args.file:
        audio_path = Path(args.file)
        if not audio_path.is_file():
            print(f"File not found: {audio_path}", file=sys.stderr)
            return 2
        if not args.api_url:
            print("Pass --api-url (or --heard) to transcribe an audio file.", file=sys.stderr)
            return 2
        import httpx

        with audio_path.open("rb") as f:
            resp = httpx.post(
                f"{args.api_url.rstrip('/')}/v1/audit-audio",
                files={"file": (audio_path.name, f)},
                data={"expectedText": args.expect, "language": args.lang, "pack": args.pack},
                timeout=60.0,
            )
        if resp.status_code >= 400:
            print(f"Remote audit failed ({resp.status_code}): {resp.text}", file=sys.stderr)
            return 2
        body = resp.json()
        print(json.dumps(body, ensure_ascii=False, indent=2))
        verdict = body.get("prama5l", {}).get("verdict", "review")
        return 1 if verdict == "block" else 0

    report = evaluate_multilayer(
        args.expect,
        verbatim_transcript=verbatim,
        codemix_transcript=codemix,
        language=args.lang,
        pack=args.pack,
    )
    if args.json:
        print(report.model_dump_json(by_alias=True, indent=2))
    else:
        print(
            f"PRAMA-5L Verdict: {report.verdict.upper()} | "
            f"Trust: {report.trust_score:.1f}/100 | "
            f"Attribution: {report.primary_attribution}"
        )
        for layer in report.layers:
            print(f"  L{layer.layer} [{layer.status.upper():6s}] {layer.score:5.1f}  {layer.name}")
    return 1 if report.verdict == "block" or report.trust_score < args.min_trust else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="toneops", description="ToneOps PRAMA-5L Voice Safety CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_lint = sub.add_parser("lint", help="Zero-credit L1 pre-flight script check")
    p_lint.add_argument("text", help="Input script text to check")
    p_lint.add_argument("--lang", default="en-IN", help="Locale code (default: en-IN)")
    p_lint.add_argument("--json", action="store_true", help="Output JSON")
    p_lint.set_defaults(func=_cmd_lint)

    p_audit = sub.add_parser("audit", help="Run full PRAMA-5L audit on transcripts or an audio file")
    p_audit.add_argument("--expect", required=True, help="Expected sentence")
    p_audit.add_argument("--heard", default="", help="Verbatim transcript (offline mode)")
    p_audit.add_argument("--codemix", default="", help="Optional codemix transcript")
    p_audit.add_argument("--file", default="", help="Optional WAV/MP3/WebM audio file")
    p_audit.add_argument("--api-url", default="", help="ToneOps API base URL for audio upload mode")
    p_audit.add_argument("--lang", default="en-IN", help="Locale code")
    p_audit.add_argument("--pack", default="banking", help="Domain pack")
    p_audit.add_argument("--min-trust", type=float, default=0.0, help="Fail if Trust Score < value")
    p_audit.add_argument("--json", action="store_true", help="Output JSON")
    p_audit.set_defaults(func=_cmd_audit)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
