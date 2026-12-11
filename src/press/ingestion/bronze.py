"""Bronze: DataStampa rows as received, with change history.

Rule: a new row is stored only when, for that PDF (source, url, issue), the content differs from the
latest stored version. Therefore:
  - first time a PDF is seen              -> 1 row
  - identical re-reads (30-day re-check)  -> 0 rows
  - DataStampa flips the Status to "x"    -> 1 new row (history is kept)
Bronze is also the log of "when DataStampa changed what".

AS-IS: no history; process() checked whether the article existed in the DB (SchedulerService:121-129)
and updated its state in place (DELETE / DONE).
"""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime

from press.ingestion.datastampa import RassegnaRow

# Fields that produce a new version when they change. row_order excluded: it is just the XML position.
CONTENT_FIELDS = ["url", "issue", "status", "title", "media", "country", "article_author",
                  "order_level", "date", "extraction_date", "reach", "ocr"]

BRONZE_COLUMNS = CONTENT_FIELDS + ["row_order", "source", "review_day", "content_hash", "run_id", "ingested_at"]


def version_key(source: str, url: str, issue: str) -> tuple[str, str, str]:
    return (source, url, issue)


def content_hash(row: RassegnaRow) -> str:
    values = row.as_dict()
    payload = json.dumps([values[f] for f in CONTENT_FIELDS], ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def to_bronze_rows(source: str, day: date, rows: list[RassegnaRow], run_id: str, ingested_at: datetime) -> list[dict]:
    out = []
    for row in rows:
        record = row.as_dict()
        record.update(source=source, review_day=day.isoformat(), content_hash=content_hash(row),
                      run_id=run_id, ingested_at=ingested_at.isoformat(timespec="seconds"))
        out.append(record)
    return out


def only_changed(rows: list[dict], latest_hashes: dict[tuple, str]) -> list[dict]:
    """Keep rows that are new or changed compared to the latest known version.
    Also dedups within the same batch (same PDF listed on two days of the window)."""
    seen = dict(latest_hashes)
    out = []
    for row in rows:
        key = version_key(row["source"], row["url"], row["issue"])
        if seen.get(key) == row["content_hash"]:
            continue
        seen[key] = row["content_hash"]
        out.append(row)
    return out
