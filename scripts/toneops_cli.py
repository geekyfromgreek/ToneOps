"""ToneOps CLI: audit any voice-agent clip or script through PRAMA-5L in CI or locally.

Examples:
    python scripts/toneops_cli.py lint "Your EMI on 3/11 is ₹1,840 <hapyp>"
    python scripts/toneops_cli.py audit --expect "Your EMI is ₹1,840" --heard "Your EMI is 1840"
    python scripts/toneops_cli.py audit --file clip.wav --expect "Due on 3/11" --api-url https://toneops.onrender.com
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from toneops.multilayer_eval import evaluate_multilayer, lint_input
from toneops.pipeline import deterministic_rewrite_fallback


class _Palette:
    """Minimal ANSI color helper that cleanly degrades when piped or disabled."""

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def _wrap(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.enabled else text

    def bold(self, text: str) -> str:
        return self._wrap("1", text)

    def dim(self, text: str) -> str:
        return self._wrap("2", text)

    def green(self, text: str) -> str:
        return self._wrap("38;5;79", text)

    def amber(self, text: str) -> str:
        return self._wrap("38;5;215", text)

    def red(self, text: str) -> str:
        return self._wrap("38;5;210", text)

    def violet(self, text: str) -> str:
        return self._wrap("38;5;141", text)

    def cyan(self, text: str) -> str:
        return self._wrap("38;5;117", text)


def _use_color(no_color_flag: bool) -> bool:
    if no_color_flag or os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def _status_badge(status: str, p: _Palette) -> str:
    label = status.upper()
    if label in {"PASS", "SHIP"}:
        return p.green(f"[ {label:6s} ]")
    if label in {"REVIEW", "WARN"}:
        return p.amber(f"[ {label:6s} ]")
    return p.red(f"[ {label:6s} ]")


def _score_bar(score: float, width: int, p: _Palette) -> str:
    clamped = max(0.0, min(100.0, score))
    filled = round((clamped / 100.0) * width)
    bar = ("#" * filled) + ("-" * (width - filled))
    if clamped >= 85:
        return p.green(bar)
    if clamped >= 65:
        return p.amber(bar)
    return p.red(bar)


def _print_banner(mode: str, subtitle: str, p: _Palette) -> None:
    line = "-" * 66
    print(p.violet(f"+{line}+"))
    title = f"  TONEOPS CLI  ::  {mode}"
    print(p.violet("|") + p.bold(f"{title:<66s}") + p.violet("|"))
    sub = f"  {subtitle}"
    print(p.violet("|") + p.dim(f"{sub:<66s}") + p.violet("|"))
    print(p.violet(f"+{line}+"))


def _print_prama_summary(
    *,
    verdict: str,
    trust_score: float,
    attribution: str,
    layers: list[dict[str, Any]],
    p: _Palette,
    extra_lines: list[tuple[str, str]] | None = None,
) -> None:
    print()
    print(f"  Verdict      {_status_badge(verdict, p)}   Trust Score  {p.bold(f'{trust_score:5.1f}/100')}  [{_score_bar(trust_score, 18, p)}]")
    print(f"  Attribution  {p.cyan(attribution)}")
    if extra_lines:
        for label, val in extra_lines:
            print(f"  {label:<12s} {val}")
    print()
    print(p.dim("  LAYER  STATUS        SCORE   NAME"))
    print(p.dim("  " + "-" * 62))
    for layer in layers:
        l_num = layer.get("layer", "?")
        status = str(layer.get("status", "review"))
        score = float(layer.get("score", 0.0))
        name = str(layer.get("name", ""))
        print(f"  L{l_num}     {_status_badge(status, p)}  {score:5.1f}   {name}")
    print()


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
        p = _Palette(_use_color(args.no_color))
        _print_banner("L1 SCRIPT LINT", f"Zero-credit pre-synthesis check  |  locale={args.lang}", p)
        print()
        print(f"  Input        {args.text}")
        print(f"  L1 Status    {_status_badge(layer1.status, p)}   Score  {p.bold(f'{layer1.score:5.1f}/100')}  [{_score_bar(layer1.score, 18, p)}]")
        print(f"  Attribution  {p.cyan(layer1.attribution)}")
        print()
        if layer1.findings:
            print(p.bold("  Findings"))
            for finding in layer1.findings:
                print(f"    {p.amber('*')} {finding}")
        else:
            print(f"  {p.green('*')} No pre-synthesis issues detected.")
        print()
        print(p.bold("  Suggested Rewrite"))
        print(f"    {p.green(suggestion)}")
        print()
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
        prama = body.get("prama5l", {})
        verdict = str(prama.get("verdict", "review"))
        if args.json:
            print(json.dumps(body, ensure_ascii=False, indent=2))
        else:
            p = _Palette(_use_color(args.no_color))
            _print_banner("REMOTE AUDIO AUDIT", f"Dual Saaras STT + PRAMA-5L  |  file={audio_path.name}", p)
            _print_prama_summary(
                verdict=verdict,
                trust_score=float(prama.get("trustScore", 0.0)),
                attribution=str(prama.get("primaryAttribution", "unknown")),
                layers=list(prama.get("layers", [])),
                p=p,
                extra_lines=[
                    ("Expected", args.expect),
                    ("Verbatim", str(body.get("verbatimTranscript", ""))),
                    ("Codemix", str(body.get("codemixTranscript", ""))),
                ],
            )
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
        p = _Palette(_use_color(args.no_color))
        _print_banner("PRAMA-5L AUDIT", f"locale={args.lang}  |  pack={args.pack}  |  min_trust={args.min_trust:.0f}", p)
        layers = [
            {"layer": l.layer, "status": l.status, "score": l.score, "name": l.name}
            for l in report.layers
        ]
        _print_prama_summary(
            verdict=report.verdict,
            trust_score=report.trust_score,
            attribution=report.primary_attribution,
            layers=layers,
            p=p,
            extra_lines=[
                ("Expected", args.expect),
                ("Verbatim", verbatim or "(empty)"),
                ("Codemix", codemix or "(empty)"),
            ],
        )
    return 1 if report.verdict == "block" or report.trust_score < args.min_trust else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="toneops",
        description="ToneOps PRAMA-5L Voice Safety CLI (exit 0=ship/pass, 1=block/fail, 2=error)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_lint = sub.add_parser("lint", help="Zero-credit L1 pre-flight script check")
    p_lint.add_argument("text", help="Input script text to check")
    p_lint.add_argument("--lang", default="en-IN", help="Locale code (default: en-IN)")
    p_lint.add_argument("--json", action="store_true", help="Output pure JSON")
    p_lint.add_argument("--no-color", action="store_true", help="Disable ANSI colors")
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
    p_audit.add_argument("--json", action="store_true", help="Output pure JSON")
    p_audit.add_argument("--no-color", action="store_true", help="Disable ANSI colors")
    p_audit.set_defaults(func=_cmd_audit)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
