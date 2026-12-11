"""DataStampa press review reader (LeggiRassegna service).

AS-IS reference: base/src/paperpress-html/.../service/HtmlService.java:31-70

How the service works:
  GET <base_url>?data=MM/dd/yyyy  ->  XML (.NET DataSet) with one <Rassegna> element per PDF of that day.
  No authentication header: the URL itself acts as the credential, so it must be handled as a secret.

XML layout:
  DataSet / diffgram / RassegnaWebService / Rassegna*   <- current rows (the ones we read)
  DataSet / diffgram / before / Rassegna*               <- .NET "previous values" leftover: ignored
  Text fields are fixed-width padded (e.g. Issue is 64 chars): always strip them.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from datetime import date

import requests

# <Rassegna> fields, in XML schema order
XML_FIELDS = ["Media", "Title", "Country", "Issue", "ArticleAuthor", "OrderLevel",
              "Date", "ExtractionDate", "Status", "Reach", "Ocr", "Url"]


@dataclass(frozen=True)
class RassegnaRow:
    """One <Rassegna> element = one PDF of the press review. Values as received (stripped only)."""
    url: str
    issue: str                   # press review section (e.g. "ENERGIA COMPETITOR", "CHILE")
    status: str                  # "1" published, "x" removed, "0"/"00" front pages and posters
    title: str | None
    media: str | None            # newspaper / outlet
    country: str | None
    article_author: str | None
    order_level: str | None      # position in the published review (0 when not published)
    date: str | None             # article date, ISO with offset (e.g. 2026-12-09T00:00:00+01:00)
    extraction_date: str | None
    reach: str | None            # sometimes missing
    ocr: str | None              # article text (for Summaries: the whole PDF in one block)
    row_order: int               # position in the XML (msdata:rowOrder attribute)

    def as_dict(self) -> dict:
        return asdict(self)


class DataStampaError(RuntimeError):
    pass


def format_day(day: date) -> str:
    """Date format expected by the service: MM/dd/yyyy (DateService.convert_day in the AS-IS)."""
    return day.strftime("%m/%d/%Y")


def download_xml(base_url: str, day: date, timeout: int = 60) -> bytes:
    """Download the XML of one day. Never logs the URL (it contains the token)."""
    try:
        response = requests.get(base_url, params={"data": format_day(day)}, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException as e:
        # requests error messages include the URL: drop them
        raise DataStampaError(f"download failed for {day}: {type(e).__name__}") from None
    return response.content


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _text(element: ET.Element | None) -> str | None:
    if element is None or element.text is None:
        return None
    value = element.text.strip()
    return value or None


def parse_rassegna(xml: bytes) -> list[RassegnaRow]:
    """DataStampa XML -> rows. Elements without Url are dropped (they are not PDFs)."""
    root = ET.fromstring(xml)  # ElementTree does not resolve external entities: no XXE
    containers = [e for e in root.iter() if _local_name(e.tag) == "RassegnaWebService"]
    if not containers:
        return []  # day without a press review (same handling as the AS-IS)
    rows = []
    elements = (c for c in containers[0] if _local_name(c.tag) == "Rassegna")
    for i, element in enumerate(elements):
        fields = {_local_name(c.tag): c for c in element}
        url = _text(fields.get("Url"))
        if not url:
            continue
        row_order = next((int(v) for k, v in element.attrib.items() if _local_name(k) == "rowOrder"), i)
        ocr = fields.get("Ocr")
        rows.append(RassegnaRow(
            url=url,
            issue=_text(fields.get("Issue")) or "",
            status=_text(fields.get("Status")) or "",
            title=_text(fields.get("Title")),
            media=_text(fields.get("Media")),
            country=_text(fields.get("Country")),
            article_author=_text(fields.get("ArticleAuthor")),
            order_level=_text(fields.get("OrderLevel")),
            date=_text(fields.get("Date")),
            extraction_date=_text(fields.get("ExtractionDate")),
            reach=_text(fields.get("Reach")),
            ocr=ocr.text if ocr is not None else None,  # body text: keep as is
            row_order=row_order,
        ))
    return rows


def first_occurrence_only(rows: list[RassegnaRow]) -> list[RassegnaRow]:
    """Keep the first row for each (url, issue) of one XML.

    Real data: DataStampa sometimes lists the same PDF twice in a row in the same section, differing
    only in Reach (seen in international, Dec 2026). The AS-IS keeps the first one (the second is
    skipped as "already existing", SchedulerService:121-129); we do the same.
    """
    seen: set[tuple[str, str]] = set()
    out = []
    for row in sorted(rows, key=lambda r: r.row_order):
        key = (row.url, row.issue)
        if key not in seen:
            seen.add(key)
            out.append(row)
    return out
