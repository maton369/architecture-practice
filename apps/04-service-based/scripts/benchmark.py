"""一時schemaで出勤/退勤の代表経路を計測し、性能比較と区別して保存する."""

import json
import os
from pathlib import Path
from time import perf_counter_ns

import psycopg

from workforce.attendance.service import Attendance
from workforce.common.contracts import Actor
from workforce.common.db import Database


def main() -> None:
    """fixture/KDFの初期化を計測外に置き、実PGの逐次100操作組だけを測る."""
    dsn = os.environ["TEST_DATABASE_URL"]
    if psycopg.conninfo.conninfo_to_dict(dsn).get("dbname") != "lab_test":
        raise ValueError("Benchmark requires lab_test")
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute("DROP SCHEMA IF EXISTS benchmark_case CASCADE")
        admin.execute("CREATE SCHEMA benchmark_case")
    database = Database(dsn, schema="benchmark_case")
    try:
        database.initialize()
        service = Attendance(database)
        actor = Actor("A", "a-editor", "editor")
        start = perf_counter_ns()
        for _ in range(100):
            entry = service.clock_in(actor, 1)
            service.clock_out(actor, entry.local_id, entry.version)
        elapsed = perf_counter_ns() - start
        result = {
            "iterations": 100,
            "elapsed_ns": elapsed,
            "mean_us": elapsed / 100_000,
            "scope": "sequential real PG clock-in/out; excludes HTTP/auth/setup",
        }
        directory = Path(".build/reports")
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "benchmark.json").write_text(json.dumps(result, indent=2) + "\n")
    finally:
        database.close()
        with psycopg.connect(dsn, autocommit=True) as admin:
            admin.execute("DROP SCHEMA benchmark_case CASCADE")


if __name__ == "__main__":
    main()
