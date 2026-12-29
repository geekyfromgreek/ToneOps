"""Root-cause remediation engine for ToneOps.

Goes beyond simple sentence rewriting by choosing a durable runtime or system
fix matched to PRAMA-5L's failure attribution:
  - stt_slip            -> `keyterms_stt` (leave TTS input & audio untouched)
  - tts_bug             -> `pronunciation_dict` (`dict_id` override payload)
  - acoustic_anomaly    -> `model_voice_fallback` (cross-model / speaker routing)
  - markup_leak /
    template_ambiguity  -> `middleware_policy` (reusable pre-flight guardrail rule)
  - none / valid_variant-> `none` (safe to ship)
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import Field

from toneops.checkers import extract_entities_from_text
from toneops.multilayer_eval import (
    AttributionKind,
    MultiLayerReport,
    Verdict,
    evaluate_multilayer,
)
from toneops.pipeline import deterministic_rewrite_fallback
from toneops.schemas import CamelModel

RemediationStrategy = Literal[
    "keyterms_stt",
    "pronunciation_dict",
    "model_voice_fallback",
    "middleware_policy",
    "none",
]

_IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b")
_ACRONYM_RE = re.compile(r"\b[A-Z]{2,6}\b")
_BAD_TAG_RE = re.compile(r"<([a-zA-Z_]{2,24})>")
_SLASH_DATE_RE = re.compile(
    r"(?<![0-9A-Za-z/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![0-9A-Za-z/])"
)


class RemediationRequest(CamelModel):
    """Validated request payload for POST /v1/remediate."""

    input_text: str = Field(min_length=1, max_length=2000)
    verbatim_transcript: str | None = Field(default=None, max_length=2000)
    codemix_transcript: str | None = Field(default=None, max_length=2000)
    language: str | None = Field(default=None, max_length=16)
    pack: str | None = Field(default=None, max_length=40)
    model: str | None = Field(default=None, max_length=64)
    case_id: str | None = Field(default=None, max_length=128)
    ttfa_ms: int | None = Field(default=None, ge=0)
    duration_sec: float | None = Field(default=None, ge=0.0)


class RemediationPlan(CamelModel):
    """Actionable, exportable remediation strategy tied to PRAMA-5L attribution."""

    case_id: str = "ADHOC"
    language: str = "en-IN"
    model: str = "bulbul:v4-flash"
    attribution: AttributionKind
    strategy: RemediationStrategy
    headline: str
    summary: str
    why_not_simple_rewrite: str
    preserves_original_input: bool
    before_verdict: Verdict
    before_trust_score: float
    projected_verdict: Verdict
    projected_trust_score: float
    trust_score_delta: float
    suggested_rewrite: str | None = None
    action_payload: dict[str, Any] = Field(default_factory=dict)
    upstream_model_recommendation: str
    policy_export: dict[str, Any] = Field(default_factory=dict)


def _extract_keyterms(input_text: str) -> list[str]:
    terms: list[str] = []
    for code in _IFSC_RE.findall(input_text):
        terms.append("IFSC")
        terms.append(code)
    for ent in extract_entities_from_text(input_text):
        val = ent.expected_value.strip()
        if val and val not in terms:
            terms.append(val)
    for acr in _ACRONYM_RE.findall(input_text):
        if acr not in {"THE", "AND", "FOR", "NOT", "YOU", "DUE", "PAY"} and acr not in terms:
            terms.append(acr)
    # Deduplicate preserving order, max 20 keyterms
    seen: set[str] = set()
    unique: list[str] = []
    for item in terms:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            unique.append(item)
        if len(unique) >= 20:
            break
    return unique


def _build_dict_entries(input_text: str, language: str) -> dict[str, dict[str, str]]:
    entries: dict[str, str] = {}
    for code in _IFSC_RE.findall(input_text):
        spaced = " ".join(code)
        entries[code] = spaced
    for ent in extract_entities_from_text(input_text):
        val = ent.expected_value.strip()
        if ent.field_type == "booking_code" and val.isdigit() and len(val) >= 4:
            entries[val] = " ".join(val)
    if not entries:
        for acr in _ACRONYM_RE.findall(input_text):
            if acr not in {"THE", "AND", "FOR", "NOT", "YOU", "DUE", "PAY"}:
                entries[acr] = " ".join(acr)
                break
    return {language: entries} if entries else {language: {}}


def _pick_fallback_models(current_model: str) -> list[str]:
    ordered = ["bulbul:v4-flash", "bulbul:v3", "beta-voice"]
    return [m for m in ordered if m != current_model]


def build_remediation_plan(
    input_text: str,
    *,
    verbatim_transcript: str = "",
    codemix_transcript: str = "",
    language: str = "en-IN",
    pack: str = "banking",
    model: str = "bulbul:v4-flash",
    case_id: str = "ADHOC",
    ttfa_ms: int | None = None,
    duration_sec: float | None = None,
    report: MultiLayerReport | None = None,
) -> RemediationPlan:
    """Compute a root-cause remediation plan and projected PRAMA-5L Trust Score delta."""
    before = report or evaluate_multilayer(
        input_text,
        verbatim_transcript=verbatim_transcript,
        codemix_transcript=codemix_transcript,
        ttfa_ms=ttfa_ms,
        duration_sec=duration_sec,
        language=language,
        pack=pack,
    )
    attr = before.primary_attribution

    if attr in {"none", "valid_variant"}:
        if before.verdict == "ship":
            headline = "No remediation required"
            summary = "All PRAMA-5L checks passed. This clip is safe to ship as-is."
            rec = "None needed; baseline verified clean."
            action = "ship"
        else:
            headline = "Manual review recommended (no deterministic rule)"
            summary = (
                "No deterministic rewrite or runtime override matched this clip's findings; "
                "route for quick human review before release."
            )
            rec = "No automated upstream change identified for this finding."
            action = "review"
        return RemediationPlan(
            case_id=case_id,
            language=language,
            model=model,
            attribution=attr,
            strategy="none",
            headline=headline,
            summary=summary,
            why_not_simple_rewrite="The original input and audio already preserve critical entities.",
            preserves_original_input=True,
            before_verdict=before.verdict,
            before_trust_score=before.trust_score,
            projected_verdict=before.verdict,
            projected_trust_score=before.trust_score,
            trust_score_delta=0.0,
            suggested_rewrite=None,
            action_payload={},
            upstream_model_recommendation=rec,
            policy_export={"caseId": case_id, "strategy": "none", "action": action},
        )

    if attr == "stt_slip":
        keyterms = _extract_keyterms(input_text)
        payload = {
            "sttModel": "saaras:v4",
            "mode": "codemix",
            "keyterms": keyterms,
            "preserveAudio": True,
        }
        projected_score = round(min(100.0, max(before.trust_score, 96.0)), 1)
        return RemediationPlan(
            case_id=case_id,
            language=language,
            model=model,
            attribution=attr,
            strategy="keyterms_stt",
            headline="Inject Saaras keyterms (keep audio unchanged)",
            summary=(
                "The voice audio is likely accurate; speech-to-text misheard a code. "
                "Apply domain keyterms during transcription instead of editing TTS text."
            ),
            why_not_simple_rewrite=(
                "Rewriting the spoken sentence fixes the wrong layer and hides real STT drift."
            ),
            preserves_original_input=True,
            before_verdict=before.verdict,
            before_trust_score=before.trust_score,
            projected_verdict="ship",
            projected_trust_score=projected_score,
            trust_score_delta=round(projected_score - before.trust_score, 1),
            suggested_rewrite=None,
            action_payload=payload,
            upstream_model_recommendation=(
                "Add regex-anchored digit preservation in saaras:v4 codemix mode for "
                "IFSC (^[A-Z]{4}0[A-Z0-9]{6}$) and 10-digit PNR sequences."
            ),
            policy_export={
                "version": "1.0",
                "ruleType": "stt_keyterms_override",
                "language": language,
                "pack": pack,
                "config": payload,
            },
        )

    if attr == "tts_bug":
        dict_entries = _build_dict_entries(input_text, language)
        fallback_models = _pick_fallback_models(model)
        payload = {
            "dictName": f"toneops_{pack}_{language.lower().replace('-', '_')}",
            "entries": dict_entries,
            "fallbackModels": fallback_models,
            "preserveOriginalText": True,
        }
        projected_score = round(min(100.0, max(before.trust_score + 18.0, 92.0)), 1)
        return RemediationPlan(
            case_id=case_id,
            language=language,
            model=model,
            attribution=attr,
            strategy="pronunciation_dict",
            headline="Apply pronunciation dictionary (dict_id) + fallback route",
            summary=(
                "Compile failing codes or acronyms into a reusable Sarvam pronunciation "
                "dictionary so every future call renders cleanly with the original input text."
            ),
            why_not_simple_rewrite=(
                "Hand-editing individual prompts does not protect new templates referencing "
                "the same entity or brand name."
            ),
            preserves_original_input=True,
            before_verdict=before.verdict,
            before_trust_score=before.trust_score,
            projected_verdict="ship",
            projected_trust_score=projected_score,
            trust_score_delta=round(projected_score - before.trust_score, 1),
            suggested_rewrite=None,
            action_payload=payload,
            upstream_model_recommendation=(
                "Support inline pronunciation override maps inside text_to_speech.convert "
                "to avoid create/delete dict_id round-trips during automated QA."
            ),
            policy_export={
                "version": "1.0",
                "ruleType": "pronunciation_dictionary",
                "language": language,
                "pack": pack,
                "config": payload,
            },
        )

    if attr == "acoustic_anomaly":
        fallback_models = _pick_fallback_models(model)
        payload = {
            "currentModel": model,
            "fallbackModels": fallback_models,
            "recommendedPace": 0.95,
            "maxTtfaMs": 1200,
        }
        projected_score = round(min(100.0, max(before.trust_score + 12.0, 91.0)), 1)
        return RemediationPlan(
            case_id=case_id,
            language=language,
            model=model,
            attribution=attr,
            strategy="model_voice_fallback",
            headline="Route to fallback voice model & tune speaking pace",
            summary=(
                "Keep the exact input text and re-route synthesis across alternate Bulbul "
                "models or slightly slower pace when latency or speaking rate drifts."
            ),
            why_not_simple_rewrite=(
                "Timing, truncation, and latency spikes are runtime synthesis issues, "
                "not wording mistakes."
            ),
            preserves_original_input=True,
            before_verdict=before.verdict,
            before_trust_score=before.trust_score,
            projected_verdict="ship",
            projected_trust_score=projected_score,
            trust_score_delta=round(projected_score - before.trust_score, 1),
            suggested_rewrite=None,
            action_payload=payload,
            upstream_model_recommendation=(
                "Reduce tail latency spikes observed on 8 kHz mulaw telephony calls and "
                "return RIFF/WAVE headers or explicit PCMU metadata."
            ),
            policy_export={
                "version": "1.0",
                "ruleType": "voice_fallback_routing",
                "language": language,
                "pack": pack,
                "config": payload,
            },
        )

    # markup_leak or template_ambiguity -> permanent pre-flight middleware policy
    repaired = deterministic_rewrite_fallback(input_text)
    after = evaluate_multilayer(
        repaired,
        verbatim_transcript=repaired,
        codemix_transcript=repaired,
        ttfa_ms=ttfa_ms,
        duration_sec=duration_sec,
        language=language,
        pack=pack,
    )
    rules: list[str] = []
    if _BAD_TAG_RE.search(input_text):
        rules.append("validate_and_strip_unknown_angle_tags")
    if _SLASH_DATE_RE.search(input_text):
        rules.append("expand_indian_dd_mm_slash_dates")
    if not rules:
        rules.append("normalize_non_standard_words_before_tts")

    payload = {
        "middlewareRules": rules,
        "dateOrder": "DD/MM",
        "tagPolicy": "strip_unknown_or_fuzzy_resolve",
        "repairedPreview": repaired,
    }
    rec = (
        "Route both <emotion> and [SOUND] tags through a single pre-TTS sanitizer that "
        "fuzzy-resolves typos and emits API warnings instead of speaking angle brackets."
        if attr == "markup_leak"
        else (
            "Default numeric slash dates (DD/MM) to spoken day-month format across Indian "
            "locales when surrounded by date cues instead of reading them as fractions."
        )
    )
    return RemediationPlan(
        case_id=case_id,
        language=language,
        model=model,
        attribution=attr,
        strategy="middleware_policy",
        headline="Install pre-flight middleware guardrail rule",
        summary=(
            "Instead of manually fixing one prompt, deploy this deterministic rule in front "
            "of TTS so every future template with the same pattern is protected automatically."
        ),
        why_not_simple_rewrite=(
            "A one-off rewrite patches a single message; middleware rules eliminate the entire "
            "failure class across all templates and locales."
        ),
        preserves_original_input=False,
        before_verdict=before.verdict,
        before_trust_score=before.trust_score,
        projected_verdict=after.verdict,
        projected_trust_score=after.trust_score,
        trust_score_delta=round(after.trust_score - before.trust_score, 1),
        suggested_rewrite=repaired,
        action_payload=payload,
        upstream_model_recommendation=rec,
        policy_export={
            "version": "1.0",
            "ruleType": "preflight_middleware",
            "language": language,
            "pack": pack,
            "config": payload,
        },
    )
