<p align="center">
  <img src="assets/toneops-hero.svg" alt="ToneOps storytelling hero banner showing a Hindi banking voice error caught, repaired, and verified" width="100%" />
</p>

<p align="center">
  <a href="https://toneops.vercel.app"><img src="https://img.shields.io/badge/Live_UI-toneops.vercel.app-6750B9?style=flat-square" alt="Live UI" /></a>
  <a href="https://toneops.onrender.com/health"><img src="https://img.shields.io/badge/Live_API-toneops.onrender.com-1F7A55?style=flat-square" alt="Live API" /></a>
  <img src="https://img.shields.io/badge/Tests-26%2F26_passing-1F7A55?style=flat-square" alt="26/26 tests passing" />
  <img src="https://img.shields.io/badge/Locales-11_Indian_languages-5a4b99?style=flat-square" alt="11 Indian locales" />
  <img src="https://img.shields.io/badge/Python-3.12-1b1a21?style=flat-square" alt="Python 3.12" />
</p>

**ToneOps** is evaluation harness and guardrails infrastructure for Indian multilingual voice agents. It catches high-risk spoken failures (`₹` amounts, 10-digit PNRs, OTPs, clinical dosages, and code-mixed prompts) before callers hear them, then closes the loop with a controlled one-retry repair and human-verified sign-off.

---

## Why This Problem Is Real

<p align="center">
  <img src="assets/toneops-story.svg" alt="Three high-stakes Indian voice failure scenarios: Banking amount drop, Railways PNR digit drop, and Health dosage decimal drop" width="100%" />
</p>

Voice models routinely sound natural while failing silently on **non-standard words** (currency, numbers, identifiers, units, and abbreviations). In banking, travel, and healthcare, aggregate Word Error Rate (WER) hides the exact mistakes that break user trust: dropping a zero in `₹1,840`, truncating a digit in a 10-digit PNR, or reading `2.5 mg` as `25 mg`.

Research and production engineering teams document the same pattern:
- **[Transformer-based Models of Text Normalization for Speech Applications (arXiv:2202.00153)](https://arxiv.org/abs/2202.00153):** Numbers, currencies, and identifiers depend on surrounding context to decide between cardinal, ordinal, and digit-by-digit spoken forms.
- **[A Multi-Task Learning Model for Jointly Performing Text Normalization, POS Tagging, and Homograph Disambiguation (arXiv:2401.06321)](https://arxiv.org/abs/2401.06321):** Treating text normalization in isolation causes avoidable pronunciation and meaning errors in speech synthesis.
- **[Deepgram Voice Agent Evaluation Guides](https://deepgram.com/learn):** Production voice evaluations prioritize **entity accuracy**, **streaming latency**, and messy real-world audio over clean-dataset WER averages.

---

## How ToneOps Closes the Loop

<p align="center">
  <img src="assets/toneops-loop.svg" alt="ToneOps closed evaluation and one-retry repair loop" width="100%" />
</p>

ToneOps treats every transcript mismatch as a **suspected failure** because speech-to-text makes errors too:
1. **Synthesize (`Bulbul`):** Generates speech across 5 high-risk packs (`banking`, `railways`, `health`, `code_switching`, `expressive`) with strict `(model, speaker)` validation.
2. **Transcribe (`Saaras` dual STT):** Runs both `verbatim` (with verified word-level timestamps) and `codemix` (normalizing spoken Indian amounts straight back to digits).
3. **Deterministic Audit first (`src/toneops/checkers.py`):** Translates digits across 9 Indic Unicode blocks (`०-९`, `০-৯`, `૦-૯`, `੦-੯`, `୦-୯`, `௦-௯`, `౦-౯`, `೦-೯`, `൦-൯`) and checks exact currency, sequence, and dosage accuracy in under 1 ms before touching an LLM.
4. **Controlled Repair Loop (`Sarvam 105B` + `dict_id`):** When an entity fails, ToneOps proposes a spoken rewrite or pronunciation dictionary override, retests once inside a hard credit cap, and compares before/after audio and WER.
5. **Human-Calibrated Guardrail:** Reviewers confirm bugs, mark valid spoken variants, or flag STT slips in **Audio Diagnostics**, tracking judge precision and recall so confirmed fixes feed back into regression checks.

---

## Live Architecture (Zero-Secret Frontend)

<p align="center">
  <img src="assets/toneops-deploy.svg" alt="Zero-secret production deployment architecture connecting Vercel, Render Docker FastAPI, and Sarvam AI" width="100%" />
</p>

- **Live UI:** [toneops.vercel.app](https://toneops.vercel.app) (Next.js App Router with automatic **Live API / Sample data** toggle)
- **Live API:** [toneops.onrender.com/health](https://toneops.onrender.com/health) (FastAPI in Docker with thread-safe `CreditBreaker`)
- **API Docs:** [toneops.onrender.com/docs](https://toneops.onrender.com/docs)

---

## Sarvam Ecosystem Coverage (11 Products)

| Product | Status | Role in ToneOps |
| --- | --- | --- |
| **Bulbul** | `Live API` | Synthesizes multilingual test packs and applies `dict_id` pronunciation overrides. |
| **Saaras** | `Live API` | Dual STT (`verbatim` + `codemix`) with real word timestamps and INR normalization. |
| **Sarvam 105B** | `Live API` | Proposes spoken rewrites and repair notes inside a hard 1-retry cap. |
| **Mayura / Sarvam Translate** | `Live API` | Translates prompts across 11 Indian locales in code-mixed spoken form (`POST /v1/tools/translate`). |
| **Dictate** | `Live API` | Transcribes spoken reviewer prompts and bug notes (`POST /v1/tools/dictate`). |
| **Document AI** | `Live API` | Inspects parsing capabilities and extracts risky entities from docs (`GET /v1/tools/doc-ai/capabilities`). |
| **Voice Agents** | `Target Audited` | Primary production system evaluated and guarded before release. |
| **Token Factory** | `Roadmap` | Planned batch eval throughput and token budget telemetry. |
| **Sarvam Prism** | `Roadmap` | Planned trace export alongside human-calibrated review verdicts. |
| **Content Studio** | `Roadmap` | Planned QA gate for generated multilingual audio assets. |
| **Cowork** | `Roadmap` | Planned team review queues for confirmed voice bug triage. |

## Cumulative Daily Credit Cap

`CreditBreaker` automatically computes the active session ceiling from `TONEOPS_HACKATHON_START_DATE` (`2026-12-25` in IST) and `TONEOPS_DAILY_CREDIT_CAP` (`80.0` cr/day), capped at `TONEOPS_TOTAL_CREDIT_BUDGET` (`1000.0` cr):

- **Day 1 (Dec 25):** `80 cr`
- **Day 2 (Dec 26):** `160 cr` (Day 1 + Day 2)
- **Day 3 (Dec 27):** `240 cr` (Day 1 + Day 2 + Day 3)
- **Day 4 (Dec 28):** `320 cr`
- **Day 5 (Dec 29):** `400 cr`

Set `TONEOPS_SESSION_CREDIT_CAP` explicitly to override the automatic cumulative cap.

---

## Language Coverage (11 Indian Locales)

| Code | Language | Code | Language |
| --- | --- | --- | --- |
| `hi-IN` | Hindi | `ml-IN` | Malayalam |
| `mr-IN` | Marathi | `od-IN` | Odia |
| `bn-IN` | Bengali | `pa-IN` | Punjabi |
| `gu-IN` | Gujarati | `ta-IN` | Tamil |
| `kn-IN` | Kannada | `te-IN` | Telugu |
| `en-IN` | Indian English | | |

---

## Engineering Highlights

- **Deterministic-First Architecture:** Live API testing showed `sarvam-105b` rejects `reasoning_effort="none"` (HTTP `400`) and burns reasoning tokens on `low` effort. Running regex and Indic-digit checkers first keeps checks fast and cheap, with a deterministic rewrite fallback if the LLM returns empty content.
- **Thread-Safe `CreditBreaker`:** Reserves conservative cost estimates under a lock before every paid call and returns HTTP `402` if a session or per-run cap would be exceeded.
- **Zero-Secret Client:** `SARVAM_API_KEY` stays server-side in `SecretStr`; Vercel proxies `/api/health` and `/api/v1/*` straight to Render.
- **Verified `dict_id` Overrides:** Tested live with `client.pronunciation_dictionary.create`, confirming measurable audio and transcript changes when overriding brand and entity pronunciations.
- **Audio Diagnostics UI:** Interactive `wavesurfer.js` WebAudio waveform with real-timestamp-only red markers, word-by-word Expected vs Heard diff, JSON/Markdown report export, keyboard navigation (`Space`, `J`, `K`), dark mode, and mobile-responsive drawer/card layouts.

---

## Quick Start

### Backend (FastAPI + Tests)

```bash
cp .env.example .env
# Add SARVAM_API_KEY in .env (never commit it)

uv sync
.venv/bin/pytest -v
.venv/bin/uvicorn toneops.main:app --reload --port 8000
```

### Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` (and `http://127.0.0.1:8000/docs` for the OpenAPI docs).

---

## Architecture Documentation

Detailed module walkthroughs live in [`docs/explained/`](docs/explained/):
- [`01-frontend-ui-fixtures.md`](docs/explained/01-frontend-ui-fixtures.md)
- [`02-backend-skeleton-credit-breaker.md`](docs/explained/02-backend-skeleton-credit-breaker.md)
- [`03-day1-smoke-script.md`](docs/explained/03-day1-smoke-script.md)
- [`04-deterministic-entity-checkers.md`](docs/explained/04-deterministic-entity-checkers.md)
- [`05-live-pipeline-and-packs.md`](docs/explained/05-live-pipeline-and-packs.md)
- [`06-live-api-and-deployment.md`](docs/explained/06-live-api-and-deployment.md)

---

## Stack

- **Frontend:** Next.js (App Router), TypeScript, Tailwind CSS v4, Motion, Lenis, `wavesurfer.js`, Three.js
- **Backend:** Python 3.12 (`uv`), FastAPI, Pydantic v2, `pydantic-settings`, `sarvamai==0.1.54a1`, `jiwer`, Docker (Render)
- **Testing & Linting:** `pytest`, `ruff`, `tsc --noEmit`
