"""Validate derived XAUUSD research metrics in Google BigQuery."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import re
from uuid import uuid4

from google.api_core.exceptions import NotFound
from google.cloud import bigquery
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CAP = 128 * 1024 * 1024
SESSION_COLUMNS = "trade_year, trade_date, session, minutes, return_bars, valid_session, range_per_hour, rv_per_sqrt_hour"


def render(name: str, project: str, location: str) -> str:
    return (ROOT / "sql" / f"{name}.sql").read_text(encoding="utf-8").replace(
        "{{project}}", project,
    ).replace("{{location}}", location)


def query(client: bigquery.Client, sql: str) -> tuple[bigquery.QueryJob, list[dict]]:
    job = client.query(sql, job_config=bigquery.QueryJobConfig(
        use_query_cache=False, maximum_bytes_billed=CAP,
    ))
    return job, [dict(row.items()) for row in job.result(timeout=120)]


def load_csv(client: bigquery.Client, table: str, path: Path, fields: dict[str, str]) -> dict:
    with path.open("rb") as file:
        digest = file_digest(file, "sha256").hexdigest()[:48]
    schema = [bigquery.SchemaField(name, kind) for name, kind in fields.items()]
    try:
        existing = client.get_table(table)
    except NotFound:
        pending = bigquery.Table(table, schema=schema)
        pending.labels = {"source_sha256_prefix": digest}
        client.create_table(pending, exists_ok=True)
        existing = client.get_table(table)
    if existing.labels.get("source_sha256_prefix") != digest:
        raise RuntimeError("Table snapshot differs from the prepared CSV. Use a fresh project dataset.")
    expected = len(pd.read_csv(path))
    if not expected:
        raise RuntimeError(f"Empty source CSV: {path.name}")
    _, before = query(client, f"SELECT COUNT(*) AS n FROM `{table}`")
    load_job_id = None
    if before[0]["n"] == 0:
        settings = bigquery.LoadJobConfig(
            schema=schema, source_format=bigquery.SourceFormat.CSV, skip_leading_rows=1, max_bad_records=0,
            write_disposition=bigquery.WriteDisposition.WRITE_EMPTY,
        )
        with path.open("rb") as file:
            job = client.load_table_from_file(file, table, job_config=settings)
            job.result(timeout=120)
        load_job_id = job.job_id
        if job.output_rows != expected:
            raise RuntimeError(f"Load count mismatch for {table}: {job.output_rows} != {expected}")
    count_job, after = query(client, f"SELECT COUNT(*) AS n FROM `{table}`")
    if after[0]["n"] != expected:
        raise RuntimeError(f"Raw count mismatch for {table}: {after[0]['n']} != {expected}")
    return {"expected_rows": expected, "before_rows": before[0]["n"],
            "raw_rows": after[0]["n"], "load_job_id": load_job_id, "count_job_id": count_job.job_id}


def compare(expected: pd.DataFrame, rows: list[dict], keys: list[str]) -> int:
    actual = pd.DataFrame(rows).loc[:, expected.columns]
    if keys:
        expected = expected.sort_values(keys).reset_index(drop=True)
        actual = actual.sort_values(keys).reset_index(drop=True)
    pd.testing.assert_frame_equal(expected, actual, check_dtype=False, check_exact=False, atol=1e-10)
    return len(expected)


def benchmark(client: bigquery.Client, table: str, schema: str, year: int) -> dict[str, object]:
    reference = f"{schema}.scan_reference_{uuid4().hex[:10]}"
    query(client, f"""
        CREATE TABLE `{reference}`
        OPTIONS (expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 3 HOUR)) AS
        SELECT {SESSION_COLUMNS} FROM `{table}`
    """)
    values, results = {}, {}
    for name, relation in (("unpartitioned", reference), ("year_partitioned", table)):
        sql = f"""
            SELECT session, COUNT(*) AS n_days, AVG(rv_per_sqrt_hour) AS mean_rv
            FROM `{relation}`
            WHERE trade_year = {year} AND trade_date >= DATE '{year}-01-01' AND trade_date < DATE '{year+1}-01-01'
              AND valid_session
            GROUP BY session ORDER BY session
        """
        estimate = client.query(sql, job_config=bigquery.QueryJobConfig(
            dry_run=True, use_query_cache=False, maximum_bytes_billed=CAP,
        ))
        job, rows = query(client, sql)
        values[name] = rows
        results[name] = {
            "dry_run_bytes": estimate.total_bytes_processed, "scanned_bytes": job.total_bytes_processed,
            "billed_bytes": job.total_bytes_billed, "cache_hit": job.cache_hit, "job_id": job.job_id,
        }
    compare(pd.DataFrame(values["unpartitioned"]), values["year_partitioned"], ["session"])
    return {"year": year, "reconciled_sessions": len(values["year_partitioned"]), **results}


def run(project: str, location: str, source: Path) -> None:
    if not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", project) or not re.fullmatch(
        r"[A-Za-z0-9-]+", location,
    ):
        raise ValueError("Invalid project ID or location.")
    client = bigquery.Client(project=project, location=location)
    raw = f"{project}.gold_raw"
    query(client, render("01_load_and_schema", project, location))
    daily_load = load_csv(client, f"{raw}.daily_returns", source/"warehouse_daily.csv", {
        "trade_date": "DATE", "daily_log_return": "FLOAT",
    })
    session_load = load_csv(client, f"{raw}.session_summary", source/"warehouse_sessions.csv", {
        "trade_date": "DATE", "session": "STRING", "minutes": "INTEGER", "return_bars": "INTEGER",
        "valid_session": "BOOLEAN", "range_per_hour": "FLOAT", "rv_per_sqrt_hour": "FLOAT",
    })
    transform_job, _ = query(client, render("02_cleaning", project, location))
    grain_job, records = query(client, render("04_reconcile_grains", project, location))
    grains = records[0]
    results = json.loads((source/"results.json").read_text(encoding="utf-8"))
    daily_expected = results["full_period_risk"]
    if grains["daily_rows"] != daily_expected["price_days"] or grains["daily_rows"] != grains["distinct_daily_rows"]:
        raise RuntimeError(f"Invalid BigQuery daily grain: {grains}")
    if (grains["session_rows"] != session_load["raw_rows"]
            or grains["session_rows"] != grains["distinct_session_rows"] or grains["invalid_eligible_sessions"]):
        raise RuntimeError(f"Invalid BigQuery session grain: {grains}")
    evidence = {"engine": "Google BigQuery (GoogleSQL)", "raw_loads": {
        "daily": daily_load, "sessions": session_load}, "transform_job_id": transform_job.job_id,
        "grain_job_id": grain_job.job_id, "grains": grains}
    for label, filename, expected, keys in [
        ("period_risk", "03_tail_risk", pd.DataFrame([daily_expected]), []),
        ("annual_risk", "04_reconcile_annual", pd.read_csv(source/"annual_risk.csv"), ["year"]),
        ("session_metrics", "04_reconcile_sessions", pd.read_csv(source/"session_metrics.csv"), ["session"]),
    ]:
        job, rows = query(client, render(filename, project, location))
        evidence[label] = {"rows": compare(expected, rows, keys), "scanned_bytes": job.total_bytes_processed,
                           "billed_bytes": job.total_bytes_billed, "job_id": job.job_id}
        print(f"Reconciled {label}.", flush=True)
    schema = f"{project}.gold"
    evidence["benchmark"] = benchmark(client, f"{schema}.session_summary_year", schema, results["years"][-1])
    report = json.dumps(evidence, indent=2) + "\n"
    (source/"bigquery-evidence.json").write_text(report, encoding="utf-8")
    print(report, flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--location", required=True)
    parser.add_argument("--summary", type=Path, default=Path("data/local/summary"))
    args = parser.parse_args()
    run(args.project, args.location, args.summary)


if __name__ == "__main__":
    main()
