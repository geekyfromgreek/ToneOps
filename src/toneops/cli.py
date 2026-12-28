"""ToneOps CLI: production voice safety harness for local dev, ops, and CI gates.

Subcommands:
    lint         Zero-credit L1 pre-flight script check (local or --remote)
    audit        PRAMA-5L audit on transcripts, audio file upload, or HTTPS webhook
    gate         CI regression gate over a benchmark/showcase JSON file
    status       Live API health, credit usage, Redis cache, and Langfuse tracing
    scorecard    Model comparison scorecard and judge precision/recall metrics
    runs         List recent benchmark runs from the ToneOps API
    methodology  Inspect PRAMA-5L layers, weights, and decision rules
    doctor       Check local environment, PRAMA-5L self-test, and live API reachability

Environment variables:
    TONEOPS_API_URL  Default API base URL (fallback: https://toneops.onrender.com)
    NO_COLOR         Disable ANSI colors when set

Exit codes:
    0  pass / ship / healthy
    1  fail / block / threshold violation / unhealthy
    2  usage, I/O, or remote API error
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from toneops.multilayer_eval import (
    MultiLayerReport,
    evaluate_multilayer,
    get_methodology_summary,
    lint_input,
)
from toneops.pipeline import deterministic_rewrite_fallback

DEFAULT_API_URL = "https://toneops.onrender.com"
DEFAULT_BENCHMARK_PATH = Path("frontend/src/lib/realShowcase.json")
DEFAULT_TIMEOUT_SEC = 20.0


def _get_version() -> str:
    try:
        return importlib.metadata.version("toneops")
    except importlib.metadata.PackageNotFoundError:
        return "0.1.0"


def _resolve_api_url(explicit: str | None) -> str:
    raw = (explicit or os.environ.get("TONEOPS_API_URL") or DEFAULT_API_URL).strip()
    return raw.rstrip("/")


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
    if label in {"PASS", "SHIP", "OK", "HEALTHY", "ALLOWED", "COMPLETED", "REDIS", "LANGFUSE"}:
        return p.green(f"[ {label:8s} ]")
    if label in {"REVIEW", "WARN", "MEMORY", "RUNNING", "SKIP"}:
        return p.amber(f"[ {label:8s} ]")
    return p.red(f"[ {label:8s} ]")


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
    title = f"  TONEOPS CLI v{_get_version()}  ::  {mode}"
    sub = f"  {subtitle}"
    width = max(68, len(title) + 2, len(sub) + 2)
    line = "-" * width
    print(p.violet(f"+{line}+"))
    print(p.violet("|") + p.bold(f"{title:<{width}s}") + p.violet("|"))
    print(p.violet("|") + p.dim(f"{sub:<{width}s}") + p.violet("|"))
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
    print(
        f"  Verdict      {_status_badge(verdict, p)}   Trust Score  "
        f"{p.bold(f'{trust_score:5.1f}/100')}  [{_score_bar(trust_score, 18, p)}]"
    )
    print(f"  Attribution  {p.cyan(attribution)}")
    if extra_lines:
        for label, val in extra_lines:
            print(f"  {label:<12s} {val}")
    print()
    print(p.dim("  LAYER  STATUS          SCORE   NAME"))
    print(p.dim("  " + "-" * 64))
    for layer in layers:
        l_num = layer.get("layer", "?")
        status = str(layer.get("status", "review"))
        score = float(layer.get("score", 0.0))
        name = str(layer.get("name", ""))
        print(f"  L{l_num}     {_status_badge(status, p)}  {score:5.1f}   {name}")
    print()


def _http_request(
    method: str,
    url: str,
    *,
    timeout: float = DEFAULT_TIMEOUT_SEC,
    **kwargs: Any,
) -> tuple[dict[str, Any] | list[Any] | None, str | None]:
    """Perform an HTTP request via httpx and return (json_body, error_message)."""
    import httpx

    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.request(method, url, **kwargs)
    except httpx.HTTPError as exc:
        return None, f"{type(exc).__name__}: {exc}"
    if resp.status_code >= 400:
        detail = resp.text.strip()[:300]
        return None, f"HTTP {resp.status_code} from {url}: {detail}"
    try:
        return resp.json(), None
    except json.JSONDecodeError as exc:
        return None, f"Invalid JSON from {url}: {exc}"


def _cmd_lint(args: argparse.Namespace) -> int:
    if args.remote:
        api_url = _resolve_api_url(args.api_url)
        body, err = _http_request(
            "POST",
            f"{api_url}/v1/eval/lint",
            timeout=args.timeout,
            json={"inputText": args.text, "language": args.lang},
        )
        if err or not isinstance(body, dict):
            print(f"Remote lint failed: {err}", file=sys.stderr)
            return 2
        status = str(body.get("status", "review"))
        score = float(body.get("score", 0.0))
        findings = [str(f) for f in body.get("findings", [])]
        attribution = str(body.get("attribution", "clean"))
        suggestion = str(body.get("cleanedSuggestion") or body.get("suggestedRewrite") or args.text)
        source_label = f"remote={api_url}"
    else:
        layer1 = lint_input(args.text, language=args.lang)
        status = layer1.status
        score = layer1.score
        findings = list(layer1.findings)
        attribution = layer1.attribution
        suggestion = deterministic_rewrite_fallback(args.text)
        source_label = "offline"

    if args.json:
        print(
            json.dumps(
                {
                    "status": status,
                    "score": score,
                    "findings": findings,
                    "attribution": attribution,
                    "suggestedRewrite": suggestion,
                    "mode": source_label,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        p = _Palette(_use_color(args.no_color))
        _print_banner(
            "L1 SCRIPT LINT",
            f"Pre-synthesis check  |  locale={args.lang}  |  {source_label}",
            p,
        )
        print()
        print(f"  Input        {args.text}")
        print(
            f"  L1 Status    {_status_badge(status, p)}   Score  "
            f"{p.bold(f'{score:5.1f}/100')}  [{_score_bar(score, 18, p)}]"
        )
        print(f"  Attribution  {p.cyan(attribution)}")
        print()
        if findings:
            print(p.bold("  Findings"))
            for finding in findings:
                print(f"    {p.amber('*')} {finding}")
        else:
            print(f"  {p.green('*')} No pre-synthesis issues detected.")
        print()
        print(p.bold("  Suggested Rewrite"))
        print(f"    {p.green(suggestion)}")
        print()
    return 1 if status == "fail" else 0


def _cmd_audit(args: argparse.Namespace) -> int:
    verbatim = args.heard or ""
    codemix = args.codemix or verbatim

    if args.file and args.webhook:
        print("Pass either --file or --webhook, not both.", file=sys.stderr)
        return 2

    if args.webhook:
        api_url = _resolve_api_url(args.api_url)
        token = args.auth_token or (os.environ.get(args.auth_env, "") if args.auth_env else "")
        payload: dict[str, Any] = {
            "url": args.webhook,
            "expectedText": args.expect,
            "language": args.lang,
            "pack": args.pack,
            "textField": args.text_field,
        }
        if token:
            payload["authToken"] = token
            payload["authHeader"] = args.auth_header
        body, err = _http_request(
            "POST",
            f"{api_url}/v1/audit-webhook",
            timeout=max(args.timeout, 60.0),
            json=payload,
        )
        if err or not isinstance(body, dict):
            print(f"Webhook audit failed: {err}", file=sys.stderr)
            return 2
        return _emit_remote_prama(body, args, mode="WEBHOOK AUDIT", subtitle=f"SSRF-guarded  |  {api_url}")

    if args.file:
        audio_path = Path(args.file)
        if not audio_path.is_file():
            print(f"File not found: {audio_path}", file=sys.stderr)
            return 2
        if not args.api_url and not os.environ.get("TONEOPS_API_URL"):
            print("Pass --api-url (or set TONEOPS_API_URL) to upload an audio file.", file=sys.stderr)
            return 2
        api_url = _resolve_api_url(args.api_url)
        with audio_path.open("rb") as f:
            body, err = _http_request(
                "POST",
                f"{api_url}/v1/audit-audio",
                timeout=max(args.timeout, 60.0),
                files={"file": (audio_path.name, f)},
                data={"expectedText": args.expect, "language": args.lang, "pack": args.pack},
            )
        if err or not isinstance(body, dict):
            print(f"Remote audio audit failed: {err}", file=sys.stderr)
            return 2
        return _emit_remote_prama(
            body,
            args,
            mode="REMOTE AUDIO AUDIT",
            subtitle=f"Dual Saaras STT + PRAMA-5L  |  file={audio_path.name}",
        )

    if args.remote:
        api_url = _resolve_api_url(args.api_url)
        body, err = _http_request(
            "POST",
            f"{api_url}/v1/eval/multilayer",
            timeout=args.timeout,
            json={
                "inputText": args.expect,
                "verbatimTranscript": verbatim,
                "codemixTranscript": codemix,
                "language": args.lang,
                "pack": args.pack,
            },
        )
        if err or not isinstance(body, dict):
            print(f"Remote multilayer eval failed: {err}", file=sys.stderr)
            return 2
        verdict = str(body.get("verdict", "review"))
        trust_score = float(body.get("trustScore", 0.0))
        if args.json:
            print(json.dumps(body, ensure_ascii=False, indent=2))
        else:
            p = _Palette(_use_color(args.no_color))
            _print_banner(
                "PRAMA-5L REMOTE AUDIT",
                f"locale={args.lang}  |  pack={args.pack}  |  min_trust={args.min_trust:.0f}",
                p,
            )
            _print_prama_summary(
                verdict=verdict,
                trust_score=trust_score,
                attribution=str(body.get("primaryAttribution", "unknown")),
                layers=list(body.get("layers", [])),
                p=p,
                extra_lines=[
                    ("API", api_url),
                    ("Expected", args.expect),
                    ("Verbatim", verbatim or "(empty)"),
                    ("Codemix", codemix or "(empty)"),
                ],
            )
        return 1 if verdict == "block" or trust_score < args.min_trust else 0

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
        _print_banner(
            "PRAMA-5L AUDIT",
            f"locale={args.lang}  |  pack={args.pack}  |  min_trust={args.min_trust:.0f}",
            p,
        )
        layers = [
            {"layer": lyr.layer, "status": lyr.status, "score": lyr.score, "name": lyr.name}
            for lyr in report.layers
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


def _emit_remote_prama(
    body: dict[str, Any], args: argparse.Namespace, *, mode: str, subtitle: str
) -> int:
    prama = body.get("prama5l", {})
    if not isinstance(prama, dict):
        prama = {}
    verdict = str(prama.get("verdict", "review"))
    trust_score = float(prama.get("trustScore", 0.0))
    if args.json:
        print(json.dumps(body, ensure_ascii=False, indent=2))
    else:
        p = _Palette(_use_color(args.no_color))
        _print_banner(mode, subtitle, p)
        _print_prama_summary(
            verdict=verdict,
            trust_score=trust_score,
            attribution=str(prama.get("primaryAttribution", "unknown")),
            layers=list(prama.get("layers", [])),
            p=p,
            extra_lines=[
                ("Run ID", str(body.get("id", ""))),
                ("Expected", args.expect),
                ("Verbatim", str(body.get("verbatimTranscript", ""))),
                ("Codemix", str(body.get("codemixTranscript", ""))),
            ],
        )
    return 1 if verdict == "block" or trust_score < args.min_trust else 0


def _extract_gate_items(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict) and isinstance(payload.get("items"), list):
        return [item for item in payload["items"] if isinstance(item, dict)]
    raise ValueError("Input JSON must contain an 'items' list or be a JSON array of cases.")


def _evaluate_gate_item(item: dict[str, Any]) -> tuple[str, MultiLayerReport]:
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


def _render_gate_markdown(
    results: list[tuple[str, dict[str, Any], MultiLayerReport, str]],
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
    for case_id, item, report, gate_cell in results:
        locale = str(item.get("language") or "")
        lines.append(
            f"| `{case_id}` | `{locale}` | `{report.verdict}` | {report.trust_score:.1f} "
            f"| `{report.primary_attribution}` | {gate_cell} |"
        )
    lines.append("")
    return "\n".join(lines)


def _cmd_gate(args: argparse.Namespace) -> int:
    target_path = Path(args.path)
    if not target_path.is_file():
        print(f"Benchmark file not found: {target_path}", file=sys.stderr)
        return 2
    try:
        payload = json.loads(target_path.read_text(encoding="utf-8"))
        items = _extract_gate_items(payload)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"Failed to load benchmark JSON: {exc}", file=sys.stderr)
        return 2
    if not items:
        print("Benchmark JSON contains no items to evaluate.", file=sys.stderr)
        return 2

    allow_ids = {tok.strip() for tok in str(args.allow_ids).split(",") if tok.strip()}
    results: list[tuple[str, dict[str, Any], MultiLayerReport, str]] = []
    violations: list[str] = []

    for item in items:
        case_id, report = _evaluate_gate_item(item)
        allowed = case_id in allow_ids
        if allowed:
            gate_cell = "ALLOWED"
        elif args.fail_on_block and report.verdict == "block":
            gate_cell = "BLOCKED"
            violations.append(f"{case_id}: verdict=block (trust={report.trust_score:.1f})")
        elif report.trust_score < args.min_trust:
            gate_cell = "BELOW_THRESHOLD"
            violations.append(
                f"{case_id}: trust={report.trust_score:.1f} < min_trust={args.min_trust:.1f}"
            )
        else:
            gate_cell = "PASS"
        results.append((case_id, item, report, gate_cell))

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if summary_path:
        markdown = _render_gate_markdown(
            results, min_trust=args.min_trust, failed_count=len(violations)
        )
        with Path(summary_path).open("a", encoding="utf-8") as fh:
            fh.write(markdown + "\n")

    if args.json:
        print(
            json.dumps(
                {
                    "passed": not violations,
                    "casesEvaluated": len(results),
                    "minTrust": args.min_trust,
                    "violations": violations,
                    "results": [
                        {
                            "caseId": cid,
                            "language": str(item.get("language") or ""),
                            "verdict": rep.verdict,
                            "trustScore": rep.trust_score,
                            "attribution": rep.primary_attribution,
                            "gate": gate_cell,
                        }
                        for cid, item, rep, gate_cell in results
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        p = _Palette(_use_color(args.no_color))
        _print_banner(
            "CI REGRESSION GATE",
            f"file={target_path.name}  |  cases={len(results)}  |  min_trust={args.min_trust:.1f}",
            p,
        )
        print()
        print(p.dim("  CASE ID                LOCALE  TRUST  GATE           ATTRIBUTION"))
        print(p.dim("  " + "-" * 68))
        for cid, item, rep, gate_cell in results:
            locale = str(item.get("language") or "")
            print(
                f"  {cid:<22s} {locale:<7s} {rep.trust_score:5.1f}  "
                f"{_status_badge(gate_cell, p)}  {p.cyan(rep.primary_attribution)}"
            )
        print()
        if violations:
            print(p.red(f"  FAILED: {len(violations)} violation(s)"))
            for v in violations:
                print(f"    {p.red('*')} {v}")
        else:
            print(p.green(f"  PASSED: all {len(results)} case(s) cleared the gate."))
        print()
    return 1 if violations else 0


def _cmd_status(args: argparse.Namespace) -> int:
    api_url = _resolve_api_url(args.api_url)
    health, health_err = _http_request("GET", f"{api_url}/health", timeout=args.timeout)
    cache, cache_err = _http_request("GET", f"{api_url}/v1/cache/stats", timeout=args.timeout)
    tracing, tracing_err = _http_request(
        "GET", f"{api_url}/v1/tracing/stats", timeout=args.timeout
    )

    ok = health_err is None and isinstance(health, dict) and health.get("status") == "ok"
    payload = {
        "apiUrl": api_url,
        "healthy": ok,
        "health": health if isinstance(health, dict) else {"error": health_err},
        "cache": cache if isinstance(cache, dict) else {"error": cache_err},
        "tracing": tracing if isinstance(tracing, dict) else {"error": tracing_err},
    }

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        p = _Palette(_use_color(args.no_color))
        _print_banner("LIVE SERVICE STATUS", api_url, p)
        print()
        if isinstance(health, dict):
            cap = float(health.get("sessionCreditCap", 0.0))
            used = float(health.get("sessionCreditsUsed", 0.0))
            pct = (used / cap * 100.0) if cap > 0 else 0.0
            print(f"  API Health   {_status_badge(str(health.get('status', 'down')), p)}  env={health.get('env', '?')}")
            print(f"  Sarvam Key   {'configured' if health.get('sarvamKeyConfigured') else 'missing'}")
            print(f"  Beta Voice   {'configured' if health.get('betaVoiceConfigured') else 'disabled'}")
            print(f"  Day / Cap    Day {health.get('hackathonDay', '?')}  |  {used:.2f} / {cap:.2f} cr ({pct:.1f}%)")
        else:
            print(f"  API Health   {_status_badge('error', p)}  {health_err}")

        print()
        if isinstance(cache, dict):
            backend = str(cache.get("backend", "unknown"))
            hits = cache.get("hits", 0)
            misses = cache.get("misses", 0)
            print(f"  Cache        {_status_badge(backend, p)}  hits={hits}  misses={misses}  entries={cache.get('entries', 0)}")
        else:
            print(f"  Cache        {_status_badge('error', p)}  {cache_err}")

        if isinstance(tracing, dict):
            t_backend = str(tracing.get("backend", "unknown"))
            events = tracing.get("eventsRecorded", tracing.get("events_recorded", 0))
            print(f"  Tracing      {_status_badge(t_backend, p)}  events={events}")
        else:
            print(f"  Tracing      {_status_badge('error', p)}  {tracing_err}")
        print()

    if health_err is not None:
        return 2
    return 0 if ok else 1


def _cmd_scorecard(args: argparse.Namespace) -> int:
    api_url = _resolve_api_url(args.api_url)
    body, err = _http_request("GET", f"{api_url}/v1/scorecard", timeout=args.timeout)
    if err or not isinstance(body, dict):
        print(f"Scorecard request failed: {err}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(body, ensure_ascii=False, indent=2))
        return 0

    p = _Palette(_use_color(args.no_color))
    _print_banner("EVALUATION SCORECARD", api_url, p)
    print()
    used = float(body.get("creditsUsed", 0.0))
    budget = float(body.get("creditBudget", 0.0))
    print(f"  Credits      {used:.2f} / {budget:.2f} cr")
    print(f"  Labelled     {body.get('humanLabelledClips', 0)} clip(s)")
    print(
        f"  Judge P / R  {float(body.get('judgePrecision', 0.0)):.3f} / "
        f"{float(body.get('judgeRecall', 0.0)):.3f}"
    )
    print(
        f"  Fix Recovery {float(body.get('fixRecoveryRate', 0.0)) * 100:.1f}%  "
        f"(worse after fix: {body.get('worseAfterFixCount', 0)})"
    )
    rows = body.get("modelRows", [])
    print()
    if isinstance(rows, list) and rows:
        print(p.dim("  MODEL               CASES   PASS%    WER     P50/P95 TTFA   CR/CASE"))
        print(p.dim("  " + "-" * 68))
        for row in rows:
            if not isinstance(row, dict):
                continue
            model = str(row.get("model", "?"))
            cases = int(row.get("casesRun", 0))
            pass_pct = float(row.get("entityPassRate", 0.0)) * 100.0
            wer = float(row.get("meanWer", 0.0))
            p50 = int(row.get("p50TtfaMs", 0))
            p95 = int(row.get("p95TtfaMs", 0))
            cr = float(row.get("creditsPerCase", 0.0))
            print(
                f"  {model:<19s} {cases:5d}  {pass_pct:5.1f}%  {wer:5.3f}  "
                f"{p50:4d}/{p95:<4d} ms   {cr:6.3f}"
            )
    else:
        print(p.dim("  No live benchmark runs recorded yet on this API instance."))
    print()
    return 0


def _cmd_runs(args: argparse.Namespace) -> int:
    api_url = _resolve_api_url(args.api_url)
    body, err = _http_request("GET", f"{api_url}/v1/runs", timeout=args.timeout)
    if err or not isinstance(body, list):
        print(f"Runs request failed: {err}", file=sys.stderr)
        return 2

    limited = body[: max(0, args.limit)]
    if args.json:
        print(json.dumps(limited, ensure_ascii=False, indent=2))
        return 0

    p = _Palette(_use_color(args.no_color))
    _print_banner("RECENT BENCHMARK RUNS", f"{api_url}  |  showing {len(limited)} of {len(body)}", p)
    print()
    if not limited:
        print(p.dim("  No benchmark runs found on this API instance."))
        print()
        return 0

    print(p.dim("  RUN ID         STATUS       PASS/FAIL/REV   CREDITS   TITLE"))
    print(p.dim("  " + "-" * 68))
    for run in limited:
        if not isinstance(run, dict):
            continue
        run_id = str(run.get("id", "?"))[:13]
        status = str(run.get("status", "?"))
        passed = int(run.get("passCount", 0))
        failed = int(run.get("failedCount", 0))
        review = int(run.get("reviewCount", 0))
        credits = float(run.get("creditsUsed", 0.0))
        title = str(run.get("title", ""))[:26]
        print(
            f"  {run_id:<14s} {_status_badge(status, p)}  "
            f"{passed:2d}/{failed:2d}/{review:<2d}        {credits:6.2f}    {title}"
        )
    print()
    return 0


def _cmd_methodology(args: argparse.Namespace) -> int:
    if args.offline:
        body: dict[str, Any] = get_methodology_summary()
        source = "offline"
    else:
        api_url = _resolve_api_url(args.api_url)
        fetched, err = _http_request("GET", f"{api_url}/v1/eval/methodology", timeout=args.timeout)
        if err or not isinstance(fetched, dict):
            print(f"Methodology request failed: {err}", file=sys.stderr)
            return 2
        body = fetched
        source = api_url

    if args.json:
        print(json.dumps(body, ensure_ascii=False, indent=2))
        return 0

    p = _Palette(_use_color(args.no_color))
    _print_banner(
        "PRAMA-5L METHODOLOGY",
        f"{body.get('shortName', 'PRAMA-5L')}  |  source={source}",
        p,
    )
    print()
    print(f"  Method       {p.bold(str(body.get('method', 'PRAMA-5L')))}")
    print()
    layers = body.get("layers", [])
    if isinstance(layers, list):
        print(p.dim("  LAYER  WEIGHT   NAME"))
        print(p.dim("  " + "-" * 64))
        for lyr in layers:
            if not isinstance(lyr, dict):
                continue
            num = lyr.get("layer", "?")
            weight = float(lyr.get("weight", 0.0))
            name = str(lyr.get("name", ""))
            print(f"  L{num}     {weight * 100:5.0f}%   {name}")
    print()
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    env_keys = (
        "TONEOPS_API_URL",
        "SARVAM_API_KEY",
        "REDIS_URL",
        "LANGFUSE_PUBLIC_KEY",
        "LANGFUSE_SECRET_KEY",
    )
    env_status = {k: bool(os.environ.get(k, "").strip()) for k in env_keys}

    # Local PRAMA-5L self-test (zero-credit)
    self_test = evaluate_multilayer(
        "Your EMI is ₹1,840",
        verbatim_transcript="Your EMI is 1840",
        codemix_transcript="Your EMI is ₹1,840",
        language="en-IN",
        pack="banking",
    )
    self_test_ok = self_test.verdict == "ship" and self_test.trust_score >= 85.0

    api_url = _resolve_api_url(args.api_url)
    remote_ok: bool | None = None
    remote_detail = "skipped (--offline)"
    cache_backend = "skipped"
    tracing_backend = "skipped"
    if not args.offline:
        health, h_err = _http_request("GET", f"{api_url}/health", timeout=args.timeout)
        if h_err or not isinstance(health, dict):
            remote_ok = False
            remote_detail = h_err or "unreachable"
        else:
            remote_ok = health.get("status") == "ok"
            remote_detail = f"status={health.get('status')} env={health.get('env')}"
        cache, c_err = _http_request("GET", f"{api_url}/v1/cache/stats", timeout=args.timeout)
        cache_backend = str(cache.get("backend", "unknown")) if isinstance(cache, dict) and not c_err else "error"
        tracing, t_err = _http_request("GET", f"{api_url}/v1/tracing/stats", timeout=args.timeout)
        tracing_backend = str(tracing.get("backend", "unknown")) if isinstance(tracing, dict) and not t_err else "error"

    all_ok = self_test_ok and (remote_ok is not False)
    if args.json:
        print(
            json.dumps(
                {
                    "version": _get_version(),
                    "python": sys.version.split()[0],
                    "selfTestPassed": self_test_ok,
                    "selfTestVerdict": self_test.verdict,
                    "selfTestTrust": self_test.trust_score,
                    "envConfigured": env_status,
                    "apiUrl": api_url,
                    "remoteHealthy": remote_ok,
                    "remoteDetail": remote_detail,
                    "cacheBackend": cache_backend,
                    "tracingBackend": tracing_backend,
                    "ok": all_ok,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        p = _Palette(_use_color(args.no_color))
        _print_banner("ENVIRONMENT DOCTOR", f"python={sys.version.split()[0]}  |  {api_url}", p)
        print()
        print(
            f"  PRAMA-5L     {_status_badge('pass' if self_test_ok else 'fail', p)}  "
            f"trust={self_test.trust_score:.1f}/100 ({self_test.verdict})"
        )
        remote_badge = "skip" if remote_ok is None else ("ok" if remote_ok else "fail")
        print(f"  Remote API   {_status_badge(remote_badge, p)}  {remote_detail}")
        if not args.offline:
            print(f"  Cache        {_status_badge(cache_backend, p)}")
            print(f"  Tracing      {_status_badge(tracing_backend, p)}")
        print()
        print(p.bold("  Local Environment (presence only, values never printed)"))
        for key, present in env_status.items():
            state = p.green("configured") if present else p.dim("unset")
            print(f"    {key:<22s} {state}")
        print()

    return 0 if all_ok else 1


def _add_common_output_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--json", action="store_true", help="Output pure JSON")
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI colors")


def _add_remote_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--api-url",
        default="",
        help=f"ToneOps API base URL (env: TONEOPS_API_URL, default: {DEFAULT_API_URL})",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SEC,
        help=f"HTTP timeout in seconds (default: {DEFAULT_TIMEOUT_SEC:.0f})",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="toneops",
        description="ToneOps PRAMA-5L Voice Safety CLI (exit 0=pass/ship, 1=fail/block, 2=error)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"toneops {_get_version()}",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # lint
    p_lint = sub.add_parser("lint", help="Zero-credit L1 pre-flight script check")
    p_lint.add_argument("text", help="Input script text to check")
    p_lint.add_argument("--lang", default="en-IN", help="Locale code (default: en-IN)")
    p_lint.add_argument("--remote", action="store_true", help="Call POST /v1/eval/lint on API")
    _add_remote_flags(p_lint)
    _add_common_output_flags(p_lint)
    p_lint.set_defaults(func=_cmd_lint)

    # audit
    p_audit = sub.add_parser(
        "audit",
        help="Run PRAMA-5L audit on transcripts, audio file upload, or HTTPS webhook",
    )
    p_audit.add_argument("--expect", required=True, help="Expected sentence")
    p_audit.add_argument("--heard", default="", help="Verbatim transcript (offline/remote mode)")
    p_audit.add_argument("--codemix", default="", help="Optional codemix transcript")
    p_audit.add_argument("--file", default="", help="Optional WAV/MP3/WebM/OGG/FLAC audio file")
    p_audit.add_argument("--webhook", default="", help="External HTTPS voice agent webhook URL")
    p_audit.add_argument("--text-field", default="text", help="JSON field name for webhook POST")
    p_audit.add_argument("--auth-header", default="Authorization", help="Auth header name for webhook")
    p_audit.add_argument("--auth-token", default="", help="Auth token for webhook (prefer --auth-env)")
    p_audit.add_argument("--auth-env", default="", help="Env var holding webhook auth token")
    p_audit.add_argument("--remote", action="store_true", help="Evaluate via POST /v1/eval/multilayer")
    p_audit.add_argument("--lang", default="en-IN", help="Locale code (default: en-IN)")
    p_audit.add_argument("--pack", default="banking", help="Domain pack (default: banking)")
    p_audit.add_argument("--min-trust", type=float, default=0.0, help="Fail if Trust Score < value")
    _add_remote_flags(p_audit)
    _add_common_output_flags(p_audit)
    p_audit.set_defaults(func=_cmd_audit)

    # gate
    p_gate = sub.add_parser("gate", help="Run PRAMA-5L CI regression gate over a benchmark JSON")
    p_gate.add_argument(
        "path",
        nargs="?",
        default=str(DEFAULT_BENCHMARK_PATH),
        help=f"Path to benchmark JSON (default: {DEFAULT_BENCHMARK_PATH})",
    )
    p_gate.add_argument("--min-trust", type=float, default=0.0, help="Minimum Trust Score (0-100)")
    p_gate.add_argument("--allow-ids", default="", help="Comma-separated allowlisted case IDs")
    p_gate.add_argument(
        "--fail-on-block",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Exit 1 on non-allowlisted block verdicts (default: true)",
    )
    _add_common_output_flags(p_gate)
    p_gate.set_defaults(func=_cmd_gate)

    # status
    p_status = sub.add_parser(
        "status",
        help="Show live API health, credit cap, Redis cache, and Langfuse tracing stats",
    )
    _add_remote_flags(p_status)
    _add_common_output_flags(p_status)
    p_status.set_defaults(func=_cmd_status)

    # scorecard
    p_score = sub.add_parser("scorecard", help="Display model comparison scorecard from live API")
    _add_remote_flags(p_score)
    _add_common_output_flags(p_score)
    p_score.set_defaults(func=_cmd_scorecard)

    # runs
    p_runs = sub.add_parser("runs", help="List recent benchmark runs from live API")
    p_runs.add_argument("--limit", type=int, default=10, help="Maximum runs to display (default: 10)")
    _add_remote_flags(p_runs)
    _add_common_output_flags(p_runs)
    p_runs.set_defaults(func=_cmd_runs)

    # methodology
    p_meth = sub.add_parser("methodology", help="Display PRAMA-5L layer definitions and weights")
    p_meth.add_argument("--offline", action="store_true", help="Read methodology locally without HTTP")
    _add_remote_flags(p_meth)
    _add_common_output_flags(p_meth)
    p_meth.set_defaults(func=_cmd_methodology)

    # doctor
    p_doc = sub.add_parser("doctor", help="Diagnose local environment, PRAMA-5L, and live API")
    p_doc.add_argument("--offline", action="store_true", help="Skip live API probe")
    _add_remote_flags(p_doc)
    _add_common_output_flags(p_doc)
    p_doc.set_defaults(func=_cmd_doctor)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
