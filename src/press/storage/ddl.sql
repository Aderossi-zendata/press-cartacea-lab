-- Unity Catalog objects for the press pipeline.
-- Placeholders: ${catalog} (e.g. workspace), ${prefix} (dev_ / prod_).
-- Applied by DatabricksStorage.setup_tables(). Idempotent.

CREATE SCHEMA IF NOT EXISTS ${catalog}.${prefix}bronze;
CREATE SCHEMA IF NOT EXISTS ${catalog}.${prefix}silver;
CREATE SCHEMA IF NOT EXISTS ${catalog}.${prefix}ops;

CREATE VOLUME IF NOT EXISTS ${catalog}.${prefix}bronze.raw;

-- One row per new or changed version of a DataStampa <Rassegna> element (append-only history).
CREATE TABLE IF NOT EXISTS ${catalog}.${prefix}bronze.datastampa_items (
  url STRING NOT NULL,
  issue STRING NOT NULL,
  status STRING,
  title STRING,
  media STRING,
  country STRING,
  article_author STRING,
  order_level STRING,
  date STRING,
  extraction_date STRING,
  reach STRING,
  ocr STRING,
  row_order INT,
  source STRING NOT NULL,
  review_day STRING NOT NULL,
  content_hash STRING NOT NULL,
  run_id STRING NOT NULL,
  ingested_at STRING NOT NULL
) COMMENT 'DataStampa LeggiRassegna rows, one row per content version';

-- One row per PDF (url + issue) with its current state.
CREATE TABLE IF NOT EXISTS ${catalog}.${prefix}silver.documents (
  document_id STRING NOT NULL,
  url STRING NOT NULL,
  issue STRING NOT NULL,
  source STRING NOT NULL,
  review_day STRING,
  datastampa_status STRING,
  state STRING NOT NULL,
  title STRING,
  media STRING,
  content_hash STRING,
  updated_at STRING
) COMMENT 'Press review PDFs with current state (ACTIVE / REMOVED)';

CREATE TABLE IF NOT EXISTS ${catalog}.${prefix}ops.ingestion_runs (
  run_id STRING,
  started_at STRING,
  finished_at STRING,
  status STRING,
  days_requested BIGINT,
  rows_read BIGINT,
  bronze_rows_written BIGINT,
  documents_upserted BIGINT,
  errors STRING
) COMMENT 'One row per ingestion job run';
