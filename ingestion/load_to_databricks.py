"""Idempotent loader from local daily JSONL snapshot to Databricks Delta Bronze.

Designed for Databricks Free Edition SQL Warehouse:
- Uses `databricks-sql-connector` with parameterized batches (no Spark cluster needed).
- Enforces daily snapshot idempotency via partition DELETE + batched INSERT
  for the target `snapshot_date`.
- Records every run in `bronze_ingestion_runs` for observability and freshness checks.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any

logger = logging.getLogger("ingestion.load_to_databricks")


def _require_env(name: str) -> str:
    val = os.getenv(name, "").strip()
    if not val:
        raise EnvironmentError(f"Missing required environment variable: {name}")
    return val


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def ensure_tables(cursor: Any, catalog: str, schema: str) -> None:
    fq_jobs = f"`{catalog}`.`{schema}`.`bronze_job_snapshots`"
    fq_runs = f"`{catalog}`.`{schema}`.`bronze_ingestion_runs`"

    cursor.execute(f"CREATE SCHEMA IF NOT EXISTS `{catalog}`.`{schema}`")
    cursor.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {fq_jobs} (
            snapshot_date DATE,
            ingested_at_utc TIMESTAMP,
            run_id STRING,
            source_ats STRING,
            company_slug STRING,
            company_name STRING,
            onboarding_date DATE,
            external_job_id STRING,
            api_url STRING,
            payload_sha256 STRING,
            raw_payload STRING
        )
        USING DELTA
        PARTITIONED BY (snapshot_date)
        """
    )
    cursor.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {fq_runs} (
            run_id STRING,
            snapshot_date DATE,
            ingested_at_utc TIMESTAMP,
            boards_total INT,
            boards_ok INT,
            boards_failed INT,
            failure_ratio DOUBLE,
            israel_jobs_saved INT,
            status STRING
        )
        USING DELTA
        """
    )


def _sql_literal(value: Any) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return str(value)
    escaped = str(value).replace("\\", "\\\\").replace("'", "\\'")
    return f"'{escaped}'"


def load_snapshot_to_delta(
    snapshot_file: Path,
    summary_file: Path | None,
    catalog: str,
    schema: str,
    batch_size: int = 50,
) -> int:
    from databricks import sql as databricks_sql

    host = _require_env("DATABRICKS_HOST").replace("https://", "").rstrip("/")
    http_path = _require_env("DATABRICKS_HTTP_PATH")
    token = _require_env("DATABRICKS_TOKEN")

    records = load_jsonl(snapshot_file)
    if not records:
        raise RuntimeError(f"Snapshot file is empty: {snapshot_file}")

    snapshot_date = str(records[0]["snapshot_date"])
    if any(r["snapshot_date"] != snapshot_date for r in records):
        raise ValueError("Snapshot file contains mixed snapshot_date values.")

    fq_jobs = f"`{catalog}`.`{schema}`.`bronze_job_snapshots`"
    fq_runs = f"`{catalog}`.`{schema}`.`bronze_ingestion_runs`"

    with databricks_sql.connect(
        server_hostname=host,
        http_path=http_path,
        access_token=token,
    ) as conn:
        with conn.cursor() as cursor:
            ensure_tables(cursor, catalog, schema)

            # Idempotent replace for the target snapshot_date partition.
            logger.info("Clearing existing rows in %s for snapshot_date=%s", fq_jobs, snapshot_date)
            cursor.execute(f"DELETE FROM {fq_jobs} WHERE snapshot_date = DATE'{snapshot_date}'")

            for start in range(0, len(records), batch_size):
                batch = records[start : start + batch_size]
                values_sql = []
                for r in batch:
                    values_sql.append(
                        "("
                        f"DATE{_sql_literal(r['snapshot_date'])}, "
                        f"TIMESTAMP{_sql_literal(r['ingested_at_utc'])}, "
                        f"{_sql_literal(r['run_id'])}, "
                        f"{_sql_literal(r['source_ats'])}, "
                        f"{_sql_literal(r['company_slug'])}, "
                        f"{_sql_literal(r['company_name'])}, "
                        f"DATE{_sql_literal(r['onboarding_date'])}, "
                        f"{_sql_literal(r['external_job_id'])}, "
                        f"{_sql_literal(r['api_url'])}, "
                        f"{_sql_literal(r['payload_sha256'])}, "
                        f"{_sql_literal(r['raw_payload'])}"
                        ")"
                    )
                insert_sql = (
                    f"INSERT INTO {fq_jobs} ("
                    "snapshot_date, ingested_at_utc, run_id, source_ats, company_slug, "
                    "company_name, onboarding_date, external_job_id, api_url, "
                    "payload_sha256, raw_payload"
                    ") VALUES " + ", ".join(values_sql)
                )
                cursor.execute(insert_sql)
                logger.info("Inserted batch %d-%d of %d", start + 1, start + len(batch), len(records))

            if summary_file and summary_file.exists():
                summary = json.loads(summary_file.read_text(encoding="utf-8"))
                cursor.execute(
                    f"DELETE FROM {fq_runs} WHERE run_id = {_sql_literal(summary['run_id'])}"
                )
                cursor.execute(
                    f"""
                    INSERT INTO {fq_runs} (
                        run_id, snapshot_date, ingested_at_utc, boards_total,
                        boards_ok, boards_failed, failure_ratio, israel_jobs_saved, status
                    ) VALUES (
                        {_sql_literal(summary['run_id'])},
                        DATE{_sql_literal(summary['snapshot_date'])},
                        TIMESTAMP{_sql_literal(summary['ingested_at_utc'])},
                        {int(summary['boards_total'])},
                        {int(summary['boards_ok'])},
                        {int(summary['boards_failed'])},
                        {float(summary['failure_ratio'])},
                        {int(summary['israel_jobs_saved'])},
                        {_sql_literal(summary['status'])}
                    )
                    """
                )

    return len(records)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Load daily snapshot JSONL to Databricks Delta Bronze.")
    parser.add_argument("--snapshot-file", type=Path, required=True)
    parser.add_argument("--summary-file", type=Path, default=None)
    parser.add_argument("--catalog", default=os.getenv("DATABRICKS_CATALOG", "workspace"))
    parser.add_argument("--schema", default=os.getenv("DATABRICKS_BRONZE_SCHEMA", "bronze"))
    parser.add_argument("--batch-size", type=int, default=50)
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )
    args = parse_args()
    try:
        loaded = load_snapshot_to_delta(
            snapshot_file=args.snapshot_file,
            summary_file=args.summary_file,
            catalog=args.catalog,
            schema=args.schema,
            batch_size=args.batch_size,
        )
        logger.info("Loaded %d rows into %s.%s.bronze_job_snapshots", loaded, args.catalog, args.schema)
        return 0
    except Exception as exc:
        logger.exception("Databricks Bronze load failed: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
