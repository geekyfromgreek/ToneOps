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


def test_remediation_generates_implementation_markdown_and_rfc_without_em_dashes() -> None:
    plan = build_remediation_plan(
        "<exctied>Your refund of ₹1.5L clears on 3/11. Call 24/7.",
        verbatim_transcript=(
            "Less than exceed greater than your refund of one point five rupees L "
            "clears on three by eleven call twenty four by seven"
        ),
        codemix_transcript="Your refund of 1.5 rupees L clears on 3/11.",
        language="en-IN",
        pack="expressive",
        model="beta-voice",
        case_id="PARA-EXPR-EN-01",
    )
    assert plan.strategy == "middleware_policy"
    assert "expand_indian_currency_shorthand_before_rupee_symbol" in plan.action_payload["middlewareRules"]
    assert "validate_and_strip_unknown_angle_tags" in plan.action_payload["middlewareRules"]
    assert "expand_indian_dd_mm_slash_dates" in plan.action_payload["middlewareRules"]
    assert plan.internal_model_rfc["rfcId"].startswith("RFC-")
    md = plan.implementation_markdown
    assert "## 1. Root Cause Summary" in md
    assert "## 2. Why Not a Simple Input Rewrite" in md
    assert "## 3. Concrete Production Fix" in md
    assert "## 4. Recommended Sarvam API & Runtime Configuration" in md
    assert "## 5. Internal Model-Level RFC Suggestions" in md
    assert "## 6. CI Regression Gate Snippet" in md
    assert "## 7. Verification Checklist" in md
    assert "arXiv:" in md
    assert "\u2014" not in md
    assert ("bulbul:" + "v4-pro") not in md.lower()
    assert ("v4 " + "pro") not in md.lower()
    assert ("31-" + "paper") not in md.lower()


def test_remediation_stt_slip_markdown_cites_thutmose_and_roundtrip_masking() -> None:
    plan = build_remediation_plan(
        "Please verify IFSC code SBIN0001234 before sending money.",
        verbatim_transcript="Please verify I F S C Code S B I N zero zero zero one two three four before sending money.",
        codemix_transcript="Please verify IFSC code SBI N 00001234 before sending money.",
        language="en-IN",
        pack="banking",
        case_id="ADV-IFSC-EN",
    )
    assert plan.strategy == "keyterms_stt"
    assert plan.internal_model_rfc["rfcId"] == "RFC-SAARAS-ITN-01"
    assert "arXiv:2208.00064" in plan.implementation_markdown
    assert "arXiv:2608.10606" in plan.implementation_markdown
    assert "SBIN0001234" in plan.implementation_markdown
    assert "\u2014" not in plan.implementation_markdown


def test_remediation_code_snippets_parse_and_sdk_matches_sarvamai() -> None:
    import ast
    import re

    scenarios = [
        (
            "keyterms_stt",
            "Verify IFSC SBIN0001234.",
            "Verify I F S C S B I N zero zero zero one two three four.",
            "Verify IFSC SBI N 00001234.",
            "en-IN",
            "banking",
        ),
        (
            "pronunciation_dict",
            "Your ToneOps ID is 004190.",
            "Your Tones ID is four one nine.",
            "Your Tones ID is 419.",
            "en-IN",
            "banking",
        ),
        (
            "middleware_policy",
            "<exctied>Refund ₹1.5L cleared on 3/11. Call 24/7.",
            "Less than exceed greater than refund one point five rupees L cleared on three by eleven.",
            "Refund 1.5 rupees L cleared on 3/11.",
            "en-IN",
            "expressive",
        ),
        (
            "model_voice_fallback",
            "Your EMI is ₹1,840.",
            "Your EMI is one thousand eight hundred forty rupees.",
            "Your EMI is ₹1840.",
            "en-IN",
            "banking",
        ),
    ]
    for expected_strategy, text, verb, mix, lang, pack in scenarios:
        ttfa = 3500 if expected_strategy == "model_voice_fallback" else 400
        plan = build_remediation_plan(
            text,
            verbatim_transcript=verb,
            codemix_transcript=mix,
            language=lang,
            pack=pack,
            ttfa_ms=ttfa,
            case_id=f"TEST-{expected_strategy}",
        )
        assert plan.strategy == expected_strategy
        py_blocks = re.findall(r"```python\n(.*?)```", plan.implementation_markdown, re.DOTALL)
        assert len(py_blocks) >= 2
        for block in py_blocks:
            ast.parse(block)

        # Ensure Section 6 assertion threshold never exceeds the real projected score.
        m = re.search(r"assert plan\.projected_trust_score >= ([0-9.]+)", plan.implementation_markdown)
        assert m is not None
        assert plan.projected_trust_score >= float(m.group(1))

        if expected_strategy == "pronunciation_dict":
            code = py_blocks[0]
            assert "file=" in code
            assert "dictionary_id" in code
            assert "name=" not in code
            assert "data=" not in code

        if expected_strategy == "middleware_policy":
            ns: dict[str, object] = {}
            exec(py_blocks[0], ns)  # noqa: S102 - testing locally generated snippet
            fn = ns["normalize_for_indic_tts"]
            assert callable(fn)
            cleaned = fn("<happy>Hi</happy> <exctied>₹1.5L due 3/11, 24/7 [CHUCKL]")
            assert "</happy>" not in cleaned
            assert "<exctied>" not in cleaned
            assert "Rs. 1.5 lakh" in cleaned
            assert "3 November" in cleaned
            assert "24 by 7" in cleaned
            related = plan.internal_model_rfc.get("relatedRfcs") or []
            assert any(r["rfcId"] == "RFC-TTS-TN-03" for r in related)
            assert plan.projected_trust_score >= 90.0


def test_remediation_includes_dual_level_fallback_and_aggressive_timeouts() -> None:
    import json
    import re

    plan = build_remediation_plan(
        "Your EMI is ₹1,840.",
        verbatim_transcript="Your EMI is one thousand eight hundred forty rupees.",
        codemix_transcript="Your EMI is ₹1840.",
        language="en-IN",
        pack="banking",
        model="bulbul:v4-flash",
        ttfa_ms=3500,
        case_id="LAT-FALLBACK-EN",
    )
    assert plan.strategy == "model_voice_fallback"
    assert len(plan.action_payload["fallbackLevels"]) == 2
    assert plan.action_payload["stepTimeoutsMs"]["cacheLookupMs"] == 20
    assert plan.action_payload["stepTimeoutsMs"]["ttsTtfaMs"] == 1200

    md = plan.implementation_markdown
    assert "## 8. Dual-Level Fallback Policy, Aggressive Timeouts & Circuit Breaker" in md
    assert "Level 1" in md
    assert "Same-provider model swap" in md
    assert "Level 2" in md
    assert "Cross-provider swap" in md
    assert "20 ms" in md
    assert "350 ms" in md
    assert "700 ms" in md
    assert "1200 ms" in md

    # Section 4 JSON includes the resilience config block.
    json_blocks = re.findall(r"```json\n(.*?)```", md, re.DOTALL)
    assert json_blocks
    api_cfg = json.loads(json_blocks[0])
    assert api_cfg["resilience"]["cache_lookup_deadline_ms"] == 20
    assert len(api_cfg["resilience"]["fallback_levels"]) == 2
    assert api_cfg["resilience"]["circuit_breaker"]["key"] == "(provider, model)"

    # Section 8 Python snippet executes cleanly against ModelCircuitBreaker.
    py_blocks = re.findall(r"```python\n(.*?)```", md, re.DOTALL)
    ns: dict[str, object] = {}
    exec(py_blocks[-1], ns)  # noqa: S102 - testing locally generated snippet
    pick = ns["pick_tts_route"]
    assert callable(pick)
    assert pick() == ("sarvam", "bulbul:v4-flash")

    assert "\u2014" not in md
    assert ("bulbul:" + "v4-pro") not in md.lower()
    assert ("v4 " + "pro") not in md.lower()
    assert ("31-" + "paper") not in md.lower()


def test_backchannel_recommendation_threshold_and_localization() -> None:
    # At or below 1200 ms -> no backchannel section emitted.
    at_boundary = build_remediation_plan(
        "Your EMI is ₹1,840.",
        verbatim_transcript="Your EMI is ₹1840.",
        codemix_transcript="Your EMI is ₹1840.",
        language="hi-IN",
        pack="banking",
        ttfa_ms=1200,
    )
    assert "## 9. Localized Backchannel Recommendation" not in at_boundary.implementation_markdown

    no_ttfa = build_remediation_plan(
        "Your EMI is ₹1,840.",
        verbatim_transcript="Your EMI is ₹1840.",
        codemix_transcript="Your EMI is ₹1840.",
        language="en-IN",
        pack="banking",
        ttfa_ms=None,
    )
    assert "## 9. Localized Backchannel Recommendation" not in no_ttfa.implementation_markdown

    # Strictly above 1200 ms -> localized backchannel phrase emitted.
    hi_plan = build_remediation_plan(
        "आपका EMI ₹1,840 है।",
        verbatim_transcript="आपका EMI ₹1840 है।",
        codemix_transcript="आपका EMI ₹1840 है।",
        language="hi-IN",
        pack="banking",
        ttfa_ms=1201,
    )
    assert "## 9. Localized Backchannel Recommendation" in hi_plan.implementation_markdown
    assert "जी, एक सेकंड, मैं चेक कर रही हूँ।" in hi_plan.implementation_markdown
    assert "800 ms" in hi_plan.implementation_markdown
    assert "\u2014" not in hi_plan.implementation_markdown

    en_plan = build_remediation_plan(
        "Your EMI is ₹1,840.",
        verbatim_transcript="Your EMI is ₹1840.",
        codemix_transcript="Your EMI is ₹1840.",
        language="en-IN",
        pack="banking",
        ttfa_ms=1650,
    )
    assert "## 9. Localized Backchannel Recommendation" in en_plan.implementation_markdown
    assert "Sure, just a second while I check that." in en_plan.implementation_markdown
    assert "\u2014" not in en_plan.implementation_markdown

    ta_plan = build_remediation_plan(
        "உங்கள் EMI ₹1,840, தயவுசெய்து 3/11க்குள் செலுத்தவும்.",
        verbatim_transcript="உங்கள் EMI ₹1840 மூன்று பை பதினொன்றுக்குள்",
        codemix_transcript="உங்கள் EMI ₹1840 3/11-க்குள்",
        language="ta-IN",
        pack="banking",
        ttfa_ms=2887,
    )
    assert "## 9. Localized Backchannel Recommendation" in ta_plan.implementation_markdown
    assert "சரி, ஒரு நிமிடம், பார்க்கிறேன்." in ta_plan.implementation_markdown
    assert "\u2014" not in ta_plan.implementation_markdown
    assert ("bulbul:" + "v4-pro") not in ta_plan.implementation_markdown.lower()
    assert ("v4 " + "pro") not in ta_plan.implementation_markdown.lower()
    assert ("31-" + "paper") not in ta_plan.implementation_markdown.lower()
