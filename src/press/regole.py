"""Regole di business (cap. 2.3 del documento tecnico), versione semplificata.

Sono funzioni Python "pure": non usano Spark né Databricks, quindi si testano
in pochi millisecondi con pytest, anche nella CI su GitHub (tests/test_regole.py).
"""
import hashlib
import re

SENTIMENTI = ("POSITIVE", "NEUTRAL", "NEGATIVE")


def instrada(media: str, title: str) -> str:
    """Media Report -> SCARTA; Summaries di Media Monitoring -> SUMMARY; altro -> ARTICOLO."""
    if title == "Media Report":
        return "SCARTA"
    if media == "Media Monitoring" and title == "Summaries":
        return "SUMMARY"
    return "ARTICOLO"


def contiene_keyword(testo: str, keywords: list[str]) -> bool:
    t = (testo or "").lower()
    return any(k.lower() in t for k in keywords)


def stato_da_status(status: str) -> str:
    """Status 'x' -> DELETE, qualunque altro valore -> PUBLISHED."""
    return "DELETE" if (status or "").strip().lower() == "x" else "PUBLISHED"


def scomponi_summary(testo: str) -> list[dict]:
    """Estrae solo le sezioni che iniziano con 'ENEL –'. Dopo una riga 'NEUTRAL' il sentiment è forzato."""
    notizie, cur, neutral = [], None, False
    for riga in (r.strip() for r in testo.splitlines()):
        if not riga:
            continue
        if riga == "NEUTRAL":
            neutral = True
            continue
        m = re.match(r"^([A-Z][A-Z ]+?) [–-] (.+)$", riga)
        if m:
            if cur:
                notizie.append(cur)
            cur = {"titolo": m.group(2), "testate": [], "testo": "", "neutral": neutral} if m.group(1) == "ENEL" else None
        elif cur is not None:
            if riga.startswith("Media:"):
                cur["testate"] = [t.strip() for t in riga[len("Media:"):].split("####")]
            else:
                cur["testo"] = (cur["testo"] + " " + riga).strip()
    if cur:
        notizie.append(cur)
    return notizie


def chiave_notizia(url: str, titolo: str) -> str:
    return hashlib.sha1(f"{url}|{titolo}".encode()).hexdigest()


_NEGATIVE = ("blackout", "guasto", "protest", "indagine", "ferito", "outage")
_POSITIVE = ("crescita", "inaugura", "investimenti", "assume", "wind farms")


def sentiment_finto(testo: str) -> str:
    """Segnaposto dell'LLM: nel progetto vero qui c'è la chiamata al GenAI Hub."""
    t = (testo or "").lower()
    if any(w in t for w in _NEGATIVE):
        return "NEGATIVE"
    if any(w in t for w in _POSITIVE):
        return "POSITIVE"
    return "NEUTRAL"
