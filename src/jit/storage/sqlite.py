import json
import sqlite3
from pathlib import Path
from typing import Any

from jit.core.models import NormalizedVacancy


def _normalize_payload(raw_payload: dict[str, Any] | str) -> str:
    if isinstance(raw_payload, str):
        return raw_payload
    return json.dumps(raw_payload, ensure_ascii=False, sort_keys=True)


def connect(db_path: str) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS vacancies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            external_id TEXT,
            fingerprint TEXT NOT NULL,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            url TEXT NOT NULL,
            location TEXT,
            published_at TEXT,
            raw_payload TEXT NOT NULL,
            first_seen_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS ux_vacancies_source_external_id
        ON vacancies(source, external_id)
        WHERE external_id IS NOT NULL
        """
    )
    conn.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS ux_vacancies_fingerprint
        ON vacancies(fingerprint)
        """
    )
    conn.commit()


def insert_vacancy(conn: sqlite3.Connection, vacancy: NormalizedVacancy) -> bool:
    row = vacancy.to_storage_dict()
    cursor = conn.execute(
        """
        INSERT OR IGNORE INTO vacancies (
            source,
            external_id,
            fingerprint,
            title,
            company,
            url,
            location,
            published_at,
            raw_payload,
            first_seen_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            row["source"],
            row["external_id"],
            row["fingerprint"],
            row["title"],
            row["company"],
            row["url"],
            row["location"],
            row["published_at"],
            _normalize_payload(row["raw_payload"]),
            row["first_seen_at"],
        ),
    )
    conn.commit()
    return cursor.rowcount == 1


def list_vacancies(conn: sqlite3.Connection, limit: int = 50) -> list[sqlite3.Row]:
    cursor = conn.execute(
        """
        SELECT
            id,
            source,
            external_id,
            title,
            company,
            url,
            location,
            published_at,
            first_seen_at
        FROM vacancies
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,),
    )
    return cursor.fetchall()


def list_vacancies_for_export(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    cursor = conn.execute(
        """
        SELECT
            id,
            source,
            external_id,
            title,
            company,
            url,
            location,
            published_at,
            first_seen_at
        FROM vacancies
        ORDER BY first_seen_at DESC, id DESC
        """
    )
    return cursor.fetchall()


def count_vacancies(conn: sqlite3.Connection) -> int:
    cursor = conn.execute("SELECT COUNT(*) AS cnt FROM vacancies")
    row = cursor.fetchone()
    return int(row["cnt"])
