"""Synthetic DataStampa XML, same shape as the real service (no real data).

Real quirks reproduced: .NET DataSet + diffgram, a `before` block to ignore, fixed-width padded
fields, missing Reach, an element without Url.
"""
from __future__ import annotations


def item(url: str, issue: str = "ENERGIA", status: str = "1", title: str = "Enel investe",
         media: str = "Giornale", ocr: str = "Testo con Enel", reach: str | None = "1000",
         order_level: str = "1", row_order: int = 0) -> dict:
    return dict(url=url, issue=issue, status=status, title=title, media=media, ocr=ocr,
                reach=reach, order_level=order_level, row_order=row_order)


def _element(d: dict, with_url: bool = True, changes: bool = True) -> str:
    attrs = f'diffgr:id="Rassegna{d["row_order"] + 1}" msdata:rowOrder="{d["row_order"]}"'
    if changes:
        attrs += ' diffgr:hasChanges="modified"'
    reach = f"<Reach>{d['reach']}</Reach>" if d["reach"] is not None else ""
    url = f"<Url>{d['url']}</Url>" if with_url else ""
    return (
        f"<Rassegna {attrs}>"
        f"<Media>{d['media']:<128}</Media><Title>{d['title']}</Title><Country />"
        f"<Issue>{d['issue']:<64}</Issue><ArticleAuthor>...</ArticleAuthor>"
        f"<OrderLevel>{d['order_level']}</OrderLevel>"
        f"<Date>2026-12-09T00:00:00+01:00</Date><ExtractionDate>2026-12-09T00:00:00+01:00</ExtractionDate>"
        f"<Status>{d['status']:<2}</Status>{reach}<Ocr>{d['ocr']}</Ocr>{url}"
        f"</Rassegna>"
    )


def build_xml(items: list[dict], include_urlless: bool = False) -> bytes:
    current = "".join(_element(d) for d in items)
    if include_urlless:
        current += _element(item(url="", row_order=99), with_url=False)
    before = "".join(_element(dict(d, status="9"), with_url=False, changes=False) for d in items)
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<DataSet xmlns="http://tempuri.org/">'
        '<xs:schema id="RassegnaWebService" xmlns="" xmlns:xs="http://www.w3.org/2001/XMLSchema" '
        'xmlns:msdata="urn:schemas-microsoft-com:xml-msdata"><xs:element name="RassegnaWebService"/></xs:schema>'
        '<diffgr:diffgram xmlns:msdata="urn:schemas-microsoft-com:xml-msdata" '
        'xmlns:diffgr="urn:schemas-microsoft-com:xml-diffgram-v1">'
        f'<RassegnaWebService xmlns="">{current}</RassegnaWebService>'
        f'<diffgr:before><RassegnaWebService xmlns="">{before}</RassegnaWebService></diffgr:before>'
        '</diffgr:diffgram></DataSet>'
    ).encode("utf-8")
