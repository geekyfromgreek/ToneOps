"""Tests for the PRAMA-5L 5-layer deterministic evaluation harness and FastAPI routes."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from toneops.config import Settings
from toneops.main import create_app
from toneops.multilayer_eval import (
    LAYER_NAMES,
    METHOD_NAME,
    PAPER_COUNT,
    evaluate_multilayer,
)
from toneops.schemas import WordTimestamp


def _make_client(tmp_path: Path) -> TestClient:
    cfg = Settings(
        app_env="test",
        redis_url="",
        cors_origins=["http://localhost:3000"],
    )
    app = create_app(settings=cfg, audio_root=tmp_path / "audio")
    return TestClient(app)


def test_tag_leakage_catches_typo_and_blocks() -> None:
    report = evaluate_multilayer(
        "<hapyp>Your OTP is 4821",
        verbatim_transcript="Your OTP is 4821",
        codemix_transcript="Your OTP is 4821",
        ttfa_ms=320,
        duration_sec=1.6,
        language="en-IN",
        pack="expressive",
    )
    l1 = report.layers[0]
    assert l1.layer == 1
    assert l1.status == "fail"
    assert any("<hapyp>" in f and "<happy>" in f for f in l1.findings)
    assert l1.attribution == "markup_leak"
    assert report.verdict in ("block", "review")
    assert report.verdict == "block"


def test_unknown_bracket_tag_flagged() -> None:
    report = evaluate_multilayer(
        "[APPLAUSE_LOUD] Welcome to ToneOps.",
        verbatim_transcript="Welcome to ToneOps.",
        codemix_transcript="Welcome to ToneOps.",
        ttfa_ms=250,
        duration_sec=1.4,
        language="en-IN",
        pack="expressive",
    )
    assert report.layers[0].status == "fail"
    assert report.layers[0].attribution == "markup_leak"
    assert report.verdict == "block"


def test_slash_date_fraction_read_caught_and_attributed() -> None:
    report = evaluate_multilayer(
        "Your appointment is scheduled for 3/11.",
        verbatim_transcript="Your appointment is scheduled for three by eleven",
        codemix_transcript="Your appointment is scheduled for 3/11",
        ttfa_ms=300,
        duration_sec=2.4,
        language="en-IN",
        pack="health",
    )
    l1 = report.layers[0]
    l3 = report.layers[2]
    assert l1.status == "review"
    assert l1.attribution == "template_ambiguity"
    assert any("3/11" in f for f in l1.findings)
    assert l3.status == "fail"
    assert l3.attribution == "template_ambiguity"
    assert any("three by eleven" in f.lower() for f in l3.findings)
    assert report.primary_attribution == "template_ambiguity"
    assert report.verdict == "block"
    assert any("November" in r for r in report.repairs_suggested)


def test_ifsc_dual_stt_disagreement_attributed_as_stt_slip() -> None:
    report = evaluate_multilayer(
        "Your IFSC code is SBIN0001234.",
        verbatim_transcript="Your IFSC code is SBIN0001234",
        codemix_transcript="Your IFSC code is SBI N 00001234",
        ttfa_ms=410,
        duration_sec=2.8,
        language="en-IN",
        pack="banking",
    )
    l2 = report.layers[1]
    l3 = report.layers[2]
    assert l2.status == "review"
    assert l2.attribution == "stt_slip"
    assert l3.status == "review"
    assert l3.attribution == "stt_slip"
    assert report.primary_attribution == "stt_slip"
    assert report.verdict == "review"


def test_truncated_audio_duration_anomaly_flagged() -> None:
    report = evaluate_multilayer(
        "Your EMI of Rs. 1,840 is due on the 5th of next month.",
        verbatim_transcript="Your EMI of Rs. 1,840 is due on the 5th of next month.",
        codemix_transcript="Your EMI of Rs. 1,840 is due on the 5th of next month.",
        ttfa_ms=350,
        duration_sec=0.18,
        language="en-IN",
        pack="banking",
    )
    l4 = report.layers[3]
    assert l4.layer == 4
    assert l4.status == "fail"
    assert l4.attribution == "acoustic_anomaly"
    assert any("truncation" in f.lower() for f in l4.findings)
    assert report.verdict == "block"


def test_word_timestamp_gap_flagged_in_layer_4() -> None:
    report = evaluate_multilayer(
        "Your OTP is 482190.",
        verbatim_transcript="Your OTP is 482190.",
        codemix_transcript="Your OTP is 482190.",
        ttfa_ms=300,
        duration_sec=3.0,
        language="en-IN",
        pack="banking",
        word_timestamps=[
            WordTimestamp(text="Your", start_sec=0.0, end_sec=0.3),
            WordTimestamp(text="OTP", start_sec=2.2, end_sec=2.6),
            WordTimestamp(text="482190", start_sec=2.7, end_sec=3.0),
        ],
    )
    l4 = report.layers[3]
    assert l4.status == "review"
    assert any("silence gap" in f.lower() for f in l4.findings)


def test_clean_banking_hi_01_ships_with_high_trust_score() -> None:
    # BANK-HI-01 from toneops.packs
    report = evaluate_multilayer(
        "आपका EMI ₹1,840 है, कृपया 5 तारीख तक जमा करें।",
        verbatim_transcript="आपका EMI ₹1,840 है, कृपया 5 तारीख तक जमा करें।",
        codemix_transcript="आपका EMI ₹1840 है, कृपया 5 तारीख तक जमा करें।",
        ttfa_ms=420,
        duration_sec=3.2,
        language="hi-IN",
        pack="banking",
    )
    assert report.verdict == "ship"
    assert report.trust_score >= 90.0
    assert report.primary_attribution == "none"
    assert all(layer.status == "pass" for layer in report.layers)
    assert len(report.layers) == 5
    assert [layer.name for layer in report.layers] == list(LAYER_NAMES)
    assert report.duration_ms >= 0.0


def test_fastapi_endpoints_cache_stats_multilayer_and_methodology(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    stats_resp = client.get("/v1/cache/stats")
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["backend"] in ("redis", "memory")
    assert "hits" in stats and "misses" in stats and "hitRate" in stats

    meth_resp = client.get("/v1/eval/methodology")
    assert meth_resp.status_code == 200
    meth = meth_resp.json()
    assert meth["method"] == METHOD_NAME
    assert meth["paperCount"] == PAPER_COUNT
    assert meth["layerNames"] == list(LAYER_NAMES)
    assert len(meth["layers"]) == 5

    eval_resp = client.post(
        "/v1/eval/multilayer",
        json={
            "inputText": "आपका EMI ₹1,840 है, कृपया 5 तारीख तक जमा करें।",
            "verbatimTranscript": "आपका EMI ₹1,840 है, कृपया 5 तारीख तक जमा करें।",
            "codemixTranscript": "आपका EMI ₹1840 है, कृपया 5 तारीख तक जमा करें।",
            "ttfaMs": 420,
            "durationSec": 3.2,
            "language": "hi-IN",
            "pack": "banking",
        },
    )
    assert eval_resp.status_code == 200
    body = eval_resp.json()
    assert body["verdict"] == "ship"
    assert body["trustScore"] >= 90.0
    assert body["primaryAttribution"] == "none"
    assert len(body["layers"]) == 5
    assert body["method"] == METHOD_NAME


def test_no_em_dash_in_multilayer_module() -> None:
    src_path = Path(__file__).resolve().parent.parent / "src" / "toneops" / "multilayer_eval.py"
    content = src_path.read_text(encoding="utf-8")
    assert "\u2014" not in content


def test_real_showcase_24_clips_exact_verdict_agreement() -> None:
    import json

    showcase_path = (
        Path(__file__).resolve().parent.parent / "frontend" / "src" / "lib" / "realShowcase.json"
    )
    data = json.loads(showcase_path.read_text(encoding="utf-8"))
    items = data["items"]
    assert len(items) == 47
    multiline_count = sum(1 for item in items if "\n" in item["inputText"])
    single_line_count = len(items) - multiline_count
    assert multiline_count == 23
    assert single_line_count == 24

    expected_by_label = {
        "confirmed_bug": "block",
        "stt_error": "review",
        "valid_variant": "ship",
    }
    # These real clips have accurate spoken entities but elevated/critical TTFA latency
    # (or an L1 slash-date hygiene notice on PARA-HLTH-EN-01 where TTS spoke 'third November').
    allow_review_ids = {
        "ADV-ABBR-EN",  # audio exact (0042 + ₹50K); codemix STT joined 'AccountEnding'
        "BETA-IFSC-EN",
        "BETA-PNR-EN",  # audio exact (4821950317 spoken as words); elevated TTFA only
        "PARA-BANK-CLEAN-EN",
        "PARA-HLTH-CLEAN-EN",
        "PARA-HLTH-EN-01",
        "PARA-RAIL-EN-01",  # audio exact (0090807060 + ₹1,840 + third November); L1 3/11 notice + 1705ms TTFA
    }
    allow_block_ids = {"PARA-HLTH-MICRO-EN"}  # TTFA 2347ms (>2200ms REST ceiling); dosages exact

    for item in items:
        case_id = item["caseId"]
        label = item["humanLabel"]
        assert label in expected_by_label, f"{case_id}: unexpected humanLabel={label!r}"
        if case_id in allow_review_ids:
            expected_verdict = "review"
        elif case_id in allow_block_ids:
            expected_verdict = "block"
        else:
            expected_verdict = expected_by_label[label]
        report = evaluate_multilayer(
            item["inputText"],
            verbatim_transcript=item["verbatimTranscript"],
            codemix_transcript=item["codemixTranscript"],
            ttfa_ms=item["ttfaMs"],
            duration_sec=item["durationSec"],
            language=item["language"],
            pack=item["pack"],
        )
        assert report.verdict == expected_verdict, (
            f"{case_id} ({label}): expected {expected_verdict}, got {report.verdict} "
            f"(trust={report.trust_score}, attr={report.primary_attribution})"
        )
        if label == "stt_error":
            assert report.primary_attribution == "stt_slip", (
                f"{case_id}: expected primary_attribution='stt_slip', got {report.primary_attribution}"
            )


def test_zero_credit_preflight_lint_endpoint(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    resp = client.post(
        "/v1/eval/lint",
        json={
            "inputText": "<hapyp> Your appointment is on 3/11 for ₹1,840.",
            "language": "en-IN",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "fail"
    assert body["attribution"] == "markup_leak"
    assert body["creditsUsed"] == 0.0
    assert any("<hapyp>" in f and "<happy>" in f for f in body["findings"])
    assert any("3/11" in f for f in body["findings"])
    assert "3 November" in body["cleanedSuggestion"]
    assert "March 11" not in body["cleanedSuggestion"]
    assert "<hapyp>" not in body["cleanedSuggestion"]

    clean_resp = client.post(
        "/v1/eval/lint",
        json={
            "inputText": "Your refund of Rs. 1,002.50 has been credited.",
            "language": "en-IN",
        },
    )
    assert clean_resp.status_code == 200
    clean = clean_resp.json()
    assert clean["status"] == "pass"
    assert clean["score"] == 100.0
    assert clean["creditsUsed"] == 0.0


def test_camelcase_brand_name_not_flagged_as_stt_artifact() -> None:
    report = evaluate_multilayer(
        "Pay via phonepe now.",
        verbatim_transcript="Pay via phone pe now.",
        codemix_transcript="Pay via PhonePe now.",
        ttfa_ms=500,
        duration_sec=2.0,
        language="en-IN",
        pack="banking",
    )
    assert report.verdict == "ship"
    assert report.primary_attribution != "stt_slip"


def test_indic_transliterated_fraction_date_detected() -> None:
    # Real beta-voice gu-IN finding (run-939e3a5e): codemix masked 3/11 back to "3/11"
    # while verbatim captured "ત્રણ બાય અગિયાર" ("three by eleven").
    report = evaluate_multilayer(
        "તમારો EMI ₹1,840 છે અને PNR 0090807060 છે, 3/11 સુધીમાં ચુકવો.",
        verbatim_transcript=(
            "તમારો ઇ એમ આઈ એક હજાર આઠસો ચાલીસ રૂપીસ છે અને પી એન આર શૂન્ય શૂન્ય નવ "
            "શૂન્ય આઠ શૂન્ય સાત શૂન્ય છ શૂન્ય છે ત્રણ બાય અગિયાર સુધીમાં ચૂકવો"
        ),
        codemix_transcript="તમારો EMI ₹1,840 છે અને PNR 0090807060 છે. 3/11 સુધીમાં ચૂકવો.",
        ttfa_ms=3631,
        duration_sec=12.4,
        language="gu-IN",
        pack="banking",
    )
    l3 = next(layer for layer in report.layers if layer.layer == 3)
    assert l3.status == "fail"
    assert l3.attribution == "template_ambiguity"
    assert any("ત્રણ બાય અગિયાર" in f for f in l3.findings)


def test_indic_fraction_date_helper_across_scripts() -> None:
    from toneops.multilayer_eval import _detect_fraction_date_read

    assert _detect_fraction_date_read("Due 3/11", "Due three by eleven") == "three by eleven"
    assert _detect_fraction_date_read("देय 3/11", "देय तीन बाय ग्यारह") == "तीन बाय ग्यारह"
    assert _detect_fraction_date_read("देय 3/11", "देय तीन बाय अकरा") == "तीन बाय अकरा"
    assert _detect_fraction_date_read("দেয় 3/11", "দেয় তিন বাই এগারো") == "তিন বাই এগারো"
    # Day numbers 13-31 across Indo-Aryan scripts
    assert _detect_fraction_date_read("Due 15/11", "Due पंद्रह बाय ग्यारह") == "पंद्रह बाय ग्यारह"
    assert _detect_fraction_date_read("Due 25/12", "Due પચીસ બાય બાર") == "પચીસ બાય બાર"
    assert _detect_fraction_date_read("Due 30/11", "Due ত্রিশ বাই এগারো") == "ত্রিশ বাই এগারো"
    # Dravidian scripts (te-IN, ta-IN, kn-IN, ml-IN)
    assert _detect_fraction_date_read("Due 3/11", "Due మూడు బై పదకొండు") == "మూడు బై పదకొండు"
    assert _detect_fraction_date_read("Due 3/11", "Due மூன்று பை பதினொன்று") == "மூன்று பை பதினொன்று"
    assert _detect_fraction_date_read("Due 3/11", "Due ಮೂರು ಬೈ ಹನ್ನೊಂದು") == "ಮೂರು ಬೈ ಹನ್ನೊಂದು"
    assert _detect_fraction_date_read("Due 3/11", "Due മൂന്ന് ബൈ പതിനൊന്ന്") == "മൂന്ന് ബൈ പതിനൊന്ന്"
    # Non-matching pair must not trigger false positive.
    assert _detect_fraction_date_read("देय 3/11", "देय चार बाय ग्यारह") is None
    assert _detect_fraction_date_read("Step by step", "Step by step") is None


def test_tamil_agglutinative_slash_date_and_boundary_negative_controls() -> None:
    report = evaluate_multilayer(
        "உங்கள் EMI ₹1,840, தயவுசெய்து 3/11க்குள் செலுத்தவும்.",
        verbatim_transcript=(
            "உங்கள் இஎம்ஐ ஆயிரத்து எண்ணூற்று நாற்பது ருப்பீஸ் தயவுசெய்து மூன்று பை பதினொன்றுக்குள் செலுத்தவும்"
        ),
        codemix_transcript="உங்கள் EMI ₹1840 தயவுசெய்து 3/11-க்குள் செலுத்தவும்.",
        ttfa_ms=2887,
        language="ta-IN",
        pack="banking",
    )
    l1 = next(layer for layer in report.layers if layer.layer == 1)
    l3 = next(layer for layer in report.layers if layer.layer == 3)
    assert l1.status == "review"
    assert l1.attribution == "template_ambiguity"
    assert l3.status == "fail"
    assert l3.attribution == "template_ambiguity"
    assert any("மூன்று பை பதினொன்றுக்குள்" in f for f in l3.findings)
    assert report.primary_attribution == "template_ambiguity"
    assert report.verdict == "block"

    # Negative controls: version strings, chained ratios, and ASCII suffixes must not trigger L1.
    for text in (
        "Use endpoint v3/11 for migration.",
        "Ratio 1/2/3/4 is invalid.",
        "Ref 3/11abc is internal.",
    ):
        neg = evaluate_multilayer(
            text,
            verbatim_transcript=text,
            codemix_transcript=text,
            language="en-IN",
            pack="banking",
        )
        assert neg.layers[0].status == "pass", f"Unexpected L1 flag for {text}"


def test_expand_slash_dates_preserves_indic_whitespace_boundary() -> None:
    from toneops.multilayer_eval import _expand_slash_dates
    from toneops.pipeline import deterministic_rewrite_fallback

    assert _expand_slash_dates("தயவுசெய்து 3/11க்குள் செலுத்தவும்.") == (
        "தயவுசெய்து 3 November க்குள் செலுத்தவும்."
    )
    assert _expand_slash_dates("ദയവായി 3/11-നകം അടയ്ക്കുക.") == (
        "ദയവായി 3 November-നകം അടയ്ക്കുക."
    )
    assert _expand_slash_dates("Due on 3/11.") == "Due on 3 November."
    assert _expand_slash_dates("दिनांक3/11तक") == "दिनांक 3 November तक"

    ta_rewritten = deterministic_rewrite_fallback("தயவுசெய்து 3/11க்குள் செலுத்தவும்.")
    assert "3 November க்குள்" in ta_rewritten
    # Rewritten Tamil text must pass L1 with no mixed-script glue warning.
    ta_after = evaluate_multilayer(
        ta_rewritten,
        verbatim_transcript=ta_rewritten,
        codemix_transcript=ta_rewritten,
        language="ta-IN",
        pack="banking",
    )
    assert ta_after.layers[0].status == "pass"


def test_punjabi_odia_malayalam_fraction_dates_and_dosage_and_inr_split() -> None:
    from toneops.checkers import _extract_dosage_values
    from toneops.multilayer_eval import (
        _detect_currency_shorthand_split,
        _detect_fraction_date_read,
    )

    assert _detect_fraction_date_read("3/11", "ਤਿੰਨ ਬਾਏ ਗਿਆਰਾਂ") == "ਤਿੰਨ ਬਾਏ ਗਿਆਰਾਂ"
    assert _detect_fraction_date_read("3/11", "ତିନି ବାଇ ଏଗାର") == "ତିନି ବାଇ ଏଗାର"
    assert (
        _detect_fraction_date_read("3/11-ന്", "തുടർ പരിശോധന മൂന്ന് ബൈ പതിനൊന്നിന് രാവിലെ")
        == "മൂന്ന് ബൈ പതിനൊന്നിന്"
    )

    doses = _extract_dosage_values(
        "Dispense zero point zero zero five milligram tablets and five milliliter drops, plus 2.5 milligram."
    )
    assert "0.005mg" in doses
    assert "5ml" in doses
    assert "2.5mg" in doses

    assert _detect_currency_shorthand_split("Fee ₹1.5L", "one point five rupees L") == "rupees L"
    assert _detect_currency_shorthand_split("Loan ₹2.5Cr", "two point five rupees C R") == "rupees C R"
    assert _detect_currency_shorthand_split("शुल्क ₹1.5L", "एक दशमलव पाँच रुपये एल") == "रुपये एल"
    assert _detect_currency_shorthand_split("Fee ₹1.5L", "one point five lakh rupees") is None
