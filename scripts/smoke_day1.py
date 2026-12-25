"""Day 1 smoke script: run TTS -> STT (verbatim + codemix) -> sarvam-105b once.

Uses the server-side SARVAM_API_KEY from .env, reserves spend through CreditBreaker
before calling the API, saves the synthesized WAV locally, and logs latency and
estimated cost. Never prints or writes the API key.

Usage:
    .venv/bin/python scripts/smoke_day1.py
    .venv/bin/python scripts/smoke_day1.py --model bulbul:v4-flash --speaker ishita_hi_banking
"""

from __future__ import annotations

import argparse
import base64
import json
import time
from pathlib import Path

from sarvamai import SarvamAI

from toneops.config import get_settings
from toneops.credit_breaker import CreditBreaker, estimate_single_case_credits

DEFAULT_TEXT = "आपका EMI ₹1,840 है, कृपया 5 तारीख तक जमा करें।"
DEFAULT_LANG = "hi-IN"
DEFAULT_MODEL = "bulbul:v4-flash"
DEFAULT_SPEAKER = "ishita_hi_banking"
OUT_DIR = Path("data/smoke")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ToneOps Day 1 end-to-end smoke test")
    parser.add_argument("--text", default=DEFAULT_TEXT, help="Input text (<= 500 chars)")
    parser.add_argument("--language", default=DEFAULT_LANG, help="BCP-47 language code")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="TTS model ID")
    parser.add_argument("--speaker", default=DEFAULT_SPEAKER, help="Speaker persona ID")
    parser.add_argument("--dict-id", default=None, help="Optional pronunciation dict_id")
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR, help="Output directory")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    settings = get_settings()
    api_key = settings.get_sarvam_key()

    breaker = CreditBreaker(
        session_cap=settings.session_credit_cap,
        total_budget=settings.total_credit_budget,
    )
    estimate = estimate_single_case_credits(
        char_count=len(args.text),
        expected_duration_sec=6.0,
        stt_passes=2,
        llm_tokens=800,
    )
    reservation = breaker.reserve(estimate.total, run_id="smoke-day1")

    client = SarvamAI(
        api_subscription_key=api_key,
        timeout=settings.sarvam_timeout_sec,
    )

    args.out_dir.mkdir(parents=True, exist_ok=True)
    wav_path = args.out_dir / "smoke_output.wav"
    result_path = args.out_dir / "smoke_result.json"

    try:
        # 1. Text-to-Speech
        tts_kwargs: dict[str, object] = {
            "text": args.text,
            "language_code": args.language,
            "speaker": args.speaker,
            "model": args.model,
            "output_audio_codec": "wav",
        }
        if args.dict_id:
            tts_kwargs["dict_id"] = args.dict_id

        t0 = time.perf_counter()
        tts_resp = client.text_to_speech.convert(**tts_kwargs)
        tts_ms = round((time.perf_counter() - t0) * 1000, 1)

        if not tts_resp.audios:
            raise RuntimeError("TTS response returned no audio payloads.")
        audio_bytes = base64.b64decode(tts_resp.audios[0])
        wav_path.write_bytes(audio_bytes)

        # 2. Speech-to-Text (verbatim with word timestamps)
        t1 = time.perf_counter()
        with wav_path.open("rb") as audio_file:
            stt_verbatim = client.speech_to_text.transcribe(
                file=audio_file,
                model=settings.default_stt_model,
                mode="verbatim",
                language_code=args.language,
                with_timestamps=True,
                timestamp_granularity="word",
            )
        stt_verbatim_ms = round((time.perf_counter() - t1) * 1000, 1)

        # 3. Speech-to-Text (codemix)
        t2 = time.perf_counter()
        with wav_path.open("rb") as audio_file:
            stt_codemix = client.speech_to_text.transcribe(
                file=audio_file,
                model=settings.default_stt_model,
                mode="codemix",
                language_code=args.language,
            )
        stt_codemix_ms = round((time.perf_counter() - t2) * 1000, 1)

        # 4. LLM judge check (sarvam-105b)
        prompt = (
            "You are auditing spoken voice output. Compare expected text against the "
            "transcribed text and state concisely whether the numeric amount matches "
            "(PASS or SUSPECTED_FAIL) with a one-sentence reason.\n"
            f"Expected: {args.text}\n"
            f"Heard (verbatim): {stt_verbatim.transcript}\n"
            f"Heard (codemix): {stt_codemix.transcript}"
        )
        t3 = time.perf_counter()
        chat_resp = client.chat.completions(
            model=settings.default_llm_model,
            messages=[
                {
                    "role": "system",
                    "content": "Be brief. Do not overthink. Output only the verdict and one sentence.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.0,
            max_tokens=2048,
            reasoning_effort="low",
        )
        llm_ms = round((time.perf_counter() - t3) * 1000, 1)

        verdict = ""
        finish_reason = None
        if chat_resp.choices:
            finish_reason = chat_resp.choices[0].finish_reason
            if chat_resp.choices[0].message:
                verdict = chat_resp.choices[0].message.content or ""

        usage_tokens = getattr(chat_resp.usage, "total_tokens", None) if chat_resp.usage else None
        reasoning_tokens = None
        if chat_resp.usage and getattr(chat_resp.usage, "completion_tokens_details", None):
            reasoning_tokens = chat_resp.usage.completion_tokens_details.reasoning_tokens
        word_count = len(stt_verbatim.words) if stt_verbatim.words else 0

        reservation.commit(estimate.total)

        summary = {
            "model": args.model,
            "speaker": args.speaker,
            "language": args.language,
            "dict_id": args.dict_id,
            "input_text": args.text,
            "audio_bytes": len(audio_bytes),
            "audio_path": str(wav_path),
            "tts_request_id": tts_resp.request_id,
            "tts_warnings": getattr(tts_resp, "warnings", None),
            "tts_latency_ms": tts_ms,
            "stt_verbatim_transcript": stt_verbatim.transcript,
            "stt_verbatim_word_count": word_count,
            "stt_verbatim_latency_ms": stt_verbatim_ms,
            "stt_codemix_transcript": stt_codemix.transcript,
            "stt_codemix_latency_ms": stt_codemix_ms,
            "llm_model": settings.default_llm_model,
            "llm_verdict": verdict.strip(),
            "llm_finish_reason": finish_reason,
            "llm_total_tokens": usage_tokens,
            "llm_reasoning_tokens": reasoning_tokens,
            "llm_latency_ms": llm_ms,
            "estimated_cost_credits": {
                "tts": estimate.tts_credits,
                "stt": estimate.stt_credits,
                "llm": estimate.llm_credits,
                "total": estimate.total,
            },
        }
        result_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    except Exception:
        reservation.release()
        raise


if __name__ == "__main__":
    raise SystemExit(main())
