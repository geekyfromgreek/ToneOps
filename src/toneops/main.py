"""FastAPI backend for ToneOps with live Sarvam evaluation & one-retry repair."""

import asyncio
import hashlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Annotated
from uuid import uuid4

import httpx
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import SecretStr

from toneops.cache import VoiceEvalCache, make_cache_key
from toneops.checkers import extract_entities_from_text
from toneops.config import Settings, get_settings
from toneops.credit_breaker import CreditBreaker, CreditCapExceededError, estimate_tts_credits
from toneops.ecosystem import (
    SARVAM_ECOSYSTEM_PRODUCTS,
    fetch_doc_ai_capabilities,
    run_dictate_file,
    run_doc_ai_parse,
    run_identify_language,
    run_translate,
)
from toneops.external_audit import (
    ExternalAuditSecurityError,
    fetch_audio_from_webhook,
    validate_audio_bytes,
)
from toneops.model_breaker import ModelCircuitBreaker
from toneops.multilayer_eval import (
    LintReport,
    LintRequest,
    MultiLayerReport,
    MultiLayerRequest,
    evaluate_multilayer,
    get_methodology_summary,
    lint_input,
)
from toneops.packs import DEFAULT_PACK_CASES, EvalCaseSpec, list_packs_summary, select_cases
from toneops.pipeline import (
    AUDIO_ROOT,
    LiveSarvamVoiceClient,
    SarvamVoiceClient,
    TranscriptionResult,
    deterministic_rewrite_fallback,
    evaluate_case,
    repair_case_once,
)
from toneops.remediation import RemediationRequest, build_remediation_plan
from toneops.schemas import (
    SPEAKERS_BY_MODEL,
    BenchmarkRun,
    CaseEvaluation,
    CreateRunRequest,
    CreditStatusResponse,
    DictateToolResponse,
    EcosystemProduct,
    HealthResponse,
    HumanReviewRequest,
    LanguageIdentifyRequest,
    LanguageIdentifyResponse,
    ScorecardSummary,
    TranslateRequest,
    TranslateResponse,
    WordTimestamp,
)
from toneops.store import ToneOpsStore
from toneops.tracing import ToneOpsTracer
from toneops.workflows import (
    build_dictate_to_test_result,
    build_doc_test_candidates,
    pick_speaker_for_model,
)

_SPEC_BY_CASE_ID: dict[str, EvalCaseSpec] = {spec.case_id: spec for spec in DEFAULT_PACK_CASES}


def create_app(
    settings: Settings | None = None,
    voice_client: SarvamVoiceClient | None = None,
    audio_root: Path | None = None,
) -> FastAPI:
    """Create and configure the ToneOps FastAPI application."""
    cfg = settings or get_settings()
    breaker = CreditBreaker(
        session_cap=cfg.effective_session_credit_cap(),
        total_budget=cfg.total_credit_budget,
    )
    resolved_audio_root = (audio_root or AUDIO_ROOT).resolve()
    db_path = resolved_audio_root.parent / "toneops.db"
    persistence = ToneOpsStore(db_path)
    runs_store, run_meta = persistence.load_all()
    cache = VoiceEvalCache(
        redis_url=cfg.redis_url,
        lookup_deadline_ms=cfg.cache_lookup_deadline_ms,
    )
    model_breaker = ModelCircuitBreaker()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        _app.state.settings = cfg
        _app.state.credit_breaker = breaker
        _app.state.runs_store = runs_store
        _app.state.run_meta = run_meta
        _app.state.voice_client = voice_client
        _app.state.audio_root = resolved_audio_root
        _app.state.cache = cache
        _app.state.model_breaker = model_breaker

        ping_task: asyncio.Task[None] | None = None
        if cfg.keepalive_url.strip():
            target = f"{cfg.keepalive_url.rstrip('/')}/health"
            interval = cfg.keepalive_interval_sec
            log = logging.getLogger(__name__)

            async def _keepalive_loop() -> None:
                async with httpx.AsyncClient(timeout=15.0) as http:
                    while True:
                        await asyncio.sleep(interval)
                        try:
                            resp = await http.get(target)
                            log.info("keepalive ping %s -> %s", target, resp.status_code)
                        except httpx.HTTPError as exc:
                            log.warning("keepalive ping failed for %s: %s", target, exc)

            ping_task = asyncio.create_task(_keepalive_loop())

        try:
            yield
        finally:
            if ping_task is not None:
                ping_task.cancel()
                with suppress(asyncio.CancelledError):
                    await ping_task

    app = FastAPI(
        title=cfg.app_name,
        version="0.2.0",
        description="Voice agent evaluation harness and guardrails API.",
        lifespan=lifespan,
    )

    # Populate state eagerly so TestClient works even without entering lifespan.
    app.state.settings = cfg
    app.state.credit_breaker = breaker
    app.state.runs_store = runs_store
    app.state.run_meta = run_meta
    app.state.voice_client = voice_client
    app.state.audio_root = resolved_audio_root
    app.state.cache = cache
    app.state.model_breaker = model_breaker
    app.state.tracer = ToneOpsTracer()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(CreditCapExceededError)
    async def credit_cap_handler(_request: Request, exc: CreditCapExceededError) -> JSONResponse:
        return JSONResponse(
            status_code=402,
            content={
                "error": "credit_cap_exceeded",
                "message": str(exc),
                "scope": exc.scope,
                "requested": exc.requested,
                "used": exc.used,
                "cap": exc.cap,
            },
        )

    def get_app_settings(request: Request) -> Settings:
        return request.app.state.settings

    def get_credit_breaker(request: Request) -> CreditBreaker:
        return request.app.state.credit_breaker

    def get_runs_store(request: Request) -> dict[str, BenchmarkRun]:
        return request.app.state.runs_store

    def get_or_create_voice_client(request: Request) -> SarvamVoiceClient:
        injected = request.app.state.voice_client
        if injected is not None:
            return injected
        app_cfg: Settings = request.app.state.settings
        client = LiveSarvamVoiceClient(
            api_key=app_cfg.get_sarvam_key(),
            timeout_sec=app_cfg.sarvam_timeout_sec,
            stt_model=app_cfg.default_stt_model,
            llm_model=app_cfg.default_llm_model,
            model_resolver=app_cfg.resolve_tts_model,
        )
        request.app.state.voice_client = client
        return client

    def _transcribe_dual_cached(
        *,
        request: Request,
        audio_bytes: bytes,
        audio_path: Path,
        language: str,
    ) -> tuple[TranscriptionResult, bool]:
        """Run dual STT through `app.state.cache` keyed by audio SHA-256 + language + model."""
        eval_cache: VoiceEvalCache = request.app.state.cache
        app_cfg: Settings = request.app.state.settings
        audio_sha = hashlib.sha256(audio_bytes).hexdigest()
        stt_key = make_cache_key(
            kind="stt",
            text=audio_sha,
            language=language,
            model=app_cfg.default_stt_model,
            mode="dual",
        )
        cached = eval_cache.get_json(stt_key)
        if isinstance(cached, dict) and "verbatim" in cached and "codemix" in cached:
            raw_ts = cached.get("word_timestamps")
            parsed_ts = (
                [WordTimestamp.model_validate(item) for item in raw_ts]
                if isinstance(raw_ts, list)
                else None
            )
            return (
                TranscriptionResult(
                    verbatim=str(cached["verbatim"]),
                    codemix=str(cached["codemix"]),
                    word_timestamps=parsed_ts,
                ),
                True,
            )

        client = get_or_create_voice_client(request)
        stt = client.transcribe_dual(audio_path=audio_path, language_code=language)
        eval_cache.set_json(
            stt_key,
            {
                "verbatim": stt.verbatim,
                "codemix": stt.codemix,
                "word_timestamps": (
                    [ts.model_dump() for ts in stt.word_timestamps]
                    if stt.word_timestamps
                    else None
                ),
            },
        )
        return stt, False

    SettingsDep = Annotated[Settings, Depends(get_app_settings)]
    BreakerDep = Annotated[CreditBreaker, Depends(get_credit_breaker)]
    StoreDep = Annotated[dict[str, BenchmarkRun], Depends(get_runs_store)]

    @app.get("/", tags=["system"])
    async def root() -> dict[str, str]:
        return {
            "service": cfg.app_name,
            "status": "ok",
            "health": "/health",
            "docs": "/docs",
            "packs": "/v1/packs",
            "runs": "/v1/runs",
        }

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    async def health(app_cfg: SettingsDep, cb: BreakerDep) -> HealthResponse:
        snap = cb.snapshot()
        return HealthResponse(
            app=app_cfg.app_name,
            env=app_cfg.app_env,
            sarvam_key_configured=app_cfg.has_sarvam_key(),
            beta_voice_configured=app_cfg.has_beta_voice(),
            session_credit_cap=float(snap["session_cap"]),
            session_credits_used=float(snap["session_used"]),
            hackathon_day=app_cfg.hackathon_day(),
            daily_credit_cap=app_cfg.daily_credit_cap,
            sample_data_mode=False,
        )

    @app.get("/v1/credits", response_model=CreditStatusResponse, tags=["credits"])
    async def credit_status(app_cfg: SettingsDep, cb: BreakerDep) -> CreditStatusResponse:
        snap = cb.snapshot()
        return CreditStatusResponse(
            **snap,
            hackathon_day=app_cfg.hackathon_day(),
            daily_credit_cap=app_cfg.daily_credit_cap,
        )

    @app.get("/v1/cache/stats", tags=["eval"])
    async def cache_stats(request: Request) -> dict[str, object]:
        """Return Redis / memory fallback cache statistics."""
        eval_cache: VoiceEvalCache = request.app.state.cache
        return eval_cache.stats()

    @app.get("/v1/tracing/stats", tags=["eval"])
    async def tracing_stats(request: Request) -> dict[str, object]:
        """Return optional Langfuse tracer status and recorded event count."""
        tracer: ToneOpsTracer = request.app.state.tracer
        return tracer.stats()

    @app.post("/v1/eval/multilayer", response_model=MultiLayerReport, tags=["eval"])
    async def run_multilayer_eval(payload: MultiLayerRequest, request: Request) -> MultiLayerReport:
        """Run the deterministic 5-layer PRAMA-5L evaluation harness."""
        report = evaluate_multilayer(
            payload.input_text,
            verbatim_transcript=payload.verbatim_transcript,
            codemix_transcript=payload.codemix_transcript,
            ttfa_ms=payload.ttfa_ms,
            duration_sec=payload.duration_sec,
            language=payload.language,
            pack=payload.pack,
            word_timestamps=payload.word_timestamps,
        )
        tracer: ToneOpsTracer = request.app.state.tracer
        tracer.record_eval(
            trace_id=f"ml-{uuid4().hex[:10]}",
            case_id="MULTILAYER",
            model="prama-5l",
            language=payload.language,
            verdict=report.verdict,
            trust_score=report.trust_score,
            attribution=report.primary_attribution,
            ttfa_ms=payload.ttfa_ms,
        )
        return report

    @app.post("/v1/remediate", tags=["eval"])
    async def run_remediation_plan(
        payload: RemediationRequest,
        request: Request,
    ) -> dict[str, object]:
        """Return a root-cause remediation plan beyond simple input rewriting (zero-credit)."""
        input_text = payload.input_text.strip()
        if not input_text:
            raise HTTPException(status_code=422, detail="Provide inputText to remediate.")

        plan = build_remediation_plan(
            input_text,
            verbatim_transcript=payload.verbatim_transcript or "",
            codemix_transcript=payload.codemix_transcript or "",
            language=payload.language or "en-IN",
            pack=payload.pack or "banking",
            model=payload.model or "bulbul:v4-flash",
            case_id=payload.case_id or "ADHOC",
            ttfa_ms=payload.ttfa_ms,
            duration_sec=payload.duration_sec,
        )
        tracer: ToneOpsTracer = request.app.state.tracer
        tracer.record_eval(
            trace_id=f"rem-{uuid4().hex[:10]}",
            case_id=plan.case_id,
            model=plan.model,
            language=plan.language,
            verdict=plan.projected_verdict,
            trust_score=plan.projected_trust_score,
            attribution=plan.attribution,
            metadata={"strategy": plan.strategy, "delta": plan.trust_score_delta},
        )
        return plan.model_dump(by_alias=True)

    @app.post("/v1/audit-audio", tags=["eval"])
    async def audit_uploaded_audio(
        request: Request,
        cb: BreakerDep,
        file: Annotated[UploadFile, File(...)],
        expected_text: Annotated[str, Form(alias="expectedText")],
        language: Annotated[str, Form()] = "en-IN",
        pack: Annotated[str, Form()] = "banking",
    ) -> dict[str, object]:
        """Audit any uploaded audio clip (WAV/MP3/WebM/OGG/FLAC) via Sarvam dual STT + PRAMA-5L."""
        if not expected_text.strip():
            raise HTTPException(status_code=422, detail="Provide expectedText to audit against.")
        audio_bytes = await file.read()
        try:
            ext = validate_audio_bytes(audio_bytes, filename=file.filename or "")
        except ExternalAuditSecurityError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        est = 0.12
        reservation = cb.reserve(est)
        run_id = f"ext-{uuid4().hex[:8]}"
        root: Path = request.app.state.audio_root
        out_dir = root / run_id
        out_dir.mkdir(parents=True, exist_ok=True)
        audio_name = f"uploaded{ext}"
        audio_path = out_dir / audio_name
        audio_path.write_bytes(audio_bytes)
        persistence.save_audio(run_id, audio_name, audio_bytes)

        try:
            stt, cache_hit = _transcribe_dual_cached(
                request=request,
                audio_bytes=audio_bytes,
                audio_path=audio_path,
                language=language,
            )
            effective_cost = 0.0 if cache_hit else est
            reservation.commit(effective_cost)
        except Exception as exc:
            reservation.release()
            raise HTTPException(status_code=502, detail=f"Audio transcription failed: {exc}") from exc

        report = evaluate_multilayer(
            expected_text.strip()[:500],
            verbatim_transcript=stt.verbatim,
            codemix_transcript=stt.codemix,
            language=language,
            pack=pack,
            word_timestamps=stt.word_timestamps,
        )
        tracer: ToneOpsTracer = request.app.state.tracer
        tracer.record_eval(
            trace_id=run_id,
            case_id="BYO-AUDIO",
            model="external-audio",
            language=language,
            verdict=report.verdict,
            trust_score=report.trust_score,
            attribution=report.primary_attribution,
            cost_credits=effective_cost,
        )
        return {
            "id": run_id,
            "source": "upload",
            "cacheHit": cache_hit,
            "audioUrl": f"/v1/audio/{run_id}/{audio_name}",
            "verbatimTranscript": stt.verbatim,
            "codemixTranscript": stt.codemix,
            "prama5l": report.model_dump(by_alias=True),
        }

    @app.post("/v1/audit-webhook", tags=["eval"])
    async def audit_external_webhook(
        payload: dict[str, object],
        request: Request,
        cb: BreakerDep,
    ) -> dict[str, object]:
        """Call any external HTTPS voice-agent API safely (SSRF-guarded) and audit via PRAMA-5L."""
        target_url = str(payload.get("url", "")).strip()
        expected_text = str(payload.get("expectedText", "")).strip()[:500]
        language = str(payload.get("language", "en-IN")).strip() or "en-IN"
        pack = str(payload.get("pack", "banking")).strip() or "banking"
        text_field = str(payload.get("textField", "text")).strip() or "text"
        auth_header = str(payload.get("authHeader", "Authorization")).strip() or "Authorization"
        raw_token = payload.get("authToken")
        auth_token = SecretStr(str(raw_token)) if raw_token else None

        if not target_url or not expected_text:
            raise HTTPException(
                status_code=422, detail="Provide both url and expectedText."
            )

        try:
            audio_bytes, ext = fetch_audio_from_webhook(
                url=target_url,
                text=expected_text,
                language=language,
                text_field=text_field,
                auth_token=auth_token,
                auth_header=auth_header,
            )
        except ExternalAuditSecurityError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=502,
                detail=f"External endpoint request failed: {type(exc).__name__}.",
            ) from exc

        est = 0.12
        reservation = cb.reserve(est)
        run_id = f"hook-{uuid4().hex[:8]}"
        root: Path = request.app.state.audio_root
        out_dir = root / run_id
        out_dir.mkdir(parents=True, exist_ok=True)
        audio_name = f"response{ext}"
        audio_path = out_dir / audio_name
        audio_path.write_bytes(audio_bytes)
        persistence.save_audio(run_id, audio_name, audio_bytes)

        try:
            stt, cache_hit = _transcribe_dual_cached(
                request=request,
                audio_bytes=audio_bytes,
                audio_path=audio_path,
                language=language,
            )
            effective_cost = 0.0 if cache_hit else est
            reservation.commit(effective_cost)
        except Exception as exc:
            reservation.release()
            raise HTTPException(status_code=502, detail=f"Audio transcription failed: {exc}") from exc

        report = evaluate_multilayer(
            expected_text,
            verbatim_transcript=stt.verbatim,
            codemix_transcript=stt.codemix,
            language=language,
            pack=pack,
            word_timestamps=stt.word_timestamps,
        )
        tracer: ToneOpsTracer = request.app.state.tracer
        tracer.record_eval(
            trace_id=run_id,
            case_id="BYO-WEBHOOK",
            model="external-api",
            language=language,
            verdict=report.verdict,
            trust_score=report.trust_score,
            attribution=report.primary_attribution,
            cost_credits=effective_cost,
        )
        return {
            "id": run_id,
            "source": "webhook",
            "cacheHit": cache_hit,
            "audioUrl": f"/v1/audio/{run_id}/{audio_name}",
            "verbatimTranscript": stt.verbatim,
            "codemixTranscript": stt.codemix,
            "prama5l": report.model_dump(by_alias=True),
        }

    @app.post("/v1/eval/lint", response_model=LintReport, tags=["eval"])
    async def run_preflight_lint(payload: LintRequest) -> LintReport:
        """Run zero-credit Layer 1 pre-flight linting (<1 ms, zero API dependency)."""
        cleaned = deterministic_rewrite_fallback(payload.input_text)
        return lint_input(
            payload.input_text,
            language=payload.language,
            cleaned_suggestion=cleaned,
        )

    @app.get("/v1/eval/methodology", tags=["eval"])
    async def eval_methodology() -> dict[str, object]:
        """Return PRAMA-5L methodology definition, layer weights, and paper count."""
        return get_methodology_summary()

    @app.get("/v1/ecosystem", response_model=list[EcosystemProduct], tags=["ecosystem"])
    async def list_ecosystem_products() -> list[EcosystemProduct]:
        return SARVAM_ECOSYSTEM_PRODUCTS

    @app.get("/v1/platform/token-telemetry", tags=["platform"])
    async def platform_token_telemetry(
        app_cfg: SettingsDep, cb: BreakerDep, store: StoreDep
    ) -> dict[str, object]:
        """Live Token Factory-style throughput and credit telemetry across evaluated runs."""
        snap = cb.snapshot()
        runs = list(store.values())
        all_items = [item for run in runs for item in run.items]
        total_chars = sum(len(item.input_text) for item in all_items)
        avg_ttfa = (
            round(sum(item.ttfa_ms for item in all_items) / len(all_items))
            if all_items
            else 0
        )
        avg_cost = (
            round(sum(item.cost_credits for item in all_items) / len(all_items), 4)
            if all_items
            else 0.0
        )
        return {
            "hackathonDay": app_cfg.hackathon_day(),
            "dailyCap": app_cfg.daily_credit_cap,
            "sessionCap": float(snap["session_cap"]),
            "sessionUsed": float(snap["session_used"]),
            "sessionRemaining": float(snap["session_remaining"]),
            "totalRuns": len(runs),
            "totalEvaluatedCases": len(all_items),
            "totalCharactersSynthesized": total_chars,
            "avgTtfaMs": avg_ttfa,
            "avgCreditsPerCase": avg_cost,
        }

    @app.get("/v1/platform/traces", tags=["platform"])
    async def platform_traces(store: StoreDep) -> dict[str, object]:
        """Live Sarvam Prism-style structured trace export for evaluated voice cases."""
        traces = [
            {
                "traceId": item.id,
                "runId": run.id,
                "caseId": item.case_id,
                "model": item.model,
                "speaker": item.speaker,
                "language": item.language,
                "pack": item.pack,
                "ttfaMs": item.ttfa_ms,
                "durationSec": item.duration_sec,
                "wer": item.wer,
                "entityF1": item.entity_f1,
                "status": item.status,
                "humanLabel": item.human_label,
                "costCredits": item.cost_credits,
                "failedFieldCount": len(item.failed_fields),
            }
            for run in store.values()
            for item in run.items
        ]
        return {"count": len(traces), "traces": traces}

    @app.get("/v1/platform/assets", tags=["platform"])
    async def platform_assets(store: StoreDep) -> dict[str, object]:
        """Live Content Studio-style QA gate catalog of generated multilingual WAV assets."""
        assets = [
            {
                "assetId": item.id,
                "runId": run.id,
                "caseId": item.case_id,
                "language": item.language,
                "pack": item.pack,
                "model": item.model,
                "durationSec": item.duration_sec,
                "audioUrl": item.audio_url,
                "qaStatus": item.status,
                "humanLabel": item.human_label,
            }
            for run in store.values()
            for item in run.items
        ]
        return {"count": len(assets), "assets": assets}

    @app.get("/v1/platform/triage-queue", tags=["platform"])
    async def platform_triage_queue(store: StoreDep) -> dict[str, object]:
        """Live Cowork-style review queue surfacing flagged or unreviewed voice cases."""
        queue = [
            {
                "itemId": item.id,
                "runId": run.id,
                "caseId": item.case_id,
                "language": item.language,
                "model": item.model,
                "status": item.status,
                "humanLabel": item.human_label,
                "wer": item.wer,
                "reason": item.failed_fields[0].reason if item.failed_fields else "Awaiting sign-off",
                "audioUrl": item.audio_url,
            }
            for run in store.values()
            for item in run.items
            if item.status != "pass" or item.human_label == "unreviewed"
        ]
        return {"count": len(queue), "queue": queue}

    @app.post("/v1/tools/translate", response_model=TranslateResponse, tags=["tools"])
    async def tool_translate(
        payload: TranslateRequest, app_cfg: SettingsDep, cb: BreakerDep
    ) -> TranslateResponse:
        est = max(0.05, estimate_tts_credits(len(payload.text), rate_per_1k_chars=0.25))
        reservation = cb.reserve(est)
        try:
            result = run_translate(
                app_cfg.get_sarvam_key(),
                timeout_sec=app_cfg.sarvam_timeout_sec,
                text=payload.text,
                source_language_code=payload.source_language_code,
                target_language_code=payload.target_language_code,
                model=payload.model,
                mode=payload.mode,
                output_script=payload.output_script,
                numerals_format=payload.numerals_format,
            )
            reservation.commit(est)
            return TranslateResponse(**result, estimated_credits=est)
        except Exception as exc:
            reservation.release()
            raise HTTPException(status_code=502, detail=f"Translate failed: {exc}") from exc

    @app.post(
        "/v1/tools/identify-language",
        response_model=LanguageIdentifyResponse,
        tags=["tools"],
    )
    async def tool_identify_language(
        payload: LanguageIdentifyRequest, app_cfg: SettingsDep
    ) -> LanguageIdentifyResponse:
        try:
            result = run_identify_language(
                app_cfg.get_sarvam_key(),
                timeout_sec=app_cfg.sarvam_timeout_sec,
                text=payload.text,
            )
            return LanguageIdentifyResponse(**result)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Language ID failed: {exc}") from exc

    @app.get("/v1/tools/doc-ai/capabilities", tags=["tools"])
    async def tool_doc_ai_capabilities(app_cfg: SettingsDep) -> dict[str, object]:
        try:
            return fetch_doc_ai_capabilities(
                app_cfg.get_sarvam_key(),
                timeout_sec=app_cfg.sarvam_timeout_sec,
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Doc AI failed: {exc}") from exc

    @app.post("/v1/tools/doc-ai/parse", tags=["tools"])
    async def tool_doc_ai_parse(
        app_cfg: SettingsDep,
        cb: BreakerDep,
        file: Annotated[UploadFile, File(...)],
        language: Annotated[str, Form()] = "en-IN",
        output_format: Annotated[str, Form()] = "md",
    ) -> dict[str, object]:
        """Submit a PDF or document image to Sarvam Document AI (client.doc_ai.parse)."""
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Uploaded document file is empty.")
        reservation = cb.reserve(0.5)
        try:
            result = run_doc_ai_parse(
                app_cfg.get_sarvam_key(),
                timeout_sec=app_cfg.sarvam_timeout_sec,
                filename=file.filename or "document.pdf",
                content=content,
                language=language,
                output_format=output_format,
            )
            reservation.commit(0.5)
            return result
        except Exception as exc:
            reservation.release()
            raise HTTPException(status_code=502, detail=f"Doc AI parse failed: {exc}") from exc

    @app.post("/v1/tools/dictate", response_model=DictateToolResponse, tags=["tools"])
    async def tool_dictate(
        app_cfg: SettingsDep,
        cb: BreakerDep,
        file: Annotated[UploadFile, File(...)],
        language_code: Annotated[str | None, Form()] = None,
    ) -> DictateToolResponse:
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Uploaded audio file is empty.")
        est = 0.25
        reservation = cb.reserve(est)
        try:
            result = run_dictate_file(
                app_cfg.get_sarvam_key(),
                timeout_sec=app_cfg.sarvam_timeout_sec,
                filename=file.filename or "note.wav",
                content=content,
                language_code=language_code,
            )
            reservation.commit(est)
            return DictateToolResponse(**result, estimated_credits=est)
        except Exception as exc:
            reservation.release()
            raise HTTPException(status_code=502, detail=f"Dictate failed: {exc}") from exc

    @app.get("/v1/packs", tags=["packs"])
    async def list_packs() -> dict[str, object]:
        return list_packs_summary()

    @app.get("/v1/speakers", tags=["packs"])
    async def list_speakers() -> dict[str, list[str]]:
        return SPEAKERS_BY_MODEL

    @app.get("/v1/audio/{run_id}/{filename}", tags=["audio"], response_model=None)
    async def get_audio(run_id: str, filename: str, request: Request) -> Response:
        root: Path = request.app.state.audio_root
        target = (root / run_id / filename).resolve()
        if not target.is_relative_to(root):
            raise HTTPException(status_code=404, detail="Audio file not found.")
        if target.is_file():
            return FileResponse(target, media_type="audio/wav", filename=target.name)
        blob = persistence.get_audio(run_id, filename)
        if blob is not None:
            return Response(content=blob, media_type="audio/wav")
        raise HTTPException(status_code=404, detail="Audio file not found.")

    @app.post("/v1/workflows/doc-to-tests", tags=["workflows"])
    async def workflow_doc_to_tests(
        payload: dict[str, object],
    ) -> dict[str, object]:
        raw_text = str(payload.get("text", "")).strip()
        language = str(payload.get("language", "en-IN"))
        pack = str(payload.get("pack", "banking"))
        if not raw_text:
            raise HTTPException(status_code=422, detail="Provide document text to extract tests.")
        candidates = build_doc_test_candidates(
            raw_text,
            language=language,  # type: ignore[arg-type]
            pack=pack,  # type: ignore[arg-type]
        )
        return {"candidates": candidates, "count": len(candidates)}

    @app.post("/v1/workflows/doc-file-to-tests", tags=["workflows"])
    async def workflow_doc_file_to_tests(
        file: Annotated[UploadFile, File(...)],
        language: Annotated[str, Form()] = "en-IN",
        pack: Annotated[str, Form()] = "banking",
    ) -> dict[str, object]:
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Uploaded document file is empty.")
        if len(content) > 5 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="File size exceeds 5 MB limit.")

        filename = (file.filename or "document.txt").lower()
        raw_text = ""
        if filename.endswith((".txt", ".csv", ".md", ".json", ".log")):
            raw_text = content.decode("utf-8", errors="ignore")
        elif filename.endswith(".pdf"):
            # Extract readable ASCII/UTF-8 text spans from simple text-based PDFs without heavy deps.
            raw_text = content.decode("latin-1", errors="ignore")
            raw_text = " ".join(
                chunk for chunk in raw_text.splitlines() if any(ch.isdigit() for ch in chunk)
            )[:4000]
        else:
            raise HTTPException(
                status_code=415,
                detail="Supported formats: .txt, .csv, .md, .json, or text-based .pdf.",
            )

        if not raw_text.strip():
            raise HTTPException(
                status_code=422,
                detail="Could not extract readable text from this file. Paste the text directly.",
            )
        candidates = build_doc_test_candidates(
            raw_text,
            language=language,  # type: ignore[arg-type]
            pack=pack,  # type: ignore[arg-type]
        )
        return {
            "filename": file.filename or "document",
            "extractedPreview": raw_text.strip()[:300],
            "candidates": candidates,
            "count": len(candidates),
        }

    @app.post("/v1/workflows/dictate-to-test", tags=["workflows"])
    async def workflow_dictate_to_test(
        app_cfg: SettingsDep,
        cb: BreakerDep,
        file: Annotated[UploadFile, File(...)],
        language_code: Annotated[str | None, Form()] = None,
    ) -> dict[str, object]:
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Uploaded audio file is empty.")
        est = 0.25
        reservation = cb.reserve(est)
        try:
            dictated = run_dictate_file(
                app_cfg.get_sarvam_key(),
                timeout_sec=app_cfg.sarvam_timeout_sec,
                filename=file.filename or "note.wav",
                content=content,
                language_code=language_code,
            )
            transcript = str(dictated.get("transcript", ""))
            detected_lang = dictated.get("language_code") or language_code
            script_code = None
            if transcript.strip():
                try:
                    lang_res = run_identify_language(
                        app_cfg.get_sarvam_key(),
                        timeout_sec=app_cfg.sarvam_timeout_sec,
                        text=transcript,
                    )
                    detected_lang = lang_res.get("language_code") or detected_lang
                    script_code = lang_res.get("script_code")
                except (RuntimeError, ValueError, httpx.HTTPError):
                    logging.getLogger(__name__).warning("Language ID skipped during dictate flow")
            reservation.commit(est)
            out = build_dictate_to_test_result(
                transcript=transcript,
                language_code=detected_lang,
                script_code=script_code,
                request_id=dictated.get("request_id"),
            )
            out["estimatedCredits"] = est
            return out
        except Exception as exc:
            reservation.release()
            raise HTTPException(status_code=502, detail=f"Dictate workflow failed: {exc}") from exc

    @app.post("/v1/workflows/translate-and-audit", response_model=BenchmarkRun, tags=["workflows"])
    async def workflow_translate_and_audit(
        payload: dict[str, object],
        request: Request,
        app_cfg: SettingsDep,
        cb: BreakerDep,
        store: StoreDep,
    ) -> BenchmarkRun:
        source_text = str(payload.get("text", "")).strip()
        target_lang = str(payload.get("targetLanguageCode", "hi-IN"))
        source_lang = str(payload.get("sourceLanguageCode", "en-IN"))
        pack = str(payload.get("pack", "banking"))
        raw_models = payload.get("models") or ["bulbul:v4-flash"]
        models = list(raw_models) if isinstance(raw_models, list) else ["bulbul:v4-flash"]
        requested_speaker = str(payload.get("speaker", "ishita_hi_banking"))
        translate_model = str(payload.get("translateModel", "mayura:v1"))
        if not source_text:
            raise HTTPException(status_code=422, detail="Provide text to translate and audit.")
        if "beta-voice" in models and not app_cfg.has_beta_voice():
            raise HTTPException(
                status_code=503,
                detail="Beta voice model is not configured on this server. Set TONEOPS_BETA_TTS_MODEL.",
            )

        est_t = max(0.05, estimate_tts_credits(len(source_text), rate_per_1k_chars=0.25))
        t_res = cb.reserve(est_t)
        try:
            tr = run_translate(
                app_cfg.get_sarvam_key(),
                timeout_sec=app_cfg.sarvam_timeout_sec,
                text=source_text,
                source_language_code=source_lang,
                target_language_code=target_lang,
                model=translate_model,
                mode="code-mixed",
                output_script="spoken-form-in-native",
                numerals_format="international",
            )
            t_res.commit(est_t)
        except Exception as exc:
            t_res.release()
            raise HTTPException(status_code=502, detail=f"Translation failed: {exc}") from exc

        translated_text = str(tr["translated_text"])[:500]
        spec = EvalCaseSpec(
            case_id="TRANS-1",
            pack=pack,  # type: ignore[arg-type]
            language=target_lang,  # type: ignore[arg-type]
            text=translated_text,
            entities=extract_entities_from_text(translated_text),
        )

        run_id = f"run-{uuid4().hex[:8]}"
        cb.register_run(run_id, 15.0)
        run = BenchmarkRun(
            id=run_id,
            title=f"Translate & Audit ({source_lang} -> {target_lang})",
            packs=[pack],
            models=models,  # type: ignore[arg-type]
            speaker=requested_speaker,
            credit_cap=15.0,
            credits_used=round(est_t, 4),
            total_cases=len(models),
            completed_cases=0,
            status="running",
            items=[],
        )
        store[run_id] = run
        request.app.state.run_meta[run_id] = {"specs": [spec]}
        client = get_or_create_voice_client(request)
        root: Path = request.app.state.audio_root
        eval_cache: VoiceEvalCache = request.app.state.cache
        m_breaker: ModelCircuitBreaker = request.app.state.model_breaker
        for model in run.models:
            speaker = pick_speaker_for_model(model, requested_speaker)
            ev = evaluate_case(
                run_id=run_id,
                spec=spec,
                model=model,
                speaker=speaker,
                client=client,
                breaker=cb,
                audio_root=root,
                cache=eval_cache,
                model_breaker=m_breaker,
            )
            run.items.append(ev)
            run.completed_cases = len(run.items)
            run.credits_used = round(run.credits_used + ev.cost_credits, 4)
            if ev.status == "fail":
                run.failed_count += 1
            elif ev.status == "review":
                run.review_count += 1
            else:
                run.pass_count += 1
            wav_name = ev.audio_url.rsplit("/", 1)[-1]
            wav_file = root / run_id / wav_name
            if wav_file.is_file():
                persistence.save_audio(run_id, wav_name, wav_file.read_bytes())

        run.status = "completed"
        persistence.save_run(run, [spec])
        return run

    @app.get("/v1/runs", response_model=list[BenchmarkRun], tags=["runs"])
    async def list_runs(store: StoreDep) -> list[BenchmarkRun]:
        return list(store.values())

    @app.post("/v1/runs", response_model=BenchmarkRun, status_code=201, tags=["runs"])
    async def create_run(
        payload: CreateRunRequest,
        request: Request,
        cb: BreakerDep,
        store: StoreDep,
    ) -> BenchmarkRun:
        primary_model = payload.models[0]
        allowed_speakers = SPEAKERS_BY_MODEL.get(primary_model, [])
        if allowed_speakers and payload.speaker not in allowed_speakers:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Speaker '{payload.speaker}' is not registered for model '{primary_model}'."
                ),
            )

        if payload.credit_cap > cb.session_cap:
            raise CreditCapExceededError(
                f"Requested run cap ({payload.credit_cap}) exceeds session cap ({cb.session_cap}).",
                scope="session",
                requested=payload.credit_cap,
                used=float(cb.snapshot()["session_used"]),
                cap=cb.session_cap,
            )

        app_cfg: Settings = request.app.state.settings
        if "beta-voice" in payload.models and not app_cfg.has_beta_voice():
            raise HTTPException(
                status_code=503,
                detail="Beta voice model is not configured on this server. Set TONEOPS_BETA_TTS_MODEL.",
            )
        if not payload.packs and not payload.custom_cases:
            raise HTTPException(
                status_code=422,
                detail="Provide at least one test pack or one custom sentence.",
            )

        selected: list[EvalCaseSpec] = []
        for idx, custom in enumerate(payload.custom_cases, start=1):
            selected.append(
                EvalCaseSpec(
                    case_id=f"CUSTOM-{idx}",
                    pack=custom.pack,
                    language=custom.language,
                    text=custom.text,
                    entities=extract_entities_from_text(custom.text),
                )
            )
        if payload.packs:
            selected.extend(
                select_cases(
                    packs=list(payload.packs),
                    languages=list(payload.languages),
                    max_cases=payload.max_cases,
                )
            )

        run_id = f"run-{uuid4().hex[:8]}"
        cb.register_run(run_id, payload.credit_cap)

        pack_names = list(dict.fromkeys([*payload.packs, *(c.pack for c in payload.custom_cases)]))
        run = BenchmarkRun(
            id=run_id,
            title=payload.title,
            packs=pack_names,
            models=list(payload.models),
            speaker=payload.speaker,
            credit_cap=payload.credit_cap,
            credits_used=0.0,
            total_cases=len(selected) * len(payload.models),
            completed_cases=0,
            status="running",
            items=[],
        )
        store[run_id] = run
        request.app.state.run_meta[run_id] = {"specs": selected}
        persistence.save_run(run, selected)
        return run

    @app.post("/v1/runs/{run_id}/execute", response_model=BenchmarkRun, tags=["runs"])
    async def execute_run(
        run_id: str,
        request: Request,
        cb: BreakerDep,
        store: StoreDep,
    ) -> BenchmarkRun:
        log = logging.getLogger(__name__)
        run = store.get(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
        if run.status == "completed":
            return run

        meta = request.app.state.run_meta.get(run_id, {})
        specs: list[EvalCaseSpec] = meta.get("specs") or select_cases(packs=run.packs, max_cases=3)
        client = get_or_create_voice_client(request)
        root: Path = request.app.state.audio_root
        eval_cache: VoiceEvalCache = request.app.state.cache
        m_breaker: ModelCircuitBreaker = request.app.state.model_breaker

        # Reset run state cleanly when resuming a previously failed run.
        if run.status == "failed":
            run.status = "running"
        done_keys = {(item.case_id, item.model) for item in run.items}

        stopped_for_cap = False
        try:
            for model in run.models:
                speaker = pick_speaker_for_model(model, run.speaker)
                for spec in specs:
                    if (spec.case_id, model) in done_keys:
                        continue
                    try:
                        evaluation = await asyncio.to_thread(
                            evaluate_case,
                            run_id=run_id,
                            spec=spec,
                            model=model,
                            speaker=speaker,
                            client=client,
                            breaker=cb,
                            audio_root=root,
                            cache=eval_cache,
                            model_breaker=m_breaker,
                        )
                    except CreditCapExceededError:
                        stopped_for_cap = True
                        break

                    run.items.append(evaluation)
                    run.completed_cases = len(run.items)
                    run.credits_used = round(run.credits_used + evaluation.cost_credits, 4)
                    if evaluation.status == "fail":
                        run.failed_count += 1
                    elif evaluation.status == "review":
                        run.review_count += 1
                    else:
                        run.pass_count += 1

                    # Persist each completed case immediately so multi-case runs never lose progress.
                    wav_name = evaluation.audio_url.rsplit("/", 1)[-1]
                    wav_file = root / run_id / wav_name
                    if wav_file.is_file():
                        persistence.save_audio(run_id, wav_name, wav_file.read_bytes())
                    persistence.save_run(run, specs)
                if stopped_for_cap:
                    break
        except Exception as exc:
            run.status = "failed"
            persistence.save_run(run, specs)
            log.exception("Run %s failed during execution", run_id)
            raise HTTPException(
                status_code=502,
                detail=f"Run '{run_id}' failed during execution ({type(exc).__name__}: {exc}).",
            ) from exc

        run.status = "stopped_cap" if stopped_for_cap else "completed"
        persistence.save_run(run, specs)
        return run

    @app.get("/v1/runs/{run_id}", response_model=BenchmarkRun, tags=["runs"])
    async def get_run(run_id: str, store: StoreDep) -> BenchmarkRun:
        run = store.get(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
        return run

    @app.post(
        "/v1/runs/{run_id}/cases/{case_id}/review",
        response_model=CaseEvaluation,
        tags=["runs"],
    )
    async def submit_human_review(
        run_id: str,
        case_id: str,
        payload: HumanReviewRequest,
        store: StoreDep,
    ) -> CaseEvaluation:
        run = store.get(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
        for item in run.items:
            if item.id == case_id or item.case_id == case_id:
                item.human_label = payload.label
                persistence.save_run(run)
                return item
        raise HTTPException(
            status_code=404,
            detail=f"Case '{case_id}' not found in run '{run_id}'.",
        )

    @app.post(
        "/v1/runs/{run_id}/cases/{case_id}/retest",
        response_model=CaseEvaluation,
        tags=["runs"],
    )
    async def retest_case(
        run_id: str,
        case_id: str,
        request: Request,
        cb: BreakerDep,
        store: StoreDep,
    ) -> CaseEvaluation:
        run = store.get(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
        target = next(
            (i for i in run.items if i.id == case_id or i.case_id == case_id),
            None,
        )
        if target is None:
            raise HTTPException(
                status_code=404,
                detail=f"Case '{case_id}' not found in run '{run_id}'.",
            )
        meta_specs: list[EvalCaseSpec] = request.app.state.run_meta.get(run_id, {}).get("specs", [])
        spec = next((s for s in meta_specs if s.case_id == target.case_id), None)
        if spec is None:
            spec = _SPEC_BY_CASE_ID.get(target.case_id)
        if spec is None:
            raise HTTPException(
                status_code=404,
                detail=f"Case spec '{target.case_id}' not found.",
            )
        client = get_or_create_voice_client(request)
        root: Path = request.app.state.audio_root
        eval_cache: VoiceEvalCache = request.app.state.cache
        m_breaker: ModelCircuitBreaker = request.app.state.model_breaker
        fix = repair_case_once(
            run_id=run_id,
            item=target,
            spec=spec,
            client=client,
            breaker=cb,
            audio_root=root,
            cache=eval_cache,
            model_breaker=m_breaker,
        )
        target.fix_attempt = fix
        after_name = fix.after_audio_url.rsplit("/", 1)[-1]
        after_file = root / run_id / after_name
        if after_file.is_file():
            persistence.save_audio(run_id, after_name, after_file.read_bytes())
        persistence.save_run(run)
        return target

    @app.post("/v1/retest-adhoc", tags=["runs"])
    async def retest_adhoc(
        payload: dict[str, object],
        request: Request,
        cb: BreakerDep,
    ) -> dict[str, object]:
        """Run a real live Sarvam 105B rewrite + TTS + dual STT retest on any showcase or custom clip."""
        from toneops.schemas import FailedField, FixAttempt

        input_text = str(payload.get("inputText", "")).strip()
        if not input_text:
            raise HTTPException(status_code=422, detail="Provide inputText to retest.")

        case_id = str(payload.get("caseId", "ADHOC"))
        pack = str(payload.get("pack", "banking"))
        language = str(payload.get("language", "hi-IN"))
        model = str(payload.get("model", "bulbul:v4-flash"))
        requested_speaker = str(payload.get("speaker", "ishita_hi_banking"))
        if model == "beta-voice" and not request.app.state.settings.has_beta_voice():
            model = "bulbul:v4-flash"
        speaker = pick_speaker_for_model(model, requested_speaker)  # type: ignore[arg-type]

        before_wer = float(payload.get("wer", 0.5) or 0.5)
        before_audio_url = str(payload.get("beforeAudioUrl", ""))
        verbatim = str(payload.get("verbatimTranscript", ""))
        codemix = str(payload.get("codemixTranscript", ""))
        reason = str(payload.get("failedReason", "Pronunciation or normalization mismatch."))

        run_id = f"fix-{uuid4().hex[:8]}"
        spec = EvalCaseSpec(
            case_id=case_id,
            pack=pack,  # type: ignore[arg-type]
            language=language,  # type: ignore[arg-type]
            text=input_text,
            entities=extract_entities_from_text(input_text),
        )
        dummy_fields = (
            [
                FailedField(
                    id=f"{run_id}-f0",
                    field_name="speech_output",
                    field_type="code_mix",
                    expected_value=input_text[:80],
                    accepted_forms=[input_text[:80]],
                    heard_value=(codemix or verbatim)[:80],
                    reason=reason,
                )
            ]
            if reason
            else []
        )
        dummy_item = CaseEvaluation(
            id=f"{run_id}-{case_id}",
            case_id=case_id,
            pack=spec.pack,
            language=spec.language,
            model=model,  # type: ignore[arg-type]
            speaker=speaker,
            input_text=input_text,
            verbatim_transcript=verbatim,
            codemix_transcript=codemix,
            audio_url=before_audio_url,
            duration_sec=1.0,
            ttfa_ms=0,
            cost_credits=0.0,
            wer=before_wer,
            entity_f1=0.0,
            status="fail",
            failed_fields=dummy_fields,
        )
        client = get_or_create_voice_client(request)
        root: Path = request.app.state.audio_root
        eval_cache: VoiceEvalCache = request.app.state.cache
        m_breaker: ModelCircuitBreaker = request.app.state.model_breaker
        fix: FixAttempt = repair_case_once(
            run_id=run_id,
            item=dummy_item,
            spec=spec,
            client=client,
            breaker=cb,
            audio_root=root,
            cache=eval_cache,
            model_breaker=m_breaker,
        )
        after_name = fix.after_audio_url.rsplit("/", 1)[-1]
        after_file = root / run_id / after_name
        if after_file.is_file():
            persistence.save_audio(run_id, after_name, after_file.read_bytes())
        return fix.model_dump(by_alias=True)

    @app.get("/v1/runs/{run_id}/export", tags=["runs"])
    async def export_run_report(run_id: str, store: StoreDep) -> dict[str, object]:
        """Export a structured JSON + Markdown evaluation and bug report for a run."""
        run = store.get(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")

        lines = [
            f"# ToneOps Report: {run.title}",
            f"- Run ID: `{run.id}`",
            f"- Status: `{run.status}`",
            (
                f"- Cases: `{run.completed_cases}/{run.total_cases}` "
                f"(`{run.failed_count}` fail, `{run.review_count}` review, `{run.pass_count}` pass)"
            ),
            f"- Credits used: `{run.credits_used:.2f} / {run.credit_cap:.2f}`",
            "",
            "## Findings",
        ]
        for item in run.items:
            fix_note = (
                f" | fix: `{item.fix_attempt.outcome}` (WER {item.wer:.2f} -> {item.fix_attempt.after_wer:.2f})"
                if item.fix_attempt
                else ""
            )
            lines.append(
                f"- **{item.case_id}** (`{item.language}`, `{item.model}`, `{item.status}`, "
                f"human: `{item.human_label}`, WER `{item.wer:.2f}`){fix_note}"
            )
            for field in item.failed_fields:
                lines.append(
                    f"  - `{field.field_name}`: expected `{field.expected_value}`, "
                    f"heard `{field.heard_value}` ({field.reason})"
                )

        return {
            "runId": run.id,
            "title": run.title,
            "status": run.status,
            "failedCount": run.failed_count,
            "reviewCount": run.review_count,
            "passCount": run.pass_count,
            "creditsUsed": run.credits_used,
            "markdown": "\n".join(lines),
        }

    @app.get("/v1/scorecard", response_model=ScorecardSummary, tags=["scorecard"])
    async def get_scorecard(cb: BreakerDep, store: StoreDep) -> ScorecardSummary:
        from toneops.schemas import ModelScoreRow

        snap = cb.snapshot()
        all_items = [item for run in store.values() for item in run.items]
        labelled = [i for i in all_items if i.human_label != "unreviewed"]
        repaired = [i for i in all_items if i.fix_attempt is not None]
        fixed = [i for i in repaired if i.fix_attempt and i.fix_attempt.outcome == "fixed"]
        worse = [i for i in repaired if i.fix_attempt and i.fix_attempt.outcome == "worse"]

        # Dynamic judge precision / recall against human-labelled clips
        tp = sum(1 for i in labelled if i.status != "pass" and i.human_label == "confirmed_bug")
        fp = sum(
            1
            for i in labelled
            if i.status != "pass" and i.human_label in ("stt_error", "valid_variant")
        )
        fn = sum(1 for i in labelled if i.status == "pass" and i.human_label == "confirmed_bug")
        precision = round(tp / (tp + fp), 3) if (tp + fp) > 0 else 0.0
        recall = round(tp / (tp + fn), 3) if (tp + fn) > 0 else 0.0

        # Group real per-model comparison rows
        by_model: dict[str, list[CaseEvaluation]] = {}
        for item in all_items:
            by_model.setdefault(item.model, []).append(item)

        def _percentile(values: list[int], pct: float) -> int:
            if not values:
                return 0
            ordered = sorted(values)
            idx = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * pct)))
            return ordered[idx]

        model_rows = [
            ModelScoreRow(
                model=model,  # type: ignore[arg-type]
                cases_run=len(items),
                entity_pass_rate=round(
                    sum(1 for i in items if i.status == "pass") / len(items), 3
                ),
                mean_wer=round(sum(i.wer for i in items) / len(items), 3),
                p50_ttfa_ms=_percentile([i.ttfa_ms for i in items], 0.50),
                p95_ttfa_ms=_percentile([i.ttfa_ms for i in items], 0.95),
                credits_per_case=round(sum(i.cost_credits for i in items) / len(items), 3),
            )
            for model, items in sorted(
                by_model.items(),
                key=lambda kv: (
                    0 if kv[0] == "beta-voice" else 1 if kv[0] == "bulbul:v4-flash" else 2,
                    kv[0],
                ),
            )
        ]

        flagged_items = [i for i in all_items if i.status != "pass"]
        if flagged_items:
            top = flagged_items[0]
            detail = top.failed_fields[0].reason if top.failed_fields else f"status={top.status}"
            failure_note = f"{len(flagged_items)} flagged case(s) active. Latest: {top.case_id} ({top.model}, WER {top.wer:.2f}) - {detail}"
        elif all_items:
            failure_note = "All evaluated cases passed deterministic checks. Add adversarial cases or label clips to calibrate judge accuracy."
        else:
            failure_note = "No evaluations executed yet on this instance. Run a custom sentence or workflow to populate live metrics."

        return ScorecardSummary(
            is_sample_data=len(all_items) == 0,
            sample_notice=(
                "No live evaluations executed yet."
                if len(all_items) == 0
                else f"Computed dynamically from {len(all_items)} evaluated case(s) across {len(model_rows)} model(s)."
            ),
            credits_used=float(snap["session_used"]),
            credit_budget=float(snap["total_budget"]),
            human_labelled_clips=len(labelled),
            judge_precision=precision,
            judge_recall=recall,
            fix_recovery_rate=round(len(fixed) / len(repaired), 3) if repaired else 0.0,
            worse_after_fix_count=len(worse),
            honest_failure_note=failure_note,
            model_rows=model_rows,
        )

    return app


app = create_app()
