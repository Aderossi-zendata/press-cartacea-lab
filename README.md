# press-cartacea-lab

Databricks pipeline for Enel Media Monitoring – Press Cartacea (migration from the AWS ORM platform).

## Status

| Step | Content | Status |
|---|---|---|
| 1-2 | DataStampa ingestion → `bronze.datastampa_items` → `silver.documents` (ACTIVE / REMOVED) | done, runs locally |
| 3-5 | Document type, single articles, Summaries splitting → `silver.articles` | next |
| 6 | Sentiment / LLM analysis | later |

## Layout

```
src/press/
  ingestion/   datastampa.py (download + XML parsing), window.py (days to read),
               bronze.py (versioned raw rows), documents.py (document state)
  storage/     base.py (interface), local.py (SQLite), databricks.py (Unity Catalog), ddl.sql
  jobs/        ingest.py (job entry point: press-ingest)
resources/     Databricks job definitions
tests/         unit tests (synthetic data only), golden set definitions
data/          local data, NOT in git (real DataStampa samples, local DB, golden PDFs)
```

## Run locally

```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements-dev.txt -e .
.venv/Scripts/python -m pytest
# needs a .env file (not in git) with DATASTAMPA_URL_NATIONAL and DATASTAMPA_URL_INTERNATIONAL
.venv/Scripts/python -m press.jobs.ingest --storage local --recheck-days 1
```

Local output: `data/local/press.db` (tables `bronze__datastampa_items`, `silver__documents`,
`ops__ingestion_runs`) and raw XML under `data/local/volumes/bronze/`.

## Run on Databricks

1. Secret scope `press` with keys `datastampa-url-national` and `datastampa-url-international`.
2. `databricks bundle deploy -t dev` then `databricks bundle run press_ingest -t dev`.

The DataStampa URLs contain the access token: never commit, print or log them.
