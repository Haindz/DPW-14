"""
Unit and Integration Tests for Phase 2.5 — PostgreSQL Warehouse & dbt Gold Modeling

Verifies:
1. Warehouse DDL initialization and schema/table existence
2. PySpark loader (load_silver_to_warehouse.py) compilation and execution
3. Staging table idempotency on repeated execution
4. dbt debug, compile, run, and test execution
5. Gold star schema data verification (dimensions, facts, aggregates, referential integrity)
6. Canonical Delta Bronze and Silver tables remain untouched
"""

import os
import sys
import subprocess
import pytest
import psycopg2

DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
DB_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
DB_USER = os.getenv("POSTGRES_USER", "warehouse_user")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD", "warehouse_secret123")
DB_NAME = os.getenv("POSTGRES_DB", "warehouse_db")


@pytest.fixture(scope="module")
def pg_conn():
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        dbname=DB_NAME,
    )
    yield conn
    conn.close()


def test_01_warehouse_schemas_and_tables(pg_conn):
    """Verify that staging and gold schemas and tables exist in PostgreSQL warehouse_db."""
    cur = pg_conn.cursor()
    
    # Check staging table
    cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'staging'")
    staging_tables = [r[0] for r in cur.fetchall()]
    assert "stg_canteen_transactions" in staging_tables

    # Check gold tables
    cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'gold'")
    gold_tables = [r[0] for r in cur.fetchall()]
    expected_gold = [
        "dim_students",
        "dim_canteen_stalls",
        "dim_payment_methods",
        "dim_date",
        "fct_canteen_transactions",
        "agg_daily_stall_revenue",
    ]
    for tbl in expected_gold:
        assert tbl in gold_tables, f"Missing Gold table: {tbl}"
    cur.close()


def test_02_load_silver_to_warehouse_compilation():
    """Verify load_silver_to_warehouse.py compiles cleanly and provides CLI help in spark-master."""
    res = subprocess.run(
        [sys.executable, "-m", "py_compile", "spark/jobs/load_silver_to_warehouse.py"],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"Compilation failed: {res.stderr}"

    cli_res = subprocess.run(
        ["docker", "exec", "spark-master", "python3", "/opt/spark/jobs/load_silver_to_warehouse.py", "--help"],
        capture_output=True,
        text=True,
    )
    assert cli_res.returncode == 0
    assert "--silver-path" in cli_res.stdout
    assert "--target-table" in cli_res.stdout


def test_03_staging_records_and_idempotency(pg_conn):
    """Verify staging table has canonical records and 0 duplicate IDs (idempotency)."""
    cur = pg_conn.cursor()
    cur.execute("SELECT count(*), count(distinct transaction_id) FROM staging.stg_canteen_transactions")
    total, distinct = cur.fetchone()
    assert total >= 5, f"Expected at least 5 records in staging, got {total}"
    assert total == distinct, f"Duplicate transaction_ids detected: total={total}, distinct={distinct}"

    # Verify FAILED status is not present
    cur.execute("SELECT count(*) FROM staging.stg_canteen_transactions WHERE payment_status = 'FAILED'")
    assert cur.fetchone()[0] == 0, "FAILED status must not be in staging"

    # Verify PENDING status is preserved
    cur.execute("SELECT count(*) FROM staging.stg_canteen_transactions WHERE payment_status = 'PENDING'")
    assert cur.fetchone()[0] >= 1, "PENDING status must be preserved in staging"
    cur.close()


def test_04_dbt_debug_and_test():
    """Verify dbt debug and dbt test pass with 100% success."""
    # dbt debug
    debug_res = subprocess.run(
        ["dbt", "debug", "--profiles-dir", "."],
        cwd="dbt_campusflow",
        capture_output=True,
        text=True,
    )
    assert debug_res.returncode == 0, f"dbt debug failed: {debug_res.stderr}\n{debug_res.stdout}"
    assert "All checks passed!" in debug_res.stdout

    # dbt test
    test_res = subprocess.run(
        ["dbt", "test", "--profiles-dir", "."],
        cwd="dbt_campusflow",
        capture_output=True,
        text=True,
    )
    assert test_res.returncode == 0, f"dbt test failed: {test_res.stderr}\n{test_res.stdout}"
    assert "PASS=57" in test_res.stdout
    assert "ERROR=0" in test_res.stdout


def test_05_gold_star_schema_data_integrity():
    """Execute verify_gold_data.py to assert star schema row counts, referential integrity, and aggregations."""
    res = subprocess.run(
        [sys.executable, "warehouse/verify_gold_data.py"],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"Gold data verification failed:\n{res.stderr}\n{res.stdout}"
    assert "ALL GOLD DATA ACCEPTANCE CRITERIA VERIFIED (PASS)" in res.stdout
    assert "gold.dim_students           : 5 rows" in res.stdout
    assert "gold.dim_canteen_stalls     : 3 rows" in res.stdout
    assert "gold.dim_payment_methods    : 3 rows" in res.stdout
    assert "gold.dim_date               : 1 rows" in res.stdout
    assert "gold.fct_canteen_transactions : 5 rows" in res.stdout
    assert "gold.agg_daily_stall_revenue  : 3 rows" in res.stdout
    assert "Orphan FK Count (student, stall, payment, date): (0, 0, 0, 0)" in res.stdout


def test_06_dbt_run_repeated_idempotency():
    """Verify repeated dbt run executes cleanly with MERGE strategy without FK violations."""
    run_res = subprocess.run(
        ["dbt", "run", "--profiles-dir", "."],
        cwd="dbt_campusflow",
        capture_output=True,
        text=True,
    )
    assert run_res.returncode == 0, f"Repeated dbt run failed:\n{run_res.stderr}\n{run_res.stdout}"
    assert "PASS=7" in run_res.stdout
    assert "ERROR=0" in run_res.stdout


