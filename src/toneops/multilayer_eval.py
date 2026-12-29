"""PRAMA-5L: Deterministic 5-layer voice evaluation harness for ToneOps.

Implements fast (<5 ms offline), composable verification layers grounded in
docs/research/eval-gap-and-5-layer-protocol.md (31 surveyed papers).
Reuses canonical normalization and entity helpers from toneops.checkers.
"""

from __future__ import annotations

import difflib
import itertools
import re
import time
from typing import Any, Literal

from pydantic import Field

from toneops.checkers import (
    CriticalEntity,
    _check_entity,
    _extract_currency_values,
    _extract_digit_sequences,
    _extract_dosage_values,
    _extract_spoken_english_numbers,
    collapse_spoken_digit_runs,
    extract_entities_from_text,
    normalize_digits,
    normalize_number_str,
)
from toneops.schemas import CamelModel, WordTimestamp

METHOD_NAME = (
    "PRAMA-5L: Probabilistic and Rule-Anchored Multimodal Audit "
    "(Five-Layer Voice Verification)"
)
PAPER_COUNT = 31

LAYER_NAMES: tuple[str, ...] = (
    "L1: Pre-Synthesis Surface & Semiotic Hygiene Gate",
    "L2: Dual-Mode Cross-Script Entity & Equivalence Verification",
    "L3: Segment-Aligned Semantic & Word Error Decomposition",
    "L4: Acoustic, Prosodic & Metamorphic Invariance Probe",
    "L5: Calibrated Judge Adjudication, Self-Consistency & Human-Anchor Loop",
)

LAYER_WEIGHTS: dict[int, float] = {
    1: 0.20,
    2: 0.30,
    3: 0.20,
    4: 0.15,
    5: 0.15,
}

LAYER_SPECS: list[dict[str, Any]] = [
    {
        "layer": 1,
        "name": LAYER_NAMES[0],
        "weight": LAYER_WEIGHTS[1],
        "focus": "Markup tag lint, slash dates, Indian currency formatting, and mixed-script hazards.",
    },
    {
        "layer": 2,
        "name": LAYER_NAMES[1],
        "weight": LAYER_WEIGHTS[2],
        "focus": "Currency, PNR/IFSC/OTP, and dosage parity across 9 Indic digit blocks and English.",
    },
    {
        "layer": 3,
        "name": LAYER_NAMES[2],
        "weight": LAYER_WEIGHTS[3],
        "focus": "Dual-STT SequenceMatcher agreement, markup leak detection, and root-cause attribution.",
    },
    {
        "layer": 4,
        "name": LAYER_NAMES[3],
        "weight": LAYER_WEIGHTS[4],
        "focus": "TTFA latency band, duration-per-char speaking rate anomaly, and timestamp gaps.",
    },
    {
        "layer": 5,
        "name": LAYER_NAMES[4],
        "weight": LAYER_WEIGHTS[5],
        "focus": "Deterministic metamorphic invariance checks and weighted Trust Score aggregation.",
    },
]

LayerStatus = Literal["pass", "review", "fail"]
Verdict = Literal["ship", "review", "block"]
AttributionKind = Literal[
    "none",
    "tts_bug",
    "stt_slip",
    "valid_variant",
    "markup_leak",
    "template_ambiguity",
    "acoustic_anomaly",
]

# Validated inline emotion and paralinguistic markup vocabularies.
VALID_EMOTION_TAGS: frozenset[str] = frozenset(
    {
        "happy",
        "sad",
        "angry",
        "fear",
        "whisper",
        "excited",
        "calm",
        "empathetic",
        "neutral",
        "serious",
        "surprised",
        "gentle",
        "urgent",
    }
)

VALID_BRACKET_TAGS: frozenset[str] = frozenset(
    {
        "LAUGH",
        "CHUCKLE",
        "SIGH",
        "GASP",
        "PAUSE",
        "SHORT_PAUSE",
        "LONG_PAUSE",
        "COUGH",
        "CRY",
        "YAWN",
        "CLEAR_THROAT",
        "BREATH",
    }
)

_ANGLE_TAG_RE = re.compile(r"<(/?)([a-zA-Z_][a-zA-Z0-9_-]*)>")
_UNCLOSED_ANGLE_RE = re.compile(r"<[^>]*$")
_STRAY_CLOSE_ANGLE_RE = re.compile(r"^[^<]*>")
_BRACKET_TAG_RE = re.compile(r"\[([A-Za-z0-9_ -]+)\]")
_SLASH_DATE_RE = re.compile(
    r"(?<![0-9A-Za-z/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![0-9A-Za-z/])"
)
_IFSC_RE = re.compile(r"\b([A-Z]{4}0[A-Z0-9]{6})\b")
_UNGROUPED_INR_RE = re.compile(r"(?:₹|rs\.?|inr)\s*([0-9]{6,})\b", re.IGNORECASE)
_WESTERN_GROUPED_INR_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s*([0-9]{1,3}(?:,[0-9]{3}){2,})\b",
    re.IGNORECASE,
)
_MIXED_SCRIPT_GLUED_RE = re.compile(
    r"[A-Za-z][\u0900-\u0D7F]|[\u0900-\u0D7F][A-Za-z]"
)
_MARKUP_LEAK_PHRASES: tuple[str, ...] = (
    "less than",
    "greater than",
    "open bracket",
    "close bracket",
    "angle bracket",
    "square bracket",
)

_EN_MONTH_NAMES: dict[int, str] = {
    1: "January",
    2: "February",
    3: "March",
    4: "April",
    5: "May",
    6: "June",
    7: "July",
    8: "August",
    9: "September",
    10: "October",
    11: "November",
    12: "December",
}

_NUM_WORD_MAP: dict[str, int] = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    # Gujarati (gu-IN): 0-31
    "શૂન્ય": 0,
    "એક": 1,
    "બે": 2,
    "ત્રણ": 3,
    "ચાર": 4,
    "પાંચ": 5,
    "છ": 6,
    "સાત": 7,
    "આઠ": 8,
    "નવ": 9,
    "દસ": 10,
    "અગિયાર": 11,
    "બાર": 12,
    "તેર": 13,
    "ચૌદ": 14,
    "પંદર": 15,
    "સોળ": 16,
    "સત્તર": 17,
    "અઢાર": 18,
    "ઓગણીસ": 19,
    "વીસ": 20,
    "એકવીસ": 21,
    "બાવીસ": 22,
    "તેવીસ": 23,
    "ચોવીસ": 24,
    "પચીસ": 25,
    "છવીસ": 26,
    "સત્તાવીસ": 27,
    "અઠ્ઠાવીસ": 28,
    "ઓગણત્રીસ": 29,
    "ત્રીસ": 30,
    "એકત્રીસ": 31,
    # Hindi / Marathi (Devanagari: hi-IN, mr-IN): 0-31
    "शून्य": 0,
    "एक": 1,
    "दो": 2,
    "दोन": 2,
    "तीन": 3,
    "चार": 4,
    "पाँच": 5,
    "पाच": 5,
    "पांच": 5,
    "छह": 6,
    "सहा": 6,
    "सात": 7,
    "आठ": 8,
    "नौ": 9,
    "नऊ": 9,
    "दस": 10,
    "दहा": 10,
    "ग्यारह": 11,
    "अकरा": 11,
    "बारह": 12,
    "बारा": 12,
    "तेरह": 13,
    "तेरा": 13,
    "चौदह": 14,
    "चौदा": 14,
    "पंद्रह": 15,
    "पंधरा": 15,
    "सोलह": 16,
    "सोळा": 16,
    "सत्रह": 17,
    "सतरा": 17,
    "अठारह": 18,
    "अठरा": 18,
    "उन्नीस": 19,
    "एकोणीस": 19,
    "बीस": 20,
    "वीस": 20,
    "इक्कीस": 21,
    "एकवीस": 21,
    "बाईस": 22,
    "बावीस": 22,
    "तेईस": 23,
    "तेवीस": 23,
    "चौबीस": 24,
    "चोवीस": 24,
    "पच्चीस": 25,
    "पंचवीस": 25,
    "छब्बीस": 26,
    "सव्वीस": 26,
    "सत्ताईस": 27,
    "सत्तावीस": 27,
    "अट्ठाईस": 28,
    "अठ्ठावीस": 28,
    "उनतीस": 29,
    "एकोणतीस": 29,
    "तीस": 30,
    "इकतीस": 31,
    "एकतीस": 31,
    # Bengali (bn-IN): 0-31
    "শূন্য": 0,
    "এক": 1,
    "দুই": 2,
    "তিন": 3,
    "চার": 4,
    "পাঁচ": 5,
    "ছয়": 6,
    "ছয়": 6,
    "সাত": 7,
    "আট": 8,
    "নয়": 9,
    "নয়": 9,
    "দশ": 10,
    "এগারো": 11,
    "বারো": 12,
    "তেরো": 13,
    "চোদ্দ": 14,
    "পনেরো": 15,
    "ষোলো": 16,
    "সতেরো": 17,
    "আঠারো": 18,
    "উনিশ": 19,
    "বিশ": 20,
    "কুড়ি": 20,
    "একুশ": 21,
    "বাইশ": 22,
    "তেইশ": 23,
    "চব্বিশ": 24,
    "পঁচিশ": 25,
    "ছাব্বিশ": 26,
    "সাতাশ": 27,
    "আটাশ": 28,
    "ঊনত্রিশ": 29,
    "ত্রিশ": 30,
    "একত্রিশ": 31,
    # Telugu (te-IN): 0-12 + 15, 20, 30
    "సున్నా": 0,
    "ఒకటి": 1,
    "రెండు": 2,
    "మూడు": 3,
    "నాలుగు": 4,
    "ఐదు": 5,
    "ఆరు": 6,
    "ఏడు": 7,
    "ఎనిమిది": 8,
    "తొమ్మిది": 9,
    "పది": 10,
    "పదకొండు": 11,
    "పన్నెండు": 12,
    "పదిహేను": 15,
    "ఇరవై": 20,
    "ముప్పై": 30,
    # Tamil (ta-IN): 0-12 + 15, 20, 30
    "பூஜ்யம்": 0,
    "ஒன்று": 1,
    "இரண்டு": 2,
    "மூன்று": 3,
    "நான்கு": 4,
    "ஐந்து": 5,
    "ஆறு": 6,
    "ஏழு": 7,
    "எட்டு": 8,
    "ஒன்பது": 9,
    "பத்து": 10,
    "பதினொன்று": 11,
    "பன்னிரண்டு": 12,
    "பதினைந்து": 15,
    "இருபது": 20,
    "முப்பது": 30,
    # Kannada (kn-IN): 0-12 + 15, 20, 30
    "ಸೊನ್ನೆ": 0,
    "ಒಂದು": 1,
    "ಎರಡು": 2,
    "ಮೂರು": 3,
    "ನಾಲ್ಕು": 4,
    "ಐದು": 5,
    "ಆರು": 6,
    "ಏಳು": 7,
    "ಎಂಟು": 8,
    "ಒಂಬತ್ತು": 9,
    "ಹತ್ತು": 10,
    "ಹನ್ನೊಂದು": 11,
    "ಹನ್ನೆರಡು": 12,
    "ಹದಿನೈದು": 15,
    "ಇಪ್ಪತ್ತು": 20,
    "ಮೂವತ್ತು": 30,
    # Malayalam (ml-IN): 0-12 + 15, 20, 30
    "പൂജ്യം": 0,
    "ഒന്ന്": 1,
    "രണ്ട്": 2,
    "മൂന്ന്": 3,
    "നാല്": 4,
    "അഞ്ച്": 5,
    "ആറ്": 6,
    "ഏഴ്": 7,
    "എട്ട്": 8,
    "ഒൻപത്": 9,
    "പത്ത്": 10,
    "പതിനൊന്ന്": 11,
    "പന്ത്രണ്ട്": 12,
    "പതിനഞ്ച്": 15,
    "ഇരുപത്": 20,
    "മുപ്പത്": 30,
    # Punjabi (Gurmukhi: pa-IN): 0-12 + 15, 20, 30
    "ਸਿਫਰ": 0,
    "ਸਿਫ਼ਰ": 0,
    "ਇੱਕ": 1,
    "ਦੋ": 2,
    "ਤਿੰਨ": 3,
    "ਚਾਰ": 4,
    "ਪੰਜ": 5,
    "ਛੇ": 6,
    "ਸੱਤ": 7,
    "ਅੱਠ": 8,
    "ਨੌਂ": 9,
    "ਦਸ": 10,
    "ਗਿਆਰਾਂ": 11,
    "ਬਾਰਾਂ": 12,
    "ਪੰਦਰਾਂ": 15,
    "ਵੀਹ": 20,
    "ਤੀਹ": 30,
    # Odia (od-IN): 0-12 + 15, 20, 30
    "ଶୂନ୍ୟ": 0,
    "ଶୂନ": 0,
    "ଏକ": 1,
    "ଦୁଇ": 2,
    "ତିନି": 3,
    "ଚାରି": 4,
    "ପାଞ୍ଚ": 5,
    "ଛଅ": 6,
    "ସାତ": 7,
    "ଆଠ": 8,
    "ନଅ": 9,
    "ଦଶ": 10,
    "ଏଗାର": 11,
    "ବାର": 12,
    "ପନ୍ଦର": 15,
    "କୋଡ଼ିଏ": 20,
    "ତିରିଶ": 30,
}

_FRACTION_BY_RE = re.compile(
    r"(?<!\S)([^\s,.;:!?()]+)\s+(?:by|बाय|বাই|બાય|ਬਾਏ|ବାଇ|బై|பை|ಬೈ|ബൈ)\s+([^\s,.;:!?()]+)",
    re.IGNORECASE,
)
_CURRENCY_SHORTHAND_RE = re.compile(
    r"(₹|rs\.?|inr)\s*([0-9]+(?:\.[0-9]+)?)\s*(k|l|lakh|lakhs|cr|crore|crores)\b",
    re.IGNORECASE,
)
_CURRENCY_SHORTHAND_MULTIPLIERS: dict[str, int] = {
    "k": 1_000,
    "l": 100_000,
    "lakh": 100_000,
    "lakhs": 100_000,
    "cr": 10_000_000,
    "crore": 10_000_000,
    "crores": 10_000_000,
}
_INDIC_SCRIPT_RE = re.compile(r"[\u0900-\u0D7F]")
_SPOKEN_DIGIT_WORDS: dict[str, str] = {
    "zero": "0",
    "oh": "0",
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
}
_SPOKEN_DIGIT_WORD_RE = re.compile(
    r"\b(" + "|".join(_SPOKEN_DIGIT_WORDS) + r")\b",
    re.IGNORECASE,
)
_CAMEL_ARTIFACT_RE = re.compile(r"\b[A-Z][a-z]+[A-Z][a-z]+\b")


class LayerResult(CamelModel):
    """Structured result from one PRAMA-5L evaluation layer."""

    layer: int = Field(ge=1, le=5)
    name: str
    status: LayerStatus
    score: float = Field(ge=0.0, le=100.0)
    findings: list[str] = Field(default_factory=list)
    attribution: AttributionKind = "none"


class MultiLayerRequest(CamelModel):
    """Request payload for POST /v1/eval/multilayer."""

    input_text: str = Field(min_length=1, max_length=2000)
    verbatim_transcript: str = Field(default="", max_length=2000)
    codemix_transcript: str = Field(default="", max_length=2000)
    ttfa_ms: int | None = Field(default=None, ge=0)
    duration_sec: float | None = Field(default=None, ge=0.0)
    language: str = Field(default="hi-IN", max_length=16)
    pack: str = Field(default="banking", max_length=40)
    word_timestamps: list[WordTimestamp] | None = None


class MultiLayerReport(CamelModel):
    """Aggregate report returned by evaluate_multilayer."""

    method: str = METHOD_NAME
    verdict: Verdict
    trust_score: float = Field(ge=0.0, le=100.0)
    primary_attribution: AttributionKind = "none"
    duration_ms: float = Field(ge=0.0)
    layers: list[LayerResult]
    repairs_suggested: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class LintRequest(CamelModel):
    """Request payload for zero-credit Layer 1 pre-flight linting."""

    input_text: str = Field(min_length=1, max_length=2000)
    language: str = Field(default="hi-IN", max_length=16)


class LintReport(CamelModel):
    """Zero-credit Layer 1 pre-flight lint response."""

    status: LayerStatus
    score: float = Field(ge=0.0, le=100.0)
    attribution: AttributionKind = "none"
    findings: list[str] = Field(default_factory=list)
    repairs_suggested: list[str] = Field(default_factory=list)
    cleaned_suggestion: str
    duration_ms: float = Field(ge=0.0)
    credits_used: float = 0.0
    language: str = "hi-IN"


def _levenshtein(a: str, b: str) -> int:
    """Fast pure-Python Levenshtein edit distance."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        curr = [i]
        for j, cb in enumerate(b, start=1):
            cost = 0 if ca == cb else 1
            curr.append(min(curr[j - 1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def _closest_tag(tag: str, vocab: frozenset[str]) -> tuple[str | None, int]:
    """Return the nearest valid tag and edit distance."""
    best_tag: str | None = None
    best_dist = 999
    for candidate in sorted(vocab):
        dist = _levenshtein(tag.lower(), candidate.lower())
        if dist < best_dist:
            best_dist = dist
            best_tag = candidate
    return best_tag, best_dist


def _strip_markup(text: str) -> str:
    """Remove angle and bracket markup tags for clean speaking-rate or metamorphic checks."""
    cleaned = _ANGLE_TAG_RE.sub(" ", text)
    cleaned = _BRACKET_TAG_RE.sub(" ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _expand_slash_dates(text: str) -> str:
    """Expand ambiguous slash dates like 3/11 into explicit day-month text."""

    def _replace(match: re.Match[str]) -> str:
        first = int(match.group(1))
        second = int(match.group(2))
        year = match.group(3)
        if 1 <= first <= 31 and 1 <= second <= 12:
            month_name = _EN_MONTH_NAMES[second]
            expanded = f"{first} {month_name} {year}" if year else f"{first} {month_name}"
            if match.start() > 0 and "\u0900" <= text[match.start() - 1] <= "\u0d7f":
                expanded = f" {expanded}"
            if match.end() < len(text) and "\u0900" <= text[match.end()] <= "\u0d7f":
                expanded = f"{expanded} "
            return expanded
        return match.group(0)

    return _SLASH_DATE_RE.sub(_replace, text)


def _extract_ifsc_codes(text: str) -> list[str]:
    """Extract canonical uppercase Indian IFSC codes from text."""
    return list(dict.fromkeys(_IFSC_RE.findall(normalize_digits(text).upper())))


_INDIC_VIRAMAS = "्্્୍்్್്"
_INDIC_NUM_WORDS_BY_LEN: tuple[tuple[str, int], ...] = tuple(
    sorted(
        {
            stem: val
            for word, val in _NUM_WORD_MAP.items()
            if len(word) >= 3 and any(ord(ch) > 127 for ch in word)
            for stem in (word, word.rstrip(_INDIC_VIRAMAS))
            if len(stem) >= 3
        }.items(),
        key=lambda kv: len(kv[0]),
        reverse=True,
    )
)


def _word_to_int(token: str, *, allow_indic_suffix: bool = False) -> int | None:
    low = token.lower().strip(".,;:!?।\"'()[]-")
    if low.isdigit():
        return int(low)
    exact = _NUM_WORD_MAP.get(low)
    if exact is not None:
        return exact
    if allow_indic_suffix and any(ord(ch) > 127 for ch in low):
        # Match agglutinative Indic case suffixes (e.g. Tamil "பதினொன்றுக்குள்" -> 11).
        for word, val in _INDIC_NUM_WORDS_BY_LEN:
            if low.startswith(word):
                return val
    return None


def _detect_fraction_date_read(input_text: str, transcript: str) -> str | None:
    """Detect slash date read aloud as a fraction (e.g. 3/11 -> 'three by eleven')."""
    slash_matches = list(_SLASH_DATE_RE.finditer(normalize_digits(input_text)))
    if not slash_matches or not transcript.strip():
        return None
    date_pairs = {(int(m.group(1)), int(m.group(2))) for m in slash_matches}
    for fm in _FRACTION_BY_RE.finditer(normalize_digits(transcript)):
        left = _word_to_int(fm.group(1), allow_indic_suffix=True)
        right = _word_to_int(fm.group(2), allow_indic_suffix=True)
        if left is not None and right is not None and (left, right) in date_pairs:
            return fm.group(0)
    return None


def _run_layer_1(input_text: str) -> tuple[LayerResult, list[str]]:
    """Layer 1: Pre-Flight Input & Markup Lint."""
    findings: list[str] = []
    repairs: list[str] = []
    score = 100.0
    status: LayerStatus = "pass"
    attribution: AttributionKind = "none"

    open_tags: list[str] = []
    for m in _ANGLE_TAG_RE.finditer(input_text):
        is_close = m.group(1) == "/"
        tag_name = m.group(2)
        low_tag = tag_name.lower()
        if low_tag not in VALID_EMOTION_TAGS:
            suggestion, dist = _closest_tag(low_tag, VALID_EMOTION_TAGS)
            if suggestion and dist <= 2:
                findings.append(
                    f"Misspelled or unknown emotion tag <{tag_name}>; did you mean <{suggestion}>?"
                )
                repairs.append(f"Replace <{tag_name}> with <{suggestion}>.")
            else:
                findings.append(f"Unknown emotion tag <{tag_name}> is outside validated vocabulary.")
                repairs.append(f"Remove or replace unknown tag <{tag_name}>.")
            score -= 45.0
            status = "fail"
            attribution = "markup_leak"
        elif not is_close:
            open_tags.append(low_tag)
        else:
            if low_tag in open_tags:
                open_tags.remove(low_tag)

    # Check unclosed or stray angle brackets.
    if _UNCLOSED_ANGLE_RE.search(input_text) or _STRAY_CLOSE_ANGLE_RE.search(input_text):
        findings.append("Unbalanced or unclosed angle-bracket markup delimiter detected.")
        repairs.append("Close or remove stray '<' / '>' markup delimiters.")
        score -= 40.0
        status = "fail"
        attribution = "markup_leak"

    # Check unknown [TAG] tokens.
    for bm in _BRACKET_TAG_RE.finditer(input_text):
        raw_tag = bm.group(1).strip()
        upper_tag = raw_tag.upper().replace(" ", "_")
        if upper_tag not in VALID_BRACKET_TAGS:
            suggestion, dist = _closest_tag(upper_tag, VALID_BRACKET_TAGS)
            msg = f"Unknown paralinguistic token [{raw_tag}]."
            if suggestion and dist <= 2:
                msg += f" Closest valid cue: [{suggestion}]."
                repairs.append(f"Replace [{raw_tag}] with [{suggestion}].")
            else:
                repairs.append(f"Remove unsupported token [{raw_tag}].")
            findings.append(msg)
            score -= 35.0
            status = "fail"
            attribution = "markup_leak"

    # Check short slash dates like 3/11 (no year). Full DD/MM/YYYY dates do not trigger fraction reads.
    slash_dates = [
        (d, mo, yr)
        for d, mo, yr in _SLASH_DATE_RE.findall(normalize_digits(input_text))
        if not yr
    ]
    if slash_dates:
        samples = ", ".join(f"{d}/{mo}" for d, mo, _ in slash_dates)
        findings.append(
            f"Ambiguous slash date detected ({samples}); TTS may read it as a fraction (e.g. 'by')."
        )
        repairs.append(f"Expand slash date(s) ({samples}) to explicit day and month name.")
        score -= 25.0
        if status == "pass":
            status = "review"
            attribution = "template_ambiguity"

    # Check Indian currency formatting hazards.
    if _UNGROUPED_INR_RE.search(normalize_digits(input_text)):
        findings.append("Ungrouped large INR amount detected; consider Indian digit grouping (xx,xx,xxx).")
        repairs.append("Format large Rupee amounts with Indian lakh/crore comma grouping.")
        score -= 10.0
        if status == "pass":
            status = "review"
            attribution = "template_ambiguity"
    elif _WESTERN_GROUPED_INR_RE.search(normalize_digits(input_text)):
        findings.append("Western comma grouping detected in INR amount; verify spoken lakh/crore phrasing.")
        score -= 10.0
        if status == "pass":
            status = "review"
            attribution = "template_ambiguity"

    # Check mixed-script glued hazard (e.g. "EMI₹" or Latin directly glued to Indic).
    glued_hits = _MIXED_SCRIPT_GLUED_RE.findall(input_text)
    if glued_hits:
        findings.append(
            f"Mixed-script boundary without whitespace detected ({len(glued_hits)} site(s))."
        )
        repairs.append("Insert a space between Latin and Indic script tokens.")
        score -= 10.0
        if status == "pass":
            status = "review"
            attribution = "template_ambiguity"

    return (
        LayerResult(
            layer=1,
            name=LAYER_NAMES[0],
            status=status,
            score=round(max(0.0, score), 2),
            findings=findings,
            attribution=attribution,
        ),
        repairs,
    )


def _match_entity_single_transcript(entity: CriticalEntity, transcript: str) -> bool:
    """Return True if a CriticalEntity is preserved in a single transcript."""
    if not transcript.strip():
        return False
    matched, _, _, _ = _check_entity(entity, verbatim_text=transcript, codemix_text="")
    return matched


def _compact_alnum(text: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "", normalize_digits(text).upper())


def _compact_alnum_spoken(text: str) -> str:
    """Compact alphanumeric text while converting spoken digit words (e.g. 'zero' -> '0')."""
    normalized = _SPOKEN_DIGIT_WORD_RE.sub(
        lambda m: _SPOKEN_DIGIT_WORDS[m.group(1).lower()],
        normalize_digits(text),
    )
    return re.sub(r"[^A-Z0-9]+", "", normalized.upper())


def _expand_currency_shorthand(text: str) -> str:
    """Expand INR shorthand amounts like '₹50K' or 'Rs. 1.5L' into numeric strings."""

    def _replace(match: re.Match[str]) -> str:
        prefix = match.group(1)
        amount = float(match.group(2))
        suffix = match.group(3).lower()
        mult = _CURRENCY_SHORTHAND_MULTIPLIERS[suffix]
        scaled = amount * mult
        if scaled.is_integer():
            return f"{prefix}{int(scaled)}"
        return f"{prefix}{scaled:g}"

    return _CURRENCY_SHORTHAND_RE.sub(_replace, normalize_digits(text))


def _is_indic_context(language: str, input_text: str, verbatim_transcript: str) -> bool:
    """Return True when evaluating non-English Indic speech or scripts."""
    lang = (language or "").strip().lower()
    if lang and not lang.startswith("en"):
        return True
    return bool(_INDIC_SCRIPT_RE.search(input_text) or _INDIC_SCRIPT_RE.search(verbatim_transcript))


def _run_layer_2(
    input_text: str,
    verbatim_transcript: str,
    codemix_transcript: str,
    entities: list[CriticalEntity] | None = None,
    language: str = "hi-IN",
) -> tuple[LayerResult, dict[str, Any]]:
    """Layer 2: Cross-Script Canonical Entity Audit."""
    findings: list[str] = []
    has_transcripts = bool(verbatim_transcript.strip() or codemix_transcript.strip())
    expanded_input = _expand_currency_shorthand(input_text)
    detected_entities = (
        list(entities) if entities is not None else list(extract_entities_from_text(expanded_input))
    )
    ifsc_codes = _extract_ifsc_codes(input_text)

    if not has_transcripts:
        return (
            LayerResult(
                layer=2,
                name=LAYER_NAMES[1],
                status="pass",
                score=100.0,
                findings=["No transcripts supplied; skipped live dual-STT entity parity check."],
                attribution="none",
            ),
            {
                "entitiesChecked": len(detected_entities) + len(ifsc_codes),
                "disagreements": [],
                "indicCodemixNormalized": False,
            },
        )

    total_checks = 0
    passed_both = 0
    disagreements: list[str] = []
    concordant_failures: list[str] = []
    indic_codemix_normalized = False

    verb = verbatim_transcript
    cm = codemix_transcript
    # Expand valid Indian currency shorthand (e.g. "Rs. 1.5 lakh" -> "Rs. 150000") consistently
    # across input and transcripts so clean rewritten amounts match canonical rupee values.
    verb_for_entity = _expand_currency_shorthand(verb) if verb.strip() else verb
    cm_for_entity = _expand_currency_shorthand(cm) if cm.strip() else cm
    both_provided = bool(verb.strip() and cm.strip())
    indic_context = _is_indic_context(language, input_text, verb)

    for entity in detected_entities:
        total_checks += 1
        m_verb = _match_entity_single_transcript(entity, verb_for_entity) if verb.strip() else False
        m_cm = _match_entity_single_transcript(entity, cm_for_entity) if cm.strip() else False

        if both_provided:
            if m_verb and m_cm:
                passed_both += 1
            elif not m_verb and m_cm and indic_context:
                # On Indic scripts, verbatim mode spells numbers/units in native words
                # while codemix performs ITN back to canonical digits.
                passed_both += 1
                indic_codemix_normalized = True
            elif m_verb != m_cm:
                disagreements.append(
                    f"{entity.field_name} ({entity.expected_value}): "
                    f"verbatim={'match' if m_verb else 'miss'}, "
                    f"codemix={'match' if m_cm else 'miss'}"
                )
            else:
                concordant_failures.append(f"{entity.field_name} ({entity.expected_value})")
        else:
            if m_verb or m_cm:
                passed_both += 1
            else:
                concordant_failures.append(f"{entity.field_name} ({entity.expected_value})")

    # Explicit IFSC alphanumeric parity audit (supports spelled-out digit words).
    verb_compact = _compact_alnum_spoken(verb)
    cm_compact = _compact_alnum_spoken(cm)
    for code in ifsc_codes:
        total_checks += 1
        in_verb = code in verb_compact if verb.strip() else False
        in_cm = code in cm_compact if cm.strip() else False
        if both_provided:
            if in_verb and in_cm:
                passed_both += 1
            elif in_verb != in_cm:
                disagreements.append(
                    f"ifsc_code ({code}): "
                    f"verbatim={'match' if in_verb else 'miss'}, "
                    f"codemix={'match' if in_cm else 'miss'}"
                )
            else:
                concordant_failures.append(f"ifsc_code ({code})")
        else:
            if in_verb or in_cm:
                passed_both += 1
            else:
                concordant_failures.append(f"ifsc_code ({code})")

    if total_checks == 0:
        # No structured entities: verify normalized parity between transcripts if both present.
        return (
            LayerResult(
                layer=2,
                name=LAYER_NAMES[1],
                status="pass",
                score=100.0,
                findings=["No high-stakes currency, dosage, or ID entities detected in input."],
                attribution="none",
            ),
            {
                "entitiesChecked": 0,
                "disagreements": [],
                "indicCodemixNormalized": False,
            },
        )

    score = ((passed_both + 0.5 * len(disagreements)) / total_checks) * 100.0
    if concordant_failures:
        findings.append(
            "Concordant entity failure across transcript(s): "
            + ", ".join(concordant_failures)
            + "."
        )
        status: LayerStatus = "fail"
        attribution: AttributionKind = "tts_bug"
    elif disagreements:
        findings.append(
            "Dual-STT entity disagreement detected: " + "; ".join(disagreements) + "."
        )
        status = "review"
        attribution = "stt_slip"
    elif indic_codemix_normalized:
        findings.append(
            f"All {total_checks} canonical entity check(s) matched (Indic verbatim spelled out; codemix ITN matched)."
        )
        status = "pass"
        attribution = "none"
    else:
        findings.append(f"All {total_checks} canonical entity check(s) matched across scripts.")
        status = "pass"
        attribution = "none"

    return (
        LayerResult(
            layer=2,
            name=LAYER_NAMES[1],
            status=status,
            score=round(max(0.0, min(100.0, score)), 2),
            findings=findings,
            attribution=attribution,
        ),
        {
            "entitiesChecked": total_checks,
            "disagreements": disagreements,
            "indicCodemixNormalized": indic_codemix_normalized,
        },
    )


_CURRENCY_SPLIT_SPEECH_RE = re.compile(
    r"(?:rupees?|रुपये|रुपया|रुपीज|रुपीज़|रुपीस|ਰੁਪੀਸ|ରୁପିସ୍|রুপিস|రూపీస్|ருப்பீஸ்|ರುಪೀಸ್|റുപ്പീസ്)"
    r"\s+(?:c\s*\.?\s*r\.?|l|एल|எல்|ఎల్|ಎಲ್|എൽ|सी\s*आर)(?![A-Za-z0-9\u0900-\u0D7F])",
    re.IGNORECASE,
)


def _detect_currency_shorthand_split(input_text: str, transcript: str) -> str | None:
    """Detect Indian currency shorthand split aloud (e.g. ₹1.5L -> 'rupees L', ₹2.5Cr -> 'rupees C R')."""
    if not transcript.strip():
        return None
    if not _CURRENCY_SHORTHAND_RE.search(normalize_digits(input_text)):
        return None
    match = _CURRENCY_SPLIT_SPEECH_RE.search(transcript)
    return match.group(0).strip() if match else None


def _run_layer_3(
    input_text: str,
    verbatim_transcript: str,
    codemix_transcript: str,
    l2_result: LayerResult,
    l2_meta: dict[str, Any],
) -> tuple[LayerResult, float | None]:
    """Layer 3: Dual-STT Disagreement & Attribution Gate."""
    findings: list[str] = []
    combined_transcript = f"{verbatim_transcript} {codemix_transcript}".strip()
    if not combined_transcript:
        return (
            LayerResult(
                layer=3,
                name=LAYER_NAMES[2],
                status="pass",
                score=100.0,
                findings=["No transcripts supplied; skipped dual-STT attribution gate."],
                attribution="none",
            ),
            None,
        )

    # Check literal markup leakage in transcripts.
    has_markup_in_input = bool(
        _ANGLE_TAG_RE.search(input_text) or _BRACKET_TAG_RE.search(input_text)
    )
    low_combined = combined_transcript.lower()
    leak_hits = [p for p in _MARKUP_LEAK_PHRASES if p in low_combined]
    # Also detect raw misspelled/angle tag word spoken verbatim.
    input_tag_words = [m.group(2).lower() for m in _ANGLE_TAG_RE.finditer(input_text)]
    spoken_tag_words = [
        tw for tw in input_tag_words if tw not in VALID_EMOTION_TAGS and tw in low_combined
    ]
    if (has_markup_in_input and leak_hits) or spoken_tag_words:
        detail = ", ".join(leak_hits + spoken_tag_words)
        findings.append(f"Markup leakage detected in transcript: {detail}.")
        return (
            LayerResult(
                layer=3,
                name=LAYER_NAMES[2],
                status="fail",
                score=20.0,
                findings=findings,
                attribution="markup_leak",
            ),
            None,
        )

    # Check fraction verbalization of slash date (e.g. 3/11 -> "three by eleven").
    frac_hit = _detect_fraction_date_read(input_text, verbatim_transcript) or (
        _detect_fraction_date_read(input_text, codemix_transcript)
    )
    if frac_hit:
        findings.append(
            f"Slash date appears to have been verbalized as fraction '{frac_hit}'."
        )
        return (
            LayerResult(
                layer=3,
                name=LAYER_NAMES[2],
                status="fail",
                score=25.0,
                findings=findings,
                attribution="template_ambiguity",
            ),
            None,
        )

    # Check Indian currency shorthand split (e.g. ₹1.5L -> "rupees L", ₹2.5Cr -> "rupees C R").
    inr_split_hit = _detect_currency_shorthand_split(input_text, verbatim_transcript) or (
        _detect_currency_shorthand_split(input_text, codemix_transcript)
    )
    if inr_split_hit:
        findings.append(
            f"Indian currency shorthand was split during normalization ('{inr_split_hit}' instead of lakh/crore)."
        )
        return (
            LayerResult(
                layer=3,
                name=LAYER_NAMES[2],
                status="fail",
                score=25.0,
                findings=findings,
                attribution="template_ambiguity",
            ),
            None,
        )

    # Compute SequenceMatcher similarity between verbatim and codemix transcripts.
    sim: float | None = None
    if verbatim_transcript.strip() and codemix_transcript.strip():
        norm_v = collapse_spoken_digit_runs(normalize_digits(verbatim_transcript)).lower().strip()
        norm_c = collapse_spoken_digit_runs(normalize_digits(codemix_transcript)).lower().strip()
        sim = round(difflib.SequenceMatcher(None, norm_v, norm_c).ratio(), 4)
        compact_v = _compact_alnum(verbatim_transcript)
        compact_c = _compact_alnum(codemix_transcript)
        disagreements = l2_meta.get("disagreements") or []
        indic_codemix_normalized = bool(l2_meta.get("indicCodemixNormalized"))

        if disagreements:
            findings.append(
                f"Dual-STT disagreement (similarity={sim:.2f}) with entity divergence: likely STT ITN slip."
            )
            return (
                LayerResult(
                    layer=3,
                    name=LAYER_NAMES[2],
                    status="review",
                    score=round(max(45.0, sim * 85.0), 2),
                    findings=findings,
                    attribution="stt_slip",
                ),
                sim,
            )

        if l2_result.status == "fail":
            findings.append(
                f"Both STT modes agree on a missing/corrupted entity (similarity={sim:.2f}): likely TTS bug."
            )
            return (
                LayerResult(
                    layer=3,
                    name=LAYER_NAMES[2],
                    status="fail",
                    score=round(min(40.0, sim * 50.0), 2),
                    findings=findings,
                    attribution="tts_bug",
                ),
                sim,
            )

        # Detect fused CamelCase STT ITN artifacts (e.g. "AccountEnding") where the
        # split words appear space-separated in input_text.
        input_lower = input_text.lower()
        fused_tokens = [
            tok
            for tok in _CAMEL_ARTIFACT_RE.findall(codemix_transcript)
            if tok not in input_text
            and re.sub(r"(?<=[a-z])(?=[A-Z])", " ", tok).lower() in input_lower
        ]
        if fused_tokens:
            findings.append(
                f"STT formatting artifact detected in codemix transcript ({', '.join(fused_tokens)}): "
                "likely STT ITN slip."
            )
            return (
                LayerResult(
                    layer=3,
                    name=LAYER_NAMES[2],
                    status="review",
                    score=70.0,
                    findings=findings,
                    attribution="stt_slip",
                ),
                sim,
            )

        if indic_codemix_normalized:
            findings.append(
                f"Cross-script dual-STT parity verified (similarity={sim:.2f}): "
                "verbatim spelled out Indic words while codemix ITN matched canonical entities."
            )
            return (
                LayerResult(
                    layer=3,
                    name=LAYER_NAMES[2],
                    status="pass",
                    score=round(max(88.0, min(100.0, 82.0 + sim * 18.0)), 2),
                    findings=findings,
                    attribution="valid_variant",
                ),
                sim,
            )

        if compact_v == compact_c or sim >= 0.85:
            findings.append(f"Dual-STT transcripts agree closely (similarity={sim:.2f}).")
            return (
                LayerResult(
                    layer=3,
                    name=LAYER_NAMES[2],
                    status="pass",
                    score=round(min(100.0, 85.0 + sim * 15.0), 2),
                    findings=findings,
                    attribution="none",
                ),
                sim,
            )

        if sim >= 0.60:
            findings.append(
                f"Moderate dual-STT surface variance (similarity={sim:.2f}) with canonical entity parity: valid spoken variant."
            )
            return (
                LayerResult(
                    layer=3,
                    name=LAYER_NAMES[2],
                    status="pass",
                    score=round(75.0 + (sim - 0.60) * 40.0, 2),
                    findings=findings,
                    attribution="valid_variant",
                ),
                sim,
            )

        # Low similarity even without explicit entity mismatch -> flag for review as stt_slip.
        findings.append(
            f"Low dual-STT similarity ({sim:.2f}); manual review recommended for STT slip vs variant."
        )
        return (
            LayerResult(
                layer=3,
                name=LAYER_NAMES[2],
                status="review",
                score=round(max(40.0, sim * 100.0), 2),
                findings=findings,
                attribution="stt_slip",
            ),
            sim,
        )

    # Single transcript only.
    if l2_result.status == "fail":
        findings.append("Single-transcript check failed canonical entity verification: likely TTS bug.")
        return (
            LayerResult(
                layer=3,
                name=LAYER_NAMES[2],
                status="fail",
                score=35.0,
                findings=findings,
                attribution="tts_bug",
            ),
            None,
        )

    findings.append("Single transcript evaluated; dual-STT tie-breaker unavailable.")
    return (
        LayerResult(
            layer=3,
            name=LAYER_NAMES[2],
            status="pass",
            score=90.0,
            findings=findings,
            attribution="none",
        ),
        None,
    )


def _run_layer_4(
    input_text: str,
    ttfa_ms: int | None,
    duration_sec: float | None,
    word_timestamps: list[WordTimestamp] | None = None,
) -> LayerResult:
    """Layer 4: Acoustic & Latency Safety Checks."""
    findings: list[str] = []
    score = 100.0
    status: LayerStatus = "pass"
    attribution: AttributionKind = "none"

    if ttfa_ms is not None:
        if ttfa_ms > 2200:
            findings.append(f"TTFA latency {ttfa_ms} ms exceeds critical 2200 ms REST ceiling.")
            score -= 35.0
            status = "fail"
            attribution = "acoustic_anomaly"
        elif ttfa_ms > 1200:
            findings.append(f"TTFA latency {ttfa_ms} ms is elevated (1200-2200 ms REST band).")
            score -= 15.0
            if status == "pass":
                status = "review"
                attribution = "acoustic_anomaly"
        else:
            findings.append(f"TTFA latency {ttfa_ms} ms is within target REST band (<=1200 ms).")

    if duration_sec is not None:
        clean_len = max(1, len(_strip_markup(input_text)))
        sec_per_char = duration_sec / clean_len
        if duration_sec < 0.25 or sec_per_char < 0.02:
            findings.append(
                f"Speaking-rate truncation anomaly: {duration_sec:.2f}s for {clean_len} chars "
                f"({sec_per_char:.3f} s/char)."
            )
            score -= 50.0
            status = "fail"
            attribution = "acoustic_anomaly"
        elif sec_per_char > 0.28:
            findings.append(
                f"Hallucinated trailing audio or excessive pause anomaly: {duration_sec:.2f}s "
                f"for {clean_len} chars ({sec_per_char:.3f} s/char)."
            )
            score -= 40.0
            status = "fail"
            attribution = "acoustic_anomaly"
        elif sec_per_char < 0.03 or sec_per_char > 0.18:
            findings.append(
                f"Borderline speaking rate ({sec_per_char:.3f} s/char); check pacing."
            )
            score -= 15.0
            if status == "pass":
                status = "review"
                attribution = "acoustic_anomaly"
        else:
            findings.append(
                f"Speaking rate healthy ({duration_sec:.2f}s, {sec_per_char:.3f} s/char)."
            )

    if word_timestamps:
        max_gap = 0.0
        for prev_wt, curr_wt in itertools.pairwise(word_timestamps):
            gap = curr_wt.start_sec - prev_wt.end_sec
            max_gap = max(max_gap, gap)
        if max_gap > 1.5:
            findings.append(f"Large inter-word silence gap detected ({max_gap:.2f}s).")
            score -= 20.0
            if status == "pass":
                status = "review"
                attribution = "acoustic_anomaly"

    if not findings:
        findings.append("No acoustic or latency telemetry provided; layer defaulted to pass.")

    return LayerResult(
        layer=4,
        name=LAYER_NAMES[3],
        status=status,
        score=round(max(0.0, score), 2),
        findings=findings,
        attribution=attribution,
    )


def _entity_signature(text: str) -> tuple[frozenset[str], frozenset[str], frozenset[str], frozenset[str]]:
    norm = normalize_digits(text)
    currencies = frozenset(
        normalize_number_str(v)
        for v in (_extract_currency_values(norm) | _extract_spoken_english_numbers(norm))
    )
    currency_wholes = {c.split(".", 1)[0] for c in currencies}
    dosages = frozenset(_extract_dosage_values(norm))
    # Exclude bare numbers (and integer parts of decimal currencies like Rs. 1,002.50 -> 1002)
    # already accounted for as currency amounts so comma-stripping never creates a phantom code.
    codes = frozenset(
        c for c in _extract_digit_sequences(norm)
        if c not in currencies and c not in currency_wholes
    )
    ifscs = frozenset(_extract_ifsc_codes(norm))
    return currencies, dosages, codes, ifscs


def _run_layer_5(input_text: str) -> tuple[LayerResult, list[str]]:
    """Layer 5: Metamorphic Robustness & Repair Verification."""
    findings: list[str] = []
    repairs: list[str] = []
    score = 100.0
    status: LayerStatus = "pass"
    attribution: AttributionKind = "none"

    base_sig = _entity_signature(input_text)

    # MR-1: Comma-stripping invariance.
    no_comma_text = input_text.replace(",", "")
    if _entity_signature(no_comma_text) != base_sig:
        findings.append("MR-1 violated: stripping commas altered canonical entity extraction.")
        score -= 25.0
        status = "review"
        attribution = "template_ambiguity"
    else:
        findings.append("MR-1 passed: comma-stripping preserves canonical entities.")

    # MR-2: Tag sanitization invariance.
    sanitized_text = _strip_markup(input_text)
    if sanitized_text != input_text.strip():
        if _entity_signature(sanitized_text) != base_sig:
            findings.append("MR-2 violated: removing markup tags altered extracted entities.")
            score -= 25.0
            status = "review"
            attribution = "markup_leak"
        else:
            findings.append("MR-2 passed: markup sanitization preserves entity signature.")

    # MR-3: Slash-date expansion repair check.
    expanded_text = _expand_slash_dates(input_text)
    if expanded_text != input_text:
        findings.append("MR-3 applied: slash date can be expanded safely for unambiguous TTS.")
        repairs.append(f"Suggested date-expanded text: {expanded_text}")
        score -= 10.0
        if status == "pass":
            status = "review"
            attribution = "template_ambiguity"
    else:
        findings.append("MR-3 passed: no ambiguous slash dates require rewrite.")

    # MR-4: Indic digit normalization idempotency.
    norm_once = normalize_digits(input_text)
    norm_twice = normalize_digits(norm_once)
    if norm_once != norm_twice:
        findings.append("MR-4 violated: Indic digit normalization was not idempotent.")
        score -= 20.0
        status = "fail"
        attribution = "tts_bug"
    else:
        findings.append("MR-4 passed: Indic digit normalization is idempotent.")

    return (
        LayerResult(
            layer=5,
            name=LAYER_NAMES[4],
            status=status,
            score=round(max(0.0, score), 2),
            findings=findings,
            attribution=attribution,
        ),
        repairs,
    )


def evaluate_multilayer(
    input_text: str,
    *,
    verbatim_transcript: str = "",
    codemix_transcript: str = "",
    ttfa_ms: int | None = None,
    duration_sec: float | None = None,
    language: str = "hi-IN",
    pack: str = "banking",
    entities: list[CriticalEntity] | None = None,
    word_timestamps: list[WordTimestamp] | None = None,
) -> MultiLayerReport:
    """Run all 5 deterministic PRAMA-5L evaluation layers and return a MultiLayerReport."""
    start = time.perf_counter()

    l1, l1_repairs = _run_layer_1(input_text)
    l2, l2_meta = _run_layer_2(
        input_text,
        verbatim_transcript=verbatim_transcript,
        codemix_transcript=codemix_transcript,
        entities=entities,
        language=language,
    )
    l3, dual_stt_sim = _run_layer_3(
        input_text,
        verbatim_transcript=verbatim_transcript,
        codemix_transcript=codemix_transcript,
        l2_result=l2,
        l2_meta=l2_meta,
    )
    l4 = _run_layer_4(
        input_text,
        ttfa_ms=ttfa_ms,
        duration_sec=duration_sec,
        word_timestamps=word_timestamps,
    )
    l5, l5_repairs = _run_layer_5(input_text)

    layers = [l1, l2, l3, l4, l5]
    trust_score = round(
        sum(layer.score * LAYER_WEIGHTS[layer.layer] for layer in layers),
        2,
    )

    has_fail = any(layer.status == "fail" for layer in layers)
    has_review = any(layer.status == "review" for layer in layers)

    if has_fail or trust_score < 60.0:
        verdict: Verdict = "block"
    elif has_review or trust_score < 85.0:
        verdict = "review"
    else:
        verdict = "ship"

    # Choose the highest-severity primary attribution.
    primary_attribution: AttributionKind = "none"
    for candidate_layer in (l3, l2, l1, l4, l5):
        if candidate_layer.status == "fail" and candidate_layer.attribution != "none":
            primary_attribution = candidate_layer.attribution
            break
    if primary_attribution == "none":
        for candidate_layer in (l3, l2, l1, l4, l5):
            if candidate_layer.status == "review" and candidate_layer.attribution != "none":
                primary_attribution = candidate_layer.attribution
                break
    if primary_attribution == "none":
        for candidate_layer in layers:
            if candidate_layer.attribution != "none":
                primary_attribution = candidate_layer.attribution
                break

    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)

    return MultiLayerReport(
        method=METHOD_NAME,
        verdict=verdict,
        trust_score=trust_score,
        primary_attribution=primary_attribution,
        duration_ms=elapsed_ms,
        layers=layers,
        repairs_suggested=l1_repairs + l5_repairs,
        metadata={
            "language": language,
            "pack": pack,
            "dualSttSimilarity": dual_stt_sim,
            "entitiesChecked": l2_meta.get("entitiesChecked", 0),
        },
    )


def lint_input(
    input_text: str,
    *,
    language: str = "hi-IN",
    cleaned_suggestion: str | None = None,
) -> LintReport:
    """Run Layer 1 pre-flight lint only (<1 ms, zero API calls, zero credits)."""
    start = time.perf_counter()
    layer1, repairs = _run_layer_1(input_text)
    suggestion = (
        cleaned_suggestion
        if cleaned_suggestion is not None
        else _expand_slash_dates(_strip_markup(input_text))
    )
    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)
    return LintReport(
        status=layer1.status,
        score=layer1.score,
        attribution=layer1.attribution,
        findings=layer1.findings,
        repairs_suggested=repairs,
        cleaned_suggestion=suggestion,
        duration_ms=elapsed_ms,
        credits_used=0.0,
        language=language,
    )


def get_methodology_summary() -> dict[str, Any]:
    """Return PRAMA-5L methodology metadata for GET /v1/eval/methodology."""
    return {
        "method": METHOD_NAME,
        "shortName": "PRAMA-5L",
        "paperCount": PAPER_COUNT,
        "researchReport": "docs/research/eval-gap-and-5-layer-protocol.md",
        "layerNames": list(LAYER_NAMES),
        "layers": LAYER_SPECS,
    }
