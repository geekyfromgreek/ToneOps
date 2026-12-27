"""LangChain + LangGraph closed-loop voice evaluation and one-retry repair workflow.

Graph topology (hard max-1-retry invariant enforced structurally by edges):

    synthesize -> dual_stt -> rule_check
        |-- pass ---------> finalize
        |-- flagged ------> semantic_judge
                                |-- cleared --------> finalize
                                |-- still_flagged --> rewrite -> retest_once -> finalize

There is no edge looping back from ``retest_once``, so a single case can execute
at most one rewrite and one resynthesis pass.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Literal, TypedDict

from langchain_core.exceptions import OutputParserException
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field, ValidationError

from toneops.checkers import evaluate_case_deterministic
from toneops.credit_breaker import estimate_single_case_credits
from toneops.packs import EvalCaseSpec
from toneops.pipeline import AUDIO_ROOT, SarvamVoiceClient, deterministic_rewrite_fallback
from toneops.schemas import (
    AlignedWord,
    CaseEvaluation,
    EvalStatus,
    FailedField,
    FixAttempt,
    FixOutcome,
    ModelId,
    WordTimestamp,
)

logger = logging.getLogger(__name__)

RewriteStrategy = Literal[
    "normalize_currency",
    "expand_date",
    "strip_markup",
    "space_code",
    "clarify_dosage",
    "none",
]


class SemanticJudgeVerdict(BaseModel):
    """Structured verdict returned by the semantic QA judge."""

    verdict: Literal["pass", "review", "fail"]
    reason: str
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)


class RewriteProposal(BaseModel):
    """Structured single-retry rewrite proposal for a flagged voice clip."""

    rewritten_text: str
    strategy: RewriteStrategy = "none"
    note: str = ""


JUDGE_PARSER = PydanticOutputParser(pydantic_object=SemanticJudgeVerdict)
REWRITE_PARSER = PydanticOutputParser(pydantic_object=RewriteProposal)

JUDGE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            (
                "You are a strict Indian multilingual voice QA judge. Compare what the caller "
                "should hear with what dual STT heard. Treat natural spoken equivalences as pass "
                "(for example, 'Rs. 1,840' matches 'one thousand eight hundred and forty rupees', "
                "'0.05 mg' matches 'zero point zero five milligram', 'ToneOps' matches 'Tone Ops'). "
                "Mark fail if a digit, amount, decimal, or zero is wrong or dropped, a markup tag "
                "is spoken aloud, or a slash date like 3/11 is read as 'three by eleven'. "
                "Mark review if verbatim and codemix STT disagree on a critical code or amount.\n"
                "{format_instructions}"
            ),
        ),
        (
            "user",
            (
                "Expected: {expected_text}\n"
                "Verbatim STT: {verbatim_transcript}\n"
                "Codemix STT: {codemix_transcript}\n"
                "Deterministic flags: {failed_reasons}"
            ),
        ),
    ]
).partial(format_instructions=JUDGE_PARSER.get_format_instructions())

REWRITE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            (
                "Propose exactly one TTS-safe rewrite for Indian voice synthesis. "
                "Always interpret numeric slash dates in Indian DD/MM order "
                "(e.g. 3/11 -> '3 November', never 'March 11'), strip stray/misspelled markup tags, "
                "and keep exact currency, decimal dosages, and digit codes intact.\n"
                "{format_instructions}"
            ),
        ),
        (
            "user",
            (
                "Input: {expected_text}\n"
                "Heard: {heard_text}\n"
                "Issue: {failed_reason}"
            ),
        ),
    ]
).partial(format_instructions=REWRITE_PARSER.get_format_instructions())


class EvalGraphState(TypedDict, total=False):
    """Explicit state passed across LangGraph nodes for one evaluation case."""

    run_id: str
    spec: EvalCaseSpec
    model: ModelId
    speaker: str
    audio_root: Path
    safe_model: str
    wav_name: str
    wav_path: Path
    duration_sec: float
    latency_ms: int
    verbatim_transcript: str
    codemix_transcript: str
    word_timestamps: list[WordTimestamp] | None
    wer: float
    entity_f1: float
    status: EvalStatus
    aligned_words: list[AlignedWord]
    failed_fields: list[FailedField]
    cost_credits: float
    judge_verdict: SemanticJudgeVerdict | None
    rewrite_proposal: RewriteProposal | None
    used_fallback_rewrite: bool
    retry_count: int
    fix_attempt: FixAttempt | None
    visited_nodes: list[str]
    evaluation: CaseEvaluation | None


def _record_visit(state: EvalGraphState, node_name: str) -> list[str]:
    return [*state.get("visited_nodes", []), node_name]


def _infer_fallback_strategy(text: str) -> RewriteStrategy:
    if re.search(r"<[^>]+>|\[[A-Z]+\]", text):
        return "strip_markup"
    if re.search(r"\b\d{1,2}/\d{1,2}\b", text):
        return "expand_date"
    if re.search(r"₹|,|\brs\.?", text, re.IGNORECASE):
        return "normalize_currency"
    if re.search(r"\b\d{6,16}\b", text):
        return "space_code"
    if re.search(r"\b\d+(?:\.\d+)?\s*(?:mg|ml|mcg)\b", text, re.IGNORECASE):
        return "clarify_dosage"
    return "none"


def parse_judge_verdict(raw: object) -> SemanticJudgeVerdict | None:
    """Parse a raw judge response into a validated SemanticJudgeVerdict or None."""
    if raw is None:
        return None
    if isinstance(raw, SemanticJudgeVerdict):
        return raw
    if isinstance(raw, dict):
        payload = dict(raw)
        payload.setdefault("reason", "")
        payload.setdefault("confidence", 0.8)
        try:
            return SemanticJudgeVerdict.model_validate(payload)
        except ValidationError:
            return None
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return None
        try:
            return JUDGE_PARSER.parse(text)
        except (OutputParserException, ValidationError, ValueError):
            match = re.search(r"\{.*\}", text, re.DOTALL)
            if not match:
                return None
            try:
                return JUDGE_PARSER.parse(match.group(0))
            except (OutputParserException, ValidationError, ValueError):
                return None
    return None


def parse_rewrite_proposal(raw: object, original_text: str) -> tuple[RewriteProposal, bool]:
    """Parse a raw rewrite output into (RewriteProposal, used_fallback)."""
    if isinstance(raw, RewriteProposal) and raw.rewritten_text.strip():
        return raw, False

    if isinstance(raw, dict):
        try:
            proposal = RewriteProposal.model_validate(raw)
            if proposal.rewritten_text.strip():
                return proposal, False
        except ValidationError:
            pass

    if isinstance(raw, str):
        text = raw.strip()
        if text:
            try:
                proposal = REWRITE_PARSER.parse(text)
                if proposal.rewritten_text.strip():
                    return proposal, False
            except (OutputParserException, ValidationError, ValueError):
                match = re.search(r"\{.*\}", text, re.DOTALL)
                if match:
                    try:
                        proposal = REWRITE_PARSER.parse(match.group(0))
                        if proposal.rewritten_text.strip():
                            return proposal, False
                    except (OutputParserException, ValidationError, ValueError):
                        pass
                elif not text.startswith("{") and not text.startswith("["):
                    return (
                        RewriteProposal(
                            rewritten_text=text[:500],
                            strategy="none",
                            note="Accepted plain-text rewrite from voice client.",
                        ),
                        False,
                    )

    fallback = deterministic_rewrite_fallback(original_text)
    return (
        RewriteProposal(
            rewritten_text=fallback,
            strategy=_infer_fallback_strategy(original_text),
            note="Used deterministic rewrite fallback after empty or unparseable LLM output.",
        ),
        True,
    )


def route_after_rule_check(state: EvalGraphState) -> Literal["pass", "flagged"]:
    """Route clean rule checks straight to finalize; otherwise invoke semantic judge."""
    return "pass" if state["status"] == "pass" else "flagged"


def route_after_judge(state: EvalGraphState) -> Literal["cleared", "still_flagged"]:
    """Route judge-cleared false positives to finalize; otherwise run single retry."""
    return "cleared" if state["status"] == "pass" else "still_flagged"


def build_eval_graph(
    *,
    voice_client: SarvamVoiceClient,
    audio_root: Path = AUDIO_ROOT,
) -> Any:
    """Build and compile the closed-loop LangGraph evaluation and repair workflow."""

    def synthesize_node(state: EvalGraphState) -> dict[str, Any]:
        spec = state["spec"]
        run_id = state["run_id"]
        model = state["model"]
        speaker = state["speaker"]
        root = state.get("audio_root", audio_root)

        safe_model = re.sub(r"[^a-zA-Z0-9]+", "-", model).strip("-")
        run_dir = root / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        wav_name = f"{spec.case_id}-{safe_model}.wav"
        wav_path = run_dir / wav_name

        synth = voice_client.synthesize(
            text=spec.text,
            language_code=spec.language,
            model=model,
            speaker=speaker,
        )
        wav_path.write_bytes(synth.audio_bytes)
        return {
            "audio_root": root,
            "safe_model": safe_model,
            "wav_name": wav_name,
            "wav_path": wav_path,
            "duration_sec": synth.duration_sec,
            "latency_ms": synth.latency_ms,
            "retry_count": 0,
            "used_fallback_rewrite": False,
            "visited_nodes": _record_visit(state, "synthesize"),
        }

    def dual_stt_node(state: EvalGraphState) -> dict[str, Any]:
        spec = state["spec"]
        stt = voice_client.transcribe_dual(
            audio_path=state["wav_path"],
            language_code=spec.language,
        )
        return {
            "verbatim_transcript": stt.verbatim,
            "codemix_transcript": stt.codemix,
            "word_timestamps": stt.word_timestamps,
            "visited_nodes": _record_visit(state, "dual_stt"),
        }

    def rule_check_node(state: EvalGraphState) -> dict[str, Any]:
        spec = state["spec"]
        estimate = estimate_single_case_credits(
            char_count=len(spec.text),
            expected_duration_sec=6.0,
            stt_passes=2,
            llm_tokens=0,
        )
        check = evaluate_case_deterministic(
            expected_text=spec.text,
            verbatim_transcript=state["verbatim_transcript"],
            codemix_transcript=state["codemix_transcript"],
            entities=list(spec.entities),
            word_timestamps=state.get("word_timestamps"),
        )
        return {
            "wer": check.wer,
            "entity_f1": check.entity_f1,
            "status": check.status,
            "aligned_words": check.aligned_words,
            "failed_fields": list(check.failed_fields),
            "cost_credits": estimate.total,
            "visited_nodes": _record_visit(state, "rule_check"),
        }

    def semantic_judge_node(state: EvalGraphState) -> dict[str, Any]:
        spec = state["spec"]
        failed_fields = list(state.get("failed_fields", []))
        failed_reasons = [f.reason for f in failed_fields]

        # Render the structured LangChain prompt template for traceability and validation.
        JUDGE_PROMPT.format_messages(
            expected_text=spec.text,
            verbatim_transcript=state["verbatim_transcript"],
            codemix_transcript=state["codemix_transcript"],
            failed_reasons="; ".join(failed_reasons) or "none",
        )

        verdict: SemanticJudgeVerdict | None = None
        new_status = state["status"]
        new_f1 = state["entity_f1"]
        new_cost = state.get("cost_credits", 0.0)

        judge_fn = getattr(voice_client, "judge_semantic", None)
        if callable(judge_fn):
            raw_verdict = judge_fn(
                expected_text=spec.text,
                verbatim_transcript=state["verbatim_transcript"],
                codemix_transcript=state["codemix_transcript"],
                failed_reasons=failed_reasons,
            )
            new_cost = round(new_cost + 0.05, 4)
            verdict = parse_judge_verdict(raw_verdict)
            if verdict is not None:
                if verdict.verdict == "pass":
                    new_status = "pass"
                    new_f1 = 1.0
                    failed_fields = []
                elif verdict.verdict in ("review", "fail"):
                    new_status = verdict.verdict
                    if verdict.reason and failed_fields:
                        failed_fields[0] = failed_fields[0].model_copy(
                            update={"reason": verdict.reason[:240]}
                        )

        return {
            "judge_verdict": verdict,
            "status": new_status,
            "entity_f1": new_f1,
            "failed_fields": failed_fields,
            "cost_credits": new_cost,
            "visited_nodes": _record_visit(state, "semantic_judge"),
        }

    def rewrite_node(state: EvalGraphState) -> dict[str, Any]:
        spec = state["spec"]
        failed_fields = state.get("failed_fields", [])
        reason = failed_fields[0].reason if failed_fields else "Entity mismatch detected."

        # Render the structured LangChain rewrite prompt template.
        REWRITE_PROMPT.format_messages(
            expected_text=spec.text,
            heard_text=state["verbatim_transcript"],
            failed_reason=reason,
        )

        raw_proposal: object = ""
        try:
            raw_proposal = voice_client.propose_repair(
                expected_text=spec.text,
                heard_text=state["verbatim_transcript"],
                failed_reason=reason,
            )
        except Exception:
            logger.warning(
                "LLM rewrite proposal failed; using deterministic rewrite fallback.",
                exc_info=True,
            )

        proposal, used_fallback = parse_rewrite_proposal(raw_proposal, spec.text)
        return {
            "rewrite_proposal": proposal,
            "used_fallback_rewrite": used_fallback,
            "visited_nodes": _record_visit(state, "rewrite"),
        }

    def retest_once_node(state: EvalGraphState) -> dict[str, Any]:
        spec = state["spec"]
        run_id = state["run_id"]
        model = state["model"]
        speaker = state["speaker"]
        root = state.get("audio_root", audio_root)
        proposal = state["rewrite_proposal"]
        assert proposal is not None

        run_dir = root / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        after_name = f"{spec.case_id}-after.wav"
        after_path = run_dir / after_name

        synth = voice_client.synthesize(
            text=proposal.rewritten_text,
            language_code=spec.language,
            model=model,
            speaker=speaker,
        )
        after_path.write_bytes(synth.audio_bytes)
        stt = voice_client.transcribe_dual(
            audio_path=after_path,
            language_code=spec.language,
        )
        after_check = evaluate_case_deterministic(
            expected_text=spec.text,
            verbatim_transcript=stt.verbatim,
            codemix_transcript=stt.codemix,
            entities=list(spec.entities),
            word_timestamps=stt.word_timestamps,
        )

        before_wer = state["wer"]
        before_status = state["status"]
        outcome: FixOutcome
        if after_check.wer < before_wer or (
            before_status != "pass" and after_check.status == "pass"
        ):
            outcome = "fixed"
        elif after_check.wer > before_wer:
            outcome = "worse"
        else:
            outcome = "unchanged"

        retry_estimate = estimate_single_case_credits(
            char_count=len(proposal.rewritten_text),
            expected_duration_sec=6.0,
            stt_passes=2,
            llm_tokens=800,
        )
        note = proposal.note or "One-retry rewrite applied and verified against dual STT."
        fix_attempt = FixAttempt(
            method="text_rewrite",
            proposal_note=note,
            before_text=spec.text,
            after_text=proposal.rewritten_text,
            before_audio_url=f"/v1/audio/{run_id}/{state['wav_name']}",
            after_audio_url=f"/v1/audio/{run_id}/{after_name}",
            after_heard_transcript=stt.verbatim,
            after_codemix_transcript=stt.codemix,
            after_aligned_words=after_check.aligned_words,
            after_wer=after_check.wer,
            outcome=outcome,
        )
        return {
            "fix_attempt": fix_attempt,
            "retry_count": state.get("retry_count", 0) + 1,
            "cost_credits": round(state.get("cost_credits", 0.0) + retry_estimate.total, 4),
            "visited_nodes": _record_visit(state, "retest_once"),
        }

    def finalize_node(state: EvalGraphState) -> dict[str, Any]:
        spec = state["spec"]
        run_id = state["run_id"]
        safe_model = state["safe_model"]
        evaluation = CaseEvaluation(
            id=f"{run_id}-{spec.case_id}-{safe_model}",
            case_id=spec.case_id,
            pack=spec.pack,
            language=spec.language,
            model=state["model"],
            speaker=state["speaker"],
            input_text=spec.text,
            verbatim_transcript=state["verbatim_transcript"],
            codemix_transcript=state["codemix_transcript"],
            audio_url=f"/v1/audio/{run_id}/{state['wav_name']}",
            duration_sec=state["duration_sec"],
            ttfa_ms=state["latency_ms"],
            cost_credits=state.get("cost_credits", 0.0),
            wer=state["wer"],
            entity_f1=state["entity_f1"],
            status=state["status"],
            human_label="unreviewed",
            has_real_timestamps=bool(state.get("word_timestamps")),
            word_timestamps=state.get("word_timestamps"),
            aligned_words=state.get("aligned_words", []),
            failed_fields=state.get("failed_fields", []),
            fix_attempt=state.get("fix_attempt"),
        )
        return {
            "evaluation": evaluation,
            "visited_nodes": _record_visit(state, "finalize"),
        }

    graph = StateGraph(EvalGraphState)
    graph.add_node("synthesize", synthesize_node)
    graph.add_node("dual_stt", dual_stt_node)
    graph.add_node("rule_check", rule_check_node)
    graph.add_node("semantic_judge", semantic_judge_node)
    graph.add_node("rewrite", rewrite_node)
    graph.add_node("retest_once", retest_once_node)
    graph.add_node("finalize", finalize_node)

    graph.add_edge(START, "synthesize")
    graph.add_edge("synthesize", "dual_stt")
    graph.add_edge("dual_stt", "rule_check")
    graph.add_conditional_edges(
        "rule_check",
        route_after_rule_check,
        {
            "pass": "finalize",
            "flagged": "semantic_judge",
        },
    )
    graph.add_conditional_edges(
        "semantic_judge",
        route_after_judge,
        {
            "cleared": "finalize",
            "still_flagged": "rewrite",
        },
    )
    graph.add_edge("rewrite", "retest_once")
    graph.add_edge("retest_once", "finalize")
    graph.add_edge("finalize", END)

    return graph.compile()


def run_eval_graph(
    *,
    run_id: str,
    spec: EvalCaseSpec,
    model: ModelId,
    speaker: str,
    voice_client: SarvamVoiceClient,
    audio_root: Path = AUDIO_ROOT,
) -> EvalGraphState:
    """Compile and execute the evaluation graph for a single case."""
    compiled = build_eval_graph(voice_client=voice_client, audio_root=audio_root)
    initial_state: EvalGraphState = {
        "run_id": run_id,
        "spec": spec,
        "model": model,
        "speaker": speaker,
        "audio_root": audio_root,
        "visited_nodes": [],
        "retry_count": 0,
    }
    return compiled.invoke(initial_state)
