"""Test unitari delle regole di business. Girano con: pytest  (anche nella CI su GitHub)."""
from press.fonte_finta import SUMMARY
from press.regole import contiene_keyword, instrada, scomponi_summary, sentiment_finto, stato_da_status


def test_instradamento():
    assert instrada("Media Monitoring", "Summaries") == "SUMMARY"
    assert instrada("Media Monitoring", "Media Report") == "SCARTA"
    assert instrada("Corriere della Sera", "Enel cresce") == "ARTICOLO"


def test_stato():
    assert stato_da_status("x") == "DELETE"
    assert stato_da_status("X ") == "DELETE"
    assert stato_da_status("1") == "PUBLISHED"


def test_keyword():
    assert contiene_keyword("Proteste contro E-Distribuzione", ["e-distribuzione"])
    assert not contiene_keyword("Il meteo del weekend", ["enel"])


def test_summary_solo_sezioni_enel():
    notizie = scomponi_summary(SUMMARY)
    assert [n["titolo"] for n in notizie] == [
        "Endesa announces new wind farms in Andalusia",
        "Power outage hits Santiago after storm",
        "Enel attends energy conference in Bogotá",
    ]


def test_summary_testate_multiple_e_neutral():
    notizie = scomponi_summary(SUMMARY)
    assert notizie[0]["testate"] == ["El País", "Expansión"]
    assert [n["neutral"] for n in notizie] == [False, False, True]


def test_sentiment_finto():
    assert sentiment_finto("Blackout a Milano") == "NEGATIVE"
    assert sentiment_finto("Utile in crescita") == "POSITIVE"
