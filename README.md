# ToneOps

**Multilingual Voice Evaluation Harness, Repair Loop, and Guardrail for Indian AI Systems**

---

## The Problem

Voice agents and text-to-speech (TTS) pipelines in India read critical numbers, banking amounts, railway PNR codes, clinical dosages, and code-mixed Hindi-English or Marathi-English sentences. A synthesized clip can sound completely fluent to a casual listener while dropping a zero in `₹1,840` (speaking `184`), skipping a digit in a 10-digit booking code, or misreading a medicine name.

Worse, automated speech-to-text (STT) checks fail in both directions:
- **False alarms:** A valid Devanagari or Romanized spoken form (`पाँच` vs `5`, `Metformin` vs `मेटफॉर्मिन`) spikes raw Word Error Rate (WER) even when the audio is right.
- **Silent misses:** An STT language model can auto-correct a slurred digit and hide a real voice bug.

Manual listening does not scale across releases, and generic WER stress benches stop at reporting numbers instead of proving fixes or guarding production.

---

## What ToneOps Is

ToneOps is an **end-to-end voice evaluation harness and guardrail** built for Indian multilingual voice output. It catches critical spoken failures before callers hear them, repairs pronunciation defects in a controlled one-retry loop, measures how accurate its own judge is against human labels, and blocks regressions before deployment.

### Core System Pillars

1. **Multilingual Evaluation Harness**
   - Tests high-risk domain packs (`banking`, `railways`, `health`, `code_switching`, `expressive`) across `hi-IN` and `mr-IN`.
   - Compares Sarvam Bulbul models (`bulbul:v4-flash`, `bulbul:v3`, plus configurable account-enabled endpoints) with strict `(model, speaker)` validation before any API call.
   - Transcribes every clip with `saaras:v4` in both `verbatim` and `codemix` modes with word-level timestamps.

2. **Word-Aligned Failure Inspector**
   - Visualizes audio waveforms (`wavesurfer.js`) with timestamp-verified anomaly regions (never guessed positions).
   - Aligns **Expected** vs **Heard** tokens word by word so reviewers spot broken amounts, codes, and tag leaks in seconds.
   - Treats every mismatch as a **suspected failure** until human review confirms whether it is a TTS bug, an STT error, or an accepted spoken variant, tracking **judge precision and recall** over time.

3. **One-Retry Pronunciation Repair Loop**
   - Uses `sarvam-105b` (and `dict_id` pronunciation dictionaries where supported) to propose a schema-valid repair.
   - Retests once within a hard session credit breaker and displays **before-and-after audio and WER** side by side (`fixed`, `unchanged`, or `worse`).

4. **CI Gate & Runtime Guardrail**
   - **CI Regression Gate:** Fails builds when critical entity accuracy or WER regresses beyond release thresholds using recorded fixtures (zero CI credit burn).
   - **Verified Guard Proxy:** Caches verified clips, enforces latency/cost caps, and falls back safely when needed.

---

## Stack

- **Frontend:** Next.js (App Router), TypeScript, Tailwind CSS, Motion, Lenis, `wavesurfer.js`
- **Backend & Workflow:** Python 3.12 (`uv`), FastAPI, Pydantic, LangGraph, LangChain helpers, `sarvamai`, `jiwer`, `librosa`
- **Storage & Caching:** PostgreSQL / SQLite, Redis (guard proxy cache), Langfuse tracing

---

## Current Repository Status

- **Ready now:** Full Next.js frontend UI (`Overview`, `Failure Inspector`, `Scorecard`) running on sample fixtures, plus pinned Python dependency environment (`pyproject.toml`, `uv.lock`).
- **In progress (Day 1 next steps):** FastAPI backend skeleton, credit breaker, live Sarvam TTS -> STT -> 105B smoke pipeline, and recorded unit tests.

## Quick Start (Frontend UI)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` to explore the live story flow, Failure Inspector (`Space` to play/pause, `J`/`K` to cycle flagged failures), and Scorecard.
