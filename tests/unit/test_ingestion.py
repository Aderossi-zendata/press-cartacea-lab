from datetime import date, datetime, timezone

import pytest

from press.ingestion.bronze import content_hash, only_changed, to_bronze_rows
from press.ingestion.datastampa import format_day, parse_rassegna
from press.ingestion.documents import STATE_ACTIVE, STATE_REMOVED, document_id, state_from_status
from press.ingestion.window import date_range, days_to_read
from tests.fixtures.datastampa import build_xml, item

NOW = datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc)


# --- step 1: reading the XML -------------------------------------------------------------

def test_parse_reads_only_current_rows_and_strips_padding():
    xml = build_xml([item("https://x/1.pdf", issue="ENERGIA COMPETITOR"), item("https://x/2.pdf", row_order=1)])
    rows = parse_rassegna(xml)
    assert [r.url for r in rows] == ["https://x/1.pdf", "https://x/2.pdf"]  # `before` block ignored
    assert rows[0].issue == "ENERGIA COMPETITOR"                            # 64-char padding stripped
    assert rows[0].status == "1"
    assert rows[0].media == "Giornale"
    assert rows[1].row_order == 1


def test_parse_skips_elements_without_url_and_handles_missing_reach():
    xml = build_xml([item("https://x/1.pdf", reach=None)], include_urlless=True)
    rows = parse_rassegna(xml)
    assert len(rows) == 1
    assert rows[0].reach is None


def test_parse_day_without_review_returns_empty_list():
    assert parse_rassegna(b'<DataSet xmlns="http://tempuri.org/"></DataSet>') == []


def test_format_day_matches_service_format():
    assert format_day(date(2026, 12, 9)) == "12/09/2026"


# --- which days ----------------------------------------------------------------------------

def test_default_window_is_yesterday_plus_30_days_like_as_is():
    days = days_to_read(date(2026, 12, 10))
    assert len(days) == 31
    assert days[0] == date(2026, 11, 9) and days[-1] == date(2026, 12, 9)


def test_frequent_window_reads_yesterday_and_today():
    assert days_to_read(date(2026, 12, 10), recheck_days=0, include_today=True) == [date(2026, 12, 9), date(2026, 12, 10)]


def test_date_range_rejects_inverted_interval():
    with pytest.raises(ValueError):
        date_range(date(2026, 12, 10), date(2026, 12, 9))


# --- bronze versions -----------------------------------------------------------------------

def _bronze(items, day=date(2026, 12, 9)):
    return to_bronze_rows("national", day, parse_rassegna(build_xml(items)), "run1", NOW)


def test_only_changed_skips_identical_rereads():
    first = _bronze([item("https://x/1.pdf")])
    known = {("national", r["url"], r["issue"]): r["content_hash"] for r in first}
    assert only_changed(_bronze([item("https://x/1.pdf")]), known) == []


def test_status_flip_creates_new_version():
    first = _bronze([item("https://x/1.pdf")])
    known = {("national", r["url"], r["issue"]): r["content_hash"] for r in first}
    changed = only_changed(_bronze([item("https://x/1.pdf", status="x")]), known)
    assert len(changed) == 1 and changed[0]["status"] == "x"


def test_row_order_alone_is_not_a_change():
    a = parse_rassegna(build_xml([item("https://x/1.pdf", row_order=0)]))[0]
    b = parse_rassegna(build_xml([item("https://x/1.pdf", row_order=5)]))[0]
    assert content_hash(a) == content_hash(b)


def test_same_pdf_in_two_sections_is_two_documents():
    rows = _bronze([item("https://x/1.pdf", issue="ENEL"), item("https://x/1.pdf", issue="ECONOMIA", row_order=1)])
    assert len(only_changed(rows, {})) == 2
    assert document_id("https://x/1.pdf", "ENEL") != document_id("https://x/1.pdf", "ECONOMIA")


def test_same_pdf_on_two_days_of_the_window_is_stored_once():
    rows = _bronze([item("https://x/1.pdf")], date(2026, 12, 8)) + _bronze([item("https://x/1.pdf")])
    assert len(only_changed(rows, {})) == 1


# --- step 2: document state ----------------------------------------------------------------

@pytest.mark.parametrize("status,state", [
    ("1", STATE_ACTIVE), ("x", STATE_REMOVED), ("X", STATE_REMOVED),
    ("0", STATE_ACTIVE), ("00", STATE_ACTIVE), ("", STATE_ACTIVE), (None, STATE_ACTIVE),
])
def test_state_from_status(status, state):
    assert state_from_status(status) == state


def test_duplicate_pdf_in_same_xml_keeps_first_occurrence():
    from press.ingestion.datastampa import first_occurrence_only

    rows = parse_rassegna(build_xml([
        item("https://x/1.pdf", reach="1566000", row_order=40),
        item("https://x/1.pdf", reach="373916", row_order=41),
    ]))
    kept = first_occurrence_only(rows)
    assert len(kept) == 1 and kept[0].reach == "1566000"
