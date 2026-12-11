"""Local storage: SQLite database + raw files, mirroring the Unity Catalog layout.

Table names use "<schema>__<table>" because SQLite has no schemas (bronze__datastampa_items, ...).
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from press.ingestion.bronze import BRONZE_COLUMNS
from press.ingestion.documents import DOCUMENT_COLUMNS

DDL = """
CREATE TABLE IF NOT EXISTS bronze__datastampa_items (
    url TEXT NOT NULL, issue TEXT NOT NULL, status TEXT, title TEXT, media TEXT, country TEXT,
    article_author TEXT, order_level TEXT, date TEXT, extraction_date TEXT, reach TEXT, ocr TEXT,
    row_order INTEGER, source TEXT NOT NULL, review_day TEXT NOT NULL, content_hash TEXT NOT NULL,
    run_id TEXT NOT NULL, ingested_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_bronze_key ON bronze__datastampa_items (source, url, issue, ingested_at);

CREATE TABLE IF NOT EXISTS silver__documents (
    document_id TEXT PRIMARY KEY, url TEXT NOT NULL, issue TEXT NOT NULL, source TEXT NOT NULL,
    review_day TEXT, datastampa_status TEXT, state TEXT NOT NULL, title TEXT, media TEXT,
    content_hash TEXT, updated_at TEXT
);

CREATE TABLE IF NOT EXISTS ops__ingestion_runs (
    run_id TEXT PRIMARY KEY, started_at TEXT, finished_at TEXT, status TEXT,
    days_requested INTEGER, rows_read INTEGER, bronze_rows_written INTEGER,
    documents_upserted INTEGER, errors TEXT
);
"""


class LocalStorage:
    def __init__(self, root: str | Path = "data/local"):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.db_path = self.root / "press.db"
        self.conn = sqlite3.connect(self.db_path)
        self.conn.executescript(DDL)

    def latest_bronze_hashes(self) -> dict[tuple[str, str, str], str]:
        sql = """
            SELECT source, url, issue, content_hash FROM (
                SELECT *, ROW_NUMBER() OVER (PARTITION BY source, url, issue ORDER BY ingested_at DESC, review_day DESC, rowid DESC) AS rn
                FROM bronze__datastampa_items)
            WHERE rn = 1"""
        return {(s, u, i): h for s, u, i, h in self.conn.execute(sql)}

    def append_bronze(self, rows: list[dict]) -> None:
        if not rows:
            return
        placeholders = ",".join("?" * len(BRONZE_COLUMNS))
        self.conn.executemany(
            f"INSERT INTO bronze__datastampa_items ({','.join(BRONZE_COLUMNS)}) VALUES ({placeholders})",
            [[r[c] for c in BRONZE_COLUMNS] for r in rows])
        self.conn.commit()

    def upsert_documents(self, rows: list[dict]) -> None:
        if not rows:
            return
        cols = DOCUMENT_COLUMNS
        updates = ",".join(f"{c}=excluded.{c}" for c in cols if c != "document_id")
        self.conn.executemany(
            f"INSERT INTO silver__documents ({','.join(cols)}) VALUES ({','.join('?' * len(cols))}) "
            f"ON CONFLICT(document_id) DO UPDATE SET {updates}",
            [[r[c] for c in cols] for r in rows])
        self.conn.commit()

    def save_raw_file(self, relative_path: str, content: bytes) -> str:
        path = self.root / "volumes" / "bronze" / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return str(path)

    def log_run(self, run: dict) -> None:
        cols = ["run_id", "started_at", "finished_at", "status", "days_requested", "rows_read",
                "bronze_rows_written", "documents_upserted", "errors"]
        values = [json.dumps(run[c]) if c == "errors" else run[c] for c in cols]
        self.conn.execute(
            f"INSERT OR REPLACE INTO ops__ingestion_runs ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
            values)
        self.conn.commit()

    def query(self, sql: str, params: tuple = ()) -> list[tuple]:
        """Helper for tests and local inspection."""
        return list(self.conn.execute(sql, params))
