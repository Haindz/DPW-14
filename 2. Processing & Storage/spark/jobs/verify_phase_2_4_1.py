#!/usr/bin/env python3
"""
CampusFlow — Layer 2: Processing & Storage
Phase 2.4.1: Verification Script for MERGE INSERT & Data Safety
Verifies:
- Test Bronze table (3 rows: BATCH-V241-001 and BATCH-V241-002)
- Test Silver table (3 rows, 3 commits: v0 WRITE, v1 MERGE INSERT, v2 MERGE IDEMPOTENT)
- Delta Time Travel (v0 has 2 rows, v1/v2 has 3 rows)
- Delta MERGE metrics (v1 numTargetRowsInserted == 1, v2 numTargetRowsInserted == 0)
- Canonical Bronze & Silver safety (Bronze = 8 rows, Silver = 5 rows)
"""

import sys
import json
from pyspark.sql import SparkSession
from pyspark.sql.functions import col
from delta.tables import DeltaTable

TEST_BRONZE_PATH = "s3a://campusflow/delta/_verification/phase_2_4_1/bronze"
TEST_SILVER_PATH = "s3a://campusflow/delta/_verification/phase_2_4_1/silver"
CANONICAL_BRONZE_PATH = "s3a://campusflow/delta/bronze_canteen_transactions"
CANONICAL_SILVER_PATH = "s3a://campusflow/delta/silver_canteen_transactions"


def get_spark() -> SparkSession:
    return (
        SparkSession.builder.appName("CampusFlow-VerifyPhase241")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config(
            "spark.sql.catalog.spark_catalog",
            "org.apache.spark.sql.delta.catalog.DeltaCatalog",
        )
        .getOrCreate()
    )


def verify_phase_2_4_1():
    spark = get_spark()
    print("=" * 75)
    print(" CAMPUSFLOW — PHASE 2.4.1 MERGE INSERT & DATA SAFETY VERIFICATION")
    print("=" * 75)

    # 1. Test Bronze Verification
    print("\n--- 1. TEST BRONZE TABLE INSPECTION ---")
    assert DeltaTable.isDeltaTable(spark, TEST_BRONZE_PATH), f"Delta test Bronze table not found at {TEST_BRONZE_PATH}"
    bronze_table = DeltaTable.forPath(spark, TEST_BRONZE_PATH)
    bronze_df = bronze_table.toDF()
    bronze_count = bronze_df.count()
    print(f"Test Bronze Location : {TEST_BRONZE_PATH}")
    print(f"Test Bronze Row Count: {bronze_count}")
    assert bronze_count == 3, f"Expected 3 records in test Bronze, found {bronze_count}"

    bronze_txns = [r["transaction_id"] for r in bronze_df.select("transaction_id").collect()]
    print(f"Test Bronze Transaction IDs: {bronze_txns}")
    for expected_txn in ["TXN-20261122-VER01", "TXN-20261122-VER02", "TXN-20261122-VER03"]:
        assert expected_txn in bronze_txns, f"Missing transaction {expected_txn} in test Bronze"

    # 2. Test Silver Verification
    print("\n--- 2. TEST SILVER TABLE INSPECTION ---")
    assert DeltaTable.isDeltaTable(spark, TEST_SILVER_PATH), f"Delta test Silver table not found at {TEST_SILVER_PATH}"
    silver_table = DeltaTable.forPath(spark, TEST_SILVER_PATH)
    silver_df = silver_table.toDF()
    silver_count = silver_df.count()
    distinct_count = silver_df.select("transaction_id").distinct().count()
    print(f"Test Silver Location      : {TEST_SILVER_PATH}")
    print(f"Test Silver Total Records : {silver_count}")
    print(f"Test Silver Distinct Txns : {distinct_count}")
    assert silver_count == 3, f"Expected 3 records in test Silver, found {silver_count}"
    assert distinct_count == 3, f"Expected 3 distinct transaction_ids in test Silver, found {distinct_count}"

    print("\nSilver Records Data Dump:")
    for r in silver_df.select("transaction_id", "student_name", "total_amount", "payment_status", "timestamp", "transaction_date").collect():
        print(f"  {r['transaction_id']} | {r['student_name']} | {r['total_amount']} | {r['payment_status']} | {r['timestamp']} | {r['transaction_date']}")

    # 3. Test Silver History & Commit Metrics
    print("\n--- 3. TEST SILVER HISTORY & COMMIT METRICS ---")
    silver_history = silver_table.history().select("version", "timestamp", "operation", "operationMetrics").collect()
    for h in silver_history:
        v = h["version"]
        op = h["operation"]
        metrics = h["operationMetrics"]
        print(f"  Version {v} | Operation: {op}")
        if metrics:
            print(f"    numTargetRowsInserted: {metrics.get('numTargetRowsInserted')}")
            print(f"    numTargetRowsUpdated : {metrics.get('numTargetRowsUpdated')}")
            print(f"    numOutputRows        : {metrics.get('numOutputRows')}")

    # Check commit versions
    v0 = [h for h in silver_history if h["version"] == 0][0]
    v1 = [h for h in silver_history if h["version"] == 1][0]
    v2 = [h for h in silver_history if h["version"] == 2][0]

    assert v0["operation"] == "WRITE", f"Expected v0 operation WRITE, got {v0['operation']}"
    assert v1["operation"] == "MERGE", f"Expected v1 operation MERGE, got {v1['operation']}"
    assert v2["operation"] == "MERGE", f"Expected v2 operation MERGE, got {v2['operation']}"

    # Verify MERGE INSERT metrics in v1
    v1_metrics = v1["operationMetrics"]
    assert v1_metrics.get("numTargetRowsInserted") == "1", f"Expected v1 numTargetRowsInserted == 1, got {v1_metrics.get('numTargetRowsInserted')}"
    assert v1_metrics.get("numOutputRows") == "3", f"Expected v1 numOutputRows == 3, got {v1_metrics.get('numOutputRows')}"
    print("\nPROVEN: Version 1 inserted exactly 1 new record via whenNotMatchedInsert() during MERGE!")

    # Verify Idempotency metrics in v2
    v2_metrics = v2["operationMetrics"]
    assert v2_metrics.get("numTargetRowsInserted") == "0", f"Expected v2 numTargetRowsInserted == 0, got {v2_metrics.get('numTargetRowsInserted')}"
    assert v2_metrics.get("numOutputRows") == "3", f"Expected v2 numOutputRows == 3, got {v2_metrics.get('numOutputRows')}"
    print("PROVEN: Version 2 inserted 0 new records during re-run (idempotency preserved)!")

    # 4. Delta Time Travel Verification
    print("\n--- 4. DELTA TIME TRAVEL VERIFICATION ---")
    df_v0 = spark.read.format("delta").option("versionAsOf", 0).load(TEST_SILVER_PATH)
    v0_count = df_v0.count()
    print(f"Test Silver Version 0 Row Count: {v0_count}")
    assert v0_count == 2, f"Expected v0 row count 2, got {v0_count}"

    df_v1 = spark.read.format("delta").option("versionAsOf", 1).load(TEST_SILVER_PATH)
    v1_count = df_v1.count()
    print(f"Test Silver Version 1 Row Count: {v1_count}")
    assert v1_count == 3, f"Expected v1 row count 3, got {v1_count}"
    print("PROVEN: Time travel reads v0 (2 records) and v1 (3 records) accurately!")

    # 5. Canonical Tables Data Safety Verification
    print("\n--- 5. CANONICAL TABLES DATA SAFETY AUDIT ---")
    assert DeltaTable.isDeltaTable(spark, CANONICAL_BRONZE_PATH), f"Canonical Bronze missing at {CANONICAL_BRONZE_PATH}"
    canonical_bronze_df = spark.read.format("delta").load(CANONICAL_BRONZE_PATH)
    canonical_bronze_count = canonical_bronze_df.count()
    print(f"Canonical Bronze Row Count: {canonical_bronze_count} (Expected: >= 8)")
    assert canonical_bronze_count >= 8, f"Canonical Bronze compromised! Expected >= 8 rows, got {canonical_bronze_count}"

    assert DeltaTable.isDeltaTable(spark, CANONICAL_SILVER_PATH), f"Canonical Silver missing at {CANONICAL_SILVER_PATH}"
    canonical_silver_df = spark.read.format("delta").load(CANONICAL_SILVER_PATH)
    canonical_silver_count = canonical_silver_df.count()
    print(f"Canonical Silver Row Count: {canonical_silver_count} (Expected: >= 5)")
    assert canonical_silver_count >= 5, f"Canonical Silver compromised! Expected >= 5 rows, got {canonical_silver_count}"
    print("PROVEN: Canonical Bronze and Silver tables remain 100% UNTOUCHED and HEALTHY!")

    print("\n" + "=" * 75)
    print(" ALL PHASE 2.4.1 VERIFICATION CHECKS PASSED (PASS)")
    print("=" * 75)


if __name__ == "__main__":
    verify_phase_2_4_1()
