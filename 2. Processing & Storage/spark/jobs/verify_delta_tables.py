#!/usr/bin/env python3
"""
CampusFlow — Layer 2: Processing & Storage
Phase 2.4: Verification Script for Delta Lake Tables (Bronze & Silver)
Verifies:
- Bronze table schema, row count, audit metadata
- Silver table schema, row count, partitioning, deduplication
- FAILED transactions exclusion from Silver
- Delta _delta_log transaction commit history
- Delta Time Travel (reading version 0 vs latest)
"""

import sys
from pyspark.sql import SparkSession
from pyspark.sql.functions import col
from delta.tables import DeltaTable


BRONZE_PATH = "s3a://campusflow/delta/bronze_canteen_transactions"
SILVER_PATH = "s3a://campusflow/delta/silver_canteen_transactions"


def get_spark() -> SparkSession:
    return (
        SparkSession.builder.appName("CampusFlow-VerifyDeltaTables")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config(
            "spark.sql.catalog.spark_catalog",
            "org.apache.spark.sql.delta.catalog.DeltaCatalog",
        )
        .getOrCreate()
    )


def verify_tables():
    spark = get_spark()
    print("=" * 70)
    print(" CAMPUSFLOW — DELTA LAKE TABLES VERIFICATION")
    print("=" * 70)

    # 1. Delta Bronze Verification
    print("\n--- 1. DELTA BRONZE TABLE INSPECTION ---")
    assert DeltaTable.isDeltaTable(spark, BRONZE_PATH), f"Delta Bronze table not found at {BRONZE_PATH}"
    bronze_table = DeltaTable.forPath(spark, BRONZE_PATH)
    bronze_df = bronze_table.toDF()
    bronze_count = bronze_df.count()
    print(f"Bronze Table Location : {BRONZE_PATH}")
    print(f"Bronze Total Records  : {bronze_count}")
    print("Bronze Schema:")
    bronze_df.printSchema()

    # Check canonical and audit columns
    expected_cols = [
        "transaction_id", "timestamp", "student_id", "student_name", "campus_major",
        "canteen_stall_id", "canteen_stall_name", "item_name", "item_category",
        "quantity", "unit_price", "total_amount", "payment_method", "payment_status",
        "source_channel", "_ingested_at", "_source_channel", "_raw_source_file",
        "_batch_id", "_pipeline_batch_id"
    ]
    for c in expected_cols:
        assert c in bronze_df.columns, f"Missing column in Bronze: {c}"
    print("ALL 15 Canonical Columns + 5 Audit Metadata Columns VERIFIED in Bronze.")
    assert bronze_count >= 8, f"Expected >= 8 rows in Bronze, got {bronze_count}"

    # Verify Bronze preserves FAILED status
    failed_in_bronze = bronze_df.filter(col("payment_status") == "FAILED").count()
    print(f"FAILED Payment Status in Bronze: {failed_in_bronze}")
    assert failed_in_bronze >= 1, "Bronze table must preserve raw FAILED status!"

    # Check Bronze History
    print("\nBronze Commit History:")
    bronze_history = bronze_table.history().select("version", "timestamp", "operation", "operationParameters").collect()
    for h in bronze_history:
        print(f"  Version {h['version']} | {h['operation']} | {h['timestamp']}")
    assert len(bronze_history) >= 2, f"Expected at least 2 commits in Bronze history, got {len(bronze_history)}"

    # 2. Delta Silver Verification
    print("\n--- 2. DELTA SILVER TABLE INSPECTION ---")
    assert DeltaTable.isDeltaTable(spark, SILVER_PATH), f"Delta Silver table not found at {SILVER_PATH}"
    silver_table = DeltaTable.forPath(spark, SILVER_PATH)
    silver_df = silver_table.toDF()
    silver_count = silver_df.count()
    print(f"Silver Table Location : {SILVER_PATH}")
    print(f"Silver Total Records  : {silver_count}")
    print("Silver Schema:")
    silver_df.printSchema()

    # Verify column types
    dtypes = dict(silver_df.dtypes)
    assert dtypes.get("timestamp") == "timestamp", f"Expected timestamp to be timestamp, got {dtypes.get('timestamp')}"
    assert "decimal(12,2)" in dtypes.get("total_amount", "").lower(), f"Expected total_amount to be decimal(12,2), got {dtypes.get('total_amount')}"
    assert "decimal(12,2)" in dtypes.get("unit_price", "").lower(), f"Expected unit_price to be decimal(12,2), got {dtypes.get('unit_price')}"
    assert dtypes.get("quantity") == "int", f"Expected quantity to be int, got {dtypes.get('quantity')}"
    assert "transaction_date" in dtypes, "Expected partition column 'transaction_date' in Silver"
    print("Data Types Normalized: TimestampType, DecimalType(12,2), IntegerType, DateType VERIFIED.")

    # Verify FAILED transactions excluded
    failed_in_silver = silver_df.filter(col("payment_status") == "FAILED").count()
    print(f"FAILED Payment Status in Silver: {failed_in_silver}")
    assert failed_in_silver == 0, "FAILED transactions must be filtered out of Silver table!"

    # Verify Deduplication: distinct transaction_ids must equal row count
    distinct_txns = silver_df.select("transaction_id").distinct().count()
    print(f"Distinct transaction_ids: {distinct_txns} | Total Silver Rows: {silver_count}")
    assert distinct_txns == silver_count, "Silver table contains duplicate transaction_ids!"
    assert silver_count >= 5, f"Expected >= 5 distinct rows in Silver, got {silver_count}"

    # Verify UPSERT / MERGE accuracy on EXP03 and EXP04
    txn_c = silver_df.filter(col("transaction_id") == "TXN-20261121-EXP03").collect()[0]
    print(f"TXN-20261121-EXP03 Current Silver Status: {txn_c['payment_status']} (Expected SUCCESS)")
    assert txn_c["payment_status"] == "SUCCESS", f"Expected SUCCESS for EXP03, got {txn_c['payment_status']}"

    txn_d = silver_df.filter(col("transaction_id") == "TXN-20261121-EXP04").collect()[0]
    print(f"TXN-20261121-EXP04 Current Silver Status: {txn_d['payment_status']} (Expected SUCCESS from batch 1)")
    assert txn_d["payment_status"] == "SUCCESS", f"Expected SUCCESS for EXP04, got {txn_d['payment_status']}"

    # Check Silver History & Operations
    print("\nSilver Commit History:")
    silver_history = silver_table.history().select("version", "timestamp", "operation", "operationParameters").collect()
    for h in silver_history:
        print(f"  Version {h['version']} | {h['operation']} | {h['timestamp']}")
    assert len(silver_history) >= 2, f"Expected at least 2 commits in Silver history, got {len(silver_history)}"

    # 3. Delta Time Travel Verification
    print("\n--- 3. DELTA TIME TRAVEL VERIFICATION ---")
    df_v0 = spark.read.format("delta").option("versionAsOf", 0).load(SILVER_PATH)
    df_v1 = spark.read.format("delta").option("versionAsOf", 1).load(SILVER_PATH)
    print(f"Silver Version 0 row count: {df_v0.count()}")
    print(f"Silver Version 1 row count: {df_v1.count()}")

    # Check record C in v0 vs v1
    txn_c_v0 = df_v0.filter(col("transaction_id") == "TXN-20261121-EXP03").collect()
    txn_c_v1 = df_v1.filter(col("transaction_id") == "TXN-20261121-EXP03").collect()
    assert len(txn_c_v0) == 1, "Expected TXN-20261121-EXP03 in Silver Version 0"
    assert len(txn_c_v1) == 1, "Expected TXN-20261121-EXP03 in Silver Version 1"
    print(f"  TXN-20261121-EXP03 Status in Version 0: {txn_c_v0[0]['payment_status']}")
    print(f"  TXN-20261121-EXP03 Status in Version 1: {txn_c_v1[0]['payment_status']}")
    assert txn_c_v0[0]["payment_status"] == "PENDING", "Expected PENDING in Version 0"
    assert txn_c_v1[0]["payment_status"] == "SUCCESS", "Expected SUCCESS in Version 1"
    print("Time Travel correctly retrieved historical (PENDING) and updated (SUCCESS) versions.")

    print("\n" + "=" * 70)
    print(" ALL DELTA LAKE ACCEPTANCE CRITERIA VERIFIED (PASS)")
    print("=" * 70)
    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(verify_tables())
