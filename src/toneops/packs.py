"""Curated multilingual voice evaluation packs across 11 Indian locales."""

from __future__ import annotations

from dataclasses import dataclass

from toneops.checkers import CriticalEntity
from toneops.schemas import LanguageCode, PackName


@dataclass(frozen=True)
class EvalCaseSpec:
    """One test prompt with its critical entities that must survive TTS -> STT."""

    case_id: str
    pack: PackName
    language: LanguageCode
    text: str
    entities: tuple[CriticalEntity, ...]


DEFAULT_PACK_CASES: tuple[EvalCaseSpec, ...] = (
    # Banking (currency & EMI)
    EvalCaseSpec(
        case_id="BANK-HI-01",
        pack="banking",
        language="hi-IN",
        text="आपका EMI ₹1,840 है, कृपया 5 तारीख तक जमा करें।",
        entities=(
            CriticalEntity(
                id="f-emi-hi",
                field_name="emi_amount",
                field_type="currency",
                expected_value="₹1,840",
                accepted_forms=("₹1840", "1840 rupees", "एक हज़ार आठ सौ चालीस रुपये"),
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="BANK-EN-01",
        pack="banking",
        language="en-IN",
        text="Your EMI of Rs. 1,840 is due on the 5th of next month.",
        entities=(
            CriticalEntity(
                id="f-emi-en",
                field_name="emi_amount",
                field_type="currency",
                expected_value="1,840",
                accepted_forms=("₹1840", "Rs 1840", "1840 rupees"),
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="BANK-BN-01",
        pack="banking",
        language="bn-IN",
        text="আপনার EMI ₹2,450 বকেয়া রয়েছে, ৫ তারিখের মধ্যে পরিশোধ করুন।",
        entities=(
            CriticalEntity(
                id="f-emi-bn",
                field_name="emi_amount",
                field_type="currency",
                expected_value="₹2,450",
                accepted_forms=("₹2450", "2450"),
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="BANK-GU-01",
        pack="banking",
        language="gu-IN",
        text="તમારો EMI ₹3,120 છે, કૃપા કરીને 7 તારીખ સુધી જમા કરો.",
        entities=(
            CriticalEntity(
                id="f-emi-gu",
                field_name="emi_amount",
                field_type="currency",
                expected_value="₹3,120",
                accepted_forms=("₹3120", "3120"),
            ),
        ),
    ),
    # Railways (PNR / digit sequences)
    EvalCaseSpec(
        case_id="RAIL-MR-02",
        pack="railways",
        language="mr-IN",
        text="तुमचा PNR क्रमांक 4821950317 आहे, गाडी फलाट क्रमांक 4 वर येईल.",
        entities=(
            CriticalEntity(
                id="f-pnr-mr",
                field_name="pnr_code",
                field_type="booking_code",
                expected_value="4821950317",
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="RAIL-TA-01",
        pack="railways",
        language="ta-IN",
        text="உங்கள் PNR எண் 7391048256, ரயில் நடைமேடை 3 இல் வரும்.",
        entities=(
            CriticalEntity(
                id="f-pnr-ta",
                field_name="pnr_code",
                field_type="booking_code",
                expected_value="7391048256",
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="RAIL-TE-01",
        pack="railways",
        language="te-IN",
        text="మీ PNR సంఖ్య 6150928374, రైలు ప్లాట్‌ఫారం 2 కు వస్తుంది.",
        entities=(
            CriticalEntity(
                id="f-pnr-te",
                field_name="pnr_code",
                field_type="booking_code",
                expected_value="6150928374",
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="RAIL-KN-01",
        pack="railways",
        language="kn-IN",
        text="ನಿಮ್ಮ PNR ಸಂಖ್ಯೆ 9042817365, ರೈಲು ಪ್ಲಾಟ್‌ಫಾರ್ಮ್ 1 ಕ್ಕೆ ಬರುತ್ತದೆ.",
        entities=(
            CriticalEntity(
                id="f-pnr-kn",
                field_name="pnr_code",
                field_type="booking_code",
                expected_value="9042817365",
            ),
        ),
    ),
    # Health (dosages)
    EvalCaseSpec(
        case_id="HLTH-ML-01",
        pack="health",
        language="ml-IN",
        text="ഈ മരുന്ന് 2.5 mg വീതം ദിവസത്തിൽ രണ്ടുതവണ കഴിക്കുക.",
        entities=(
            CriticalEntity(
                id="f-dose-ml",
                field_name="dosage_mg",
                field_type="dosage",
                expected_value="2.5 mg",
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="HLTH-PA-01",
        pack="health",
        language="pa-IN",
        text="ਇਹ ਦਵਾਈ 500 mg ਦਿਨ ਵਿੱਚ ਦੋ ਵਾਰ ਖਾਓ।",
        entities=(
            CriticalEntity(
                id="f-dose-pa",
                field_name="dosage_mg",
                field_type="dosage",
                expected_value="500 mg",
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="HLTH-OD-01",
        pack="health",
        language="od-IN",
        text="ଏହି ଔଷଧ 5 ml ଦିନକୁ ଦୁଇଥର ଖାଆନ୍ତୁ।",
        entities=(
            CriticalEntity(
                id="f-dose-od",
                field_name="dosage_ml",
                field_type="dosage",
                expected_value="5 ml",
            ),
        ),
    ),
    # Code-switching & expressive
    EvalCaseSpec(
        case_id="CODE-HI-01",
        pack="code_switching",
        language="hi-IN",
        text="कृपया अपना OTP 482190 किसी के साथ share न करें।",
        entities=(
            CriticalEntity(
                id="f-otp-hi",
                field_name="otp_code",
                field_type="booking_code",
                expected_value="482190",
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="EXPR-EN-01",
        pack="expressive",
        language="en-IN",
        text="Please verify the ToneOps release report for Rs. 950 today.",
        entities=(
            CriticalEntity(
                id="f-brand-en",
                field_name="brand_name",
                field_type="proper_noun",
                expected_value="ToneOps",
            ),
            CriticalEntity(
                id="f-amt-en",
                field_name="report_amount",
                field_type="currency",
                expected_value="950",
            ),
        ),
    ),
)


def list_packs_summary() -> dict[str, object]:
    """Return supported languages and pack counts for GET /v1/packs."""
    pack_counts: dict[str, int] = {}
    languages: set[str] = set()
    for spec in DEFAULT_PACK_CASES:
        pack_counts[spec.pack] = pack_counts.get(spec.pack, 0) + 1
        languages.add(spec.language)
    return {
        "packs": pack_counts,
        "languages": sorted(languages),
        "totalCases": len(DEFAULT_PACK_CASES),
    }


def select_cases(
    *,
    packs: list[str],
    languages: list[str] | None = None,
    max_cases: int = 3,
) -> list[EvalCaseSpec]:
    """Select up to max_cases matching packs and optional language filter."""
    pack_set = set(packs)
    lang_set = set(languages) if languages else None
    matched = [
        spec
        for spec in DEFAULT_PACK_CASES
        if spec.pack in pack_set and (lang_set is None or spec.language in lang_set)
    ]
    if not matched:
        # Fallback to pack match if requested language has no case in that specific pack yet.
        matched = [spec for spec in DEFAULT_PACK_CASES if spec.pack in pack_set]
    return matched[:max_cases]
