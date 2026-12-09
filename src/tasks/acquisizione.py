"""Task 1 di press_ingest: acquisisce il giorno successivo all'ultimo presente e lo salva nel Bronze.

Ogni esecuzione del job = un giorno nuovo dalla DataStampa finta.
Idempotente: se il task viene ritentato, il giorno si riscrive (replaceWhere) invece di duplicarsi.
"""
import sys
from pathlib import Path

# Rende importabile il pacchetto src/press quando il file gira come task di un job.
try:
    _QUI = Path(__file__).resolve()
except NameError:
    _QUI = Path(sys.argv[0]).resolve()
sys.path.insert(0, str(_QUI.parents[1]))  # .../src

from datetime import date, datetime, timedelta

from press.config import leggi_parametri
from press.fonte_finta import articoli_del_giorno
from press.runtime import get_spark

cfg = leggi_parametri()
spark = get_spark()
bronze = cfg.tabella("bronze", "raw_datastampa")

# 1. Da che giorno ripartire: l'ultimo già acquisito + 1 (o la data_from della configurazione)
ultimo = spark.sql(f"SELECT max(giorno) FROM {bronze}").first()[0]
if ultimo is None:
    data_from = spark.sql(f"SELECT valore FROM {cfg.tabella('ops', 'configurazione')} WHERE chiave = 'data_from'").first()[0]
    giorno = date.fromisoformat(data_from)
else:
    giorno = ultimo + timedelta(days=1)

# 2. "Scarico" il giorno (qui dalla fonte finta) e lo salvo così com'è
righe = [dict(r, run_id=cfg.run_id, ingested_at=datetime.now()) for r in articoli_del_giorno(giorno)]
schema = spark.table(bronze).schema
(spark.createDataFrame(righe, schema).write.mode("overwrite")
      .option("replaceWhere", f"giorno = DATE'{giorno}'").saveAsTable(bronze))

print(f"Acquisito il {giorno}: {len(righe)} elementi (run {cfg.run_id})")
