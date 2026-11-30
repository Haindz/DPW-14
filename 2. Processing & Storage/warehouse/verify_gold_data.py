#!/usr/bin/env python3
"""
CampusFlow — Layer 2: Processing & Storage
Phase 2.5: Verification Script for PostgreSQL Warehouse Gold Layer Data
Verifies:
1. Row counts for all 4 dimensions
2. Row count for fact table
3. Row count for aggregate table
4. Referential integrity between fact and dimensions (orphan check)
5. Unique transaction IDs in fact table
6. Aggregate calculations vs independent calculation from staging
7. FAILED transactions strictly excluded (0 in Gold)
8. PENDING transactions preserved
"""

import os
import psycopg2

DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
DB_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
DB_USER = os.getenv("POSTGRES_USER", "warehouse_user")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD", "warehouse_secret123")
DB_NAME = os.getenv("POSTGRES_DB", "warehouse_db")


def verify_gold():
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        dbname=DB_NAME,
    )
    cur = conn.cursor()

    print("=" * 75)
    print(" CAMPUSFLOW — POSTGRESQL WAREHOUSE GOLD DATA VERIFICATION")
    print("=" * 75)

    # 1. Dimensions Row Counts
    print("\n--- 1. DIMENSIONS ROW COUNTS ---")
    dimensions = [
        ("gold.dim_students", 5),
        ("gold.dim_canteen_stalls", 3),
        ("gold.dim_payment_methods", 3),
        ("gold.dim_date", 1),
    ]
    for table_name, expected in dimensions:
        cur.execute(f"SELECT count(*) FROM {table_name}")
        cnt = cur.fetchone()[0]
        print(f"  {table_name:<28}: {cnt} rows (Expected: {expected})")
        assert cnt == expected, f"Mismatch in {table_name}: expected {expected}, got {cnt}"

    # 2. Fact Row Count
    print("\n--- 2. FACT TABLE ROW COUNT ---")
    cur.execute("SELECT count(*) FROM gold.fct_canteen_transactions")
    fact_count = cur.fetchone()[0]
    print(f"  gold.fct_canteen_transactions : {fact_count} rows (Expected: 5)")
    assert fact_count == 5, f"Expected 5 rows in fact, got {fact_count}"

    # 3. Aggregate Table Row Count
    print("\n--- 3. AGGREGATE TABLE ROW COUNT ---")
    cur.execute("SELECT count(*) FROM gold.agg_daily_stall_revenue")
    agg_count = cur.fetchone()[0]
    print(f"  gold.agg_daily_stall_revenue  : {agg_count} rows (Expected: 3)")
    assert agg_count == 3, f"Expected 3 rows in aggregate, got {agg_count}"

    # 4. Referential Integrity Check
    print("\n--- 4. REFERENTIAL INTEGRITY (ORPHAN FOREIGN KEYS) ---")
    cur.execute("""
    SELECT 
        sum(case when s.student_key is null then 1 else 0 end) as orphan_students,
        sum(case when st.stall_key is null then 1 else 0 end) as orphan_stalls,
        sum(case when pm.payment_method_key is null then 1 else 0 end) as orphan_pm,
        sum(case when d.date_key is null then 1 else 0 end) as orphan_date
    FROM gold.fct_canteen_transactions f
    LEFT JOIN gold.dim_students s ON f.student_key = s.student_key
    LEFT JOIN gold.dim_canteen_stalls st ON f.stall_key = st.stall_key
    LEFT JOIN gold.dim_payment_methods pm ON f.payment_method_key = pm.payment_method_key
    LEFT JOIN gold.dim_date d ON f.date_key = d.date_key;
    """)
    orphans = cur.fetchone()
    print(f"  Orphan FK Count (student, stall, payment, date): {orphans}")
    assert orphans == (0, 0, 0, 0), f"Referential integrity violated! Found orphans: {orphans}"

    # 5. Unique Transaction IDs
    print("\n--- 5. FACT TRANSACTION ID UNIQUENESS ---")
    cur.execute("""
    SELECT count(transaction_id) as total_txns, count(distinct transaction_id) as distinct_txns
    FROM gold.fct_canteen_transactions;
    """)
    tot, dist = cur.fetchone()
    print(f"  Total Transactions: {tot} | Distinct Transactions: {dist}")
    assert tot == dist == 5, f"Duplicate transaction_ids in fact table! total={tot}, distinct={dist}"

    # 6. Aggregate Reconciliation vs Staging
    print("\n--- 6. AGGREGATE RECONCILIATION (GOLD VS STAGING) ---")
    cur.execute("""
    SELECT 
        agg.date_key,
        st.canteen_stall_name,
        agg.total_orders,
        agg.total_items_sold,
        agg.gross_revenue,
        agg.successful_revenue
    FROM gold.agg_daily_stall_revenue agg
    JOIN gold.dim_canteen_stalls st ON agg.stall_key = st.stall_key
    ORDER BY agg.stall_key;
    """)
    agg_rows = cur.fetchall()

    cur.execute("""
    SELECT 
        to_char(timestamp, 'YYYYMMDD')::int as date_key,
        canteen_stall_name,
        count(distinct transaction_id) as total_orders,
        sum(quantity) as total_items_sold,
        sum(total_amount) as gross_revenue,
        coalesce(sum(case when payment_status = 'SUCCESS' then total_amount else 0 end), 0) as successful_revenue
    FROM staging.stg_canteen_transactions
    GROUP BY to_char(timestamp, 'YYYYMMDD')::int, canteen_stall_id, canteen_stall_name
    ORDER BY canteen_stall_id;
    """)
    stg_rows = cur.fetchall()

    print("  Gold Aggregates:")
    for r in agg_rows:
        print(f"    Stall: {r[1]:<25} | Orders: {r[2]} | Items: {r[3]} | Gross: {r[4]} | Success: {r[5]}")

    print("  Staging Independent Calculation:")
    for r in stg_rows:
        print(f"    Stall: {r[1]:<25} | Orders: {r[2]} | Items: {r[3]} | Gross: {r[4]} | Success: {r[5]}")

    assert len(agg_rows) == len(stg_rows) == 3, "Aggregate count mismatch"
    for a, s in zip(agg_rows, stg_rows):
        assert a[0] == s[0], f"Date key mismatch: {a[0]} vs {s[0]}"
        assert a[1] == s[1], f"Stall name mismatch: {a[1]} vs {s[1]}"
        assert a[2] == s[2], f"Total orders mismatch: {a[2]} vs {s[2]}"
        assert a[3] == s[3], f"Items sold mismatch: {a[3]} vs {s[3]}"
        assert a[4] == s[4], f"Gross revenue mismatch: {a[4]} vs {s[4]}"
        assert a[5] == s[5], f"Successful revenue mismatch: {a[5]} vs {s[5]}"
    print("  PROVEN: Gold aggregate measures match independent staging calculation exactly!")

    # 7. FAILED Payment Status Excluded
    print("\n--- 7. FAILED STATUS EXCLUSION AUDIT ---")
    cur.execute("SELECT count(*) FROM gold.fct_canteen_transactions WHERE payment_status = 'FAILED'")
    failed_in_gold = cur.fetchone()[0]
    print(f"  FAILED Transactions in Gold Fact: {failed_in_gold} (Expected: 0)")
    assert failed_in_gold == 0, f"FAILED records detected in Gold: {failed_in_gold}"

    # 8. PENDING Payment Status Preserved
    print("\n--- 8. PENDING STATUS PRESERVATION AUDIT ---")
    cur.execute("SELECT transaction_id, student_key, payment_status, total_amount FROM gold.fct_canteen_transactions WHERE payment_status = 'PENDING'")
    pending_rows = cur.fetchall()
    print(f"  PENDING Transactions in Gold Fact: {len(pending_rows)} (Expected: 1)")
    for p in pending_rows:
        print(f"    ID: {p[0]} | Student Key: {p[1]} | Status: {p[2]} | Amount: {p[3]}")
    assert len(pending_rows) == 1, f"Expected 1 PENDING transaction in Gold, got {len(pending_rows)}"
    assert pending_rows[0][0] == "TXN-20261121-EXP06"

    print("\n" + "=" * 75)
    print(" ALL GOLD DATA ACCEPTANCE CRITERIA VERIFIED (PASS)")
    print("=" * 75)

    cur.close()
    conn.close()


if __name__ == "__main__":
    verify_gold()
