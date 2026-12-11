"""Storage interface used by the jobs.

Two implementations with the same behaviour:
  - LocalStorage      (storage/local.py): SQLite + files under data/local, for development and tests
  - DatabricksStorage (storage/databricks.py): Unity Catalog Delta tables + Volumes

Logical tables (Unity Catalog names, schema prefix per target: dev_ / prod_):
  bronze.datastampa_items   append-only, one row per new/changed version of a PDF row
  silver.documents          one row per PDF (url + issue), current state
  ops.ingestion_runs        one row per job run, with counters and errors
Raw XML files go to the bronze volume: raw/datastampa/<source>/<day>/<run_id>.xml
"""
from __future__ import annotations

from typing import Protocol


class Storage(Protocol):
    def latest_bronze_hashes(self) -> dict[tuple[str, str, str], str]:
        """(source, url, issue) -> content_hash of the latest stored version."""

    def append_bronze(self, rows: list[dict]) -> None: ...

    def upsert_documents(self, rows: list[dict]) -> None:
        """Insert or update silver.documents by document_id."""

    def save_raw_file(self, relative_path: str, content: bytes) -> str:
        """Store a raw file in the bronze volume, return its full path."""

    def log_run(self, run: dict) -> None: ...
