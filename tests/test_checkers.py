"""Unit tests for deterministic multilingual entity checkers."""

from toneops.checkers import (
    SUPPORTED_INDIAN_LANGUAGES,
    CriticalEntity,
    evaluate_case_deterministic,
    normalize_digits,
    normalize_number_str,
)
from toneops.schemas import WordTimestamp


def test_supported_languages_covers_11_indian_locales() -> None:
    assert len(SUPPORTED_INDIAN_LANGUAGES) == 11
    for code in ("hi-IN", "mr-IN", "bn-IN", "gu-IN", "kn-IN", "ml-IN", "od-IN", "pa-IN", "ta-IN", "te-IN", "en-IN"):
        assert code in SUPPORTED_INDIAN_LANGUAGES


def test_normalize_digits_handles_multiple_indic_scripts() -> None:
    assert normalize_digits("₹१,८४०") == "₹1,840"  # Devanagari
    assert normalize_digits("১,৮৪০") == "1,840"  # Bengali
    assert normalize_digits("௧௮௪௦") == "1840"  # Tamil
    assert normalize_digits("૧,૮૪૦") == "1,840"  # Gujarati
    assert normalize_number_str("₹१,८४०.००".replace("₹", "")) == "1840"


def test_currency_pass_from_day1_real_smoke_output() -> None:
    result = evaluate_case_deterministic(
        expected_text="आपका EMI ₹1,840 है, कृपया 5 तारीख तक जमा करें।",
        verbatim_transcript="आपका ई एम आई एक हज़ार आठ सौ चालीस रुपये है कृपया पाँच तारीख तक जमा करें।",
        codemix_transcript="आपका EMI ₹1840 है, कृपया 5 तारीख तक जमा करें।",
        entities=[
            CriticalEntity(
                id="f-emi",
                field_name="emi_amount",
                field_type="currency",
                expected_value="₹1,840",
                accepted_forms=("₹1840", "1840 rupees"),
            )
        ],
    )
    assert result.status == "pass"
    assert result.entity_f1 == 1.0
    assert result.failed_fields == []
    assert result.needs_llm_review is False


def test_currency_fail_detects_dropped_zero() -> None:
    result = evaluate_case_deterministic(
        expected_text="आपका EMI ₹1,840 है",
        verbatim_transcript="आपका ई एम आई एक सौ चौरासी रुपये है",
        codemix_transcript="आपका EMI ₹184 है",
        entities=[
            CriticalEntity(
                id="f-emi",
                field_name="emi_amount",
                field_type="currency",
                expected_value="₹1,840",
            )
        ],
        word_timestamps=[
            WordTimestamp(text="आपका", start_sec=0.0, end_sec=0.35),
            WordTimestamp(text="EMI", start_sec=0.35, end_sec=0.7),
            WordTimestamp(text="₹184", start_sec=0.7, end_sec=1.3),
        ],
    )
    assert result.status == "fail"
    assert result.entity_f1 == 0.0
    assert len(result.failed_fields) == 1
    assert result.failed_fields[0].heard_value == "184"
    assert result.failed_fields[0].start_sec == 0.7
    assert result.failed_fields[0].end_sec == 1.3


def test_pnr_spaced_digits_match_and_missing_digit_fails() -> None:
    entity = CriticalEntity(
        id="f-pnr",
        field_name="pnr_code",
        field_type="booking_code",
        expected_value="4821950317",
    )
    pass_res = evaluate_case_deterministic(
        expected_text="PNR 4821950317",
        verbatim_transcript="पी एन आर 4 8 2 1 9 5 0 3 1 7",
        codemix_transcript="PNR 4 8 2 1 9 5 0 3 1 7",
        entities=[entity],
    )
    assert pass_res.status == "pass"

    fail_res = evaluate_case_deterministic(
        expected_text="PNR 4821950317",
        verbatim_transcript="PNR 482190317",
        codemix_transcript="PNR 482190317",
        entities=[entity],
    )
    assert fail_res.status == "fail"
    assert fail_res.failed_fields[0].heard_value == "482190317"


def test_dosage_decimal_check() -> None:
    entity = CriticalEntity(
        id="f-dose",
        field_name="dose_mg",
        field_type="dosage",
        expected_value="2.5 mg",
    )
    ok = evaluate_case_deterministic(
        expected_text="Give 2.5 mg twice daily",
        verbatim_transcript="Give 2.5 mg twice daily",
        codemix_transcript="Give 2.5mg twice daily",
        entities=[entity],
    )
    assert ok.status == "pass"

    bad = evaluate_case_deterministic(
        expected_text="Give 2.5 mg twice daily",
        verbatim_transcript="Give 25 mg twice daily",
        codemix_transcript="Give 25 mg twice daily",
        entities=[entity],
    )
    assert bad.status == "fail"
    assert bad.failed_fields[0].heard_value == "25mg"


def test_proper_noun_miss_routes_to_review_not_hard_fail() -> None:
    result = evaluate_case_deterministic(
        expected_text="Please verify the ToneOps report",
        verbatim_transcript="Please verify the alpha bravo report",
        codemix_transcript="Please verify the alpha bravo report",
        entities=[
            CriticalEntity(
                id="f-brand",
                field_name="brand_name",
                field_type="proper_noun",
                expected_value="ToneOps",
            )
        ],
    )
    assert result.status == "review"
    assert result.needs_llm_review is True


def test_spoken_english_currency_and_spaced_brand_pass_with_aligned_words() -> None:
    result = evaluate_case_deterministic(
        expected_text="Your EMI of Rs. 1,840 is due on the 5th of next month.",
        verbatim_transcript=(
            "Your E M I of one thousand eight hundred and forty rupees is due on the fifth of next month"
        ),
        codemix_transcript=(
            "Your EMI of one thousand eight hundred and forty rupees is due on the fifth of next month."
        ),
        entities=[
            CriticalEntity(
                id="f-emi-en",
                field_name="emi_amount",
                field_type="currency",
                expected_value="1,840",
            )
        ],
    )
    assert result.status == "pass"
    assert result.entity_f1 == 1.0
    # SequenceMatcher must keep trailing words aligned rather than shifting by phrase length
    assert result.aligned_words[-1].expected == "month."
    assert result.aligned_words[-1].match == "exact"

    brand = evaluate_case_deterministic(
        expected_text="Please verify the ToneOps report for Rs. 950 today.",
        verbatim_transcript="Please verify the Tone Ops report for nine hundred and fifty rupees today.",
        codemix_transcript="Please verify the Tone Ops report for nine hundred and fifty rupees today.",
        entities=[
            CriticalEntity(
                id="f-brand",
                field_name="brand_name",
                field_type="proper_noun",
                expected_value="ToneOps",
            ),
            CriticalEntity(
                id="f-amt",
                field_name="report_amount",
                field_type="currency",
                expected_value="950",
            ),
        ],
    )
    assert brand.status == "pass"
    assert brand.entity_f1 == 1.0

    decimal_refund = evaluate_case_deterministic(
        expected_text="Your refund of Rs. 1,002.50 has been credited.",
        verbatim_transcript="Your refund of one thousand and two point five rupees has been credited",
        codemix_transcript="Your refund of one thousand and two point five rupees has been credited.",
        entities=[
            CriticalEntity(
                id="f-refund",
                field_name="refund",
                field_type="currency",
                expected_value="1002.5",
            )
        ],
    )
    assert decimal_refund.status == "pass"
    assert decimal_refund.entity_f1 == 1.0


def test_spoken_digits_times_currency_and_slash_date_distinction() -> None:
    from toneops.checkers import _extract_digit_sequences, _is_spoken_equivalent

    assert "0042" in _extract_digit_sequences("AccountEnding Zero Zero Four Two")
    assert "004190" in _extract_digit_sequences("zero zero four one nine zero")
    assert _is_spoken_equivalent("account ending 0042.", "AccountEnding Zero Zero Four Two") is True
    assert _is_spoken_equivalent("10:05", "ten o five") is True
    assert _is_spoken_equivalent("₹50K", "fifty THOUSAND Rupees") is True
    # Only actual slash-date fraction reads must NOT be treated as equivalent.
    assert _is_spoken_equivalent("3/11", "three by eleven") is False
