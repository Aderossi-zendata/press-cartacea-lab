"""Task 2 di press_ingest: applica le regole al Bronze del giro corrente e aggiorna il Silver con MERGE."""
import sys
from pathlib import Path

# Rende importabile il pacchetto src/press quando il file gira come task di un job.
try:
    _QUI = Path(__file__).resolve()
except NameError:
    _QUI = Path(sys.argv[0]).resolve()
sys.path.insert(0, str(_QUI.parents[1]))  # .../src

from datetime import datetime

from press.config import leggi_parametri
from press.regole import chiave_notizia, contiene_keyword, instrada, scomponi_summary, stato_da_status
from press.runtime import get_spark

cfg = leggi_parametri()
spark = get_spark()
silver = cfg.tabella("silver", "articoli")

keywords = spark.sql(f"SELECT valore FROM {cfg.tabella('ops', 'configurazione')} WHERE chiave = 'keywords'").first()[0].split(",")
bronze = spark.sql(f"SELECT * FROM {cfg.tabella('bronze', 'raw_datastampa')} WHERE run_id = :r", args={"r": cfg.run_id}).collect()

articoli = []
for r in bronze:
    tipo = instrada(r.media, r.title)
    if tipo == "ARTICOLO" and contiene_keyword(f"{r.title} {r.ocr}", keywords):
        articoli.append((r.url, r.url, "ARTICOLO", r.giorno, [r.media], r.title, r.ocr, stato_da_status(r.status), False))
    elif tipo == "SUMMARY":
        for n in scomponi_summary(r.ocr):
            articoli.append((chiave_notizia(r.url, n["titolo"]), r.url, "NOTIZIA_SUMMARY", r.giorno, n["testate"],
                             n["titolo"], n["testo"], stato_da_status(r.status), n["neutral"]))

schema = "article_id STRING, url_pdf STRING, tipo STRING, giorno DATE, testate ARRAY<STRING>, titolo STRING, testo STRING, stato STRING, neutral_forzato BOOLEAN"
df = spark.createDataFrame(articoli, schema)
df.createOrReplaceTempView("nuovi")
spark.sql(f"""
    MERGE INTO {silver} t
    USING (SELECT *, :r AS run_id, current_timestamp() AS aggiornato_il FROM nuovi) s
    ON t.article_id = s.article_id
    WHEN MATCHED AND s.stato <> t.stato THEN UPDATE SET t.stato = s.stato, t.run_id = s.run_id, t.aggiornato_il = s.aggiornato_il
    WHEN NOT MATCHED THEN INSERT *""", args={"r": cfg.run_id})

print(f"{len(bronze)} elementi letti dal Bronze -> {len(articoli)} articoli/notizie nel Silver")
