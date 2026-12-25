"""FastAPI backend skeleton for ToneOps (Day 1, Step 3)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from toneops.config import Settings, get_settings
from toneops.credit_breaker import CreditBreaker, CreditCapExceededError
from toneops.schemas import (
    SPEAKERS_BY_MODEL,
    BenchmarkRun,
    CaseEvaluation,
    CreateRunRequest,
    CreditStatusResponse,
    HealthResponse,
    HumanReviewRequest,
    ScorecardSummary,
)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the ToneOps FastAPI application."""
    cfg = settings or get_settings()
    breaker = CreditBreaker(
        session_cap=cfg.session_credit_cap,
        total_budget=cfg.total_credit_budget,
    )
    runs_store: dict[str, BenchmarkRun] = {}

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        _app.state.settings = cfg
        _app.state.credit_breaker = breaker
        _app.state.runs_store = runs_store
        yield

    app = FastAPI(
        title=cfg.app_name,
        version="0.1.0",
        description="AI voice evaluation harness and guardrail API skeleton.",
        lifespan=lifespan,
    )

    # Ensure state is immediately populated even when TestClient skips lifespan
    app.state.settings = cfg
    app.state.credit_breaker = breaker
    app.state.runs_store = runs_store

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

    SettingsDep = Annotated[Settings, Depends(get_app_settings)]
    BreakerDep = Annotated[CreditBreaker, Depends(get_credit_breaker)]
    StoreDep = Annotated[dict[str, BenchmarkRun], Depends(get_runs_store)]

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    async def health(app_cfg: SettingsDep, cb: BreakerDep) -> HealthResponse:
        snap = cb.snapshot()
        return HealthResponse(
            app=app_cfg.app_name,
            env=app_cfg.app_env,
            sarvam_key_configured=app_cfg.has_sarvam_key(),
            session_credit_cap=float(snap["session_cap"]),
            session_credits_used=float(snap["session_used"]),
            sample_data_mode=True,
        )

    @app.get("/v1/credits", response_model=CreditStatusResponse, tags=["credits"])
    async def credit_status(cb: BreakerDep) -> CreditStatusResponse:
        snap = cb.snapshot()
        return CreditStatusResponse(**snap)

    @app.get("/v1/runs", response_model=list[BenchmarkRun], tags=["runs"])
    async def list_runs(store: StoreDep) -> list[BenchmarkRun]:
        return list(store.values())

    @app.post("/v1/runs", response_model=BenchmarkRun, status_code=201, tags=["runs"])
    async def create_run(
        payload: CreateRunRequest,
        cb: BreakerDep,
        store: StoreDep,
    ) -> BenchmarkRun:
        # Validate speaker belongs to at least the primary selected model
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

        run_id = f"run-{uuid4().hex[:8]}"
        cb.register_run(run_id, payload.credit_cap)

        run = BenchmarkRun(
            id=run_id,
            title=payload.title,
            packs=list(payload.packs),
            models=list(payload.models),
            speaker=payload.speaker,
            credit_cap=payload.credit_cap,
            credits_used=0.0,
            total_cases=0,
            completed_cases=0,
            status="running",
            items=[],
        )
        store[run_id] = run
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
                return item
        raise HTTPException(
            status_code=404,
            detail=f"Case '{case_id}' not found in run '{run_id}'.",
        )

    @app.get("/v1/scorecard", response_model=ScorecardSummary, tags=["scorecard"])
    async def get_scorecard(cb: BreakerDep) -> ScorecardSummary:
        snap = cb.snapshot()
        return ScorecardSummary(
            is_sample_data=True,
            sample_notice=(
                "Backend skeleton active. No live Sarvam evaluations have been executed yet."
            ),
            credits_used=float(snap["session_used"]),
            credit_budget=float(snap["total_budget"]),
            human_labelled_clips=0,
            judge_precision=0.0,
            judge_recall=0.0,
            fix_recovery_rate=0.0,
            worse_after_fix_count=0,
            honest_failure_note=(
                "No real judge metrics are reported until live smoke runs and human labels exist."
            ),
            model_rows=[],
        )

    return app


app = create_app()
