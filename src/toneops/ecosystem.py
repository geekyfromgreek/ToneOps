"""Sarvam ecosystem catalog and live utility wrappers for Translate, Dictate, and Doc AI."""

from typing import Any

from sarvamai import SarvamAI

from toneops.schemas import EcosystemProduct

SARVAM_ECOSYSTEM_PRODUCTS: list[EcosystemProduct] = [
    EcosystemProduct(
        id="bulbul",
        name="Bulbul",
        category="Speech Synthesis",
        status="live_api",
        sdk_surface="client.text_to_speech + pronunciation_dictionary",
        role_in_toneops="Synthesizes multilingual test packs and applies dict_id overrides.",
    ),
    EcosystemProduct(
        id="saaras",
        name="Saaras",
        category="Speech Recognition",
        status="live_api",
        sdk_surface="client.speech_to_text (verbatim + codemix)",
        role_in_toneops="Dual STT audit with verified word timestamps and INR normalization.",
    ),
    EcosystemProduct(
        id="sarvam_105b",
        name="Sarvam 105B",
        category="Reasoning LLM",
        status="live_api",
        sdk_surface="client.chat_completion",
        role_in_toneops="Proposes spoken rewrites and repair notes inside a 1-retry cap.",
    ),
    EcosystemProduct(
        id="mayura_translate",
        name="Mayura / Sarvam Translate",
        category="Translation",
        status="live_api",
        sdk_surface="client.text.translate (mayura:v1 / sarvam-translate:v1)",
        role_in_toneops="Converts prompts across 11 Indian locales in code-mixed spoken form.",
    ),
    EcosystemProduct(
        id="dictate",
        name="Dictate",
        category="Voice Input",
        status="live_api",
        sdk_surface="client.dictate.transcribe",
        role_in_toneops="Transcribes spoken reviewer prompts and voice bug notes.",
    ),
    EcosystemProduct(
        id="document_ai",
        name="Document AI",
        category="Document Parsing",
        status="live_api",
        sdk_surface="client.doc_ai.get_capabilities / parse / extract",
        role_in_toneops="Extracts amounts, PNRs, and dosages from invoices or prescriptions.",
    ),
    EcosystemProduct(
        id="voice_agents",
        name="Voice Agents",
        category="Target System",
        status="target_audited",
        sdk_surface="Evaluated through ToneOps guardrail harness",
        role_in_toneops="Primary production system guarded by entity checks before release.",
    ),
    EcosystemProduct(
        id="token_factory",
        name="Token Factory",
        category="Inference Platform",
        status="live_api",
        sdk_surface="GET /v1/platform/token-telemetry",
        role_in_toneops="Live batch eval throughput, daily cap headroom, and cost/case telemetry.",
    ),
    EcosystemProduct(
        id="sarvam_prism",
        name="Sarvam Prism",
        category="Observability",
        status="live_api",
        sdk_surface="GET /v1/platform/traces",
        role_in_toneops="Exports structured per-case traces with latency, WER, F1, and verdicts.",
    ),
    EcosystemProduct(
        id="content_studio",
        name="Content Studio",
        category="Media Workflows",
        status="live_api",
        sdk_surface="GET /v1/platform/assets",
        role_in_toneops="Live QA gate catalog over all synthesized multilingual WAV assets.",
    ),
    EcosystemProduct(
        id="cowork",
        name="Cowork",
        category="Collaboration",
        status="live_api",
        sdk_surface="GET /v1/platform/triage-queue",
        role_in_toneops="Live team review queue surfacing flagged and unreviewed voice bugs.",
    ),
]


def _make_client(api_key: str, timeout_sec: float) -> SarvamAI:
    return SarvamAI(api_subscription_key=api_key, timeout=timeout_sec)


def run_translate(
    api_key: str,
    *,
    timeout_sec: float,
    text: str,
    source_language_code: str,
    target_language_code: str,
    model: str,
    mode: str,
    output_script: str,
    numerals_format: str,
) -> dict[str, Any]:
    """Call Sarvam Mayura / Sarvam Translate with exact SDK parameters."""
    client = _make_client(api_key, timeout_sec)
    resp = client.text.translate(
        input=text,
        source_language_code=source_language_code,
        target_language_code=target_language_code,
        model=model,
        mode=mode,
        output_script=output_script,
        numerals_format=numerals_format,
    )
    return {
        "translated_text": resp.translated_text,
        "source_language_code": resp.source_language_code,
        "target_language_code": target_language_code,
        "model": model,
        "request_id": getattr(resp, "request_id", None),
    }


def run_identify_language(
    api_key: str,
    *,
    timeout_sec: float,
    text: str,
) -> dict[str, Any]:
    """Call Sarvam language identification."""
    client = _make_client(api_key, timeout_sec)
    resp = client.text.identify_language(input=text)
    return {
        "language_code": resp.language_code,
        "script_code": getattr(resp, "script_code", None),
        "request_id": getattr(resp, "request_id", None),
    }


def fetch_doc_ai_capabilities(api_key: str, *, timeout_sec: float) -> dict[str, Any]:
    """Inspect Document AI capabilities supported on this Sarvam account."""
    client = _make_client(api_key, timeout_sec)
    resp = client.doc_ai.get_capabilities()
    if hasattr(resp, "model_dump"):
        return resp.model_dump()
    return {"raw": str(resp)}


def run_doc_ai_parse(
    api_key: str,
    *,
    timeout_sec: float,
    filename: str,
    content: bytes,
    language: str = "en-IN",
    output_format: str = "md",
) -> dict[str, Any]:
    """Start a Document AI parse job for an uploaded PDF or document image."""
    client = _make_client(api_key, timeout_sec)
    resp = client.doc_ai.parse(
        file=[(filename, content)],
        language=language,
        output_format=output_format,  # type: ignore[arg-type]
    )
    if hasattr(resp, "model_dump"):
        return resp.model_dump()
    return {"raw": str(resp)}


def create_document_translation_job(
    api_key: str,
    *,
    timeout_sec: float,
    source_language_code: str,
    target_language_codes: list[str],
    original_filename: str,
    job_name: str | None = None,
) -> dict[str, Any]:
    """Create a Sarvam Document Translation job across up to 22 scheduled Indian languages."""
    client = _make_client(api_key, timeout_sec)
    kwargs: dict[str, Any] = {
        "source_language_code": source_language_code,
        "target_language_codes": target_language_codes,
        "original_filename": original_filename,
    }
    if job_name:
        kwargs["job_name"] = job_name
    resp = client.document_translation.create(**kwargs)
    return resp.model_dump() if hasattr(resp, "model_dump") else {"raw": str(resp)}


def create_dubbing_qa_job(
    api_key: str,
    *,
    timeout_sec: float,
    source_language_code: str,
    target_language_codes: list[str],
    job_name: str | None = None,
    export_options: list[str] | None = None,
) -> dict[str, Any]:
    """Create a Sarvam Dubbing job for multilingual audio QA and entity-drift auditing."""
    client = _make_client(api_key, timeout_sec)
    kwargs: dict[str, Any] = {
        "source_language_code": source_language_code,
        "target_language_codes": target_language_codes,
    }
    if job_name:
        kwargs["job_name"] = job_name
    if export_options:
        kwargs["export_options"] = export_options
    resp = client.dubbing.create(**kwargs)
    return resp.model_dump() if hasattr(resp, "model_dump") else {"raw": str(resp)}


def list_cloned_voices(
    api_key: str,
    *,
    timeout_sec: float,
    search: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    """List cloned voices via Sarvam Voice Cloning for voice-agent regression testing."""
    client = _make_client(api_key, timeout_sec)
    resp = client.voice_cloning.list_voices(search=search, limit=limit)
    return resp.model_dump() if hasattr(resp, "model_dump") else {"raw": str(resp)}


def detect_audio_watermark(
    api_key: str,
    *,
    timeout_sec: float,
    filename: str,
    content: bytes,
) -> dict[str, Any]:
    """Detect synthetic audio watermarks via Sarvam Voice Cloning as a safety guardrail."""
    client = _make_client(api_key, timeout_sec)
    resp = client.voice_cloning.detect_watermark(file=(filename, content))
    return resp.model_dump() if hasattr(resp, "model_dump") else {"raw": str(resp)}


def run_decision_audit(
    api_key: str,
    *,
    timeout_sec: float,
    model: str,
    state: dict[str, Any] | str,
    questions: dict[str, Any],
) -> dict[str, Any]:
    """Evaluate structured guardrail questions via Sarvam Decisions (client.decisions.create)."""
    client = _make_client(api_key, timeout_sec)
    resp = client.decisions.create(model=model, state=state, questions=questions)
    return resp.model_dump() if hasattr(resp, "model_dump") else {"raw": str(resp)}


def run_dictate_file(
    api_key: str,
    *,
    timeout_sec: float,
    filename: str,
    content: bytes,
    language_code: str | None = None,
) -> dict[str, Any]:
    """Transcribe a reviewer audio note using Sarvam Dictate."""
    client = _make_client(api_key, timeout_sec)
    kwargs: dict[str, Any] = {"file": (filename, content)}
    if language_code:
        kwargs["language_code"] = language_code
    resp = client.dictate.transcribe(**kwargs)
    return {
        "transcript": getattr(resp, "transcript", "") or getattr(resp, "text", ""),
        "language_code": getattr(resp, "language_code", language_code),
        "request_id": getattr(resp, "request_id", None),
    }
