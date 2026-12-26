# 07. Ecosystem Hub, Multi-Product Workflows, Persistence & Beta Voice Alias

## 1. The Problem It Solves
Day 1 proved ToneOps could synthesize and audit speech on sample fixtures. Day 2 turned it into a live, multi-product system that:
- Accepts **any custom sentence** (not only hardcoded pack examples) and automatically detects risky entities (`₹` amounts, dosages, 6-16 digit codes).
- Persists runs and real WAV audio in SQLite so refreshes and restarts keep your evaluations intact.
- Combines **Mayura / Sarvam Translate**, **Document AI**, **Dictate**, **Language ID**, **Bulbul**, and **Saaras** into purposeful workflows.
- Compares multiple TTS models side by side (including an early-access **Beta Voice** alias whose real model ID stays strictly in server-side env vars).
- Eliminates false alarms on fluent English speech by parsing spoken English numbers (including `"point"` decimals) and aligning words with `difflib.SequenceMatcher`.

## 2. How Data Flows Through It
Example (`POST /v1/workflows/translate-and-audit`):
1. Reviewer enters `"Your EMI of Rs. 1,840 is due on the 5th of next month."` and selects `mr-IN`.
2. `CreditBreaker` reserves a conservative translation estimate.
3. `run_translate` calls `mayura:v1` (`code-mixed`, `spoken-form-in-native`) and produces a Marathi spoken prompt.
4. `extract_entities_from_text` auto-detects `₹1840`.
5. For every selected model (`beta-voice`, `bulbul:v4-flash`, or `bulbul:v3`), `evaluate_case` resolves `"beta-voice"` via `TONEOPS_BETA_TTS_MODEL` right before calling Sarvam TTS, runs dual `saaras:v4` STT (`verbatim` + `codemix`), runs deterministic entity checks, and saves WAV bytes to disk + SQLite.
6. Frontend plays the real clip through Next.js's `/api/v1/audio/...` proxy rewrite.

## 3. File Walkthrough
- `src/toneops/store.py`: Thread-safe stdlib `sqlite3` store with `runs` (JSON payload + specs) and `audio_blobs` (raw WAV bytes).
- `src/toneops/ecosystem.py`: Honest 11-product Sarvam ecosystem catalog (`6 Live API`, `1 Target audited`, `4 Roadmap`) plus live SDK wrappers for Translate, Language ID, Document AI capabilities, and Dictate.
- `src/toneops/workflows.py`: `pick_speaker_for_model` (safe cross-model speaker lookup), `build_doc_test_candidates` (document text -> voice tests), and `build_dictate_to_test_result` (dictated note -> locale + entities).
- `src/toneops/config.py`: Cumulative daily credit cap (`compute_hackathon_day`, `effective_session_credit_cap`: Day 1 = `80`, Day 2 = `160`, Day 3 = `240`, etc.) and `SecretStr`-wrapped `TONEOPS_BETA_TTS_MODEL`.
- `src/toneops/checkers.py`: Spoken English number parser (`_extract_spoken_english_numbers` including `"point"` decimals), space-insensitive proper-noun matching, `difflib.SequenceMatcher` alignment, and `extract_entities_from_text`.
- `frontend/src/components/StudioWorkflows.tsx`: 3-tab studio UI (**Translate + Audit**, **Doc to Tests**, **Dictate to Test** with browser `MediaRecorder` + file upload).
- `frontend/src/components/EcosystemHub.tsx`: 11-product ecosystem matrix and utility console.
- `frontend/src/lib/caseLabels.ts`: Human-readable names for showcase and custom cases.

## 4. Why This Design & Trade-Offs
- **SQLite vs Postgres/Supabase:** Stdlib `sqlite3` requires zero extra infra or keys for a solo 5-day build, storing both JSON and WAV bytes in one file. Trade-off: Render's free disk resets on full container redeploy, so persistent showcase clips are committed as static WAVs in `frontend/public/sample-audio/`.
- **Opaque `beta-voice` alias:** Keeps early-access model identifiers out of git, API responses, and client bundles while letting reviewers test side by side as soon as `TONEOPS_BETA_TTS_MODEL` is set.
- **`SequenceMatcher` vs naive index alignment:** Prevents a single expanded number (`"Rs. 1,840"` -> 6 spoken words) from shifting every trailing word in the diff view.

## 5. What Can Fail & How We Handle It
- **Mismatched speaker IDs across models:** `SPEAKERS_BY_MODEL` is locked to `sarvamai==0.1.54a1` via an automated unit test (`test_speakers_registry_matches_installed_sdk`).
- **Missing `TONEOPS_BETA_TTS_MODEL`:** Returns clean HTTP `503` without leaking any internal identifier.
- **Credit cap overrun:** `CreditBreaker` reserves before every paid call and releases on exceptions, returning HTTP `402` if a cap would be exceeded.
- **STT hallucinations:** Dual `verbatim` + `codemix` comparison catches cases like `ADV-IFSC-EN` (verbatim 3 zeros vs codemix 4 zeros) and routes them to human review.

## 6. 60-Second Interview Summary
ToneOps is an evaluation harness and release guardrail for Indian multilingual voice agents across 11 locales. On Day 2 I connected our FastAPI Docker backend on Render to our Next.js frontend on Vercel through same-origin `/api/v1/*` rewrites so API keys never reach the browser. I added custom sentence evaluation with auto-entity detection, SQLite persistence for runs and WAV blobs, cumulative day-by-day credit caps, and three multi-product Sarvam workflows combining Mayura Translate, Document AI, Dictate, Language ID, Bulbul, and Saaras. During live adversarial testing I caught real issues including markup tag leakage, slash-date misreading, and a codemix STT extra-zero insertion on IFSC codes, while fixing our own checker's spoken-decimal parsing and switching word alignment to `SequenceMatcher`.

## 7. Five Likely Interview Questions
1. **Why keep an opaque alias like `beta-voice`?** To decouple public client contracts and repos from private/unreleased server-side model IDs using environment configuration.
2. **Why not rely on aggregate WER?** Fluent sentences can have high WER from valid normalization (`"1,840"` vs `"one thousand eight hundred and forty"`) while a single dropped digit (`"2.5 mg"` vs `"25 mg"`) has low WER but breaks the call.
3. **Why run both `verbatim` and `codemix` STT?** `verbatim` reflects what was literally spoken word by word; `codemix` normalizes Indian amounts back to digits. Disagreements pinpoint whether TTS or STT caused the error.
4. **How do you prevent concurrent requests from blowing past your API budget?** `CreditBreaker` holds a mutex lock, atomically reserves conservative upper-bound estimates before each paid call, and settles or releases in a `try/except`.
5. **What caused the false `BANK-EN-01` and `ADV-PAISA-EN` errors?** Our original parser only looked for digit tokens and split around `"point"`. Adding spoken English number parsing (with decimal `"point"` support) and `SequenceMatcher` alignment eliminated those false positives.

## 8. One Small Change You Can Try
Add `"milligram"` -> `"mg"` and `"milliliter"` -> `"ml"` normalization inside `_extract_dosage_values` in `src/toneops/checkers.py` so `ADV-DECIMAL-EN` (`"zero point zero five milligram"`) evaluates cleanly as `PASS`.
