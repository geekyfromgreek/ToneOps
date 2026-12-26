"""Pydantic v2 schemas matching frontend/src/lib/types.ts."""

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

RunStatus = Literal["completed", "running", "stopped_cap", "failed"]
EvalStatus = Literal["fail", "review", "pass"]
HumanLabel = Literal["unreviewed", "confirmed_bug", "stt_error", "valid_variant"]
FixOutcome = Literal["fixed", "unchanged", "worse"]
MatchKind = Literal["exact", "variant", "mismatch"]
FieldType = Literal["currency", "booking_code", "dosage", "proper_noun", "code_mix"]
PackName = Literal["banking", "railways", "health", "code_switching", "expressive"]
LanguageCode = Literal[
    "hi-IN",
    "mr-IN",
    "bn-IN",
    "gu-IN",
    "kn-IN",
    "ml-IN",
    "od-IN",
    "pa-IN",
    "ta-IN",
    "te-IN",
    "en-IN",
]
ModelId = Literal["beta-voice", "bulbul:v4-flash", "bulbul:v3"]

# Verified starter speaker registry per public TTS model (checked against sarvamai==0.1.54a1).
SPEAKERS_BY_MODEL: dict[str, list[str]] = {
    "beta-voice": [
        "aparna_en_companion",
        "ishita_hi_banking",
        "shubh_enhi_ads",
        "simran_enhi_banking_expressive",
        "aparna_hi_customer",
        "ishita_mr_conversational",
        "shubh_en_narration_gentle",
        "roopa_bn_conversational",
        "pooja_gu_customer",
        "kavitha_te_conversation",
    ],
    "bulbul:v4-flash": [
        "ishita_hi_banking",
        "shubh_enhi_ads",
        "simran_enhi_banking_expressive",
        "aparna_hi_customer",
        "ishita_mr_conversational",
        "aparna_en_companion",
        "shubh_en_narration_gentle",
        "roopa_bn_conversational",
        "pooja_gu_customer",
        "kavitha_te_conversation",
    ],
    "bulbul:v3": ["shubh", "priya", "rahul", "ishita", "rohan", "simran", "ritu"],
}


class CamelModel(BaseModel):
    """Base schema serializing snake_case fields as camelCase JSON."""

    model_config = ConfigDict(
        populate_by_name=True,
        alias_generator=to_camel,
        str_strip_whitespace=True,
    )


class WordTimestamp(CamelModel):
    text: str
    start_sec: float = Field(ge=0.0)
    end_sec: float = Field(ge=0.0)


class AlignedWord(CamelModel):
    index: int = Field(ge=0)
    expected: str
    heard: str
    match: MatchKind
    field_id: str | None = None
    start_sec: float | None = Field(default=None, ge=0.0)
    end_sec: float | None = Field(default=None, ge=0.0)


class FailedField(CamelModel):
    id: str
    field_name: str
    field_type: FieldType
    expected_value: str
    accepted_forms: list[str]
    heard_value: str
    reason: str
    start_sec: float | None = Field(default=None, ge=0.0)
    end_sec: float | None = Field(default=None, ge=0.0)


class FixAttempt(CamelModel):
    method: Literal["dict_id", "text_rewrite"]
    proposal_note: str
    before_text: str
    after_text: str
    before_audio_url: str
    after_audio_url: str
    after_heard_transcript: str
    after_codemix_transcript: str
    after_aligned_words: list[AlignedWord]
    after_wer: float = Field(ge=0.0)
    outcome: FixOutcome


class CaseEvaluation(CamelModel):
    id: str
    case_id: str
    pack: PackName
    language: LanguageCode
    model: ModelId
    speaker: str
    input_text: str = Field(max_length=500)
    verbatim_transcript: str
    codemix_transcript: str
    audio_url: str
    duration_sec: float = Field(ge=0.0)
    ttfa_ms: int = Field(ge=0)
    cost_credits: float = Field(ge=0.0)
    wer: float = Field(ge=0.0)
    entity_f1: float = Field(ge=0.0, le=1.0)
    status: EvalStatus
    human_label: HumanLabel = "unreviewed"
    has_real_timestamps: bool = False
    word_timestamps: list[WordTimestamp] | None = None
    aligned_words: list[AlignedWord] = Field(default_factory=list)
    failed_fields: list[FailedField] = Field(default_factory=list)
    fix_attempt: FixAttempt | None = None


class BenchmarkRun(CamelModel):
    id: str
    title: str
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    packs: list[str]
    models: list[ModelId]
    speaker: str
    credit_cap: float = Field(gt=0.0, le=1000.0)
    credits_used: float = Field(default=0.0, ge=0.0)
    total_cases: int = Field(default=0, ge=0)
    completed_cases: int = Field(default=0, ge=0)
    failed_count: int = Field(default=0, ge=0)
    review_count: int = Field(default=0, ge=0)
    pass_count: int = Field(default=0, ge=0)
    status: RunStatus = "running"
    items: list[CaseEvaluation] = Field(default_factory=list)


class CustomCaseInput(CamelModel):
    text: str = Field(min_length=1, max_length=500)
    language: LanguageCode = "hi-IN"
    pack: PackName = "banking"


class CreateRunRequest(CamelModel):
    title: str = Field(min_length=2, max_length=120)
    packs: list[PackName] = Field(default_factory=list)
    models: list[ModelId] = Field(min_length=1)
    speaker: str = Field(min_length=1, max_length=80)
    credit_cap: float = Field(gt=0.0, le=1000.0)
    languages: list[LanguageCode] = Field(default_factory=lambda: ["hi-IN", "mr-IN"])
    max_cases: int = Field(default=3, ge=1, le=50)
    custom_cases: list[CustomCaseInput] = Field(default_factory=list)


class HumanReviewRequest(CamelModel):
    label: HumanLabel
    note: str = Field(default="", max_length=500)


class ModelScoreRow(CamelModel):
    model: ModelId
    cases_run: int = Field(ge=0)
    entity_pass_rate: float = Field(ge=0.0, le=1.0)
    mean_wer: float = Field(ge=0.0)
    p50_ttfa_ms: int = Field(ge=0)
    p95_ttfa_ms: int = Field(ge=0)
    credits_per_case: float = Field(ge=0.0)


class ScorecardSummary(CamelModel):
    is_sample_data: bool = True
    sample_notice: str
    credits_used: float = Field(ge=0.0)
    credit_budget: float = Field(ge=0.0)
    human_labelled_clips: int = Field(ge=0)
    judge_precision: float = Field(ge=0.0, le=1.0)
    judge_recall: float = Field(ge=0.0, le=1.0)
    fix_recovery_rate: float = Field(ge=0.0, le=1.0)
    worse_after_fix_count: int = Field(ge=0)
    honest_failure_note: str
    model_rows: list[ModelScoreRow] = Field(default_factory=list)


class CreditStatusResponse(CamelModel):
    session_cap: float
    session_used: float
    session_remaining: float
    total_budget: float
    hackathon_day: int = 1
    daily_credit_cap: float = 80.0
    run_caps: dict[str, float]
    run_used: dict[str, float]


class HealthResponse(CamelModel):
    status: Literal["ok"] = "ok"
    app: str
    env: str
    sarvam_key_configured: bool
    beta_voice_configured: bool = False
    session_credit_cap: float
    session_credits_used: float
    hackathon_day: int = 1
    daily_credit_cap: float = 80.0
    sample_data_mode: bool = True


class TranslateRequest(CamelModel):
    text: str = Field(min_length=1, max_length=1000)
    source_language_code: str = Field(default="en-IN")
    target_language_code: LanguageCode = "hi-IN"
    model: Literal["mayura:v1", "sarvam-translate:v1"] = "mayura:v1"
    mode: Literal["formal", "modern-colloquial", "classic-colloquial", "code-mixed"] = (
        "code-mixed"
    )
    output_script: Literal["roman", "fully-native", "spoken-form-in-native"] = (
        "spoken-form-in-native"
    )
    numerals_format: Literal["international", "native"] = "international"


class TranslateResponse(CamelModel):
    translated_text: str
    source_language_code: str
    target_language_code: str
    model: str
    request_id: str | None = None
    estimated_credits: float = 0.0


class LanguageIdentifyRequest(CamelModel):
    text: str = Field(min_length=1, max_length=1000)


class LanguageIdentifyResponse(CamelModel):
    language_code: str
    script_code: str | None = None
    request_id: str | None = None


class DictateToolResponse(CamelModel):
    transcript: str
    language_code: str | None = None
    request_id: str | None = None
    estimated_credits: float = 0.0


class EcosystemProduct(CamelModel):
    id: str
    name: str
    category: str
    status: Literal["live_api", "target_audited", "roadmap"]
    sdk_surface: str
    role_in_toneops: str
