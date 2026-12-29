"""Unit tests for scripts/ci_gate.py PRAMA-5L CI regression gate."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SHOWCASE_PATH = REPO_ROOT / "frontend" / "src" / "lib" / "realShowcase.json"
CI_GATE_PATH = REPO_ROOT / "scripts" / "ci_gate.py"

_spec = importlib.util.spec_from_file_location("ci_gate", CI_GATE_PATH)
assert _spec is not None and _spec.loader is not None
ci_gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ci_gate)


def test_ci_gate_blocks_known_failures_and_writes_summary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    summary_file = tmp_path / "step_summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary_file))

    exit_code = ci_gate.main([str(SHOWCASE_PATH)])
    assert exit_code == 1
    assert summary_file.is_file()
    summary = summary_file.read_text(encoding="utf-8")
    assert "FAILED" in summary
    assert "`ADV-DATE-SLASH-EN`" in summary
    assert "`ADV-TAG-LEAK-HI`" in summary
    assert "BLOCKED" in summary


def test_ci_gate_passes_when_known_bugs_allowlisted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    summary_file = tmp_path / "step_summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary_file))

    exit_code = ci_gate.main(
        [
            str(SHOWCASE_PATH),
            "--allow-ids",
            (
                "ADV-DATE-SLASH-EN,ADV-TAG-LEAK-HI,BETA-DATE-EN,BETA-TAG-EN,"
                "BETA-PARA-BANK-EN,BETA-PARA-EXPR-EN,PARA-BANK-EN-01,PARA-BANK-HI-01,"
                "PARA-BANK-MR-01,PARA-BANK-BN-01,PARA-BANK-GU-01,PARA-BANK-PA-01,"
                "PARA-BANK-OD-01,PARA-RAIL-TA-01,PARA-RAIL-TE-01,PARA-HLTH-ML-01,"
                "PARA-CODE-HI-01,PARA-CODE-KN-01,PARA-CODE-MR-01,PARA-EXPR-EN-01,"
                "PARA-EXPR-TAG-HI,PARA-EXPR-HTML-EN,PARA-HLTH-MICRO-EN"
            ),
            "--min-trust",
            "70",
        ]
    )
    assert exit_code == 0
    summary = summary_file.read_text(encoding="utf-8")
    assert "PASSED" in summary
    assert "ALLOWED" in summary


def test_ci_gate_passes_on_clean_subset_and_enforces_min_trust(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    data = json.loads(SHOWCASE_PATH.read_text(encoding="utf-8"))
    clean_items = [item for item in data["items"] if item["humanLabel"] == "valid_variant"]
    clean_file = tmp_path / "clean.json"
    clean_file.write_text(json.dumps({"items": clean_items}), encoding="utf-8")

    # PARA-HLTH-MICRO-EN has accurate dosages but real 2347ms TTFA latency (>2200ms REST ceiling);
    # PARA-HLTH-EN-01 has accurate spoken entities/date with L1 slash-date hygiene review (trust=88.1).
    assert (
        ci_gate.main(
            [str(clean_file), "--allow-ids", "PARA-HLTH-MICRO-EN", "--min-trust", "85"]
        )
        == 0
    )
    assert ci_gate.main([str(clean_file), "--min-trust", "99.9"]) == 1


def test_ci_gate_no_fail_on_block_updates_summary_gate_column(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    summary_file = tmp_path / "step_summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary_file))

    exit_code = ci_gate.main([str(SHOWCASE_PATH), "--no-fail-on-block", "--min-trust", "70"])
    assert exit_code == 1
    summary = summary_file.read_text(encoding="utf-8")
    assert "`ADV-DATE-SLASH-EN` | `en-IN` | `block` | 78.5 | `template_ambiguity` | PASS |" in summary
    assert (
        "`ADV-TAG-LEAK-HI` | `hi-IN` | `block` | 51.8 | `markup_leak` | BELOW_THRESHOLD |" in summary
    )
    assert "BLOCKED" not in summary

    summary_pass = tmp_path / "step_summary_pass.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary_pass))
    assert ci_gate.main([str(SHOWCASE_PATH), "--no-fail-on-block", "--min-trust", "50"]) == 1
    assert ci_gate.main([str(SHOWCASE_PATH), "--no-fail-on-block", "--min-trust", "25"]) == 0
    assert "PASSED" in summary_pass.read_text(encoding="utf-8")
