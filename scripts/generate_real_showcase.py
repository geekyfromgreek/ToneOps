"""Synthesize real Sarvam audio + dual STT + word timestamps for all 13 pack cases.

Writes real WAV files to frontend/public/sample-audio/ and real evaluation JSON to
frontend/src/lib/realShowcase.json so every demo case plays genuine model speech.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from toneops.config import get_settings
from toneops.credit_breaker import CreditBreaker
from toneops.packs import DEFAULT_PACK_CASES
from toneops.pipeline import LiveSarvamVoiceClient, evaluate_case
from toneops.schemas import BenchmarkRun

SPEAKER_PLAN: dict[str, tuple[str, str]] = {
    "BANK-HI-01": ("bulbul:v4-flash", "ishita_hi_banking"),
    "BANK-EN-01": ("bulbul:v4-flash", "aparna_en_companion"),
    "BANK-BN-01": ("bulbul:v4-flash", "roopa_bn_conversational"),
    "BANK-GU-01": ("bulbul:v4-flash", "pooja_gu_customer"),
    "RAIL-MR-02": ("bulbul:v4-flash", "ishita_mr_conversational"),
    "RAIL-TA-01": ("bulbul:v4-flash", "gokul_ta_narration"),
    "RAIL-TE-01": ("bulbul:v4-flash", "kavitha_te_conversation"),
    "RAIL-KN-01": ("bulbul:v4-flash", "chaitra_kn_conversation"),
    "HLTH-ML-01": ("bulbul:v4-flash", "anagha_ml_companion"),
    "HLTH-PA-01": ("bulbul:v4-flash", "anand_pa_customer"),
    "HLTH-OD-01": ("bulbul:v3", "shubh"),
    "CODE-HI-01": ("bulbul:v4-flash", "shubh_enhi_ads"),
    "EXPR-EN-01": ("bulbul:v4-flash", "shubh_en_narration_gentle"),
}


def main() -> None:
    cfg = get_settings()
    api_key = cfg.get_sarvam_key()
    client = LiveSarvamVoiceClient(api_key=api_key, timeout_sec=cfg.sarvam_timeout_sec)
    breaker = CreditBreaker(session_cap=20.0, total_budget=cfg.total_credit_budget)

    tmp_audio_root = Path("data/showcase_audio")
    out_audio_dir = Path("frontend/public/sample-audio")
    out_audio_dir.mkdir(parents=True, exist_ok=True)

    run_id = "run-sample-001"
    items = []
    total_cost = 0.0
    failed = 0
    review = 0
    passed = 0

    for spec in DEFAULT_PACK_CASES:
        model, speaker = SPEAKER_PLAN[spec.case_id]
        print(f"Running {spec.case_id} ({spec.language}, {model}, {speaker})...")
        ev = evaluate_case(
            run_id=run_id,
            spec=spec,
            model=model,  # type: ignore[arg-type]
            speaker=speaker,
            client=client,
            breaker=breaker,
            audio_root=tmp_audio_root,
        )
        src_wav = tmp_audio_root / run_id / f"{spec.case_id}.wav"
        dst_wav = out_audio_dir / f"{spec.case_id}.wav"
        shutil.copy2(src_wav, dst_wav)

        # Point directly at static Next.js public asset so playback is instant with zero latency.
        ev.audio_url = f"/sample-audio/{spec.case_id}.wav"
        items.append(ev)
        total_cost = round(total_cost + ev.cost_credits, 4)
        if ev.status == "fail":
            failed += 1
        elif ev.status == "review":
            review += 1
        else:
            passed += 1
        print(
            f"  -> {ev.status.upper()} | dur={ev.duration_sec}s | wer={ev.wer} | "
            f"f1={ev.entity_f1} | ts={len(ev.word_timestamps or [])} | cr={ev.cost_credits}"
        )

    run = BenchmarkRun(
        id=run_id,
        title="All-India 11-locale live voice showcase",
        created_at="2026-12-26 IST",
        packs=["banking", "railways", "health", "code_switching", "expressive"],
        models=["bulbul:v4-flash", "bulbul:v3"],
        speaker="ishita_hi_banking",
        credit_cap=20.0,
        credits_used=total_cost,
        total_cases=len(items),
        completed_cases=len(items),
        failed_count=failed,
        review_count=review,
        pass_count=passed,
        status="completed",
        items=items,
    )

    out_json = Path("frontend/src/lib/realShowcase.json")
    out_json.write_text(
        json.dumps(run.model_dump(by_alias=True), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nDONE! Saved {len(items)} real WAV clips and {out_json} (total est: {total_cost} cr)")


if __name__ == "__main__":
    main()
