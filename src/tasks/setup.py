"""Task del job press_setup: crea schemi e tabelle se non esistono (si può rilanciare senza danni)."""
import sys
from pathlib import Path

# Rende importabile il pacchetto src/press quando il file gira come task di un job.
try:
    _QUI = Path(__file__).resolve()
except NameError:
    _QUI = Path(sys.argv[0]).resolve()
sys.path.insert(0, str(_QUI.parents[1]))  # .../src

from press.config import leggi_parametri
from press.runtime import get_spark

cfg = leggi_parametri()
spark = get_spark()

for livello in ["bronze", "silver", "gold", "ops"]:
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {cfg.schema(livello)}")

spark.sql(f"""CREATE TABLE IF NOT EXISTS {cfg.tabella('bronze', 'raw_datastampa')} (
    giorno DATE, media STRING, title STRING, ocr STRING, status STRING, url STRING, run_id STRING, ingested_at TIMESTAMP)""")
spark.sql(f"""CREATE TABLE IF NOT EXISTS {cfg.tabella('silver', 'articoli')} (
    article_id STRING, url_pdf STRING, tipo STRING, giorno DATE, testate ARRAY<STRING>, titolo STRING, testo STRING,
    stato STRING, neutral_forzato BOOLEAN, run_id STRING, aggiornato_il TIMESTAMP)""")
spark.sql(f"""CREATE TABLE IF NOT EXISTS {cfg.tabella('silver', 'analisi')} (
    article_id STRING, sentiment STRING, modello STRING, run_id STRING, analizzato_il TIMESTAMP)""")
spark.sql(f"""CREATE TABLE IF NOT EXISTS {cfg.tabella('ops', 'controlli')} (
    run_id STRING, controllo STRING, valore BIGINT, ok BOOLEAN, ts TIMESTAMP)""")
spark.sql(f"""CREATE TABLE IF NOT EXISTS {cfg.tabella('ops', 'configurazione')} (chiave STRING, valore STRING)""")
if spark.sql(f"SELECT count(*) FROM {cfg.tabella('ops', 'configurazione')}").first()[0] == 0:
    spark.sql(f"""INSERT INTO {cfg.tabella('ops', 'configurazione')} VALUES
        ('keywords', 'enel,endesa,e-distribuzione,enel x,enel green power'), ('data_from', '2026-12-01')""")

spark.sql(f"""CREATE OR REPLACE VIEW {cfg.tabella('gold', 'articoli')} AS
    SELECT a.giorno, a.titolo, a.testate, a.stato, l.sentiment, a.tipo
    FROM {cfg.tabella('silver', 'articoli')} a LEFT JOIN {cfg.tabella('silver', 'analisi')} l USING (article_id)""")

print(f"Setup completato su {cfg.catalogo}, prefisso {cfg.prefisso}")
