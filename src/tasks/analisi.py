"""Task 3 di press_ingest: assegna il sentiment agli articoli non ancora analizzati (incrementale).

Qui il sentiment è finto (parole chiave). Nel progetto vero questa è la chiamata all'LLM del GenAI Hub.
"""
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
from press.regole import sentiment_finto
from press.runtime import get_spark

cfg = leggi_parametri()
spark = get_spark()

da_fare = spark.sql(f"""
    SELECT a.article_id, a.titolo, a.testo, a.neutral_forzato
    FROM {cfg.tabella('silver', 'articoli')} a
    LEFT ANTI JOIN {cfg.tabella('silver', 'analisi')} l USING (article_id)
    WHERE a.stato <> 'DELETE'""").collect()

risultati = [(r.article_id, "NEUTRAL" if r.neutral_forzato else sentiment_finto(f"{r.titolo} {r.testo}"),
              "finto", cfg.run_id, datetime.now()) for r in da_fare]
if risultati:
    spark.createDataFrame(risultati, spark.table(cfg.tabella("silver", "analisi")).schema)          .write.mode("append").saveAsTable(cfg.tabella("silver", "analisi"))
print(f"{len(risultati)} articoli analizzati")
