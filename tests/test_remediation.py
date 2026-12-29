"""Unit and API tests for ToneOps root-cause remediation engine."""

from __future__ import annotations

from fastapi.testclient import TestClient

from toneops.config import Settings
from toneops.main import create_app
from toneops.remediation import build_remediation_plan


def test_stt_slip_chooses_keyterms_and_preserves_input() -> None:
    plan = build_remediation_plan(
        "Please verify IFSC code SBIN0001234 before sending money.",
        verbatim_transcript=(
            "Please verify I F S C Code S B I N zero zero zero one two three four "
            "before sending money."
        ),
        codemix_transcript="Please verify IFSC code SBI N 00001234 before sending money.",
        language="en-IN",
        pack="banking",
        case_id="ADV-IFSC-EN",
    )
    assert plan.strategy == "keyterms_stt"
    assert plan.preserves_original_input is True
    assert "SBIN0001234" in plan.action_payload["keyterms"]
    assert plan.projected_verdict == "ship"
    assert plan.trust_score_delta >= 0


def test_markup_leak_generates_middleware_policy_and_positive_delta() -> None:
    plan = build_remediation_plan(
        "<hapyp>You came back! I knew you would.",
        verbatim_transcript="Less than happy greater than you came back I knew you would",
        codemix_transcript="Less than happy greater than you came back I knew you would",
        language="en-IN",
        pack="expressive",
        case_id="ADV-TAG-LEAK-EN",
    )
    assert plan.strategy == "middleware_policy"
    assert "validate_and_strip_unknown_angle_tags" in plan.action_payload["middlewareRules"]
    assert plan.suggested_rewrite is not None
    assert "<hapyp>" not in plan.suggested_rewrite
    assert plan.projected_trust_score > plan.before_trust_score


def test_slash_date_generates_indian_dd_mm_middleware_rule() -> None:
    plan = build_remediation_plan(
        "Your appointment is scheduled for 3/11 at 10:05 AM.",
        verbatim_transcript="Your appointment is scheduled for three by eleven at ten o five A.M.",
        codemix_transcript="Your appointment is scheduled for 3/11 at 10:05 AM.",
        language="en-IN",
        pack="banking",
        case_id="ADV-DATE-SLASH-EN",
    )
    assert plan.strategy == "middleware_policy"
    assert "expand_indian_dd_mm_slash_dates" in plan.action_payload["middlewareRules"]
    assert "3 November" in (plan.suggested_rewrite or "")


def test_clean_clip_returns_no_remediation() -> None:
    plan = build_remediation_plan(
        "Your EMI is ₹1,840.",
        verbatim_transcript="Your EMI is ₹1,840.",
        codemix_transcript="Your EMI is ₹1,840.",
        language="en-IN",
        pack="banking",
    )
    assert plan.strategy == "none"
    assert plan.preserves_original_input is True
    assert plan.trust_score_delta == 0.0


def test_remediate_api_endpoint_zero_credit(tmp_path) -> None:
    app = create_app(
        settings=Settings(SARVAM_API_KEY="", TONEOPS_SESSION_CREDIT_CAP=10.0),
        audio_root=tmp_path / "audio",
    )
    with TestClient(app) as client:
        resp = client.post(
            "/v1/remediate",
            json={
                "caseId": "ADV-DATE-SLASH-EN",
                "inputText": "Due on 3/11",
                "verbatimTranscript": "Due on three by eleven",
                "codemixTranscript": "Due on 3/11",
                "language": "en-IN",
                "pack": "banking",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["strategy"] == "middleware_policy"
        assert "policyExport" in body
        assert body["upstreamModelRecommendation"]


def test_tamil_agglutinative_slash_date_remediation() -> None:
    plan = build_remediation_plan(
        "உங்கள் EMI ₹1,840, தயவுசெய்து 3/11க்குள் செலுத்தவும்.",
        verbatim_transcript=(
            "உங்கள் இஎம்ஐ ஆயிரத்து எண்ணூற்று நாற்பது ருப்பீஸ் தயவுசெய்து மூன்று பை பதினொன்றுக்குள் செலுத்தவும்"
        ),
        codemix_transcript="உங்கள் EMI ₹1840 தயவுசெய்து 3/11-க்குள் செலுத்தவும்.",
        language="ta-IN",
        pack="banking",
        model="beta-voice",
        ttfa_ms=2887,
    )
    assert plan.attribution == "template_ambiguity"
    assert plan.strategy == "middleware_policy"
    assert "expand_indian_dd_mm_slash_dates" in plan.action_payload["middlewareRules"]
    # Expansion must insert space before Tamil suffix so Layer 1 passes without mixed-script glue.
    assert "3 November க்குள்" in (plan.suggested_rewrite or "")
    # Latency penalty (ttfa_ms=2887 -> L4 fail, -5.25 trust score) must be preserved in projection.
    assert plan.projected_trust_score == 94.75
    assert plan.projected_verdict == "block"
    assert plan.trust_score_delta == 21.5


def test_tts_bug_with_currency_and_booking_code_builds_pronunciation_dict() -> None:
    plan = build_remediation_plan(
        "Your EMI is ₹1,840 and PNR 0090807060.",
        verbatim_transcript="Your EMI is wrong and PNR wrong.",
        codemix_transcript="Your EMI is wrong and PNR wrong.",
        language="en-IN",
        pack="banking",
        case_id="REG-TTS-BUG",
    )
    assert plan.attribution == "tts_bug"
    assert plan.strategy == "pronunciation_dict"
    assert plan.preserves_original_input is True
    assert plan.action_payload["entries"]["en-IN"]["0090807060"] == "0 0 9 0 8 0 7 0 6 0"
    assert plan.projected_trust_score > plan.before_trust_score


def test_stt_slip_with_currency_and_booking_code_extracts_keyterms() -> None:
    plan = build_remediation_plan(
        "Your EMI is ₹1,840 and PNR 0090807060.",
        verbatim_transcript="Your EMI is ₹1840 and PNR 0090807060.",
        codemix_transcript="Your EMI is ₹1840 and PNR 90807060.",
        language="en-IN",
        pack="banking",
        case_id="REG-STT-SLIP",
    )
    assert plan.attribution == "stt_slip"
    assert plan.strategy == "keyterms_stt"
    assert "₹1840" in plan.action_payload["keyterms"]
    assert "0090807060" in plan.action_payload["keyterms"]


def test_remediate_api_validates_nulls_and_invalid_types(tmp_path) -> None:
    app = create_app(
        settings=Settings(SARVAM_API_KEY="", TONEOPS_SESSION_CREDIT_CAP=10.0),
        audio_root=tmp_path / "audio",
    )
    with TestClient(app) as client:
        # Null optional transcripts must not coerce to "None" or crash with HTTP 500.
        ok_null = client.post(
            "/v1/remediate",
            json={
                "caseId": None,
                "inputText": "Your EMI is Rs 1840.",
                "verbatimTranscript": None,
                "codemixTranscript": None,
                "language": None,
                "pack": None,
                "model": None,
            },
        )
        assert ok_null.status_code == 200
        body = ok_null.json()
        assert body["caseId"] == "ADHOC"
        assert body["strategy"] == "none"

        # Bad numeric types / negative values must return HTTP 422, not 500.
        bad_ttfa = client.post(
            "/v1/remediate",
            json={"inputText": "Your EMI is Rs 1840.", "ttfaMs": "abc"},
        )
        assert bad_ttfa.status_code == 422

        neg_ttfa = client.post(
            "/v1/remediate",
            json={"inputText": "Your EMI is Rs 1840.", "ttfaMs": -5},
        )
        assert neg_ttfa.status_code == 422

        # Real tts_bug over HTTP must return 200, not 500.
        tts_err = client.post(
            "/v1/remediate",
            json={
                "caseId": "BANK-EN-01",
                "inputText": "Your EMI is ₹1,840 and PNR 0090807060.",
                "verbatimTranscript": "wrong",
                "codemixTranscript": "wrong",
                "language": "en-IN",
                "pack": "banking",
            },
        )
        assert tts_err.status_code == 200
        assert tts_err.json()["strategy"] == "pronunciation_dict"


def test_valid_variant_non_ship_does_not_fall_through_to_middleware() -> None:
    from toneops.multilayer_eval import LAYER_NAMES, LayerResult, MultiLayerReport

    synthetic = MultiLayerReport(
        verdict="review",
        trust_score=82.0,
        primary_attribution="valid_variant",
        duration_ms=0.5,
        layers=[
            LayerResult(
                layer=1,
                name=LAYER_NAMES[0],
                status="pass",
                score=100.0,
                findings=[],
                attribution="none",
            ),
        ],
    )
    plan = build_remediation_plan(
        "Your EMI is ₹1,840.",
        language="en-IN",
        pack="banking",
        report=synthetic,
    )
    assert plan.strategy == "none"
    assert plan.preserves_original_input is True
    assert plan.policy_export["action"] == "review"
