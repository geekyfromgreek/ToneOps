"""FastAPI backend for ToneOps with live Sarvam evaluation & one-retry repair."""

import asyncio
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

from toneops.checkers import extract_entities_from_text
from toneops.config import Settings, get_settings
from toneops.credit_breaker import CreditBreaker, CreditCapExceededError, estimate_tts_credits
from toneops.ecosystem import (
    SARVAM_ECOSYSTEM_PRODUCTS,
    fetch_doc_ai_capabilities,
    run_dictate_file,
    run_identify_language,
    run_translate,
)
from toneops.packs import DEFAULT_PACK_CASES, EvalCaseSpec, list_packs_summary, select_cases
from toneops.pipeline import (
    AUDIO_ROOT,
    LiveSarvamVoiceClient,
    SarvamVoiceClient,
    evaluate_case,
    repair_case_once,
)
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
)
from toneops.store import ToneOpsStore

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

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        _app.state.settings = cfg
        _app.state.credit_breaker = breaker
        _app.state.runs_store = runs_store
        _app.state.run_meta = run_meta
        _app.state.voice_client = voice_client
        _app.state.audio_root = resolved_audio_root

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
        )
        request.app.state.voice_client = client
        return client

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

    @app.get("/v1/ecosystem", response_model=list[EcosystemProduct], tags=["ecosystem"])
    async def list_ecosystem_products() -> list[EcosystemProduct]:
        return SARVAM_ECOSYSTEM_PRODUCTS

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
            total_cases=len(selected),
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
        run = store.get(run_id)
        if run is None:
            raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")

        meta = request.app.state.run_meta.get(run_id, {})
        specs: list[EvalCaseSpec] = meta.get("specs") or select_cases(packs=run.packs, max_cases=3)
        client = get_or_create_voice_client(request)
        root: Path = request.app.state.audio_root
        model = run.models[0]

        stopped_for_cap = False
        for spec in specs:
            try:
                evaluation = evaluate_case(
                    run_id=run_id,
                    spec=spec,
                    model=model,
                    speaker=run.speaker,
                    client=client,
                    breaker=cb,
                    audio_root=root,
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

        run.status = "stopped_cap" if stopped_for_cap else "completed"
        for item in run.items:
            wav_name = item.audio_url.rsplit("/", 1)[-1]
            wav_file = root / run_id / wav_name
            if wav_file.is_file():
                persistence.save_audio(run_id, wav_name, wav_file.read_bytes())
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
        fix = repair_case_once(
            run_id=run_id,
            item=target,
            spec=spec,
            client=client,
            breaker=cb,
            audio_root=root,
        )
        target.fix_attempt = fix
        after_name = fix.after_audio_url.rsplit("/", 1)[-1]
        after_file = root / run_id / after_name
        if after_file.is_file():
            persistence.save_audio(run_id, after_name, after_file.read_bytes())
        persistence.save_run(run)
        return target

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
        snap = cb.snapshot()
        all_items = [item for run in store.values() for item in run.items]
        labelled = [i for i in all_items if i.human_label != "unreviewed"]
        repaired = [i for i in all_items if i.fix_attempt is not None]
        fixed = [i for i in repaired if i.fix_attempt and i.fix_attempt.outcome == "fixed"]
        worse = [i for i in repaired if i.fix_attempt and i.fix_attempt.outcome == "worse"]
        return ScorecardSummary(
            is_sample_data=len(all_items) == 0,
            sample_notice=(
                "No live evaluations executed yet."
                if len(all_items) == 0
                else f"Computed from {len(all_items)} evaluated case(s)."
            ),
            credits_used=float(snap["session_used"]),
            credit_budget=float(snap["total_budget"]),
            human_labelled_clips=len(labelled),
            judge_precision=0.0,
            judge_recall=0.0,
            fix_recovery_rate=round(len(fixed) / len(repaired), 3) if repaired else 0.0,
            worse_after_fix_count=len(worse),
            honest_failure_note=(
                "Precision and recall require human-labelled clips across pass and fail buckets."
            ),
            model_rows=[],
        )

    return app


app = create_app()
