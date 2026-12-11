"""Silver documents: one record per PDF (url + issue) with its current state.

Step 2 of the flow: DataStampa Status.
  - "x"        -> REMOVED  (taken out of the review; the data shows it is an editorial selection)
  - "1"        -> ACTIVE   (published; OrderLevel = position in the review)
  - "0" / "00" -> ACTIVE   (so far only "Prima pagina" and "Locandina": the AS-IS does not distinguish
                            them either; the document type rule discards them anyway, step 3)
  - other      -> ACTIVE, but kept in datastampa_status so it can be analysed

AS-IS: SchedulerService.process():150-198. On "x" it set DELETE on the article and on the news items
idx=0,1,2... (stopping at the first missing idx); when valid again it set DONE. Here the state is simply
derived from the latest bronze version, and news items will inherit it from their document (no loops).
"""
from __future__ import annotations

import hashlib

STATE_ACTIVE = "ACTIVE"
STATE_REMOVED = "REMOVED"

DOCUMENT_COLUMNS = ["document_id", "url", "issue", "source", "review_day", "datastampa_status",
                    "state", "title", "media", "content_hash", "updated_at"]


def document_id(url: str, issue: str) -> str:
    """Stable key of a PDF within a section. AS-IS: url + "?section=" + Issue with spaces -> "_"."""
    return hashlib.sha256(f"{url}\n{issue}".encode("utf-8")).hexdigest()[:24]


def state_from_status(status: str | None) -> str:
    return STATE_REMOVED if (status or "").strip().lower() == "x" else STATE_ACTIVE


def document_from_bronze(row: dict) -> dict:
    """Latest bronze version of a PDF -> silver.documents row (document type comes with step 3)."""
    return {
        "document_id": document_id(row["url"], row["issue"]),
        "url": row["url"],
        "issue": row["issue"],
        "source": row["source"],
        "review_day": row["review_day"],
        "datastampa_status": row["status"],
        "state": state_from_status(row["status"]),
        "title": row["title"],
        "media": row["media"],
        "content_hash": row["content_hash"],
        "updated_at": row["ingested_at"],
    }
