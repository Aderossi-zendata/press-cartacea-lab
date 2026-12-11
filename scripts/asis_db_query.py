"""Run read-only queries against the AS-IS production Postgres (exploration only).

Connection settings come from the repo `.env` (never committed):
    ASIS_PG_HOST, ASIS_PG_PORT, ASIS_PG_DB, ASIS_PG_USER, ASIS_PG_PASSWORD

The session is forced read-only, has a statement timeout, and the password is
never printed.

Usage:
    python scripts/asis_db_query.py "SELECT count(*) FROM enelreputationtracker.t_ort_webarticle"
    python scripts/asis_db_query.py --file query.sql --max-rows 50
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import psycopg

REPO_ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ["ASIS_PG_HOST", "ASIS_PG_DB", "ASIS_PG_USER", "ASIS_PG_PASSWORD"]


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def connect() -> psycopg.Connection:
    missing = [k for k in REQUIRED if not os.environ.get(k)]
    if missing:
        sys.exit(f"Missing settings in .env: {', '.join(missing)}")
    conn = psycopg.connect(
        host=os.environ["ASIS_PG_HOST"],
        port=int(os.environ.get("ASIS_PG_PORT", "5432")),
        dbname=os.environ["ASIS_PG_DB"],
        user=os.environ["ASIS_PG_USER"],
        password=os.environ["ASIS_PG_PASSWORD"],
        connect_timeout=15,
        options="-c default_transaction_read_only=on -c statement_timeout=120000",
        application_name="press-cartacea-lab-readonly",
    )
    conn.read_only = True
    return conn


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("sql", nargs="?")
    parser.add_argument("--file")
    parser.add_argument("--max-rows", type=int, default=200)
    parser.add_argument("--max-width", type=int, default=200)
    args = parser.parse_args()

    sql = Path(args.file).read_text(encoding="utf-8") if args.file else args.sql
    if not sql:
        sys.exit("Provide a query or --file")

    load_dotenv(REPO_ROOT / ".env")
    try:
        with connect() as conn, conn.cursor() as cur:
            cur.execute(sql)
            if cur.description is None:
                print("(no result set)")
                return
            cols = [d.name for d in cur.description]
            print("\t".join(cols))
            for row in cur.fetchmany(args.max_rows):
                print("\t".join(str(v)[: args.max_width] for v in row))
            if cur.fetchone() is not None:
                print(f"... truncated at {args.max_rows} rows")
    except psycopg.Error as exc:
        sys.exit(f"Query failed: {type(exc).__name__}: {str(exc).splitlines()[0]}")


if __name__ == "__main__":
    main()
