"""Task 4 di press_ingest: controlla il lavoro dei task precedenti. Se qualcosa non va, fallisce apposta:
il job segna l'errore, manda la mail configurata e si può usare 'Repair run'."""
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
from press.runtime import get_spark

cfg = leggi_parametri()
spark = get_spark()
n = lambda q: spark.sql(q).first()[0]

controlli = {
    "acquisiti_in_questo_giro": n(f"SELECT count(*) FROM {cfg.tabella('bronze', 'raw_datastampa')} WHERE run_id = '{cfg.run_id}'"),
    "non_analizzati": n(f"""SELECT count(*) FROM {cfg.tabella('silver', 'articoli')} a
                           LEFT ANTI JOIN {cfg.tabella('silver', 'analisi')} l USING (article_id) WHERE a.stato <> 'DELETE'"""),
    "sentiment_non_validi": n(f"SELECT count(*) FROM {cfg.tabella('silver', 'analisi')} WHERE sentiment NOT IN ('POSITIVE','NEUTRAL','NEGATIVE')"),
}
regole = {"acquisiti_in_questo_giro": lambda v: v > 0, "non_analizzati": lambda v: v == 0, "sentiment_non_validi": lambda v: v == 0}
if cfg.simula_errore == "si":
    controlli["errore_simulato"] = 1
    regole["errore_simulato"] = lambda v: False

righe = [(cfg.run_id, k, int(v), bool(regole[k](v)), datetime.now()) for k, v in controlli.items()]
spark.createDataFrame(righe, spark.table(cfg.tabella("ops", "controlli")).schema)      .write.mode("append").saveAsTable(cfg.tabella("ops", "controlli"))
for r in righe:
    print(("OK  " if r[3] else "KO  ") + f"{r[1]} = {r[2]}")

falliti = [r[1] for r in righe if not r[3]]
if falliti:
    raise RuntimeError(f"Controlli falliti: {falliti}")
