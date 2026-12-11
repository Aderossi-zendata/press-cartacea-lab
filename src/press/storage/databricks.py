"""Databricks storage: Unity Catalog Delta tables + Volumes.

Runs only inside Databricks (needs a SparkSession). Not covered by local tests: validated on the
dev target. Table DDL lives in storage/ddl.sql and is applied by setup_tables().
"""
from __future__ import annotations

import json
from pathlib import Path

from press.ingestion.bronze import BRONZE_COLUMNS
from press.ingestion.documents import DOCUMENT_COLUMNS

DDL_PATH = Path(__file__).with_name("ddl.sql")


class DatabricksStorage:
    def __init__(self, spark, catalog: str, schema_prefix: str):
        self.spark = spark
        self.catalog = catalog
        self.prefix = schema_prefix

    def table(self, schema: str, name: str) -> str:
        return f"{self.catalog}.{self.prefix}{schema}.{name}"

    def setup_tables(self, ddl_path: Path = DDL_PATH) -> None:
        ddl = ddl_path.read_text(encoding="utf-8")
        ddl = ddl.replace("${catalog}", self.catalog).replace("${prefix}", self.prefix)
        for statement in (s.strip() for s in ddl.split(";")):
            if statement and not statement.startswith("--"):
                self.spark.sql(statement)

    def latest_bronze_hashes(self) -> dict[tuple[str, str, str], str]:
        rows = self.spark.sql(f"""
            SELECT source, url, issue, max_by(content_hash, struct(ingested_at, review_day)) AS content_hash
            FROM {self.table('bronze', 'datastampa_items')}
            GROUP BY source, url, issue""").collect()
        return {(r.source, r.url, r.issue): r.content_hash for r in rows}

    def append_bronze(self, rows: list[dict]) -> None:
        if not rows:
            return
        df = self.spark.createDataFrame([[r[c] for c in BRONZE_COLUMNS] for r in rows],
                                        schema=self._bronze_schema())
        df.write.mode("append").saveAsTable(self.table("bronze", "datastampa_items"))

    def upsert_documents(self, rows: list[dict]) -> None:
        if not rows:
            return
        df = self.spark.createDataFrame([[r[c] for c in DOCUMENT_COLUMNS] for r in rows],
                                        schema=",".join(f"{c} STRING" for c in DOCUMENT_COLUMNS))
        df.createOrReplaceTempView("incoming_documents")
        set_clause = ", ".join(f"t.{c} = s.{c}" for c in DOCUMENT_COLUMNS if c != "document_id")
        self.spark.sql(f"""
            MERGE INTO {self.table('silver', 'documents')} t
            USING incoming_documents s ON t.document_id = s.document_id
            WHEN MATCHED THEN UPDATE SET {set_clause}
            WHEN NOT MATCHED THEN INSERT *""")

    def save_raw_file(self, relative_path: str, content: bytes) -> str:
        path = Path(f"/Volumes/{self.catalog}/{self.prefix}bronze/raw") / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return str(path)

    def log_run(self, run: dict) -> None:
        record = dict(run, errors=json.dumps(run["errors"]))
        df = self.spark.createDataFrame([record])
        df.write.mode("append").option("mergeSchema", "true").saveAsTable(self.table("ops", "ingestion_runs"))

    @staticmethod
    def _bronze_schema() -> str:
        types = {"row_order": "INT"}
        return ",".join(f"{c} {types.get(c, 'STRING')}" for c in BRONZE_COLUMNS)
