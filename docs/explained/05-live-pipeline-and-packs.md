# 05. 11-Language Packs and Live Evaluation Pipeline

## 1. The problem it solves, in plain words

Before this module, the backend skeleton could store run records in memory, but it could not actually execute a test pack against Sarvam, save audio clips, serve them to the browser, or run the one-retry pronunciation fix loop. This module adds curated test cases across 11 Indian locales and connects `Bulbul` TTS, `Saaras` dual STT, deterministic entity checkers, and `Sarvam 105B` repair into FastAPI behind our `CreditBreaker`.

---

## 2. How data flows through it, with one real example from input to output

1. `POST /v1/runs` selects matching cases from `DEFAULT_PACK_CASES` (for example `BANK-HI-01` in `hi-IN`: `"आपका EMI ₹1,840 है, कृपया 5 तारीख तक जमा करें।"`).
2. `POST /v1/runs/{run_id}/execute` calls `evaluate_case`:
   - Reserves an estimated credit slice in `CreditBreaker`.
   - Synthesizes audio via `LiveSarvamVoiceClient.synthesize` and saves `data/audio/{run_id}/BANK-HI-01.wav`.
   - Runs `saaras:v4` in both `verbatim` (with word timestamps) and `codemix` modes.
   - Scores entities with `evaluate_case_deterministic` (`checkers.py`) and attaches real `WordTimestamp` spans.
3. The Audio Diagnostics UI plays `/v1/audio/{run_id}/BANK-HI-01.wav`.
4. `POST /v1/runs/{run_id}/cases/{case_id}/review` records human confirmation (`confirmed_bug`, `stt_error`, or `valid_variant`).
5. `POST /v1/runs/{run_id}/cases/{case_id}/retest` calls `repair_case_once`: asks `sarvam-105b` for one rewrite (falling back to `deterministic_rewrite_fallback` if reasoning tokens exhaust `content`), resynthesizes **once**, re-transcribes, and reports `fixed`, `unchanged`, or `worse`.

---

## 3. Walkthrough of each file and the important functions

- `src/toneops/packs.py`: Curated `DEFAULT_PACK_CASES` spanning all 11 Indian locales (`hi-IN`, `mr-IN`, `bn-IN`, `gu-IN`, `kn-IN`, `ml-IN`, `od-IN`, `pa-IN`, `ta-IN`, `te-IN`, `en-IN`), plus `list_packs_summary()` and `select_cases()`.
- `src/toneops/pipeline.py`:
  - `SarvamVoiceClient` protocol: decouples pipeline logic from the live SDK so tests run offline with zero credit spend.
  - `LiveSarvamVoiceClient`: wraps `sarvamai==0.1.54a1` with `timeout=90.0`, `with_timestamps=True`, `timestamp_granularity="word"`, and `sarvam-105b` repair calls.
  - `deterministic_rewrite_fallback`: removes Indian commas, expands `₹` to `Rs. `, and spaces long digit codes if the reasoning model returns empty `content`.
  - `evaluate_case` and `repair_case_once`: full single-case eval and one-retry repair loop guarded by `CreditBreaker`.
- `src/toneops/main.py`: Adds `GET /v1/packs`, `GET /v1/audio/{run_id}/{filename}` (with path-traversal protection via `is_relative_to`), `POST /v1/runs/{run_id}/execute`, and `POST /v1/runs/{run_id}/cases/{case_id}/retest`.
- `tests/test_pipeline.py`: Offline end-to-end test using `FakeSarvamClient` proving create -> execute -> audio serve -> human review -> retest -> scorecard update.

---

## 4. Why this design and library, what else we could have used, and the trade-off

- **Protocol-based dependency injection (`SarvamVoiceClient`):** Lets FastAPI run real Sarvam calls in production while pytest swaps in `FakeSarvamClient` in milliseconds with zero network cost.
- **Deterministic fallback for `sarvam-105b`:** Directly addresses our Day 1 discovery where `sarvam-105b` returned empty `content` after burning 2,047 reasoning tokens.

---

## 5. What can fail and how we handle it

- **Credit cap hit mid-run:** `execute_run` catches `CreditCapExceededError`, stops cleanly without partial corruption, and sets `run.status = "stopped_cap"`.
- **Path traversal on `/v1/audio/{run_id}/{filename}`:** Resolved paths are checked with `target.is_relative_to(root)`, returning `404` for anything outside `data/audio/`.
- **Unfinished items:** Runs are still stored in memory (restart resets runs), and the Next.js frontend currently defaults to `useSampleOnly = true` until we deploy FastAPI and set `TONEOPS_API_ORIGIN` on Vercel.

---

## 6. A 60 second spoken explanation you can use in interviews

"To turn ToneOps from a skeleton into a working evaluation harness, I built a protocol-driven voice pipeline spanning 11 Indian locales. Each run pulls curated banking, railway, health, or code-mix prompts, reserves credits atomically, synthesizes speech via Bulbul, runs dual Saaras STT with word timestamps, and checks critical fields deterministically. When a reviewer hits retest, a one-retry repair loop calls Sarvam 105B with a deterministic rewrite fallback inspired by our Day 1 reasoning-token finding, resynthesizes once, and computes before/after WER. Using a Python `Protocol` lets the entire create, execute, audio-serving, human-review, and retest lifecycle pass 24 offline pytest tests in under half a second for zero credits."

---

## 7. Five likely interview questions with answers

1. **Why use a Python `Protocol` for `SarvamVoiceClient`?**
   It enables structural typing so test doubles never need to inherit from the live SDK wrapper, making offline end-to-end tests fast and deterministic.
2. **How do you prevent `/v1/audio/{run_id}/{filename}` from leaking arbitrary server files?**
   We call `.resolve()` on both `audio_root` and the requested path, verify `target.is_relative_to(root)`, and return `404` otherwise.
3. **What happens if `sarvam-105b` hits `finish_reason="length"` during a repair call?**
   `propose_repair` falls back to `deterministic_rewrite_fallback`, stripping Indian commas, expanding `₹`, and spacing out long digit strings so the one-retry loop never crashes.
4. **Why stop a run with `stopped_cap` instead of raising HTTP 500?**
   Stopping gracefully preserves every case already evaluated and gives reviewers real partial results instead of throwing away paid audio.
5. **What is the next step before making this multi-user in production?**
   Replace in-memory `runs_store` and `CreditBreaker` locks with Postgres/SQLite persistence and object storage for `.wav` files.

---

## 8. One small change you can try, to check you understand it

Add a new case in `src/toneops/packs.py` for your favorite city's railway PNR in Hindi or Marathi, then run `.venv/bin/pytest -v` and inspect `GET /v1/packs` to confirm the updated count.
