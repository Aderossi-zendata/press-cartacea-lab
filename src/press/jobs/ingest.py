"""Ingestion job (steps 1-2): DataStampa -> bronze.datastampa_items -> silver.documents.

For every source (national, international) and every day of the window:
  1. download the day's XML and parse its rows
  2. keep only rows that are new or changed (bronze history), store them and the raw XML
  3. update silver.documents with the current state (ACTIVE / REMOVED)
A failing day is recorded and skipped: the run continues (the AS-IS got stuck retrying every 20 s).

Run locally:
  python -m press.jobs.ingest --storage local --recheck-days 1
Run on Databricks: see resources/ingest.job.yml (DataStampa URLs come from a secret scope).
"""
from __future__ import annotations

import argparse
import logging
import os
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable

from press.ingestion.bronze import only_changed, to_bronze_rows, version_key
from press.ingestion.datastampa import DataStampaError, download_xml, first_occurrence_only, parse_rassegna
from press.ingestion.documents import document_from_bronze
from press.ingestion.window import date_range, days_to_read
from press import REPO_ROOT
from press.storage.base import Storage

log = logging.getLogger("press.ingest")

SOURCES = ("national", "international")
URL_ENV_VARS = {"national": "DATASTAMPA_URL_NATIONAL", "international": "DATASTAMPA_URL_INTERNATIONAL"}

Fetcher = Callable[[str, date], bytes]


def run_ingestion(storage: Storage, source_urls: dict[str, str], days: list[date],
                  fetch: Fetcher = download_xml, now: Callable[[], datetime] | None = None) -> dict:
    now = now or (lambda: datetime.now(timezone.utc))
    run_id = now().strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]
    started_at = now()
    errors: list[dict] = []
    read_rows: list[dict] = []
    raw_files: dict[tuple[str, date], bytes] = {}

    for source, url in source_urls.items():
        for day in days:
            try:
                xml = fetch(url, day)
                rows = first_occurrence_only(parse_rassegna(xml))
            except (DataStampaError, Exception) as e:  # noqa: BLE001 - one bad day must not stop the run
                log.warning("source=%s day=%s failed: %s", source, day, type(e).__name__)
                errors.append({"source": source, "day": day.isoformat(), "error": f"{type(e).__name__}: {e}"})
                continue
            raw_files[(source, day)] = xml
            read_rows += to_bronze_rows(source, day, rows, run_id, started_at)
            log.info("source=%s day=%s rows=%d", source, day, len(rows))

    changed = only_changed(read_rows, storage.latest_bronze_hashes())
    storage.append_bronze(changed)

    # keep the raw XML only for days that brought something new
    changed_days = {(r["source"], r["review_day"]) for r in changed}
    for (source, day), xml in raw_files.items():
        if (source, day.isoformat()) in changed_days:
            storage.save_raw_file(f"datastampa/{source}/{day.isoformat()}/{run_id}.xml", xml)

    # latest version per PDF among the changed rows -> silver.documents
    latest = {version_key(r["source"], r["url"], r["issue"]): r for r in changed}
    documents = [document_from_bronze(r) for r in latest.values()]
    storage.upsert_documents(documents)

    run = {
        "run_id": run_id,
        "started_at": started_at.isoformat(timespec="seconds"),
        "finished_at": now().isoformat(timespec="seconds"),
        "status": "SUCCESS" if not errors else ("FAILED" if not read_rows else "PARTIAL"),
        "days_requested": len(days) * len(source_urls),
        "rows_read": len(read_rows),
        "bronze_rows_written": len(changed),
        "documents_upserted": len(documents),
        "errors": errors,
    }
    storage.log_run(run)
    return run


def _load_dotenv(path: Path = REPO_ROOT / ".env") -> None:
    """Minimal .env loader for local runs (no extra dependency)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"'))


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="DataStampa ingestion job")
    p.add_argument("--storage", choices=["local", "databricks"], default="local")
    p.add_argument("--sources", default=",".join(SOURCES))
    p.add_argument("--recheck-days", type=int, default=30)
    p.add_argument("--include-today", action="store_true")
    p.add_argument("--start", type=date.fromisoformat, help="explicit window start (YYYY-MM-DD)")
    p.add_argument("--end", type=date.fromisoformat, help="explicit window end (YYYY-MM-DD)")
    p.add_argument("--catalog", default="workspace")
    p.add_argument("--schema-prefix", default="dev_")
    p.add_argument("--secret-scope", default="press")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> dict:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    args = _parse_args(argv)
    sources = [s.strip() for s in args.sources.split(",") if s.strip()]

    if args.start or args.end:
        days = date_range(args.start or args.end, args.end or args.start)
    else:
        days = days_to_read(date.today(), args.recheck_days, args.include_today)

    if args.storage == "local":
        from press.storage.local import LocalStorage

        _load_dotenv()
        storage = LocalStorage(REPO_ROOT / "data" / "local")
        urls = {s: os.environ[URL_ENV_VARS[s]] for s in sources}
    else:
        from databricks.sdk.runtime import dbutils, spark  # available on Databricks only

        from press.storage.databricks import DatabricksStorage

        storage = DatabricksStorage(spark, args.catalog, args.schema_prefix)
        storage.setup_tables()
        urls = {s: dbutils.secrets.get(args.secret_scope, f"datastampa-url-{s}") for s in sources}

    run = run_ingestion(storage, urls, days)
    summary = {k: v for k, v in run.items() if k != "errors"}
    log.info("run finished: %s, errors=%d", summary, len(run["errors"]))
    return run


if __name__ == "__main__":
    main()
