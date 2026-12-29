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
    # ------------------------------------------------------------------
    # Realistic 3-4 line failure-prone paragraph cases (50% of pack suite)
    # ------------------------------------------------------------------
    EvalCaseSpec(
        case_id="PARA-BANK-EN-01",
        pack="banking",
        language="en-IN",
        text=(
            "Your EMI of ₹1,840 is overdue since 3/11.\n"
            "Processing fee adjustment is ₹1.5L on your ₹2.5Cr limit.\n"
            "Verify IFSC SBIN0001234 and UTR 000048291038.\n"
            "Your OTP is 004190; helpline is open 24/7."
        ),
        entities=(
            CriticalEntity(
                id="f-pb-en-emi",
                field_name="emi_amount",
                field_type="currency",
                expected_value="₹1,840",
                accepted_forms=("₹1840", "1840 rupees"),
            ),
            CriticalEntity(
                id="f-pb-en-otp",
                field_name="otp_code",
                field_type="booking_code",
                expected_value="004190",
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="PARA-BANK-HI-01",
        pack="banking",
        language="hi-IN",
        text=(
            "नमस्ते, आपका होम लोन EMI ₹1,840 बकाया है।\n"
            "कृपया 3/11 तक ₹1.5L का भुगतान IFSC SBIN0001234 पर करें।\n"
            "आपका OTP 004190 है, इसे किसी से share न करें।\n"
            "किसी भी मदद के लिए 24/7 कस्टमर केयर पर कॉल करें।"
        ),
        entities=(
            CriticalEntity(
                id="f-pb-hi-emi",
                field_name="emi_amount",
                field_type="currency",
                expected_value="₹1,840",
                accepted_forms=("₹1840", "1840 rupees", "एक हज़ार आठ सौ चालीस रुपये"),
            ),
            CriticalEntity(
                id="f-pb-hi-otp",
                field_name="otp_code",
                field_type="booking_code",
                expected_value="004190",
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="PARA-BANK-MR-01",
        pack="banking",
        language="mr-IN",
        text=(
            "नमस्कार, तुमचा हप्ता ₹1,840 थकीत आहे.\n"
            "कृपया 3/11 पर्यंत ₹1.5L रक्कम भरा.\n"
            "IFSC HDFC0000123 वर पाठवून OTP 004190 तपासा.\n"
            "मदतीसाठी 24/7 हेल्पलाइन सुरू आहे."
        ),
        entities=(
            CriticalEntity(
                id="f-pb-mr-emi",
                field_name="emi_amount",
                field_type="currency",
                expected_value="₹1,840",
                accepted_forms=("₹1840", "1840"),
            ),
            CriticalEntity(
                id="f-pb-mr-otp",
                field_name="otp_code",
                field_type="booking_code",
                expected_value="004190",
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="PARA-BANK-BN-01",
        pack="banking",
        language="bn-IN",
        text=(
            "নমস্কার, আপনার EMI ₹2,450 বকেয়া রয়েছে।\n"
            "অনুগ্রহ করে 3/11 এর মধ্যে পরিশোধ করুন।\n"
            "IFSC SBIN0001234 যাচাই করুন ও OTP 004190 গোপন রাখুন।\n"
            "সহায়তার জন্য 24/7 হেল্পলাইনে কল করুন।"
        ),
        entities=(
            CriticalEntity(
                id="f-pb-bn-emi",
                field_name="emi_amount",
                field_type="currency",
                expected_value="₹2,450",
                accepted_forms=("₹2450", "2450"),
            ),
            CriticalEntity(
                id="f-pb-bn-otp",
                field_name="otp_code",
                field_type="booking_code",
                expected_value="004190",
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="PARA-BANK-GU-01",
        pack="banking",
        language="gu-IN",
        text=(
            "નમસ્તે, તમારો EMI ₹3,120 બાકી છે.\n"
            "કૃપા કરીને 3/11 સુધીમાં ચુકવણી પૂરી કરો.\n"
            "તમારો PNR 0090807060 અને OTP 004190 સુરક્ષિત રાખો."
        ),
        entities=(
            CriticalEntity(
                id="f-pb-gu-emi",
                field_name="emi_amount",
                field_type="currency",
                expected_value="₹3,120",
                accepted_forms=("₹3120", "3120"),
            ),
            CriticalEntity(
                id="f-pb-gu-pnr",
                field_name="pnr_code",
                field_type="booking_code",
                expected_value="0090807060",
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="PARA-RAIL-EN-01",
        pack="railways",
        language="en-IN",
        text=(
            "Attention passengers: train 12951 for PNR 0090807060 is delayed.\n"
            "Departure shifted to 3/11 from platform 4 at 10:05 AM.\n"
            "Eligible refund is ₹1,840 credited to card XXXX-4921.\n"
            "Check live status on our 24/7 rail desk."
        ),
        entities=(
            CriticalEntity(
                id="f-pr-en-pnr",
                field_name="pnr_code",
                field_type="booking_code",
                expected_value="0090807060",
            ),
            CriticalEntity(
                id="f-pr-en-ref",
                field_name="refund_amount",
                field_type="currency",
                expected_value="₹1,840",
                accepted_forms=("₹1840", "1840"),
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="PARA-RAIL-TA-01",
        pack="railways",
        language="ta-IN",
        text=(
            "வணக்கம், உங்கள் PNR 0090807060 உறுதி செய்யப்பட்டது.\n"
            "தயவுசெய்து 3/11க்குள் ₹1,840 கட்டணம் செலுத்தவும்.\n"
            "ரயில் நடைமேடை 3 இல் காலை 10:05 மணிக்கு வரும்."
        ),
        entities=(
            CriticalEntity(
                id="f-pr-ta-pnr",
                field_name="pnr_code",
                field_type="booking_code",
                expected_value="0090807060",
            ),
            CriticalEntity(
                id="f-pr-ta-emi",
                field_name="ticket_amount",
                field_type="currency",
                expected_value="₹1,840",
                accepted_forms=("₹1840", "1840"),
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="PARA-RAIL-TE-01",
        pack="railways",
        language="te-IN",
        text=(
            "నమస్కారం, మీ PNR 0090807060 టికెట్ నిర్ధారించబడింది.\n"
            "దయచేసి 3/11 లోపు ₹1,840 చెల్లించండి.\n"
            "రైలు ప్లాట్‌ఫారం 2 కు ఉదయం 10:05 కు వస్తుంది."
        ),
        entities=(
            CriticalEntity(
                id="f-pr-te-pnr",
                field_name="pnr_code",
                field_type="booking_code",
                expected_value="0090807060",
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="PARA-HLTH-EN-01",
        pack="health",
        language="en-IN",
        text=(
            "Discharge summary for your follow-up on 3/11 at 10:05 AM.\n"
            "Take 0.05 mg tablet once daily and 2.5 ml syrup after food.\n"
            "Monitor BP 120/80 mmHg and store insulin at -4.5°C.\n"
            "Contact the clinic helpline if dose looks unclear."
        ),
        entities=(
            CriticalEntity(
                id="f-ph-en-dose1",
                field_name="dosage_mg",
                field_type="dosage",
                expected_value="0.05 mg",
            ),
            CriticalEntity(
                id="f-ph-en-dose2",
                field_name="dosage_ml",
                field_type="dosage",
                expected_value="2.5 ml",
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="PARA-HLTH-ML-01",
        pack="health",
        language="ml-IN",
        text=(
            "നിങ്ങളുടെ തുടർ പരിശോധന 3/11-ന് രാവിലെ 10:05-നാണ്.\n"
            "ഈ മരുന്ന് 2.5 mg വീതം ദിവസത്തിൽ രണ്ടുതവണ കഴിക്കുക.\n"
            "ബിൽ തുക ₹1,840, OTP 004190 സുരക്ഷിതമായി സൂക്ഷിക്കുക."
        ),
        entities=(
            CriticalEntity(
                id="f-ph-ml-dose",
                field_name="dosage_mg",
                field_type="dosage",
                expected_value="2.5 mg",
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="PARA-CODE-HI-01",
        pack="code_switching",
        language="hi-IN",
        text=(
            "Hello sir, आपका claim ID 0090807060 approve हो गया है।\n"
            "Cashback ₹1.5L आपके खाते में 12/05/2026 को credit होगा।\n"
            "Verification के लिए OTP 004190 किसी से share न करें।\n"
            "Status के लिए app पर 24/7 check करें।"
        ),
        entities=(
            CriticalEntity(
                id="f-pc-hi-cid",
                field_name="claim_id",
                field_type="booking_code",
                expected_value="0090807060",
            ),
            CriticalEntity(
                id="f-pc-hi-otp",
                field_name="otp_code",
                field_type="booking_code",
                expected_value="004190",
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="PARA-CODE-KN-01",
        pack="code_switching",
        language="kn-IN",
        text=(
            "ನಮಸ್ಕಾರ, ನಿಮ್ಮ EMI ₹1,840 ಬಾಕಿ ಇದೆ.\n"
            "ದಯವಿಟ್ಟು 3/11 ಒಳಗೆ ಪಾವತಿಸಿ, PNR 0090807060 ಪರಿಶೀಲಿಸಿ.\n"
            "ನಿಮ್ಮ OTP 004190 ಯಾರಿಗೂ share ಮಾಡಬೇಡಿ."
        ),
        entities=(
            CriticalEntity(
                id="f-pc-kn-pnr",
                field_name="pnr_code",
                field_type="booking_code",
                expected_value="0090807060",
            ),
        ),
    ),
    EvalCaseSpec(
        case_id="PARA-EXPR-EN-01",
        pack="expressive",
        language="en-IN",
        text=(
            "<exctied>Great news! [CHUCKL] Refund ₹1.5L cleared.\n"
            "<break time=\"500ms\"/>Follow-up visit is on 3/11 for 0.05 mg dose.\n"
            "Do not share OTP 004190 with anyone. [LAUGHH]"
        ),
        entities=(
            CriticalEntity(
                id="f-pe-en-dose",
                field_name="dosage_mg",
                field_type="dosage",
                expected_value="0.05 mg",
            ),
            CriticalEntity(
                id="f-pe-en-otp",
                field_name="otp_code",
                field_type="booking_code",
                expected_value="004190",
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
