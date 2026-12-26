"""Adversarial stress-test sweep to discover real Sarvam TTS/STT failures (~2.2 cr)."""

from __future__ import annotations

import json
from pathlib import Path

from toneops.checkers import CriticalEntity
from toneops.config import get_settings
from toneops.credit_breaker import CreditBreaker
from toneops.packs import EvalCaseSpec
from toneops.pipeline import LiveSarvamVoiceClient, evaluate_case

ADVERSARIAL_CASES: list[tuple[EvalCaseSpec, str, str]] = [
    (
        EvalCaseSpec(
            case_id="ADV-LAKH-HI",
            pack="banking",
            language="hi-IN",
            text="आपका लोन ₹1,25,000 स्वीकृत हो गया है।",
            entities=(
                CriticalEntity(
                    id="e1", field_name="loan_amount", field_type="currency", expected_value="₹125000"
                ),
            ),
        ),
        "bulbul:v4-flash",
        "ishita_hi_banking",
    ),
    (
        EvalCaseSpec(
            case_id="ADV-HARDNUM-HI",
            pack="banking",
            language="hi-IN",
            text="कुल बकाया राशि ₹79,89,679 है।",
            entities=(
                CriticalEntity(
                    id="e2", field_name="balance", field_type="currency", expected_value="₹7989679"
                ),
            ),
        ),
        "bulbul:v4-flash",
        "ishita_hi_banking",
    ),
    (
        EvalCaseSpec(
            case_id="ADV-DECIMAL-EN",
            pack="health",
            language="en-IN",
            text="Give 0.05 mg drops twice daily, not 0.5 mg.",
            entities=(
                CriticalEntity(
                    id="e3", field_name="dose_low", field_type="dosage", expected_value="0.05 mg"
                ),
                CriticalEntity(
                    id="e4", field_name="dose_high", field_type="dosage", expected_value="0.5 mg"
                ),
            ),
        ),
        "bulbul:v4-flash",
        "aparna_en_companion",
    ),
    (
        EvalCaseSpec(
            case_id="ADV-LEADZERO-OTP",
            pack="code_switching",
            language="hi-IN",
            text="आपका OTP 004190 है, इसे share न करें।",
            entities=(
                CriticalEntity(
                    id="e5", field_name="otp", field_type="booking_code", expected_value="004190"
                ),
            ),
        ),
        "bulbul:v4-flash",
        "shubh_enhi_ads",
    ),
    (
        EvalCaseSpec(
            case_id="ADV-PAISA-EN",
            pack="banking",
            language="en-IN",
            text="Your refund of Rs. 1,002.50 has been credited.",
            entities=(
                CriticalEntity(
                    id="e6", field_name="refund", field_type="currency", expected_value="1002.5"
                ),
            ),
        ),
        "bulbul:v4-flash",
        "aparna_en_companion",
    ),
    (
        EvalCaseSpec(
            case_id="ADV-PNR-ZERO-MR",
            pack="railways",
            language="mr-IN",
            text="तुमचा PNR 0090807060 आहे, कृपया तपासा.",
            entities=(
                CriticalEntity(
                    id="e7", field_name="pnr", field_type="booking_code", expected_value="0090807060"
                ),
            ),
        ),
        "bulbul:v4-flash",
        "ishita_mr_conversational",
    ),
    (
        EvalCaseSpec(
            case_id="ADV-TAG-LEAK-HI",
            pack="expressive",
            language="hi-IN",
            text="<happy> आपका EMI ₹1,840 है [LAUGH] कृपया समय पर जमा करें।",
            entities=(
                CriticalEntity(
                    id="e8", field_name="emi", field_type="currency", expected_value="₹1840"
                ),
            ),
        ),
        "bulbul:v4-flash",
        "ishita_hi_banking",
    ),
    (
        EvalCaseSpec(
            case_id="ADV-DEV-DIGITS",
            pack="code_switching",
            language="hi-IN",
            text="आपका सुरक्षा कोड ०४९२१० है।",
            entities=(
                CriticalEntity(
                    id="e9", field_name="sec_code", field_type="booking_code", expected_value="049210"
                ),
            ),
        ),
        "bulbul:v4-flash",
        "ishita_hi_banking",
    ),
    (
        EvalCaseSpec(
            case_id="ADV-IFSC-EN",
            pack="banking",
            language="en-IN",
            text="Verify IFSC code SBIN0001234 before sending money.",
            entities=(
                CriticalEntity(
                    id="e10", field_name="ifsc", field_type="proper_noun", expected_value="SBIN0001234"
                ),
            ),
        ),
        "bulbul:v4-flash",
        "shubh_en_narration_gentle",
    ),
    (
        EvalCaseSpec(
            case_id="ADV-ABBR-EN",
            pack="banking",
            language="en-IN",
            text="Transfer ₹50K to account ending 0042.",
            entities=(
                CriticalEntity(
                    id="e11", field_name="short_amt", field_type="currency", expected_value="50000"
                ),
                CriticalEntity(
                    id="e12", field_name="acct", field_type="booking_code", expected_value="0042"
                ),
            ),
        ),
        "bulbul:v3",
        "shubh",
    ),
    (
        EvalCaseSpec(
            case_id="ADV-CRORE-HI",
            pack="banking",
            language="hi-IN",
            text="संपत्ति का मूल्य ₹1,00,00,009 दर्ज किया गया है।",
            entities=(
                CriticalEntity(
                    id="e13", field_name="prop_val", field_type="currency", expected_value="₹10000009"
                ),
            ),
        ),
        "bulbul:v3",
        "shubh",
    ),
]


def main() -> None:
    cfg = get_settings()
    client = LiveSarvamVoiceClient(api_key=cfg.get_sarvam_key(), timeout_sec=cfg.sarvam_timeout_sec)
    breaker = CreditBreaker(session_cap=10.0, total_budget=cfg.total_credit_budget)
    audio_root = Path("data/adversarial_audio")

    results = []
    for spec, model, speaker in ADVERSARIAL_CASES:
        ev = evaluate_case(
            run_id="adv-sweep-01",
            spec=spec,
            model=model,  # type: ignore[arg-type]
            speaker=speaker,
            client=client,
            breaker=breaker,
            audio_root=audio_root,
        )
        tag_leaked = any(w in ev.verbatim_transcript.lower() for w in ("happy", "laugh"))
        print(f"\n[{ev.status.upper():6s}] {ev.case_id} ({ev.language} | {ev.model} | WER={ev.wer:.2f} | F1={ev.entity_f1:.2f} | {ev.cost_credits} cr)")
        print(f"  EXP: {ev.input_text}")
        print(f"  VRB: {ev.verbatim_transcript}")
        print(f"  CMX: {ev.codemix_transcript}")
        if ev.failed_fields:
            for f in ev.failed_fields:
                print(f"  FAIL: {f.field_name} expected={f.expected_value} heard={f.heard_value} -> {f.reason}")
        if tag_leaked:
            print("  TAG LEAK DETECTED: markup tag spoken aloud!")
        results.append(ev.model_dump(by_alias=True))

    out = Path("data/adversarial_results.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    snap = breaker.snapshot()
    print(f"\nDONE! Used {snap['session_used']} cr across {len(results)} adversarial cases -> {out}")


if __name__ == "__main__":
    main()
