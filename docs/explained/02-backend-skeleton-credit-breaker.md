# 02. Backend Skeleton, Schemas, Settings, and Credit Breaker

## 1. The problem it solves, in plain words

The frontend cannot call Sarvam APIs directly because that would expose your API key in the browser, and nothing would stop a bug or loop from draining your 1,000-credit budget. This module builds the server-side foundation: a typed FastAPI server that loads secrets safely from `.env`, validates every request against strict schemas matching the frontend, and enforces a hard credit cap before any paid synthesis, transcription, or LLM call runs.

---

## 2. How data flows through it, with one real example from input to output

Suppose the frontend sends `POST /v1/runs` with:

```json
{
  "title": "Hindi banking smoke run",
  "packs": ["banking"],
  "models": ["bulbul:v4-flash"],
  "speaker": "ishita_hi_banking",
  "creditCap": 15.0
}
```

1. **Pydantic validation (`src/toneops/schemas.py`):** `CreateRunRequest` converts the incoming `camelCase` key `creditCap` into Python `credit_cap`, checks that `packs` and `models` are non-empty allowed values, and confirms `credit_cap` is between `0` and `1000`.
2. **Speaker check (`src/toneops/main.py`):** `create_run` checks `SPEAKERS_BY_MODEL["bulbul:v4-flash"]`. If someone passed a `bulbul:v3` speaker such as `"meera"`, FastAPI rejects the request with HTTP `422`.
3. **Credit cap check (`src/toneops/credit_breaker.py`):** If the requested `credit_cap` (`15.0`) is greater than the session cap (`80.0` from `TONEOPS_SESSION_CREDIT_CAP`), `CreditCapExceededError` is raised and converted into HTTP `402` JSON.
4. **Run registration:** `breaker.register_run(run_id, 15.0)` records the per-run ceiling, a `BenchmarkRun` object is stored in memory, and FastAPI returns HTTP `201` with `camelCase` JSON matching `frontend/src/lib/types.ts`.

---

## 3. Walkthrough of each file and the important functions

- `src/toneops/config.py`:
  - `Settings` subclasses `pydantic_settings.BaseSettings` and reads `.env` once via `get_settings()` (`@lru_cache`).
  - *Term:* **SecretStr** - a Pydantic wrapper that hides raw secret values (like `SARVAM_API_KEY`) as `**********` whenever an object is printed or logged.
  - `has_sarvam_key()` returns a boolean for `/health` without exposing the key.
  - `get_sarvam_key()` returns the raw value only inside server code, or raises `ValueError` if missing.
  - `sarvam_timeout_sec` defaults to `90.0` so slow TTS responses do not time out at 60 seconds.
- `src/toneops/schemas.py`:
  - `CamelModel` sets `alias_generator=to_camel` and `populate_by_name=True`, so Python code uses `snake_case` while JSON responses use `camelCase` matching the TypeScript interfaces.
  - *Term:* **Pydantic schema** - a runtime validation model that parses incoming JSON and rejects invalid types, missing fields, or out-of-range numbers before handler logic runs.
  - Defines `WordTimestamp`, `AlignedWord`, `FailedField`, `FixAttempt`, `CaseEvaluation`, `BenchmarkRun`, `CreateRunRequest`, `HumanReviewRequest`, `ModelScoreRow`, `ScorecardSummary`, `CreditStatusResponse`, and `HealthResponse`.
  - `SPEAKERS_BY_MODEL` prevents incompatible `(model, speaker)` pairs at the API boundary.
- `src/toneops/credit_breaker.py`:
  - *Term:* **Credit breaker** - a guard inspired by the circuit-breaker pattern that blocks paid API calls once spend would cross a configured budget ceiling.
  - `estimate_tts_credits`, `estimate_stt_credits`, `estimate_llm_credits`, and `estimate_single_case_credits` compute conservative pre-call credit estimates.
  - `CreditBreaker` guards both `session_cap` (`80.0` for Day 1) and per-run caps with a `threading.Lock` so concurrent requests cannot race past the limit.
  - `reserve(amount, run_id=...)` deducts the estimate atomically and returns a `CreditReservation`. Calling `.commit(actual)` settles to real spend, while `.release()` refunds the reservation if the network call fails. Both methods are idempotent.
- `src/toneops/main.py`:
  - `create_app(settings=None)` builds the FastAPI app with CORS for `localhost:3000`, dependency aliases (`SettingsDep`, `BreakerDep`, `StoreDep`), and an exception handler mapping `CreditCapExceededError` to HTTP `402`.
  - Endpoints: `GET /health`, `GET /v1/credits`, `GET /v1/runs`, `POST /v1/runs`, `GET /v1/runs/{run_id}`, `POST /v1/runs/{run_id}/cases/{case_id}/review`, and `GET /v1/scorecard`.
- `tests/test_config_and_breaker.py` & `tests/test_api.py`:
  - 13 unit tests verifying secret masking, missing-key errors, credit estimates, session/run caps, idempotent reservations, camelCase serialization, speaker mismatch `422`, over-cap `402`, `404` on missing runs, and honest zero scorecard metrics.

---

## 4. Why this design and library, what else we could have used, and the trade-off

- **FastAPI + Pydantic v2:** FastAPI gives async endpoints, automatic OpenAPI docs at `/docs`, and native Pydantic validation. Alternative: Flask with Marshmallow (lighter, but requires extra plugins for async and typed schemas). Trade-off: Pydantic adds a small validation cost per request in exchange for strict contract safety.
- **Factory function (`create_app`):** Taking an optional `Settings` object makes tests deterministic and avoids reading your real `.env` during pytest. Alternative: one global module-level `app` (simpler to read, harder to isolate tests).
- **Reserve-then-settle `CreditBreaker`:** Checking `used + estimate <= cap` *before* calling Sarvam prevents concurrent calls from both passing a naive `if used < cap` check. Trade-off: in-memory locking only protects a single Python worker process; multi-worker production deployments would need Redis or Postgres atomic counters.

---

## 5. What can fail and how we handle it

- **Missing `SARVAM_API_KEY`:** `GET /health` still responds with `sarvamKeyConfigured: false` instead of crashing at startup; `get_sarvam_key()` raises `ValueError` only when live synthesis is actually attempted.
- **Invalid `(model, speaker)` combination:** Rejected with HTTP `422` using `SPEAKERS_BY_MODEL`.
- **Budget exhaustion:** Raises `CreditCapExceededError` before the external HTTP request fires, returning HTTP `402` with `scope`, `requested`, `used`, and `cap`.
- **Double `commit()` or `release()`:** Ignored via `_settled` flag so spend is never double-counted or double-refunded.
- **Unfinished / untested items:** Runs are currently stored in memory (not SQLite/Supabase yet), `POST /v1/runs` does not execute live Sarvam calls yet (that arrives in Step 4), and `ScorecardSummary` honestly returns zeros and `isSampleData: true` until real clips and human labels exist.

---

## 6. A 60 second spoken explanation you can use in interviews

"ToneOps evaluates Indian multilingual voice output by synthesizing hard sentences, transcribing them back, and checking critical fields like currency and booking codes. Because each evaluation spends real API credits, I built the FastAPI backend skeleton around two safety boundaries first. First, Pydantic v2 settings load the Sarvam API key strictly server-side using `SecretStr` so credentials never reach the browser or logs, and strict schemas mirror our TypeScript frontend types using automatic camelCase aliasing. Second, I implemented a thread-safe reserve-then-settle credit breaker. Before any paid API call fires, the caller reserves a conservative cost estimate under a lock; if it would cross either the session cap or the per-run cap, it raises a `CreditCapExceededError` and returns HTTP 402 before touching the network. If the call succeeds, we settle to actual spend; if it fails, we release the reservation. All 13 unit tests run offline with zero paid calls."

---

## 7. Five likely interview questions with answers

1. **Why use reserve-then-settle instead of checking spend after each API call?**
   Checking after the call lets you overrun the budget on the last request or under concurrency when multiple requests start while `used < cap`. Reserving under a lock before calling guarantees the worst-case spend never crosses the ceiling.
2. **How do you make sure API keys never leak into logs or responses?**
   `SARVAM_API_KEY` is typed as `SecretStr` inside `Settings`, so `repr(settings)` redacts it. The frontend calls `/api/v1/*` through Next.js rewrites to FastAPI, and `/health` returns only a boolean `sarvamKeyConfigured`.
3. **Why did you use `Annotated[T, Depends(...)]` instead of `= Depends(...)`?**
   It is the modern FastAPI pattern that keeps function signatures clean and avoids Ruff's `B008` warning about calling functions inside default argument values.
4. **Why does the speaker validation happen in FastAPI when the frontend already filters speakers?**
   Client-side UI controls are for usability, not security or correctness. Any script or curl request can bypass the dropdown, so the backend enforces `SPEAKERS_BY_MODEL` directly.
5. **What breaks if you scale this FastAPI server to 4 Gunicorn workers?**
   Each worker would have its own in-memory `CreditBreaker` and `runs_store`, allowing up to 4x the session cap to be spent. To scale horizontally, both state maps must move to a shared store like Postgres or Redis with atomic updates.

---

## 8. One small change you can try, to check you understand it

Add a `GET /v1/models` endpoint in `src/toneops/main.py` that returns `SPEAKERS_BY_MODEL`, then add a test in `tests/test_api.py` asserting that `bulbul:v4-flash` and `bulbul:v3` have non-empty, disjoint speaker lists. Run `.venv/bin/pytest -v` to confirm it passes.
