"""End-to-end ingestion job on local storage, with a fake DataStampa."""
from datetime import date, datetime, timezone

from press.ingestion.datastampa import DataStampaError
from press.jobs.ingest import run_ingestion
from press.storage.local import LocalStorage
from tests.fixtures.datastampa import build_xml, item

DAY1, DAY2 = date(2026, 12, 8), date(2026, 12, 9)
NOW = lambda: datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc)  # noqa: E731


class FakeDataStampa:
    def __init__(self):
        self.pages: dict[date, list[dict]] = {}
        self.failing: set[date] = set()

    def __call__(self, url: str, day: date) -> bytes:
        if day in self.failing:
            raise DataStampaError(f"download failed for {day}: HTTPError")
        return build_xml(self.pages.get(day, []))


def _states(storage):
    return dict(storage.query("SELECT url, state FROM silver__documents"))


def test_first_run_writes_bronze_documents_and_raw_files(tmp_path):
    storage, ds = LocalStorage(tmp_path), FakeDataStampa()
    ds.pages[DAY2] = [item("https://x/1.pdf"), item("https://x/2.pdf", row_order=1)]
    run = run_ingestion(storage, {"national": "secret-url"}, [DAY1, DAY2], fetch=ds, now=NOW)
    assert run["status"] == "SUCCESS"
    assert run["bronze_rows_written"] == 2 and run["documents_upserted"] == 2
    assert _states(storage) == {"https://x/1.pdf": "ACTIVE", "https://x/2.pdf": "ACTIVE"}
    raw = list((tmp_path / "volumes/bronze/datastampa/national").rglob("*.xml"))
    assert len(raw) == 1 and DAY2.isoformat() in str(raw[0])  # DAY1 had nothing new


def test_rerun_without_changes_writes_nothing(tmp_path):
    storage, ds = LocalStorage(tmp_path), FakeDataStampa()
    ds.pages[DAY2] = [item("https://x/1.pdf")]
    run_ingestion(storage, {"national": "u"}, [DAY2], fetch=ds, now=NOW)
    run = run_ingestion(storage, {"national": "u"}, [DAY2], fetch=ds, now=NOW)
    assert run["bronze_rows_written"] == 0 and run["documents_upserted"] == 0
    assert storage.query("SELECT COUNT(*) FROM bronze__datastampa_items")[0][0] == 1


def test_removed_then_restored_keeps_history(tmp_path):
    storage, ds = LocalStorage(tmp_path), FakeDataStampa()
    ds.pages[DAY2] = [item("https://x/1.pdf")]
    run_ingestion(storage, {"national": "u"}, [DAY2], fetch=ds, now=NOW)

    ds.pages[DAY2] = [item("https://x/1.pdf", status="x")]
    run_ingestion(storage, {"national": "u"}, [DAY2], fetch=ds, now=NOW)
    assert _states(storage) == {"https://x/1.pdf": "REMOVED"}

    ds.pages[DAY2] = [item("https://x/1.pdf")]
    run_ingestion(storage, {"national": "u"}, [DAY2], fetch=ds, now=NOW)
    assert _states(storage) == {"https://x/1.pdf": "ACTIVE"}
    history = storage.query("SELECT status FROM bronze__datastampa_items ORDER BY rowid")
    assert [s for (s,) in history] == ["1", "x", "1"]


def test_failing_day_is_logged_and_run_continues(tmp_path):
    storage, ds = LocalStorage(tmp_path), FakeDataStampa()
    ds.pages[DAY2] = [item("https://x/1.pdf")]
    ds.failing.add(DAY1)
    run = run_ingestion(storage, {"national": "u"}, [DAY1, DAY2], fetch=ds, now=NOW)
    assert run["status"] == "PARTIAL"
    assert run["errors"][0]["day"] == DAY1.isoformat()
    assert "secret" not in str(run["errors"])  # the URL never ends up in logs
    assert _states(storage) == {"https://x/1.pdf": "ACTIVE"}
    assert storage.query("SELECT status FROM ops__ingestion_runs")[0][0] == "PARTIAL"


def test_duplicate_rows_in_xml_do_not_flip_flop_across_runs(tmp_path):
    storage, ds = LocalStorage(tmp_path), FakeDataStampa()
    ds.pages[DAY2] = [item("https://x/1.pdf", reach="10"), item("https://x/1.pdf", reach="20", row_order=1)]
    run_ingestion(storage, {"national": "u"}, [DAY2], fetch=ds, now=NOW)
    run = run_ingestion(storage, {"national": "u"}, [DAY2], fetch=ds, now=NOW)
    assert run["bronze_rows_written"] == 0
