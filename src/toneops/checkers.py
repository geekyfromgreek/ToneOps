"""Deterministic entity checkers and word alignment for multilingual speech audits.

Runs fast local checks on saaras:v4 verbatim and codemix transcripts before
spending reasoning tokens on sarvam-105b. Normalizes Indic digits across
all supported Indian scripts, extracts currency amounts, digit sequences
(PNR/OTP/account codes), and clinical dosages, and aligns expected vs heard
words with real STT timestamps when available.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from typing import Literal

from jiwer import wer as compute_wer

from toneops.schemas import AlignedWord, EvalStatus, FailedField, FieldType, WordTimestamp

# Unicode zero code points for Indic decimal digit blocks (0-9).
_INDIC_DIGIT_OFFSETS: tuple[int, ...] = (
    0x0966,  # Devanagari (hi, mr)
    0x09E6,  # Bengali / Assamese (bn)
    0x0A66,  # Gurmukhi (pa)
    0x0AE6,  # Gujarati (gu)
    0x0B66,  # Odia (od)
    0x0BE6,  # Tamil (ta)
    0x0C66,  # Telugu (te)
    0x0CE6,  # Kannada (kn)
    0x0D66,  # Malayalam (ml)
)

_DIGIT_TRANSLATION: dict[int, int] = {
    offset + digit: ord("0") + digit
    for offset in _INDIC_DIGIT_OFFSETS
    for digit in range(10)
}

SUPPORTED_INDIAN_LANGUAGES: tuple[str, ...] = (
    "hi-IN",
    "mr-IN",
    "bn-IN",
    "gu-IN",
    "kn-IN",
    "ml-IN",
    "od-IN",
    "pa-IN",
    "ta-IN",
    "te-IN",
    "en-IN",
)

_CURRENCY_RE = re.compile(
    r"(?:₹|rs\.?|inr|rupees?|रुपये|रुपया)\s*([0-9]+(?:,[0-9]{2,3})*(?:\.[0-9]+)?)"
    r"|([0-9]+(?:,[0-9]{2,3})*(?:\.[0-9]+)?)\s*(?:₹|rs\.?|inr|rupees?|रुपये|रुपया)",
    re.IGNORECASE,
)

_DOSAGE_RE = re.compile(
    r"\b([0-9]+(?:\.[0-9]+)?)\s*"
    r"(milligrams?|milliliters?|millilitres?|micrograms?|kilograms?|grams?|"
    r"mg|ml|mcg|kg|g|iu|tablet(?:s)?|cap(?:sule)?s?)\b",
    re.IGNORECASE,
)

_DOSAGE_UNIT_ALIASES: dict[str, str] = {
    "milligram": "mg",
    "milligrams": "mg",
    "milliliter": "ml",
    "milliliters": "ml",
    "millilitre": "ml",
    "millilitres": "ml",
    "microgram": "mcg",
    "micrograms": "mcg",
    "kilogram": "kg",
    "kilograms": "kg",
    "gram": "g",
    "grams": "g",
    "capsule": "cap",
    "capsules": "cap",
    "tablet": "tablet",
    "tablets": "tablet",
}

_SEQUENCE_RE = re.compile(r"\b([0-9]{4,16})\b")

_CLEAN_TOKEN_RE = re.compile(r"[^\w₹]+", re.UNICODE)


@dataclass(frozen=True)
class CriticalEntity:
    """One critical field expected to survive synthesis and transcription."""

    id: str
    field_name: str
    field_type: FieldType
    expected_value: str
    accepted_forms: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class CheckResult:
    """Structured outcome from deterministic checking of a single voice clip."""

    status: EvalStatus
    wer: float
    entity_f1: float
    failed_fields: list[FailedField]
    aligned_words: list[AlignedWord]
    needs_llm_review: bool


def normalize_digits(text: str) -> str:
    """Convert Indic script digits (Devanagari, Bengali, Tamil, etc.) to ASCII 0-9."""
    return text.translate(_DIGIT_TRANSLATION)


def normalize_number_str(raw: str) -> str:
    """Strip commas, trailing decimal zeros, and whitespace from a numeric string."""
    cleaned = normalize_digits(raw).replace(",", "").strip()
    if "." in cleaned:
        whole, frac = cleaned.split(".", 1)
        frac = frac.rstrip("0")
        return f"{int(whole)}.{frac}" if frac else str(int(whole))
    return str(int(cleaned)) if cleaned.isdigit() else cleaned


_EN_UNITS: dict[str, int] = {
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
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}
_EN_SCALES: dict[str, int] = {
    "hundred": 100,
    "thousand": 1000,
    "lakh": 100000,
    "lakhs": 100000,
    "million": 1000000,
    "crore": 10000000,
    "crores": 10000000,
}


def _extract_spoken_english_numbers(text: str) -> set[str]:
    """Convert spoken English number phrases like 'one thousand eight hundred and forty' to digits."""
    tokens = re.findall(r"[a-z]+", text.lower())
    found: set[str] = set()
    i = 0
    while i < len(tokens):
        if tokens[i] not in _EN_UNITS and tokens[i] not in _EN_SCALES:
            i += 1
            continue
        total = 0
        current = 0
        saw_number = False
        while i < len(tokens):
            tok = tokens[i]
            if tok == "and" and saw_number:
                # Only keep consuming 'and' if another number word follows
                if i + 1 < len(tokens) and (
                    tokens[i + 1] in _EN_UNITS or tokens[i + 1] in _EN_SCALES
                ):
                    i += 1
                    continue
                break
            if tok in _EN_UNITS:
                current += _EN_UNITS[tok]
                saw_number = True
                i += 1
            elif tok == "hundred":
                current = (current or 1) * 100
                saw_number = True
                i += 1
            elif tok in _EN_SCALES:
                scale = _EN_SCALES[tok]
                total += (current or 1) * scale
                current = 0
                saw_number = True
                i += 1
            else:
                break
        if saw_number:
            # Handle spoken decimal phrases like "one thousand and two point five" or "zero point zero five"
            if i < len(tokens) and tokens[i] == "point":
                j = i + 1
                frac_digits: list[str] = []
                while j < len(tokens) and tokens[j] in _EN_UNITS and _EN_UNITS[tokens[j]] < 10:
                    frac_digits.append(str(_EN_UNITS[tokens[j]]))
                    j += 1
                if frac_digits:
                    frac_str = "".join(frac_digits).rstrip("0")
                    whole_str = str(total + current)
                    found.add(f"{whole_str}.{frac_str}" if frac_str else whole_str)
                    i = j
                    continue
            found.add(str(total + current))
    return found


def _extract_currency_values(text: str) -> set[str]:
    norm = normalize_digits(text)
    values: set[str] = set()
    for match in _CURRENCY_RE.finditer(norm):
        raw = match.group(1) or match.group(2)
        if raw:
            values.add(normalize_number_str(raw))
    return values


def _canonical_dosage_unit(raw_unit: str) -> str:
    low = raw_unit.lower()
    return _DOSAGE_UNIT_ALIASES.get(low, low.rstrip("s"))


def _extract_dosage_values(text: str) -> set[str]:
    norm = normalize_digits(text)
    values: set[str] = set()
    for match in _DOSAGE_RE.finditer(norm):
        amount = normalize_number_str(match.group(1))
        unit = _canonical_dosage_unit(match.group(2))
        values.add(f"{amount}{unit}")

    # Also match spoken English number/decimal phrases directly before a dosage unit
    # (e.g. "zero point zero zero five milligram" -> "0.005mg", "five milliliter" -> "5ml").
    unit_pattern = (
        r"\b(milligrams?|milliliters?|millilitres?|micrograms?|kilograms?|grams?|"
        r"mg|ml|mcg|kg|g|iu)\b"
    )
    tokens = re.findall(r"[a-z]+", norm.lower())
    for idx, tok in enumerate(tokens):
        if not re.fullmatch(unit_pattern, tok):
            continue
        # Walk backwards over contiguous spoken number tokens ("zero", "point", "five", ...).
        start = idx
        while start > 0 and (
            tokens[start - 1] in _EN_UNITS
            or tokens[start - 1] in _EN_SCALES
            or tokens[start - 1] == "point"
            or (
                tokens[start - 1] == "and"
                and start - 2 >= 0
                and (tokens[start - 2] in _EN_UNITS or tokens[start - 2] in _EN_SCALES)
            )
        ):
            start -= 1
        if start < idx:
            phrase = " ".join(tokens[start:idx])
            nums = _extract_spoken_english_numbers(phrase)
            unit = _canonical_dosage_unit(tok)
            for num in nums:
                values.add(f"{normalize_number_str(num)}{unit}")
    return values


_SPOKEN_SINGLE_DIGITS: dict[str, str] = {
    "zero": "0",
    "oh": "0",
    "o": "0",
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    # Devanagari (hi / mr)
    "शून्य": "0",
    "जीरो": "0",
    "एक": "1",
    "दो": "2",
    "दोन": "2",
    "तीन": "3",
    "चार": "4",
    "पाँच": "5",
    "पांच": "5",
    "पाच": "5",
    "छह": "6",
    "सहा": "6",
    "सात": "7",
    "आठ": "8",
    "नौ": "9",
    "नऊ": "9",
}

_CURRENCY_SHORTHAND_VAL_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s*([0-9]+(?:\.[0-9]+)?)\s*(k|l|lakh|lakhs|cr|crore|crores)\b",
    re.IGNORECASE,
)
_SHORTHAND_MULTS: dict[str, int] = {
    "k": 1_000,
    "l": 100_000,
    "lakh": 100_000,
    "lakhs": 100_000,
    "cr": 10_000_000,
    "crore": 10_000_000,
    "crores": 10_000_000,
}


def _extract_spoken_digit_sequences(text: str) -> set[str]:
    """Convert spoken digit-word runs (e.g. 'Zero Zero Four Two') into digit strings ('0042')."""
    tokens = re.findall(r"[^\s,.;:!?()]+", text.lower())
    found: set[str] = set()
    run: list[str] = []

    def _flush() -> None:
        if 4 <= len(run) <= 16:
            found.add("".join(run))
        elif len(run) > 16:
            # Also keep trailing/sliding contiguous 4-16 runs if needed
            found.add("".join(run[:16]))
        run.clear()

    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if tok in {"double", "triple"} and idx + 1 < len(tokens):
            nxt = tokens[idx + 1]
            if nxt in _SPOKEN_SINGLE_DIGITS:
                mult = 2 if tok == "double" else 3
                run.extend([_SPOKEN_SINGLE_DIGITS[nxt]] * mult)
                idx += 2
                continue
        if tok in _SPOKEN_SINGLE_DIGITS:
            run.append(_SPOKEN_SINGLE_DIGITS[tok])
        elif tok.isdigit() and len(tok) == 1:
            run.append(tok)
        else:
            if run:
                _flush()
        idx += 1
    if run:
        _flush()
    return found


def _expand_spoken_letters_and_digits(text: str) -> str:
    """Collapse spoken alphanumeric code runs like 'S B I N zero zero zero one two three four'."""
    tokens = re.findall(r"[^\s,.;:!?()]+", text)
    out: list[str] = []
    for tok in tokens:
        low = tok.lower()
        if low in _SPOKEN_SINGLE_DIGITS:
            out.append(_SPOKEN_SINGLE_DIGITS[low])
        elif len(tok) == 1 and tok.isalpha():
            out.append(low)
        else:
            out.append(low)
    return "".join(out)


def _spoken_clock_digits(text: str) -> str | None:
    """Convert spoken clock phrasing like 'ten o five' -> '1005'."""
    toks = re.findall(r"[a-z0-9]+", text.lower())
    nums: list[str] = []
    for tok in toks:
        if tok in {"am", "pm", "a", "p", "m"}:
            continue
        if tok in _EN_UNITS:
            nums.append(str(_EN_UNITS[tok]))
        elif tok in {"o", "oh", "zero"}:
            nums.append("0")
        elif tok.isdigit():
            nums.append(tok)
        else:
            return None
    if len(nums) >= 2:
        joined = "".join(nums)
        if 3 <= len(joined) <= 4:
            return joined
    return None


def _is_spoken_equivalent(expected_phrase: str, heard_phrase: str) -> bool:
    """Return True when heard words faithfully pronounce the expected text/digits/amount/time."""
    if not expected_phrase.strip() or not heard_phrase.strip():
        return False
    # NEVER treat fraction-date reads like "3/11" -> "three by eleven" as equivalent!
    if re.fullmatch(r"\d{1,2}/\d{1,2}", expected_phrase.strip()) and re.search(
        r"\b(by|upon|over)\b", heard_phrase.lower()
    ):
        return False

    # Space- and case-insensitive match (handles "AccountEnding" == "account ending", "ToneOps" == "Tone Ops")
    exp_compact = re.sub(r"[\s,.\-_:;!?]+", "", normalize_digits(expected_phrase).lower())
    heard_compact = re.sub(r"[\s,.\-_:;!?]+", "", normalize_digits(heard_phrase).lower())
    if exp_compact and exp_compact == heard_compact:
        return True

    # Spoken digits/letters inside a phrase (e.g. "account ending 0042." == "AccountEnding Zero Zero Four Two")
    heard_collapsed = _expand_spoken_letters_and_digits(heard_phrase)
    if exp_compact and exp_compact == heard_collapsed:
        return True
    # Also strip trailing punctuation tokens from expected
    if re.sub(r"[^a-z0-9]", "", exp_compact) and (
        re.sub(r"[^a-z0-9]", "", exp_compact) == re.sub(r"[^a-z0-9]", "", heard_collapsed)
    ):
        return True

    # Clock times: "10:05" == "ten o five"
    m_time = re.fullmatch(
        r"(\d{1,2}):(\d{2})(?:\s*(?:am|pm|a\.m\.|p\.m\.))?\.?",
        expected_phrase.strip(),
        re.IGNORECASE,
    )
    if m_time:
        hh = str(int(m_time.group(1)))
        mm = m_time.group(2)
        exp_clock = f"{hh}{mm}"
        heard_clock = _spoken_clock_digits(heard_phrase)
        if heard_clock and (heard_clock == exp_clock or heard_clock == f"{m_time.group(1)}{mm}"):
            return True

    # Currency shorthand / numeric amount spoken in words (e.g. "₹50K" == "fifty THOUSAND Rupees")
    sh = _CURRENCY_SHORTHAND_VAL_RE.search(normalize_digits(expected_phrase))
    if sh:
        target = normalize_number_str(str(float(sh.group(1)) * _SHORTHAND_MULTS[sh.group(2).lower()]))
        heard_nums = _extract_spoken_english_numbers(heard_phrase) | _extract_currency_values(heard_phrase)
        if target in heard_nums:
            return True
    exp_curr = _extract_currency_values(expected_phrase)
    if exp_curr:
        heard_curr = _extract_currency_values(heard_phrase) | _extract_spoken_english_numbers(heard_phrase)
        if exp_curr & heard_curr:
            return True

    # Dosages: "2.5 mg" == "two point five milligram"
    exp_dose = _extract_dosage_values(expected_phrase)
    if exp_dose:
        heard_dose = _extract_dosage_values(heard_phrase)
        if exp_dose & heard_dose:
            return True

    # Plain digit sequence: "0042" == "Zero Zero Four Two"
    exp_digits = re.sub(r"[^0-9]", "", normalize_digits(expected_phrase))
    return len(exp_digits) >= 4 and exp_digits in _extract_digit_sequences(heard_phrase)


def collapse_spoken_digit_runs(text: str) -> str:
    """Replace contiguous runs of 4+ spoken digit words with ASCII digits for fair similarity."""
    tokens = text.split()
    out: list[str] = []
    run: list[str] = []
    raw_run: list[str] = []

    def _flush() -> None:
        if len(run) >= 4:
            out.append("".join(run))
        else:
            out.extend(raw_run)
        run.clear()
        raw_run.clear()

    idx = 0
    while idx < len(tokens):
        clean = re.sub(r"[,.;:!?()\"'।]+", "", tokens[idx]).lower()
        if clean in {"double", "triple"} and idx + 1 < len(tokens):
            nxt = re.sub(r"[,.;:!?()\"'।]+", "", tokens[idx + 1]).lower()
            if nxt in _SPOKEN_SINGLE_DIGITS:
                mult = 2 if clean == "double" else 3
                run.extend([_SPOKEN_SINGLE_DIGITS[nxt]] * mult)
                raw_run.extend([tokens[idx], tokens[idx + 1]])
                idx += 2
                continue
        if clean in _SPOKEN_SINGLE_DIGITS:
            run.append(_SPOKEN_SINGLE_DIGITS[clean])
            raw_run.append(tokens[idx])
        elif clean.isdigit() and len(clean) == 1:
            run.append(clean)
            raw_run.append(tokens[idx])
        else:
            if run:
                _flush()
            out.append(tokens[idx])
        idx += 1
    if run:
        _flush()
    return " ".join(out)


def _extract_digit_sequences(text: str) -> set[str]:
    """Extract contiguous 4-16 digit codes, collapsing spaced digits and spoken digit words."""
    norm = normalize_digits(text).replace("-", " ")
    found = {m.group(1) for m in _SEQUENCE_RE.finditer(norm)}

    # Catch digit-by-digit numeric sequences like "4 8 2 1 9 5 0 3 1 7"
    compact_runs = re.findall(r"(?:\b[0-9]\s+){3,15}[0-9]\b", norm)
    for run in compact_runs:
        found.add(re.sub(r"\s+", "", run))

    # Catch spoken digit words like "Zero Zero Four Two" -> "0042"
    found |= _extract_spoken_digit_sequences(text)
    return found


def _normalize_token(token: str) -> str:
    return _CLEAN_TOKEN_RE.sub("", normalize_digits(token).lower()).replace(",", "")


def _find_timestamp_for_value(
    value: str,
    word_timestamps: list[WordTimestamp] | None,
) -> tuple[float | None, float | None]:
    if not word_timestamps:
        return None, None
    needle = _normalize_token(value)
    if not needle:
        return None, None
    for wt in word_timestamps:
        hay = _normalize_token(wt.text)
        if hay and (needle in hay or hay in needle):
            return round(wt.start_sec, 3), round(wt.end_sec, 3)
    return None, None


def _check_entity(
    entity: CriticalEntity,
    verbatim_text: str,
    codemix_text: str,
) -> tuple[bool, bool, str, str]:
    """Check one CriticalEntity against dual transcripts.

    Returns (matched, ambiguous, heard_value, reason).
    """
    combined = f"{codemix_text}\n{verbatim_text}"
    norm_combined = normalize_digits(combined).lower().replace(",", "")
    candidates = [entity.expected_value, *entity.accepted_forms]

    # Exact string match against accepted spoken/written forms first
    for form in candidates:
        norm_form = normalize_digits(form).lower().replace(",", "").strip()
        if norm_form and norm_form in norm_combined:
            return True, False, form, ""

    if entity.field_type == "currency":
        expected_nums = {
            normalize_number_str(m.group(1) or m.group(2))
            for form in candidates
            for m in _CURRENCY_RE.finditer(normalize_digits(form))
        }
        if not expected_nums:
            raw_digits = re.findall(r"[0-9]+(?:,[0-9]+)*(?:\.[0-9]+)?", normalize_digits(entity.expected_value))
            expected_nums = {normalize_number_str(d) for d in raw_digits}

        heard_nums = (
            _extract_currency_values(codemix_text)
            | _extract_currency_values(verbatim_text)
            | _extract_spoken_english_numbers(codemix_text)
            | _extract_spoken_english_numbers(verbatim_text)
        )
        if not heard_nums:
            # Fall back to bare numbers in codemix when currency symbol was dropped
            heard_nums = {
                normalize_number_str(d)
                for d in re.findall(r"[0-9]+(?:,[0-9]+)*(?:\.[0-9]+)?", normalize_digits(codemix_text))
            }
        else:
            # Also merge any bare digit numbers in codemix alongside spoken words
            heard_nums |= {
                normalize_number_str(d)
                for d in re.findall(r"[0-9]+(?:,[0-9]+)*(?:\.[0-9]+)?", normalize_digits(codemix_text))
            }
        if expected_nums & heard_nums:
            return True, False, next(iter(expected_nums & heard_nums)), ""
        if heard_nums:
            heard_display = ", ".join(sorted(heard_nums))
            return (
                False,
                False,
                heard_display,
                f"Expected currency amount {entity.expected_value} but heard {heard_display}.",
            )
        return (
            False,
            True,
            verbatim_text.strip()[:80],
            f"Currency value {entity.expected_value} was not recovered as digits; needs review.",
        )

    if entity.field_type == "booking_code":
        expected_code = re.sub(r"[^0-9]", "", normalize_digits(entity.expected_value))
        heard_codes = _extract_digit_sequences(codemix_text) | _extract_digit_sequences(verbatim_text)
        if expected_code and expected_code in heard_codes:
            return True, False, expected_code, ""
        if heard_codes:
            best = max(heard_codes, key=lambda c: sum(a == b for a, b in zip(c, expected_code)))
            return (
                False,
                False,
                best,
                f"Expected sequence {expected_code} but heard {best}.",
            )
        return (
            False,
            True,
            verbatim_text.strip()[:80],
            f"Code {entity.expected_value} was not found as digits; needs review.",
        )

    if entity.field_type == "dosage":
        expected_doses = _extract_dosage_values(entity.expected_value)
        heard_doses = _extract_dosage_values(codemix_text) | _extract_dosage_values(verbatim_text)
        if expected_doses and (expected_doses & heard_doses):
            return True, False, next(iter(expected_doses & heard_doses)), ""
        if heard_doses:
            heard_display = ", ".join(sorted(heard_doses))
            return (
                False,
                False,
                heard_display,
                f"Expected dosage {entity.expected_value} but heard {heard_display}.",
            )
        return (
            False,
            True,
            verbatim_text.strip()[:80],
            f"Dosage {entity.expected_value} was not recovered clearly; needs review.",
        )

    # Proper nouns / code-mix terms: allow space-insensitive match (e.g. "ToneOps" vs "Tone Ops")
    compact_combined = re.sub(r"\s+", "", norm_combined)
    for form in candidates:
        compact_form = re.sub(r"\s+", "", normalize_digits(form).lower().replace(",", ""))
        if compact_form and compact_form in compact_combined:
            return True, False, form, ""
    return (
        False,
        True,
        verbatim_text.strip()[:80],
        f"Term '{entity.expected_value}' was not found verbatim; check for valid transliteration.",
    )


def align_words(
    expected_text: str,
    heard_text: str,
    failed_fields: list[FailedField],
    word_timestamps: list[WordTimestamp] | None = None,
) -> list[AlignedWord]:
    """Align expected and heard tokens using SequenceMatcher so phrases do not shift."""
    exp_tokens = expected_text.split()
    heard_tokens = heard_text.split()
    exp_norms = [_normalize_token(t) for t in exp_tokens]
    heard_norms = [_normalize_token(t) for t in heard_tokens]

    matcher = difflib.SequenceMatcher(None, exp_norms, heard_norms)
    aligned: list[AlignedWord] = []
    out_idx = 0

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for offset in range(i2 - i1):
                ei = i1 + offset
                hi = j1 + offset
                start_sec = (
                    round(word_timestamps[hi].start_sec, 3)
                    if word_timestamps and hi < len(word_timestamps)
                    else None
                )
                end_sec = (
                    round(word_timestamps[hi].end_sec, 3)
                    if word_timestamps and hi < len(word_timestamps)
                    else None
                )
                aligned.append(
                    AlignedWord(
                        index=out_idx,
                        expected=exp_tokens[ei],
                        heard=heard_tokens[hi],
                        match="exact",
                        field_id=None,
                        start_sec=start_sec,
                        end_sec=end_sec,
                    )
                )
                out_idx += 1
        elif tag in ("replace", "delete"):
            exp_chunk = exp_tokens[i1:i2]
            heard_chunk = heard_tokens[j1:j2]
            exp_phrase = " ".join(exp_chunk)
            heard_phrase = " ".join(heard_chunk)
            exp_phrase_norm = _normalize_token("".join(exp_chunk))
            # Check exact spoken equivalence first (digits as words, clock times, ₹ amounts, camel-join)
            is_equiv = _is_spoken_equivalent(exp_phrase, heard_phrase)
            matched_fail = None
            if not is_equiv:
                matched_fail = next(
                    (
                        f
                        for f in failed_fields
                        if (
                            (_normalize_token(f.expected_value) and (
                                _normalize_token(f.expected_value) in exp_phrase_norm
                                or exp_phrase_norm in _normalize_token(f.expected_value)
                            ))
                            # Match date failure descriptions like "3 November (from 3/11)" against "3/11"
                            or (
                                exp_phrase_norm
                                and len(exp_phrase_norm) >= 3
                                and exp_phrase_norm in _normalize_token(f.expected_value)
                            )
                        )
                    ),
                    None,
                )
            if is_equiv:
                match_kind: Literal["exact", "variant", "mismatch"] = "exact"
                field_id = None
            elif matched_fail is not None:
                match_kind = "mismatch"
                field_id = matched_fail.id
            else:
                match_kind = "variant"
                field_id = None
            start_sec = (
                round(word_timestamps[j1].start_sec, 3)
                if word_timestamps and j1 < len(word_timestamps)
                else None
            )
            end_hi = max(j1, j2 - 1)
            end_sec = (
                round(word_timestamps[end_hi].end_sec, 3)
                if word_timestamps and j2 > j1 and end_hi < len(word_timestamps)
                else None
            )
            aligned.append(
                AlignedWord(
                    index=out_idx,
                    expected=" ".join(exp_chunk),
                    heard=heard_phrase,
                    match=match_kind,
                    field_id=field_id,
                    start_sec=start_sec,
                    end_sec=end_sec,
                )
            )
            out_idx += 1
        elif tag == "insert":
            # Extra spoken tokens (e.g. expanded phrase) stay folded into adjacent chunk when needed
            continue

    return aligned


def extract_entities_from_text(text: str) -> tuple[CriticalEntity, ...]:
    """Auto-detect currency amounts, clinical dosages, and digit codes in free text."""
    normalized = normalize_digits(text)
    entities: list[CriticalEntity] = []
    seen_values: set[str] = set()

    for idx, match in enumerate(_CURRENCY_RE.finditer(normalized), start=1):
        raw_num = (match.group(1) or match.group(2) or "").replace(",", "")
        if not raw_num or raw_num in seen_values:
            continue
        seen_values.add(raw_num)
        entities.append(
            CriticalEntity(
                id=f"auto-cur-{idx}",
                field_name=f"amount_{idx}",
                field_type="currency",
                expected_value=f"₹{raw_num}",
                accepted_forms=(raw_num, f"Rs {raw_num}", f"₹{raw_num}"),
            )
        )

    for idx, match in enumerate(_DOSAGE_RE.finditer(normalized), start=1):
        num = match.group(1)
        unit = match.group(2).lower()
        val = f"{num} {unit}"
        if val in seen_values:
            continue
        seen_values.add(val)
        seen_values.add(num)
        entities.append(
            CriticalEntity(
                id=f"auto-dose-{idx}",
                field_name=f"dosage_{idx}",
                field_type="dosage",
                expected_value=val,
                accepted_forms=(val, f"{num}{unit}"),
            )
        )

    for idx, match in enumerate(_SEQUENCE_RE.finditer(normalized), start=1):
        code = match.group(1)
        if code in seen_values or len(code) < 6:
            continue
        seen_values.add(code)
        entities.append(
            CriticalEntity(
                id=f"auto-code-{idx}",
                field_name=f"code_{idx}",
                field_type="booking_code",
                expected_value=code,
                accepted_forms=(code, " ".join(code)),
            )
        )

    return tuple(entities)


def evaluate_case_deterministic(
    *,
    expected_text: str,
    verbatim_transcript: str,
    codemix_transcript: str,
    entities: list[CriticalEntity],
    word_timestamps: list[WordTimestamp] | None = None,
) -> CheckResult:
    """Run deterministic entity audits and compute WER, entity F1, and status."""
    safe_expected = normalize_digits(expected_text).strip() or "."
    safe_heard = normalize_digits(codemix_transcript or verbatim_transcript).strip() or "."
    wer_score = round(float(compute_wer(safe_expected, safe_heard)), 3)

    failed_fields: list[FailedField] = []
    matched_count = 0
    any_ambiguous = False

    for entity in entities:
        matched, ambiguous, heard_val, reason = _check_entity(
            entity,
            verbatim_text=verbatim_transcript,
            codemix_text=codemix_transcript,
        )
        if matched:
            matched_count += 1
            continue

        if ambiguous:
            any_ambiguous = True
        start_sec, end_sec = _find_timestamp_for_value(heard_val, word_timestamps)
        failed_fields.append(
            FailedField(
                id=entity.id,
                field_name=entity.field_name,
                field_type=entity.field_type,
                expected_value=entity.expected_value,
                accepted_forms=list(entity.accepted_forms),
                heard_value=heard_val,
                reason=reason,
                start_sec=start_sec,
                end_sec=end_sec,
            )
        )

    total = len(entities)
    if total == 0:
        entity_f1 = 1.0 if wer_score <= 0.15 else 0.0
    else:
        precision = matched_count / total
        recall = matched_count / total
        entity_f1 = round((2 * precision * recall) / (precision + recall), 3) if matched_count else 0.0

    if not failed_fields:
        status: EvalStatus = "pass"
    elif any_ambiguous and all("needs review" in f.reason or "transliteration" in f.reason for f in failed_fields):
        status = "review"
    else:
        status = "fail"

    aligned = align_words(
        expected_text=expected_text,
        heard_text=codemix_transcript or verbatim_transcript,
        failed_fields=failed_fields,
        word_timestamps=word_timestamps,
    )

    return CheckResult(
        status=status,
        wer=wer_score,
        entity_f1=entity_f1,
        failed_fields=failed_fields,
        aligned_words=aligned,
        needs_llm_review=any_ambiguous,
    )
