<p align="center">
  <img src="assets/toneops-hero.svg" alt="ToneOps animated hero banner" width="100%" />
</p>

<p align="center">
  <a href="https://toneops.vercel.app"><img src="https://img.shields.io/badge/Live_UI-toneops.vercel.app-6750B9?style=flat-square" alt="Live UI" /></a>
  <img src="https://img.shields.io/badge/Python-3.12-1b1a21?style=flat-square" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/Tests-20%2F20_passing-1F7A55?style=flat-square" alt="20/20 tests passing" />
  <img src="https://img.shields.io/badge/Locales-11_Indian_languages-5a4b99?style=flat-square" alt="11 Indian locales" />
</p>

**ToneOps** is evaluation harness and guardrails infrastructure for Indian multilingual voice agents. It audits high-risk spoken outputs (`₹` amounts, 10-digit PNRs, OTPs, clinical dosages, and code-mixed prompts) before callers hear them, and quietly closes the loop with a controlled one-retry repair and re-verification cycle.

---

## Why This Problem Is Real

Voice models routinely sound natural while failing silently on **non-standard words** (currency, numbers, identifiers, units, and abbreviations). In banking, travel, and healthcare, aggregate Word Error Rate (WER) hides the exact mistakes that break user trust: dropping a zero in `₹1,840`, truncating a digit in a 10-digit PNR, or reading `2.5 mg` as `25 mg`.

Research and production engineering teams document the same pattern:
- **[Transformer-based Models of Text Normalization for Speech Applications (arXiv:2202.00153)](https://arxiv.org/abs/2202.00153):** Numbers, currencies, and identifiers depend on surrounding context to decide between cardinal, ordinal, and digit-by-digit spoken forms.
- **[A Multi-Task Learning Model for Jointly Performing Text Normalization, POS Tagging, and Homograph Disambiguation (arXiv:2401.06321)](https://arxiv.org/abs/2401.06321):** Treating text normalization in isolation causes avoidable pronunciation and meaning errors in speech synthesis.
- **[Deepgram Voice Agent Evaluation Guides](https://deepgram.com/learn):** Production voice evaluations prioritize **entity accuracy**, **streaming latency**, and messy real-world audio over clean-dataset WER averages.

---

## How ToneOps Works

<p align="center">
  <img src="assets/toneops-loop.svg" alt="ToneOps closed evaluation and repair loop" width="100%" />
</p>

ToneOps treats every transcript mismatch as a **suspected failure** because speech-to-text makes errors too:
1. **Synthesize (`Bulbul`):** Generates speech across high-risk packs (`banking`, `railways`, `health`, `code_switching`, `expressive`) with strict `(model, speaker)` validation.
2. **Transcribe (`Saaras` dual STT):** Runs both `verbatim` (with verified word-level timestamps) and `codemix` (normalizing spoken Indian amounts straight back to digits).
3. **Deterministic Audit first (`src/toneops/checkers.py`):** Translates digits across 9 Indic Unicode blocks (`०-९`, `০-৯`, `૦-૯`, `੦-੯`, `୦-୯`, `௦-௯`, `౦-౯`, `೦-೯`, `൦-൯`) and checks exact currency, sequence, and dosage accuracy in under 1 ms before touching an LLM.
4. **Controlled Repair Loop (`Sarvam 105B` + `dict_id`):** When an entity fails, ToneOps proposes a spoken rewrite or pronunciation dictionary override, retests once inside a hard credit cap, and compares before/after audio and WER.
5. **Human-Calibrated Guardrail:** Reviewers confirm bugs, mark valid spoken variants, or flag STT slips in **Audio Diagnostics**, tracking judge precision and recall so confirmed fixes feed back into regression checks.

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

- **Deterministic-First Architecture:** Real Day 1 API testing showed `sarvam-105b` rejects `reasoning_effort="none"` (HTTP `400`) and spends over 2,000 reasoning tokens on `low` effort. Running regex/Indic-digit checkers first keeps checks fast and cheap while reserving reasoning tokens for hard repair proposals.
- **Thread-Safe `CreditBreaker`:** Reserves conservative cost estimates under a lock before every paid call and returns HTTP `402` if a session or per-run cap would be exceeded.
- **Zero-Secret Client:** `SARVAM_API_KEY` stays server-side in `SecretStr`; the Next.js frontend talks to FastAPI through `/api/v1/*` rewrites.
- **Verified `dict_id` Overrides:** Tested live with `client.pronunciation_dictionary.create`, confirming measurable audio and transcript changes when overriding brand/entity pronunciations.
- **Audio Diagnostics UI:** Interactive `wavesurfer.js` WebAudio waveform with real-timestamp-only red markers, word-by-word Expected vs Heard diff, keyboard navigation (`Space`, `J`, `K`), dark mode, and mobile-responsive drawer/card layouts.

---

## Repository Status

- **Frontend UI (`https://toneops.vercel.app`):** Mobile-responsive Next.js App Router UI (`Home`, `Test Your Agent`, `Audio Diagnostics`, `Scorecard`) currently running on clearly labelled sample data.
- **Backend & Checkers (`src/toneops/`):** FastAPI skeleton, Pydantic v2 schemas, `CreditBreaker`, `checkers.py` (11 Indian locales + 9 Indic digit blocks), `20/20` offline pytest checks passing in `0.23s`.
- **Live SDK Smoke Script (`scripts/smoke_day1.py`):** Verified end-to-end against `sarvamai==0.1.54a1` (`Bulbul`, `Saaras` `verbatim` + `codemix` with 17 word timestamps, `Sarvam 105B`, and `dict_id`).
- **Next up:** Connecting live benchmark packs and the one-retry repair loop directly into the hosted FastAPI backend so `toneops.vercel.app` runs live end-to-end evaluations.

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

---

## Stack

- **Frontend:** Next.js (App Router), TypeScript, Tailwind CSS v4, Motion, Lenis, `wavesurfer.js`
- **Backend:** Python 3.12 (`uv`), FastAPI, Pydantic v2, `pydantic-settings`, `sarvamai==0.1.54a1`, `jiwer`
- **Testing & Linting:** `pytest`, `ruff`, `tsc --noEmit`
