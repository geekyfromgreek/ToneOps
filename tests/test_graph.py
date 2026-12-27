"""Offline unit tests for the LangChain + LangGraph evaluation workflow."""

from __future__ import annotations

import json
from pathlib import Path

from toneops.checkers import CriticalEntity
from toneops.graph import (
    build_eval_graph,
    parse_judge_verdict,
    parse_rewrite_proposal,
    run_eval_graph,
)
from toneops.packs import EvalCaseSpec
from toneops.pipeline import (
    SynthesisResult,
    TranscriptionResult,
    deterministic_rewrite_fallback,
)
from toneops.schemas import WordTimestamp


class FakeVoiceClient:
    """Offline fake implementing SarvamVoiceClient plus optional judge_semantic."""

    def __init__(
        self,
        *,
        transcripts: list[tuple[str, str]],
        judge_response: object | None = None,
        repair_response: object = "",
    ) -> None:
        self._transcripts = list(transcripts)
        self._judge_response = judge_response
        self._repair_response = repair_response
        self.synth_calls: list[str] = []
        self.stt_calls: int = 0
        self.judge_calls: int = 0
        self.repair_calls: int = 0

    def synthesize(
        self,
        *,
        text: str,
        language_code: str,
        model: str,
        speaker: str,
        dict_id: str | None = None,
    ) -> SynthesisResult:
        self.synth_calls.append(text)
        return SynthesisResult(audio_bytes=b"RIFFfakewavbytes", latency_ms=120, duration_sec=1.5)

    def transcribe_dual(
        self,
        *,
        audio_path: Path,
        language_code: str,
    ) -> TranscriptionResult:
        idx = min(self.stt_calls, len(self._transcripts) - 1)
        verbatim, codemix = self._transcripts[idx]
        self.stt_calls += 1
        return TranscriptionResult(
            verbatim=verbatim,
            codemix=codemix,
            word_timestamps=[WordTimestamp(text="emi", start_sec=0.1, end_sec=0.4)],
        )

    def judge_semantic(
        self,
        *,
        expected_text: str,
        verbatim_transcript: str,
        codemix_transcript: str,
        failed_reasons: list[str],
    ) -> object:
        self.judge_calls += 1
        return self._judge_response

    def propose_repair(
        self,
        *,
        expected_text: str,
        heard_text: str,
        failed_reason: str,
    ) -> str:
        self.repair_calls += 1
        return str(self._repair_response)


def _banking_spec() -> EvalCaseSpec:
    return EvalCaseSpec(
        case_id="BANK-EN-GRAPH",
        pack="banking",
        language="en-IN",
        text="Your EMI of ₹1,840 is due on 3/11.",
        entities=(
            CriticalEntity(
                id="f-emi",
                field_name="emi_amount",
                field_type="currency",
                expected_value="₹1,840",
                accepted_forms=("₹1840", "Rs 1840", "1840 rupees"),
            ),
        ),
    )


def test_graph_compiles_and_takes_pass_fast_path(tmp_path: Path) -> None:
    spec = _banking_spec()
    client = FakeVoiceClient(
        transcripts=[(spec.text, spec.text)],
        judge_response={"verdict": "fail", "reason": "should not be called", "confidence": 0.9},
        repair_response="should not be called",
    )

    compiled = build_eval_graph(voice_client=client, audio_root=tmp_path)
    assert compiled is not None

    state = run_eval_graph(
        run_id="run-pass",
        spec=spec,
        model="bulbul:v4-flash",
        speaker="ishita_hi_banking",
        voice_client=client,
        audio_root=tmp_path,
    )

    assert state["visited_nodes"] == ["synthesize", "dual_stt", "rule_check", "finalize"]
    assert state["retry_count"] == 0
    assert client.synth_calls == [spec.text]
    assert client.stt_calls == 1
    assert client.judge_calls == 0
    assert client.repair_calls == 0
    assert state["evaluation"] is not None
    assert state["evaluation"].status == "pass"
    assert state["evaluation"].fix_attempt is None


def test_graph_clears_false_positive_via_semantic_judge(tmp_path: Path) -> None:
    spec = _banking_spec()
    # Colloquial spoken form triggers rule_check flag, then semantic judge clears it.
    heard = "Your EMI of eighteen forty rupees is due on 3 November."
    judge_json = json.dumps(
        {
            "verdict": "pass",
            "reason": "Natural spoken equivalence for Rs. 1,840.",
            "confidence": 0.96,
        }
    )
    client = FakeVoiceClient(
        transcripts=[(heard, heard)],
        judge_response=judge_json,
        repair_response="should not be called",
    )

    state = run_eval_graph(
        run_id="run-cleared",
        spec=spec,
        model="bulbul:v4-flash",
        speaker="ishita_hi_banking",
        voice_client=client,
        audio_root=tmp_path,
    )

    assert state["visited_nodes"] == [
        "synthesize",
        "dual_stt",
        "rule_check",
        "semantic_judge",
        "finalize",
    ]
    assert state["retry_count"] == 0
    assert client.judge_calls == 1
    assert client.repair_calls == 0
    assert state["judge_verdict"] is not None
    assert state["judge_verdict"].verdict == "pass"
    assert state["judge_verdict"].confidence == 0.96
    assert state["evaluation"] is not None
    assert state["evaluation"].status == "pass"
    assert state["evaluation"].entity_f1 == 1.0
    assert state["evaluation"].failed_fields == []
    assert state["evaluation"].fix_attempt is None


def test_graph_retries_at_most_once_with_deterministic_fallback(tmp_path: Path) -> None:
    spec = _banking_spec()
    wrong_heard = "Your EMI of 184 rupees is due on three by eleven."
    client = FakeVoiceClient(
        transcripts=[
            (wrong_heard, wrong_heard),
            (wrong_heard, wrong_heard),
            (wrong_heard, wrong_heard),
        ],
        judge_response=json.dumps(
            {
                "verdict": "fail",
                "reason": "Dropped trailing zero in amount.",
                "confidence": 0.99,
            }
        ),
        repair_response="   ",
    )

    state = run_eval_graph(
        run_id="run-retry-fallback",
        spec=spec,
        model="bulbul:v4-flash",
        speaker="ishita_hi_banking",
        voice_client=client,
        audio_root=tmp_path,
    )

    expected_fallback = deterministic_rewrite_fallback(spec.text)
    assert state["visited_nodes"] == [
        "synthesize",
        "dual_stt",
        "rule_check",
        "semantic_judge",
        "rewrite",
        "retest_once",
        "finalize",
    ]
    assert state["retry_count"] == 1
    assert state["used_fallback_rewrite"] is True
    assert client.synth_calls == [spec.text, expected_fallback]
    assert client.stt_calls == 2
    assert client.judge_calls == 1
    assert client.repair_calls == 1
    assert state["evaluation"] is not None
    assert state["evaluation"].status == "fail"
    assert state["evaluation"].fix_attempt is not None
    assert state["evaluation"].fix_attempt.after_text == expected_fallback
    assert state["evaluation"].fix_attempt.outcome == "unchanged"


def test_parsers_handle_malformed_and_structured_outputs() -> None:
    assert parse_judge_verdict("") is None
    assert parse_judge_verdict("not json at all") is None

    verdict = parse_judge_verdict(
        '{"verdict": "review", "reason": "STT mismatch", "confidence": 0.72}'
    )
    assert verdict is not None
    assert verdict.verdict == "review"
    assert verdict.confidence == 0.72

    text = "Pay ₹1,840 on 3/11."
    proposal, used_fallback = parse_rewrite_proposal("{bad json", text)
    assert used_fallback is True
    assert proposal.rewritten_text == deterministic_rewrite_fallback(text)

    structured, used_fallback_ok = parse_rewrite_proposal(
        json.dumps(
            {
                "rewritten_text": "Pay Rs. 1840 on 3 November.",
                "strategy": "normalize_currency",
                "note": "Removed comma and expanded slash date.",
            }
        ),
        text,
    )
    assert used_fallback_ok is False
    assert structured.strategy == "normalize_currency"
    assert structured.rewritten_text == "Pay Rs. 1840 on 3 November."
