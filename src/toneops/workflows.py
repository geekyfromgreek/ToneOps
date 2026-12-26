"""Multi-product Sarvam combo helpers powering Translate->Audit, Doc->Tests, and Dictate->Test."""

from __future__ import annotations

import re
from typing import Any

from toneops.checkers import extract_entities_from_text
from toneops.schemas import SPEAKERS_BY_MODEL, LanguageCode, ModelId, PackName


def pick_speaker_for_model(model: ModelId, preferred: str) -> str:
    """Return preferred speaker if valid for model, else the model's first verified speaker."""
    allowed = SPEAKERS_BY_MODEL.get(model, [])
    if not allowed:
        return preferred
    if preferred in allowed:
        return preferred
    return allowed[0]


def build_doc_test_candidates(
    raw_text: str,
    *,
    language: LanguageCode = "en-IN",
    pack: PackName = "banking",
) -> list[dict[str, Any]]:
    """Extract risky entities from document text and generate candidate voice audit prompts."""
    cleaned = re.sub(r"\s+", " ", raw_text).strip()
    if not cleaned:
        return []

    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?।])\s+|\n+", cleaned)
        if s.strip()
    ]
    candidates: list[dict[str, Any]] = []
    for idx, sent in enumerate(sentences, start=1):
        entities = extract_entities_from_text(sent)
        if not entities:
            continue
        candidates.append(
            {
                "id": f"DOC-{idx}",
                "text": sent[:500],
                "language": language,
                "pack": pack,
                "entities": [
                    {
                        "fieldName": e.field_name,
                        "fieldType": e.field_type,
                        "expectedValue": e.expected_value,
                    }
                    for e in entities
                ],
            }
        )
        if len(candidates) >= 8:
            break

    # Fallback: if no sentence triggered regex entities, return the first concise line for manual audit
    if not candidates:
        fallback = cleaned[:240]
        candidates.append(
            {
                "id": "DOC-1",
                "text": fallback,
                "language": language,
                "pack": pack,
                "entities": [],
            }
        )
    return candidates


def build_dictate_to_test_result(
    *,
    transcript: str,
    language_code: str | None,
    script_code: str | None,
    request_id: str | None = None,
) -> dict[str, Any]:
    """Attach auto-detected entities to a Dictate + Language ID result."""
    entities = extract_entities_from_text(transcript)
    return {
        "transcript": transcript,
        "languageCode": language_code or "hi-IN",
        "scriptCode": script_code,
        "requestId": request_id,
        "detectedEntities": [
            {
                "fieldName": e.field_name,
                "fieldType": e.field_type,
                "expectedValue": e.expected_value,
            }
            for e in entities
        ],
    }
