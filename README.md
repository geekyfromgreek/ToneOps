# ToneOps

**Multilingual Voice Reliability & Pronunciation Guard for Indian AI Systems**

ToneOps catches critical spoken errors in Indian multilingual voice output before callers hear them, proves pronunciation repairs with side-by-side audio verification, and blocks voice regressions automatically before release.

## Capabilities
- **Entity & Acoustic Audit:** Tests Hindi-English and Marathi-English prompts containing currency amounts (`₹1,840`), 10-digit PNRs, clinical dosages, and expressive cues across Sarvam Bulbul models (`bulbul:v4-flash` and `bulbul:v3`).
- **Dual-Mode STT Verification:** Transcribes synthesized clips using `saaras:v4` in both `verbatim` and `codemix` modes with word-level timestamps.
- **Measured Judge Accuracy:** Treats transcript mismatches as suspected failures, lets QA reviewers confirm bugs, and tracks judge precision and recall against human labels.
- **One-Retry Pronunciation Repair:** Proposes targeted dictionary (`dict_id`) or rewrite fixes with `sarvam-105b`, retests once within a strict credit cap, and compares before-and-after audio.

## Quick Start (Frontend UI)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`.
