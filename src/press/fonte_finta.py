"""DataStampa finta: genera gli articoli di un giorno. Nel progetto vero qui c'è il client dell'API."""
import hashlib
import random
from datetime import date

ARTICOLI = [
    ("Corriere della Sera", "Enel, utile in crescita e nuovi investimenti", "Il gruppo Enel annuncia utile in crescita."),
    ("La Repubblica", "Blackout a Milano, proteste contro E-Distribuzione", "Un guasto alla rete lascia migliaia di famiglie al buio."),
    ("Il Sole 24 Ore", "Enel pubblica i risultati del trimestre", "Risultati in linea con le attese."),
    ("Il Messaggero", "Enel X installa nuove colonnine a Roma", "Completata l'installazione di 500 colonnine."),
    ("Il Giorno", "Guasto alla rete a Bergamo", "Quartieri senza luce, protestano i commercianti. Coinvolta E-Distribuzione."),
    ("Il Tempo", "Il meteo del weekend", "Sole al nord, pioggia al sud."),
    ("Avvenire", "Enel Green Power inaugura un parco solare", "Energia per 80mila famiglie."),
]

SUMMARY = """ENEL – Endesa announces new wind farms in Andalusia
Media: El País####Expansión
Endesa will build three wind farms.
ENEL – Power outage hits Santiago after storm
Media: La Tercera
Thousands of Enel customers without power.
NEUTRAL
ENEL – Enel attends energy conference in Bogotá
Media: El Tiempo
Executives took part in the conference.
OTHER COMPANIES – Iberdrola signs PPA in Mexico
Media: Reforma
To be ignored.
"""


def articoli_del_giorno(giorno: date) -> list[dict]:
    rnd = random.Random(giorno.toordinal())          # stesso giorno -> stessi articoli
    righe = []
    for testata, titolo, testo in rnd.sample(ARTICOLI, 4):
        url = f"https://datastampa.example/{giorno:%Y%m%d}/{hashlib.md5(titolo.encode()).hexdigest()[:8]}.pdf"
        righe.append({"media": testata, "title": titolo, "ocr": testo, "status": "x" if rnd.random() < 0.15 else "1", "url": url})
    righe.append({"media": "Media Monitoring", "title": "Summaries", "ocr": SUMMARY, "status": "1",
                  "url": f"https://datastampa.example/{giorno:%Y%m%d}/summary.pdf"})
    righe.append({"media": "Media Monitoring", "title": "Media Report", "ocr": "Statistiche", "status": "1",
                  "url": f"https://datastampa.example/{giorno:%Y%m%d}/report.pdf"})
    for r in righe:
        r["giorno"] = giorno
    return righe
