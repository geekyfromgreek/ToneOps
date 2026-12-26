"""Lightweight SQLite persistence for ToneOps runs, case specs, and audio clips."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock

from toneops.checkers import CriticalEntity
from toneops.packs import EvalCaseSpec
from toneops.schemas import BenchmarkRun


def _serialize_specs(specs: list[EvalCaseSpec]) -> str:
    rows = []
    for s in specs:
        rows.append(
            {
                "case_id": s.case_id,
                "pack": s.pack,
                "language": s.language,
                "text": s.text,
                "entities": [
                    {
                        "id": e.id,
                        "field_name": e.field_name,
                        "field_type": e.field_type,
                        "expected_value": e.expected_value,
                        "accepted_forms": list(e.accepted_forms),
                    }
                    for e in s.entities
                ],
            }
        )
    return json.dumps(rows, ensure_ascii=False)


def _deserialize_specs(raw: str) -> list[EvalCaseSpec]:
    items = json.loads(raw) if raw else []
    specs: list[EvalCaseSpec] = []
    for row in items:
        entities = tuple(
            CriticalEntity(
                id=e["id"],
                field_name=e["field_name"],
                field_type=e["field_type"],
                expected_value=e["expected_value"],
                accepted_forms=tuple(e.get("accepted_forms", [])),
            )
            for e in row.get("entities", [])
        )
        specs.append(
            EvalCaseSpec(
                case_id=row["case_id"],
                pack=row["pack"],
                language=row["language"],
                text=row["text"],
                entities=entities,
            )
        )
    return specs


class ToneOpsStore:
    """Thread-safe SQLite store persisting benchmark runs and synthesized WAV audio."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path, timeout=10.0)

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    specs_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audio_blobs (
                    run_id TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    wav_bytes BLOB NOT NULL,
                    PRIMARY KEY (run_id, filename)
                )
                """
            )
            conn.commit()

    def save_run(self, run: BenchmarkRun, specs: list[EvalCaseSpec] | None = None) -> None:
        now = datetime.now(UTC).isoformat()
        payload = run.model_dump_json(by_alias=True)
        specs_json = _serialize_specs(specs or [])
        with self._lock, self._connect() as conn:
            if specs is None:
                existing = conn.execute(
                    "SELECT specs_json FROM runs WHERE id = ?", (run.id,)
                ).fetchone()
                if existing is not None:
                    specs_json = str(existing[0])
            conn.execute(
                """
                INSERT INTO runs (id, payload_json, specs_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    payload_json = excluded.payload_json,
                    specs_json = excluded.specs_json,
                    updated_at = excluded.updated_at
                """,
                (run.id, payload, specs_json, now),
            )
            conn.commit()

    def load_all(self) -> tuple[dict[str, BenchmarkRun], dict[str, dict[str, object]]]:
        runs: dict[str, BenchmarkRun] = {}
        meta: dict[str, dict[str, object]] = {}
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT id, payload_json, specs_json FROM runs ORDER BY updated_at DESC"
            ).fetchall()
        for run_id, payload_json, specs_json in rows:
            runs[str(run_id)] = BenchmarkRun.model_validate_json(payload_json)
            meta[str(run_id)] = {"specs": _deserialize_specs(specs_json)}
        return runs, meta

    def save_audio(self, run_id: str, filename: str, wav_bytes: bytes) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audio_blobs (run_id, filename, wav_bytes)
                VALUES (?, ?, ?)
                ON CONFLICT(run_id, filename) DO UPDATE SET wav_bytes = excluded.wav_bytes
                """,
                (run_id, filename, wav_bytes),
            )
            conn.commit()

    def get_audio(self, run_id: str, filename: str) -> bytes | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT wav_bytes FROM audio_blobs WHERE run_id = ? AND filename = ?",
                (run_id, filename),
            ).fetchone()
        return bytes(row[0]) if row is not None else None
