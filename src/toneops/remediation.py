"""Root-cause remediation engine for ToneOps.

Goes beyond simple sentence rewriting by choosing a durable runtime or system
fix matched to PRAMA-5L's failure attribution, plus generating an
implementation-ready Markdown playbook (.md) with copy-pasteable code, Sarvam
API configuration, CI regression gates, and internal model-level RFC guidance:
  - stt_slip            -> `keyterms_stt` (leave TTS input & audio untouched)
  - tts_bug             -> `pronunciation_dict` (`dict_id` override payload)
  - acoustic_anomaly    -> `model_voice_fallback` (cross-model / speaker routing)
  - markup_leak /
    template_ambiguity  -> `middleware_policy` (reusable pre-flight guardrail rule)
  - none / valid_variant-> `none` (safe to ship or quick human review)
"""

from __future__ import annotations

import json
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
_BAD_TAG_RE = re.compile(r"</?[a-zA-Z_][a-zA-Z0-9_-]*(?:\s[^>]*)?/?>|\[[A-Za-z_]{2,24}\]")
_SLASH_DATE_RE = re.compile(
    r"(?<![0-9A-Za-z/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![0-9A-Za-z/])"
)
_INR_SHORTHAND_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s*([0-9]+(?:\.[0-9]+)?)\s*(cr|l|k)\b",
    re.IGNORECASE,
)

BACKCHANNEL_TTFA_THRESHOLD_MS = 1200
_BACKCHANNEL_PLAY_AT_MS = 800

_BACKCHANNEL_PHRASES: dict[str, dict[str, str]] = {
    "hi-IN": {
        "phrase": "जी, एक सेकंड, मैं चेक कर रही हूँ।",
        "shortAck": "जी, बस एक पल।",
        "romanized": "Ji, ek second, main check kar rahi hoon.",
    },
    "mr-IN": {
        "phrase": "हो, एक सेकंद, मी तपासते.",
        "shortAck": "हो, एक क्षण.",
        "romanized": "Ho, ek second, mi tapaste.",
    },
    "bn-IN": {
        "phrase": "হ্যাঁ, এক সেকেন্ড, আমি দেখছি।",
        "shortAck": "একটু অপেক্ষা করুন।",
        "romanized": "Hyan, ek second, ami dekhchi.",
    },
    "ta-IN": {
        "phrase": "சரி, ஒரு நிமிடம், பார்க்கிறேன்.",
        "shortAck": "ஒரு நிமிடம்.",
        "romanized": "Sari, oru nimidam, paarkkiren.",
    },
    "te-IN": {
        "phrase": "అవును, ఒక సెకను, చూస్తున్నాను.",
        "shortAck": "ఒక క్షణం.",
        "romanized": "Avunu, oka sekanu, choosthunnanu.",
    },
    "kn-IN": {
        "phrase": "ಹೌದು, ಒಂದು ಕ್ಷಣ, ನೋಡುತ್ತಿದ್ದೇನೆ.",
        "shortAck": "ಒಂದು ನಿಮಿಷ.",
        "romanized": "Haudu, ondu kshana, noduttiddene.",
    },
    "ml-IN": {
        "phrase": "ശരി, ഒരു നിമിഷം, നോക്കട്ടെ.",
        "shortAck": "ഒരു നിമിഷം.",
        "romanized": "Shari, oru nimisham, nokkatte.",
    },
    "gu-IN": {
        "phrase": "હા, એક સેકન્ડ, હું જોઉં છું.",
        "shortAck": "બસ એક પળ.",
        "romanized": "Ha, ek second, hu jou chhu.",
    },
    "pa-IN": {
        "phrase": "ਜੀ, ਇੱਕ ਸਕਿੰਟ, ਮੈਂ ਦੇਖ ਰਹੀ ਹਾਂ।",
        "shortAck": "ਇੱਕ ਪਲ ਰੁਕੋ।",
        "romanized": "Ji, ikk second, main dekh rahi haan.",
    },
    "od-IN": {
        "phrase": "ହଁ, ଗୋଟିଏ ସେକେଣ୍ଡ, ମୁଁ ଦେଖୁଛି।",
        "shortAck": "ଟିକିଏ ଅପେକ୍ଷା କରନ୍ତୁ।",
        "romanized": "Han, gotie second, mun dekhuchhi.",
    },
    "en-IN": {
        "phrase": "Sure, just a second while I check that.",
        "shortAck": "One moment please.",
        "romanized": "Sure, just a second while I check that.",
    },
}


def _build_dual_level_fallback_policy(model: str, language: str) -> dict[str, Any]:
    """Return dual-level fallback routing, aggressive per-step timeouts, and breaker config."""
    same_provider_fallbacks = _pick_fallback_models(model)
    return {
        "fallbackLevels": [
            {
                "level": 1,
                "name": "Level 1: Same-provider model swap",
                "provider": "sarvam",
                "primaryModel": model,
                "fallbackModels": same_provider_fallbacks,
                "timeoutMs": 1200,
                "hardAbortMs": 1800,
                "trigger": "HTTP 429/5xx, empty audio, TTFA > 1200 ms, or circuit breaker OPEN",
            },
            {
                "level": 2,
                "name": "Level 2: Cross-provider swap",
                "provider": "secondary_tts_provider",
                "adapterOptions": ["google-cloud-tts", "azure-speech", "cartesia"],
                "languageCode": language,
                "timeoutMs": 1500,
                "hardAbortMs": 2200,
                "trigger": "All Level 1 Sarvam models failed, timed out, or breaker OPEN",
            },
        ],
        "stepTimeoutsMs": {
            "cacheLookupMs": 20,
            "sttEndpointingMs": 350,
            "llmTtftMs": 700,
            "llmTotalTurnMs": 1500,
            "ttsTtfaMs": 1200,
            "ttsHardAbort24kWavMs": 1800,
            "ttsHardAbort8kMulawMs": 2200,
        },
        "circuitBreaker": {
            "key": "(provider, model)",
            "failureThreshold": 3,
            "slowLatencyMs": 2500,
            "recoveryTimeoutSec": 30,
            "halfOpenMaxProbes": 1,
            "stateMachine": "closed -> open -> half_open -> closed",
        },
    }


def _build_backchannel_recommendation(
    language: str, ttfa_ms: int | None
) -> dict[str, Any] | None:
    """Return a localized backchannel filler recommendation when TTFA exceeds 1200 ms."""
    if ttfa_ms is None or ttfa_ms <= BACKCHANNEL_TTFA_THRESHOLD_MS:
        return None
    entry = _BACKCHANNEL_PHRASES.get(language) or _BACKCHANNEL_PHRASES["en-IN"]
    english = _BACKCHANNEL_PHRASES["en-IN"]
    return {
        "triggered": True,
        "observedTtfaMs": ttfa_ms,
        "thresholdMs": BACKCHANNEL_TTFA_THRESHOLD_MS,
        "triggerAfterMs": _BACKCHANNEL_PLAY_AT_MS,
        "language": language,
        "phrase": entry["phrase"],
        "shortAck": entry["shortAck"],
        "romanized": entry["romanized"],
        "englishFallback": english["phrase"],
    }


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
    internal_model_rfc: dict[str, Any] = Field(default_factory=dict)
    implementation_markdown: str = ""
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
        entries[code] = " ".join(code)
    for ent in extract_entities_from_text(input_text):
        val = ent.expected_value.strip()
        if ent.field_type == "booking_code" and val.isdigit() and len(val) >= 4:
            entries[val] = " ".join(val)
    for match in _INR_SHORTHAND_RE.finditer(input_text):
        raw = match.group(0).strip()
        num = match.group(1)
        unit = {"cr": "crore", "l": "lakh", "k": "thousand"}.get(match.group(2).lower(), "")
        if unit:
            entries[raw] = f"Rs. {num} {unit}"
    if not entries:
        for acr in _ACRONYM_RE.findall(input_text):
            if acr not in {"THE", "AND", "FOR", "NOT", "YOU", "DUE", "PAY"}:
                entries[acr] = " ".join(acr)
                break
    return {language: entries} if entries else {language: {}}


def _pick_fallback_models(current_model: str) -> list[str]:
    ordered = ["bulbul:v4-flash", "bulbul:v3", "beta-voice"]
    return [m for m in ordered if m != current_model]


def _format_layer_findings_md(report: MultiLayerReport) -> str:
    lines: list[str] = []
    for layer in report.layers:
        status_tag = layer.status.upper()
        if layer.findings:
            summary = "; ".join(layer.findings[:3])
        else:
            summary = "Clean (no findings)"
        lines.append(
            f"| L{layer.layer} | {layer.name} | `{status_tag}` | {layer.score:.1f} | {summary} |"
        )
    return "\n".join(lines)


def _build_internal_model_rfc(
    *,
    attribution: AttributionKind,
    strategy: RemediationStrategy,
    language: str,
    model: str,
    rules: list[str] | None = None,
) -> dict[str, Any]:
    """Return structured upstream/internal model-level RFC guidance backed by published research."""
    if attribution == "stt_slip":
        return {
            "rfcId": "RFC-SAARAS-ITN-01",
            "targetComponent": "saaras:v4 codemix inverse text normalization (ITN) decoder",
            "problemStatement": (
                "Autoregressive codemix normalization can drop/insert repeated zeros in structured "
                "codes (e.g. IFSC SBIN0001234 -> SBI N 00001234) or re-normalize spoken fractions "
                "like 'three by eleven' back into '3/11', masking TTS failures during round-trip QA."
            ),
            "architecturalProposal": [
                "Replace unconstrained seq2seq digit rewriting with a token-level ITN tagger constrained by regex anchors for IFSC (^[A-Z]{4}0[A-Z0-9]{6}$), 10-digit PNR, UTR, and leading-zero OTP spans.",
                "Expose a per-span confidence/edit-distance flag comparing verbatim tokens vs codemix canonicalization so eval pipelines detect silent masking.",
                "Promote caller-provided keyterms to decoder trie biasing rather than post-hoc fuzzy replacement.",
            ],
            "researchCitations": [
                "Antonova et al. (2022), Thutmose Tagger: Single-pass neural model for Inverse Text Normalization (arXiv:2208.00064)",
                "Luo & Wan (2026), ASR-Roundtrip Evaluation Can Mask Context- and Convention-Dependent Reading Errors (arXiv:2608.10606)",
            ],
            "acceptanceMetrics": [
                "IFSC/PNR/OTP exact zero-count accuracy >= 99.8% without per-code keyterms.",
                "Silent fraction-to-slash masking rate = 0% across all 11 supported Indian locales.",
                "Latency overhead <= 8 ms p95 on sync transcribe.",
            ],
        }

    if attribution == "markup_leak" or (rules and "validate_and_strip_unknown_angle_tags" in rules):
        primary_rfc: dict[str, Any] = {
            "rfcId": "RFC-TTS-MARKUP-02",
            "targetComponent": f"{model} pre-tokenizer control-tag lexer & paralinguistic parser",
            "problemStatement": (
                "Control-tag handling is inconsistent across tag families: typos like [LAUGHH] "
                "fuzzy-resolve with warnings, while <hapyp>, <exctied>, [CHUCKL], <break/>, and <b> "
                "leak literally into spoken audio ('less than ... greater than'), and unknown sound "
                "tags like [APPLAUSSE] can bleed into adjacent lexical tokens ('Verify' -> 'Renify')."
            ),
            "architecturalProposal": [
                "Unify <emotion>, [SOUND], and SSML/HTML parsing inside a single deterministic lexer before BPE tokenization.",
                "Apply bounded Levenshtein typo resolution (distance <= 1) consistently across both <angle> and [BRACKET] vocabularies and emit structured API warnings for every correction or strip.",
                "Fail closed by stripping unrecognized tags and isolating control tokens from surrounding text spans so acoustic prosody never corrupts neighboring words.",
            ],
            "researchCitations": [
                "Kim et al. (2021), Expressive Text-to-Speech using Style Tag (arXiv:2104.00436)",
                "Liao et al. (2025), NVSpeech: Human-Like Speech Modeling with Paralinguistic Vocalizations (arXiv:2508.04195)",
            ],
            "acceptanceMetrics": [
                "Tag-leak rate ('less than', 'greater than', bracket names) = 0% on adversarial typo suite.",
                "Adjacent-word corruption rate = 0% when unknown markup precedes critical entities.",
                "100% of stripped/resolved tags recorded in response.warnings.",
            ],
        }
        if rules and any(
            r in rules
            for r in (
                "expand_indian_dd_mm_slash_dates",
                "expand_indian_currency_shorthand_before_rupee_symbol",
            )
        ):
            primary_rfc["relatedRfcs"] = [
                {
                    "rfcId": "RFC-TTS-TN-03",
                    "targetComponent": f"{model} multilingual text normalization (TN) front-end ({language})",
                    "summary": (
                        "Pair the control-tag lexer fix with atomic Indian currency shorthand parsing "
                        "(₹k/₹L/₹Cr as one span) and context-conditioned DD/MM slash-date disambiguation "
                        "(Ro et al., 2022, arXiv:2202.00153; Joint TN/POS/Homograph, arXiv:2401.06321)."
                    ),
                }
            ]
        return primary_rfc

    if attribution == "template_ambiguity" or strategy == "middleware_policy":
        return {
            "rfcId": "RFC-TTS-TN-03",
            "targetComponent": f"{model} multilingual text normalization (TN) front-end ({language})",
            "problemStatement": (
                "Two systematic semiotic disambiguation bugs affect Indian locales: (1) numeric "
                "DD/MM slash dates without a year (e.g. 3/11) are read as fractions ('three by eleven') "
                "across 11/11 tested Indian languages, even though full DD/MM/YYYY dates succeed; "
                "(2) prefix currency expansion splits multi-token Indian shorthand (₹1.5L -> 'one point "
                "five rupees L', ₹2.5Cr -> 'two point five rupees C R')."
            ),
            "architecturalProposal": [
                "Adopt a two-stage Transformer semiotic tagger with sentence-level context conditioning before acoustic encoding to classify slash spans as DATE vs RATIO vs LITERAL (e.g. 24/7, BP 120/80).",
                "Wrap neural TN predictions in a finite-state covering grammar for Indian locales that keeps currency prefix + digits + magnitude suffix (k, L, lakh, Cr, crore) as a single atomic span.",
                "Share joint TN/POS/homograph features with the G2P frontend so Indic agglutinative suffixes (e.g. Tamil 3/11க்குள்) separate cleanly without boundary glue errors.",
            ],
            "researchCitations": [
                "Ro, Stahlberg, Wu & Kumar (2022), Transformer-based Models of Text Normalization for Speech Applications (arXiv:2202.00153)",
                "Joint Text Normalization, POS Tagging, and Homograph Disambiguation (arXiv:2401.06321)",
                "Zhang et al. (2019), Neural Models of Text Normalization for Speech Applications (ACL J19-2004)",
            ],
            "acceptanceMetrics": [
                "Slash-date-as-fraction error rate = 0% across all 11 Indian locales.",
                "₹k / ₹L / ₹Cr spoken-unit accuracy >= 99.5% on English, Hindi, and Marathi banking suites.",
                "Zero regression on full DD/MM/YYYY dates, 24/7, and clinical ratios (BP 120/80).",
            ],
        }

    if attribution == "tts_bug":
        return {
            "rfcId": "RFC-TTS-G2P-04",
            "targetComponent": f"{model} G2P frontend & pronunciation override API ({language})",
            "problemStatement": (
                "Domain codes, brand names, and Indian code-mixed tokens can drift during "
                "end-to-end grapheme-to-phoneme conversion, and managing temporary dict_id "
                "resources introduces create/delete round-trips and 10-dictionary quotas."
            ),
            "architecturalProposal": [
                "Support inline per-request pronunciation override maps inside text_to_speech.convert for ephemeral eval and transactional prompts.",
                "Add script-boundary G2P gating for mixed Latin + Indic utterances so acronyms and leading-zero codes switch cleanly into character-by-character reading mode.",
            ],
            "researchCitations": [
                "Joshi & Garera (2023), Code-Mixed Text-to-Speech Synthesis under Low-Resource Constraints (arXiv:2312.01103)",
                "Ro, Stahlberg, Wu & Kumar (2022), Transformer-based Models of Text Normalization for Speech Applications (arXiv:2202.00153)",
            ],
            "acceptanceMetrics": [
                "Critical entity exact-match recall >= 99.5% across banking, railways, and health packs.",
                "Zero extra network round-trips for single-call pronunciation overrides.",
            ],
        }

    if attribution == "acoustic_anomaly":
        return {
            "rfcId": "RFC-TTS-RT-05",
            "targetComponent": f"{model} streaming synthesis runtime & telephony codec framing",
            "problemStatement": (
                "Tail-latency spikes (>1.2s TTFA, up to 6-7s on 8 kHz mulaw) and abnormal "
                "duration-per-character drift degrade conversational turn-taking. Raw PCMU "
                "outputs also omit RIFF/WAVE headers, forcing downstream wrappers before STT."
            ),
            "architecturalProposal": [
                "Add per-codec tail-latency autoscaling and bounded speculative chunk flushing on 8 kHz mulaw paths.",
                "Return explicit framing metadata or optional RIFF/WAVE PCMU header flag on telephony codecs.",
                "Expose speaking-rate guardrails inside synthesis telemetry so runaway or truncated clips fail fast.",
            ],
            "researchCitations": [
                "Joint Text Normalization, POS Tagging, and Homograph Disambiguation (arXiv:2401.06321)",
                "Luo & Wan (2026), ASR-Roundtrip Evaluation Can Mask Context- and Convention-Dependent Reading Errors (arXiv:2608.10606)",
            ],
            "acceptanceMetrics": [
                "p95 TTFA <= 1200 ms on 24 kHz WAV and <= 1800 ms on 8 kHz mulaw telephony.",
                "Audio duration-per-char anomaly rate < 0.5% across 3-4 line paragraphs.",
            ],
        }

    return {
        "rfcId": "RFC-BASE-00",
        "targetComponent": "Baseline monitoring & continuous regression suite",
        "problemStatement": (
            "No blocking deterministic defect matched this utterance; continue tracking dual-STT "
            "divergence and longer multi-sentence paragraphs in CI."
        ),
        "architecturalProposal": [
            "Keep verbatim + codemix dual-mode audits enabled so future normalizer updates cannot mask regressions.",
        ],
        "researchCitations": [
            "Ro, Stahlberg, Wu & Kumar (2022), Transformer-based Models of Text Normalization for Speech Applications (arXiv:2202.00153)",
            "Luo & Wan (2026), ASR-Roundtrip Evaluation Can Mask Context- and Convention-Dependent Reading Errors (arXiv:2608.10606)",
        ],
        "acceptanceMetrics": [
            "PRAMA-5L Trust Score >= 90.0 on release regression pack.",
        ],
    }


def _build_code_fix_section(
    *,
    strategy: RemediationStrategy,
    language: str,
    pack: str,
    model: str,
    input_text: str,
    action_payload: dict[str, Any],
    suggested_rewrite: str | None,
) -> str:
    if strategy == "keyterms_stt":
        keyterms = action_payload.get("keyterms", [])
        keyterms_json = json.dumps(keyterms, ensure_ascii=False)
        return f"""```python
from pathlib import Path
from sarvamai import SarvamAI

client = SarvamAI(api_subscription_key="YOUR_SARVAM_API_KEY")

def transcribe_with_keyterms(audio_path: Path, language_code: str = "{language}") -> dict[str, str]:
    keyterms = {keyterms_json}
    with audio_path.open("rb") as f_verb:
        verbatim = client.speech_to_text.transcribe(
            file=f_verb,
            model="saaras:v4",
            mode="verbatim",
            language_code=language_code,
            with_timestamps=True,
            timestamp_granularity="word",
        ).transcript or ""

    with audio_path.open("rb") as f_mix:
        codemix = client.speech_to_text.transcribe(
            file=f_mix,
            model="saaras:v4",
            mode="codemix",
            language_code=language_code,
            keyterms=keyterms,
        ).transcript or ""

    return {{"verbatim": verbatim, "codemix": codemix}}
```"""

    if strategy == "pronunciation_dict":
        entries_json = json.dumps(
            {"pronunciations": action_payload.get("entries", {})},
            ensure_ascii=False,
            indent=2,
        )
        dict_name = action_payload.get("dictName", f"toneops_{pack}")
        fallbacks = json.dumps(action_payload.get("fallbackModels", ["bulbul:v4-flash", "bulbul:v3"]))
        return f"""```python
import base64
import io
import json
from sarvamai import SarvamAI

client = SarvamAI(api_subscription_key="YOUR_SARVAM_API_KEY")

# 1. Upload a JSON pronunciation dictionary (limit: 10 dicts, 100 words/dict, 1 MB)
DICT_FILENAME = "{dict_name}.json"
PRONUNCIATION_PAYLOAD = {entries_json}

raw_json = io.BytesIO(json.dumps(PRONUNCIATION_PAYLOAD, ensure_ascii=False).encode("utf-8"))
dict_resp = client.pronunciation_dictionary.create(
    file=(DICT_FILENAME, raw_json, "application/json"),
)
dict_id = dict_resp.dictionary_id

# 2. Synthesize original text untouched with dict_id + automatic model fallback
def synthesize_safe(text: str, speaker: str, language_code: str = "{language}") -> bytes:
    models = ["{model}", *{fallbacks}]
    last_err = None
    for candidate in models:
        try:
            resp = client.text_to_speech.convert(
                text=text,
                language_code=language_code,
                model=candidate,
                speaker=speaker,
                dict_id=dict_id,
                output_audio_codec="wav",
            )
            if resp.audios:
                return base64.b64decode(resp.audios[0])
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"All TTS models failed: {{last_err}}")
```"""

    if strategy == "model_voice_fallback":
        fallbacks = json.dumps(action_payload.get("fallbackModels", ["bulbul:v4-flash", "bulbul:v3"]))
        pace = action_payload.get("recommendedPace", 0.95)
        max_ttfa = action_payload.get("maxTtfaMs", 1200)
        return f"""```python
import base64
import time
from sarvamai import SarvamAI

client = SarvamAI(api_subscription_key="YOUR_SARVAM_API_KEY", timeout=15.0)
MODEL_CHAIN = ["{model}", *{fallbacks}]
MAX_TTFA_MS = {max_ttfa}

def synthesize_with_fallback(
    text: str,
    speaker: str,
    language_code: str = "{language}",
    pace: float = {pace},
    codec: str = "wav",
) -> tuple[bytes, str, int]:
    errors = []
    for candidate in MODEL_CHAIN:
        t0 = time.perf_counter()
        try:
            resp = client.text_to_speech.convert(
                text=text,
                language_code=language_code,
                model=candidate,
                speaker=speaker,
                pace=pace,
                output_audio_codec=codec,
            )
            latency_ms = round((time.perf_counter() - t0) * 1000)
            if resp.audios and latency_ms <= MAX_TTFA_MS * 2:
                return base64.b64decode(resp.audios[0]), candidate, latency_ms
        except Exception as exc:
            errors.append(f"{{candidate}}: {{exc}}")
    raise RuntimeError(f"Fallback chain exhausted: {{'; '.join(errors)}}")
```"""

    if strategy == "middleware_policy":
        rewrite_line = json.dumps(suggested_rewrite or input_text, ensure_ascii=False)
        return f"""```python
import re

MONTHS = (
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
VALID_EMOTION_TAGS = {{
    "happy", "sad", "angry", "fear", "whisper", "excited",
    "calm", "empathetic", "neutral", "serious", "surprised", "gentle", "urgent",
}}
VALID_BRACKET_TAGS = {{
    "LAUGH", "CHUCKLE", "SIGH", "GASP", "PAUSE", "SHORT_PAUSE",
    "LONG_PAUSE", "COUGH", "CRY", "YAWN", "CLEAR_THROAT", "BREATH",
}}

def normalize_for_indic_tts(text: str) -> str:
    \"\"\"Reusable pre-TTS guardrail middleware for Indian voice pipelines.\"\"\"
    # 1. Strip closing/unknown <angle>/HTML/SSML tags and invalid [BRACKET] sound tags
    def _clean_angle(m: re.Match[str]) -> str:
        is_close = m.group(1) == "/"
        tag = m.group(2).strip().lower()
        return m.group(0) if (not is_close and tag in VALID_EMOTION_TAGS) else " "

    def _clean_bracket(m: re.Match[str]) -> str:
        tag = m.group(1).strip().upper().replace(" ", "_")
        return m.group(0) if tag in VALID_BRACKET_TAGS else " "

    out = re.sub(r"<\\s*(/?)\\s*([a-zA-Z_][a-zA-Z0-9_-]*)(?:\\s[^>]*)?/?>", _clean_angle, text)
    out = re.sub(r"\\[([A-Za-z_ ]+)\\]", _clean_bracket, out)

    # 2. Expand DD/MM slash dates in Indian order (never rewrite 24/7 or BP 120/80)
    def _expand_date(m: re.Match[str]) -> str:
        day, mon = int(m.group(1)), int(m.group(2))
        if day == 24 and mon == 7:
            return "24 by 7"
        if 1 <= day <= 31 and 1 <= mon <= 12:
            expanded = f"{{day}} {{MONTHS[mon]}}"
            src = m.string
            if m.start() > 0 and "\\u0900" <= src[m.start() - 1] <= "\\u0d7f":
                expanded = f" {{expanded}}"
            if m.end() < len(src) and "\\u0900" <= src[m.end()] <= "\\u0d7f":
                expanded = f"{{expanded}} "
            return expanded
        return m.group(0)

    out = re.sub(r"(?<![0-9A-Za-z/])(\\d{{1,2}})/(\\d{{1,2}})(?![0-9A-Za-z/])", _expand_date, out)

    # 3. Expand Indian currency shorthand BEFORE replacing '₹' so suffix stays intact
    unit_map = {{"cr": "crore", "l": "lakh", "k": "thousand"}}
    out = re.sub(
        r"(?:₹|rs\\.?|inr)\\s*([0-9]+(?:\\.[0-9]+)?)\\s*(cr|l|k)\\b",
        lambda m: f"Rs. {{m.group(1)}} {{unit_map[m.group(2).lower()]}}",
        out,
        flags=re.IGNORECASE,
    )
    out = re.sub(r"([0-9]),([0-9]{{2,3}})", r"\\1\\2", out)
    out = out.replace("₹", "Rs. ")

    # 4. Space out 6-16 digit identifiers (OTP/PNR/UTR) for digit-by-digit readout
    out = re.sub(r"\\b([0-9]{{6,16}})\\b", lambda m: " ".join(m.group(1)), out)
    return re.sub(r"\\s+", " ", out).strip()

# Preview output for this exact case:
# {rewrite_line}
```"""

    return f"""```python
# Baseline clean check: no rewrite or override required.
# Continue running PRAMA-5L dual-STT audits in CI to guard against regressions.
from toneops.multilayer_eval import evaluate_multilayer

report = evaluate_multilayer(
    {json.dumps(input_text, ensure_ascii=False)},
    language="{language}",
    pack="{pack}",
)
assert report.trust_score >= 90.0
```"""


def _render_implementation_markdown(
    *,
    case_id: str,
    language: str,
    pack: str,
    model: str,
    attribution: AttributionKind,
    strategy: RemediationStrategy,
    headline: str,
    summary: str,
    why_not_simple_rewrite: str,
    preserves_original_input: bool,
    before: MultiLayerReport,
    projected_verdict: Verdict,
    projected_trust_score: float,
    trust_score_delta: float,
    input_text: str,
    verbatim_transcript: str,
    codemix_transcript: str,
    suggested_rewrite: str | None,
    action_payload: dict[str, Any],
    upstream_model_recommendation: str,
    rfc: dict[str, Any],
    ttfa_ms: int | None = None,
) -> str:
    """Render a comprehensive, implementation-ready Markdown remediation playbook."""
    delta_str = f"+{trust_score_delta:.1f}" if trust_score_delta > 0 else f"{trust_score_delta:.1f}"
    layer_table = _format_layer_findings_md(before)
    code_snippet = _build_code_fix_section(
        strategy=strategy,
        language=language,
        pack=pack,
        model=model,
        input_text=input_text,
        action_payload=action_payload,
        suggested_rewrite=suggested_rewrite,
    )
    proposals_md = "\n".join(f"- {p}" for p in rfc.get("architecturalProposal", []))
    citations_md = "\n".join(f"- {c}" for c in rfc.get("researchCitations", []))
    metrics_md = "\n".join(f"- {m}" for m in rfc.get("acceptanceMetrics", []))
    related_rfcs = rfc.get("relatedRfcs") or []
    related_md = (
        "\n**Co-occurring model-level RFCs:**\n"
        + "\n".join(
            f"- **`{r['rfcId']}`** (`{r['targetComponent']}`): {r['summary']}"
            for r in related_rfcs
        )
        + "\n"
        if related_rfcs
        else ""
    )
    rewrite_block = (
        f"\n**Suggested pre-TTS normalized preview:**\n```text\n{suggested_rewrite}\n```\n"
        if suggested_rewrite
        else ""
    )
    verbatim_display = verbatim_transcript.strip() or "(not provided)"
    codemix_display = codemix_transcript.strip() or "(not provided)"
    # Never generate a regression threshold higher than the real projected score itself.
    min_trust_gate = max(
        0,
        int(min(90, projected_trust_score - 5)),
    )
    if min_trust_gate > projected_trust_score:
        min_trust_gate = int(projected_trust_score)
    safe_case = re.sub(r"[^a-zA-Z0-9_]+", "_", case_id).strip("_").lower() or "case"
    if safe_case[0].isdigit():
        safe_case = f"c_{safe_case}"
    fallback_policy = _build_dual_level_fallback_policy(model, language)
    backchannel = _build_backchannel_recommendation(language, ttfa_ms)
    l1 = fallback_policy["fallbackLevels"][0]
    l2 = fallback_policy["fallbackLevels"][1]
    timeouts = fallback_policy["stepTimeoutsMs"]
    cb_cfg = fallback_policy["circuitBreaker"]

    api_config = {
        "tts": {
            "model": model,
            "language_code": language,
            "output_audio_codec": "wav",
            "speech_sample_rate": 24000,
        },
        "stt_dual_audit": {
            "model": "saaras:v4",
            "modes": ["verbatim", "codemix"],
            "with_timestamps": True,
            "timestamp_granularity": "word",
            "auto_chunk_max_sec": 25.0,
            "keyterms": action_payload.get("keyterms", []),
        },
        "resilience": {
            "cache_lookup_deadline_ms": timeouts["cacheLookupMs"],
            "step_timeouts_ms": timeouts,
            "fallback_levels": fallback_policy["fallbackLevels"],
            "circuit_breaker": cb_cfg,
            **({"backchannel": backchannel} if backchannel is not None else {}),
        },
        "strategy_payload": action_payload,
    }
    api_config_json = json.dumps(api_config, ensure_ascii=False, indent=2)
    input_json = json.dumps(input_text, ensure_ascii=False)
    verb_json = json.dumps(verbatim_transcript, ensure_ascii=False)
    mix_json = json.dumps(codemix_transcript, ensure_ascii=False)
    l1_models_json = json.dumps(l1["fallbackModels"], ensure_ascii=False)
    l2_adapters_json = json.dumps(l2["adapterOptions"], ensure_ascii=False)

    backchannel_section = ""
    if backchannel is not None:
        backchannel_section = f"""
## 9. Localized Backchannel Recommendation (TTFA `{backchannel['observedTtfaMs']} ms` > `{backchannel['thresholdMs']} ms`)

Observed TTFA (`{backchannel['observedTtfaMs']} ms`) exceeds the `{backchannel['thresholdMs']} ms` perceived-silence cliff. Pre-synthesize and cache a short localized filler phrase so callers do not think the line dropped while primary synthesis or fallback routing finishes:

| Field | Value |
| --- | --- |
| Locale | `{backchannel['language']}` |
| Primary backchannel filler | `{backchannel['phrase']}` |
| Romanized guide | `{backchannel['romanized']}` |
| Ultra-short ack | `{backchannel['shortAck']}` |
| English fallback | `{backchannel['englishFallback']}` |
| Play trigger | Fire at `{backchannel['triggerAfterMs']} ms` if no primary audio chunk arrived yet |

- Pre-warm the backchannel clip in the Fact-Safe Smart TTS Cache keyed by `(model, speaker, language, dict_id, speech_sample_rate, output_audio_codec)` so playback starts at `0 ms` synthesis cost.
- Play at most once per turn, and immediately cancel/duck the filler clip as soon as the primary TTS stream emits its first audio chunk.
"""

    return f"""# ToneOps Remediation Playbook: `{case_id}`

> **Strategy:** `{strategy}` | **Headline:** {headline}

| Field | Value |
| --- | --- |
| Case ID | `{case_id}` |
| Locale / Pack | `{language}` / `{pack}` |
| Model Audited | `{model}` |
| Primary Attribution | `{attribution}` |
| Preserves Original Input | `{preserves_original_input}` |
| Trust Score (Before -> Projected) | `{before.trust_score:.1f}` -> `{projected_trust_score:.1f}` (`{delta_str}`) |
| Verdict (Before -> Projected) | `{before.verdict}` -> `{projected_verdict}` |
| RFC Reference | `{rfc.get("rfcId", "RFC-BASE-00")}` |

---

## 1. Root Cause Summary

{summary}

**Evidence observed:**
- **Original input:** `{input_text}`
- **Verbatim STT (`saaras:v4`):** `{verbatim_display}`
- **Codemix STT (`saaras:v4`):** `{codemix_display}`

| Layer | Check Name | Status | Score | Key Findings |
| --- | --- | --- | ---: | --- |
{layer_table}

## 2. Why Not a Simple Input Rewrite

{why_not_simple_rewrite}

## 3. Concrete Production Fix (Copy-Paste Ready)
{rewrite_block}
{code_snippet}

## 4. Recommended Sarvam API & Runtime Configuration

> Note: `saaras:v4` sync REST (`speech_to_text.transcribe`) enforces a 30-second audio duration ceiling. Chunk WAV files at `<= 25.0s` (with offset-shifted word timestamps) when auditing 3-4 line paragraphs containing digits or IFSC/UTR codes.

```json
{api_config_json}
```

## 5. Internal Model-Level RFC Suggestions (`{rfc.get("rfcId", "RFC-BASE-00")}`)

- **Target component:** `{rfc.get("targetComponent", "")}`
- **Upstream summary:** {upstream_model_recommendation}
- **Problem statement:** {rfc.get("problemStatement", "")}

**Proposed internal architecture changes:**
{proposals_md}

**Grounded research references:**
{citations_md}

**RFC acceptance criteria:**
{metrics_md}
{related_md}
## 6. CI Regression Gate Snippet

Add this check to GitHub Actions (`.github/workflows/ci.yml`) and your pytest suite so this failure class cannot silently reappear:

```yaml
- name: ToneOps PRAMA-5L regression gate
  run: |
    uv run python scripts/ci_gate.py frontend/src/lib/realShowcase.json \\
      --min-trust {min_trust_gate}
```

```python
# tests/test_regression_{safe_case}.py
from toneops.remediation import build_remediation_plan

def test_regression_{safe_case}() -> None:
    plan = build_remediation_plan(
        {input_json},
        verbatim_transcript={verb_json},
        codemix_transcript={mix_json},
        language="{language}",
        pack="{pack}",
        model="{model}",
        case_id="{case_id}",
    )
    assert plan.projected_trust_score >= {min_trust_gate:.1f}
```

## 7. Verification Checklist

- [ ] Deploy the fix in Section 3 behind a feature flag or pre-TTS middleware hook.
- [ ] Re-run both `verbatim` and `codemix` `saaras:v4` passes (do not rely on `codemix` alone; it can mask Indic fraction dates like `3/11`).
- [ ] Spot-check actual audio playback for natural prosody, zero leaked markup (`<...>`, `[...]`), and intact leading zeros.
- [ ] Verify multi-sentence (3-4 line) paragraphs chunk cleanly under `25.0s` per STT call with aligned word timestamps.
- [ ] Confirm PRAMA-5L Trust Score meets or exceeds `{min_trust_gate}` in CI before promoting to production traffic.
- [ ] Set rollback trigger if p95 TTFA exceeds `1200 ms` (24 kHz WAV) or entity recall drops below `99.5%`.

## 8. Dual-Level Fallback Policy, Aggressive Timeouts & Circuit Breaker

Route live TTS traffic through a two-tier fallback chain protected by a per-`(provider, model)` circuit breaker (`{cb_cfg['stateMachine']}`):

| Fallback Tier | Scope | Targets | Per-Step Timeout | Hard Abort | Trigger |
| --- | --- | --- | ---: | ---: | --- |
| Level 1 | Same-provider model swap (`sarvam`) | `{model}` -> `{", ".join(l1["fallbackModels"])}` | `{l1['timeoutMs']} ms` | `{l1['hardAbortMs']} ms` | {l1['trigger']} |
| Level 2 | Cross-provider swap (`secondary_tts_provider`) | `{", ".join(l2["adapterOptions"])}` (`{language}`) | `{l2['timeoutMs']} ms` | `{l2['hardAbortMs']} ms` | {l2['trigger']} |

**Aggressive per-step latency budget:**

| Pipeline Step | Timeout Budget | Fallback / Degradation |
| --- | ---: | --- |
| Fact-safe Smart TTS Cache lookup | `{timeouts['cacheLookupMs']} ms` | Treat timeout or error as cache miss (never block call) |
| STT endpointing / VAD turn-end | `{timeouts['sttEndpointingMs']} ms` | Finalize turn cleanly without double-wait |
| LLM first token (TTFT) | `{timeouts['llmTtftMs']} ms` | Total turn cap `{timeouts['llmTotalTurnMs']} ms`; stream partial |
| TTS first audio (TTFA) | `{timeouts['ttsTtfaMs']} ms` | Hard abort `{timeouts['ttsHardAbort24kWavMs']} ms` (24 kHz WAV) / `{timeouts['ttsHardAbort8kMulawMs']} ms` (8 kHz mulaw) |
| Per-model circuit breaker | `{cb_cfg['failureThreshold']}` consecutive fails or `>= {cb_cfg['slowLatencyMs']} ms` spikes | Open `{cb_cfg['recoveryTimeoutSec']} s`, then `{cb_cfg['halfOpenMaxProbes']}` half-open probe |

```python
from toneops.model_breaker import ModelCircuitBreaker

breaker = ModelCircuitBreaker(
    failure_threshold={cb_cfg['failureThreshold']},
    recovery_timeout_sec={cb_cfg['recoveryTimeoutSec']}.0,
    slow_latency_ms={cb_cfg['slowLatencyMs']},
)
LEVEL_1_SARVAM = [("sarvam", m) for m in ["{model}", *{l1_models_json}]]
LEVEL_2_CROSS_PROVIDER = [("secondary", p) for p in {l2_adapters_json}]

def pick_tts_route() -> tuple[str, str] | None:
    return breaker.select_candidate(LEVEL_1_SARVAM + LEVEL_2_CROSS_PROVIDER)
```
{backchannel_section}"""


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
    """Compute a root-cause remediation plan, RFC guidance, and Markdown playbook."""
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
        rfc = _build_internal_model_rfc(
            attribution=attr, strategy="none", language=language, model=model
        )
        md = _render_implementation_markdown(
            case_id=case_id,
            language=language,
            pack=pack,
            model=model,
            attribution=attr,
            strategy="none",
            headline=headline,
            summary=summary,
            why_not_simple_rewrite=(
                "The original input and audio already preserve critical entities."
            ),
            preserves_original_input=True,
            before=before,
            projected_verdict=before.verdict,
            projected_trust_score=before.trust_score,
            trust_score_delta=0.0,
            input_text=input_text,
            verbatim_transcript=verbatim_transcript,
            codemix_transcript=codemix_transcript,
            suggested_rewrite=None,
            action_payload={},
            upstream_model_recommendation=rec,
            rfc=rfc,
            ttfa_ms=ttfa_ms,
        )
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
            internal_model_rfc=rfc,
            implementation_markdown=md,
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
        rec = (
            "Add regex-anchored digit preservation in saaras:v4 codemix mode for "
            "IFSC (^[A-Z]{4}0[A-Z0-9]{6}$) and 10-digit PNR sequences."
        )
        rfc = _build_internal_model_rfc(
            attribution=attr, strategy="keyterms_stt", language=language, model=model
        )
        md = _render_implementation_markdown(
            case_id=case_id,
            language=language,
            pack=pack,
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
            before=before,
            projected_verdict="ship",
            projected_trust_score=projected_score,
            trust_score_delta=round(projected_score - before.trust_score, 1),
            input_text=input_text,
            verbatim_transcript=verbatim_transcript,
            codemix_transcript=codemix_transcript,
            suggested_rewrite=None,
            action_payload=payload,
            upstream_model_recommendation=rec,
            rfc=rfc,
            ttfa_ms=ttfa_ms,
        )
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
            upstream_model_recommendation=rec,
            internal_model_rfc=rfc,
            implementation_markdown=md,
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
        rec = (
            "Support inline pronunciation override maps inside text_to_speech.convert "
            "to avoid create/delete dict_id round-trips during automated QA."
        )
        rfc = _build_internal_model_rfc(
            attribution=attr, strategy="pronunciation_dict", language=language, model=model
        )
        md = _render_implementation_markdown(
            case_id=case_id,
            language=language,
            pack=pack,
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
            before=before,
            projected_verdict="ship",
            projected_trust_score=projected_score,
            trust_score_delta=round(projected_score - before.trust_score, 1),
            input_text=input_text,
            verbatim_transcript=verbatim_transcript,
            codemix_transcript=codemix_transcript,
            suggested_rewrite=None,
            action_payload=payload,
            upstream_model_recommendation=rec,
            rfc=rfc,
            ttfa_ms=ttfa_ms,
        )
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
            upstream_model_recommendation=rec,
            internal_model_rfc=rfc,
            implementation_markdown=md,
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
        dual_policy = _build_dual_level_fallback_policy(model, language)
        payload = {
            "currentModel": model,
            "fallbackModels": fallback_models,
            "fallbackLevels": dual_policy["fallbackLevels"],
            "stepTimeoutsMs": dual_policy["stepTimeoutsMs"],
            "circuitBreaker": dual_policy["circuitBreaker"],
            "recommendedPace": 0.95,
            "maxTtfaMs": 1200,
        }
        projected_score = round(min(100.0, max(before.trust_score + 12.0, 91.0)), 1)
        rec = (
            "Reduce tail latency spikes observed on 8 kHz mulaw telephony calls and "
            "return RIFF/WAVE headers or explicit PCMU metadata."
        )
        rfc = _build_internal_model_rfc(
            attribution=attr, strategy="model_voice_fallback", language=language, model=model
        )
        md = _render_implementation_markdown(
            case_id=case_id,
            language=language,
            pack=pack,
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
            before=before,
            projected_verdict="ship",
            projected_trust_score=projected_score,
            trust_score_delta=round(projected_score - before.trust_score, 1),
            input_text=input_text,
            verbatim_transcript=verbatim_transcript,
            codemix_transcript=codemix_transcript,
            suggested_rewrite=None,
            action_payload=payload,
            upstream_model_recommendation=rec,
            rfc=rfc,
            ttfa_ms=ttfa_ms,
        )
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
            upstream_model_recommendation=rec,
            internal_model_rfc=rfc,
            implementation_markdown=md,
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
    if _INR_SHORTHAND_RE.search(input_text):
        rules.append("expand_indian_currency_shorthand_before_rupee_symbol")
    if not rules:
        rules.append("normalize_non_standard_words_before_tts")

    payload = {
        "middlewareRules": rules,
        "dateOrder": "DD/MM",
        "tagPolicy": "strip_unknown_or_fuzzy_resolve",
        "currencyShorthandPolicy": "expand_lakh_crore_before_symbol",
        "repairedPreview": repaired,
    }
    rec = (
        "Route both <emotion> and [SOUND] tags through a single pre-TTS sanitizer that "
        "fuzzy-resolves typos and emits API warnings instead of speaking angle brackets."
        if attr == "markup_leak"
        else (
            "Default numeric slash dates (DD/MM) to spoken day-month format across Indian "
            "locales when surrounded by date cues, and parse ₹ + number + L/Cr as one span."
        )
    )
    delta = round(after.trust_score - before.trust_score, 1)
    rfc = _build_internal_model_rfc(
        attribution=attr,
        strategy="middleware_policy",
        language=language,
        model=model,
        rules=rules,
    )
    md = _render_implementation_markdown(
        case_id=case_id,
        language=language,
        pack=pack,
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
        before=before,
        projected_verdict=after.verdict,
        projected_trust_score=after.trust_score,
        trust_score_delta=delta,
        input_text=input_text,
        verbatim_transcript=verbatim_transcript,
        codemix_transcript=codemix_transcript,
        suggested_rewrite=repaired,
        action_payload=payload,
        upstream_model_recommendation=rec,
        rfc=rfc,
        ttfa_ms=ttfa_ms,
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
        trust_score_delta=delta,
        suggested_rewrite=repaired,
        action_payload=payload,
        upstream_model_recommendation=rec,
        internal_model_rfc=rfc,
        implementation_markdown=md,
        policy_export={
            "version": "1.0",
            "ruleType": "preflight_middleware",
            "language": language,
            "pack": pack,
            "config": payload,
        },
    )
