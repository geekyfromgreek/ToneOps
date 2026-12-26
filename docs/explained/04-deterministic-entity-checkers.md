# 04. Deterministic Multilingual Entity Checkers

## 1. The problem it solves, in plain words

On Day 1 we learned that `sarvam-105b` rejects `reasoning_effort="none"` and spends over 2,000 thinking tokens even on `low` effort for a simple number check. Meanwhile, `saaras:v4` `codemix` already converts spoken Hindi amounts like `"एक हज़ार आठ सौ चालीस रुपये"` directly back to `"₹1840"` in ~200 ms. This module runs fast, deterministic Python checks on currency, booking codes, and dosages across 11 Indian locales *first*, and only flags `needs_llm_review=True` when the transcript is genuinely ambiguous.

---

## 2. How data flows through it, with one real example from input to output

Input (real Day 1 smoke output):
- `expected_text`: `"आपका EMI ₹1,840 है, कृपया 5 तारीख तक जमा करें।"`
- `verbatim_transcript`: `"आपका ई एम आई एक हज़ार आठ सौ चालीस रुपये है कृपया पाँच तारीख तक जमा करें।"`
- `codemix_transcript`: `"आपका EMI ₹1840 है, कृपया 5 तारीख तक जमा करें।"`
- `entities`: `[CriticalEntity(id="f-emi", field_name="emi_amount", field_type="currency", expected_value="₹1,840")]`

1. `normalize_digits` converts any Indic decimal digits (Devanagari, Bengali, Gujarati, Tamil, Telugu, Kannada, Malayalam, Odia, Gurmukhi) into ASCII `0-9`.
2. `_check_entity` extracts `1840` from both expected (`₹1,840`) and `codemix` (`₹1840`), strips commas and trailing decimal zeros, and confirms an exact numeric match.
3. `compute_wer` (from `jiwer`) scores overall word error rate.
4. `align_words` pairs expected and heard tokens for the Audio Debugger view, attaching real `WordTimestamp` spans only when provided.
5. Output: `CheckResult(status="pass", entity_f1=1.0, failed_fields=[], needs_llm_review=False)`.

---

## 3. Walkthrough of each file and the important functions

- `src/toneops/checkers.py`:
  - `SUPPORTED_INDIAN_LANGUAGES`: All 11 Indian locales supported by Sarvam (`hi-IN`, `mr-IN`, `bn-IN`, `gu-IN`, `kn-IN`, `ml-IN`, `od-IN`, `pa-IN`, `ta-IN`, `te-IN`, `en-IN`).
  - `normalize_digits(text)`: Translates 9 Indic Unicode digit blocks to ASCII `0-9` via `str.translate`.
  - `normalize_number_str(raw)`: Strips commas and trailing decimal zeros (`"1,840.00"` -> `"1840"`).
  - `_extract_currency_values`, `_extract_dosage_values`, `_extract_digit_sequences`: Regex extractors handling Indian currency symbols/words (`₹`, `Rs.`, `INR`, `रुपये`), medical doses (`2.5 mg`, `5 ml`), and both contiguous and spaced digit sequences (`"4 8 2 1 9 5 0 3 1 7"` -> `"4821950317"`).
  - `align_words`: Produces `AlignedWord` items (`exact`, `variant`, `mismatch`) linked to `field_id` and real STT timestamps.
  - `evaluate_case_deterministic`: Combines entity checks, WER, entity F1, status (`pass` / `review` / `fail`), and `needs_llm_review`.
- `tests/test_checkers.py`: 7 unit tests covering 11 locales, Indic digit scripts, Day 1 smoke pass, dropped-zero currency fail with timestamps, spaced vs truncated PNR codes, decimal dosages, and proper-noun ambiguity routing to `review`.

---

## 4. Why this design and library, what else we could have used, and the trade-off

- **Deterministic Python + `jiwer` before LLM judging:** Runs in under 1 ms at zero credit cost and never hallucinates on numbers. Alternative: sending every case to `sarvam-105b` (costs credits and adds ~7s latency per case). Trade-off: regex checks cannot interpret rare idiomatic phrasing without `accepted_forms`, which is why ambiguous misses cleanly route to `review` (`needs_llm_review=True`).

---

## 5. What can fail and how we handle it

- **Spoken words without digits in `codemix`:** Instead of falsely hard-failing, `_check_entity` returns `(matched=False, ambiguous=True)` and routes the case to `review` so a human or LLM can verify it.
- **Proper-noun transliterations (e.g., `"ToneOps"` vs `"tone ops"`):** Marked `review` rather than `fail` so STT spacing differences do not inflate bug counts.
- **Unfinished items:** Not yet wired to the live `POST /v1/runs` endpoint (that arrives in Day 2 Step 3). Also currently aligns tokens positionally; upgrading to Levenshtein/DP token alignment handles inserted/deleted words better.

---

## 6. A 60 second spoken explanation you can use in interviews

"After discovering on Day 1 that `sarvam-105b` consumes over 2,000 reasoning tokens even on low effort, I moved all high-signal critical-field checks into a deterministic Python module that runs in under a millisecond for zero credits. It normalizes decimal digits across nine Indic Unicode blocks into ASCII, strips Indian comma formatting, collapses spaced PNR or OTP digits, and validates exact dosages across all 11 supported Indian locales. We cross-check both `saaras:v4` `verbatim` and `codemix` transcripts, attach verified STT timestamps when a field fails, and only route genuinely ambiguous misses to `review` for LLM or human adjudication. That cuts latency by orders of magnitude while preventing false bugs from noisy STT."

---

## 7. Five likely interview questions with answers

1. **Why normalize Indic Unicode digit blocks instead of only matching ASCII `0-9`?**
   Transcripts in Hindi, Marathi, Bengali, Tamil, or Gujarati frequently emit native numerals like `१,८४०` or `௧௮௪௦`. Translating all 9 Indic decimal blocks prevents false failures on correct speech.
2. **How do you handle a PNR spoken digit-by-digit?**
   `_extract_digit_sequences` collapses whitespace-separated single digits (`"4 8 2 1 9 5 0 3 1 7"`) back into `"4821950317"` before comparing to the expected code.
3. **Why return `review` instead of `fail` when a proper noun misses exact matching?**
   STT frequently splits brand names (`"ToneOps"` -> `"tone ops"`). Routing to `review` keeps automated judge precision honest and lets humans confirm real TTS errors.
4. **Where do waveform highlight timestamps come from?**
   `_find_timestamp_for_value` searches real `WordTimestamp` entries returned by `saaras:v4`. If none exist, it returns `(None, None)` so the UI never draws fake markers.
5. **What is the limitation of positional alignment in `align_words`?**
   If TTS inserts or drops a single early word, subsequent indices shift. Replacing positional pairing with dynamic-programming edit alignment will keep later tokens aligned cleanly.

---

## 8. One small change you can try, to check you understand it

Add a test in `tests/test_checkers.py` for an OTP spoken in Devanagari digits (`"ओटीपी ४८२१९० है"`) with `expected_value="482190"` and verify it returns `status="pass"`.
