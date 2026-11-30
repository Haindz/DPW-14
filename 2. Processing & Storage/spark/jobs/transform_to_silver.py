#!/usr/bin/env python3
"""
CampusFlow — Layer 2: Processing & Storage
Phase 2.4: PySpark Delta Lake Jobs (Silver)
Job 2: Transform Delta Bronze into Cleaned, Deduplicated, Partitioned Delta Silver Table

Contract & Schema Reference:
- 01-DATA-DICTIONARY-AND-SCHEMAS.md (Section 2 & 5.2)
- 03-LAYER-2-PROCESSING-AND-STORAGE.md (Section 3.4)
- Task 2.4 (Section 6)
"""

import argparse
import sys
from datetime import datetime, timezone


DEFAULT_BRONZE_PATH = "s3a://campusflow/delta/bronze_canteen_transactions"
DEFAULT_SILVER_PATH = "s3a://campusflow/delta/silver_canteen_transactions"


def parse_args():
    parser = argparse.ArgumentParser(
        description="CampusFlow PySpark Delta Silver Transformation Job"
    )
    parser.add_argument(
        "--bronze-path",
        default=DEFAULT_BRONZE_PATH,
        help=f"Source Delta Bronze table path (default: {DEFAULT_BRONZE_PATH})",
    )
    parser.add_argument(
        "--silver-path",
        default=DEFAULT_SILVER_PATH,
        help=f"Target Delta Silver table path (default: {DEFAULT_SILVER_PATH})",
    )
    return parser.parse_args()


def get_spark_session():
    """Initialize or retrieve SparkSession with Delta Lake extensions."""
    from pyspark.sql import SparkSession
    builder = (
        SparkSession.builder.appName("CampusFlow-TransformToSilver")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config(
            "spark.sql.catalog.spark_catalog",
            "org.apache.spark.sql.delta.catalog.DeltaCatalog",
        )
    )
    return builder.getOrCreate()


def main():
    args = parse_args()
    from pyspark.sql import Window
    from pyspark.sql.functions import (
        col,
        current_timestamp,
        row_number,
        to_date,
        to_timestamp,
    )
    from pyspark.sql.types import (
        DecimalType,
        IntegerType,
        StringType,
        TimestampType,
    )
    from delta.tables import DeltaTable
    print("=" * 70)
    print(" CampusFlow — PySpark Job: Transform To Silver (Delta Lake)")
    print("=" * 70)
    print(f" Bronze Path : {args.bronze-path if hasattr(args, 'bronze-path') else args.bronze_path}")
    print(f" Silver Path : {args.silver-path if hasattr(args, 'silver-path') else args.silver_path}")
    print("=" * 70)

    bronze_path = args.bronze_path
    silver_path = args.silver_path

    spark = get_spark_session()

    # 1. Read Bronze Table
    print("\n[Step 1/5] Reading Delta Bronze table...")
    if not DeltaTable.isDeltaTable(spark, bronze_path):
        print(f" ERROR: Delta Bronze table not found at '{bronze_path}'!")
        return 1

    bronze_df = spark.read.format("delta").load(bronze_path)
    total_bronze_rows = bronze_df.count()
    print(f" Successfully loaded {total_bronze_rows} records from Bronze table.")
    if total_bronze_rows == 0:
        print(" Delta Bronze table is empty. Nothing to transform.")
        return 0

    # 2. Filter FAILED Transactions
    print("\n[Step 2/5] Filtering out failed transactions (payment_status != 'FAILED')...")
    filtered_df = bronze_df.filter(col("payment_status") != "FAILED")
    passed_filter_count = filtered_df.count()
    failed_count = total_bronze_rows - passed_filter_count
    print(f" Filtered out {failed_count} FAILED transactions. Retained {passed_filter_count} valid transactions.")

    # 3. Type Normalization & Partition Column Creation
    print("\n[Step 3/5] Normalizing data types and deriving partition date...")
    # Canonical types:
    # timestamp -> TimestampType
    # total_amount -> DecimalType(12, 2)
    # unit_price -> DecimalType(12, 2)
    # quantity -> IntegerType
    # transaction_date -> date(timestamp)
    normalized_df = (
        filtered_df
        .withColumn("timestamp", to_timestamp(col("timestamp")))
        .withColumn("total_amount", col("total_amount").cast(DecimalType(12, 2)))
        .withColumn("unit_price", col("unit_price").cast(DecimalType(12, 2)))
        .withColumn("quantity", col("quantity").cast(IntegerType()))
        .withColumn("transaction_date", to_date(col("timestamp")))
        .withColumn("_silver_processed_at", current_timestamp())
    )

    # 4. Deterministic Deduplication
    print("\n[Step 4/5] Performing deterministic deduplication on transaction_id...")
    # Rule: If multiple versions exist for the same transaction_id, pick the one with the latest timestamp.
    # Secondary order by _ingested_at to break ties deterministically.
    window_spec = Window.partitionBy("transaction_id").orderBy(
        col("timestamp").desc(),
        col("_ingested_at").desc(),
    )
    deduped_df = (
        normalized_df
        .withColumn("_row_num", row_number().over(window_spec))
        .filter(col("_row_num") == 1)
        .drop("_row_num")
    )

    deduped_count = deduped_df.count()
    duplicates_removed = passed_filter_count - deduped_count
    print(f" Deduplication result: {deduped_count} distinct transactions ({duplicates_removed} duplicate versions eliminated).")

    # 5. Delta MERGE / UPSERT into Silver Table
    print(f"\n[Step 5/5] Merging into Delta Silver table at '{silver_path}'...")
    silver_exists = DeltaTable.isDeltaTable(spark, silver_path)

    if not silver_exists:
        print(" Delta Silver table does not exist. Initializing partitioned Delta table...")
        (
            deduped_df.write.format("delta")
            .partitionBy("transaction_date")
            .mode("overwrite")
            .save(silver_path)
        )
        print(" Initial Delta Silver table created successfully.")
    else:
        print(" Delta Silver table exists. Executing Delta Lake MERGE / UPSERT...")
        silver_table = DeltaTable.forPath(spark, silver_path)

        # Match columns: all columns except transaction_id and transaction_date
        update_cols = [
            c for c in deduped_df.columns
            if c not in ("transaction_id", "transaction_date")
        ]
        update_set = {c: f"source.{c}" for c in update_cols}
        insert_set = {c: f"source.{c}" for c in deduped_df.columns}

        (
            silver_table.alias("target")
            .merge(
                source=deduped_df.alias("source"),
                condition="target.transaction_id = source.transaction_id",
            )
            .whenMatchedUpdate(
                condition="source.timestamp >= target.timestamp",
                set=update_set,
            )
            .whenNotMatchedInsert(
                values=insert_set,
            )
            .execute()
        )
        print(" Delta MERGE / UPSERT completed successfully.")

    # Read verification and metrics
    silver_table = DeltaTable.forPath(spark, silver_path)
    final_silver_df = silver_table.toDF()
    final_silver_count = final_silver_df.count()

    print("\n" + "=" * 70)
    print(" SUMMARY METRICS — TRANSFORM TO SILVER")
    print("=" * 70)
    print(f" Total Input Bronze Rows    : {total_bronze_rows}")
    print(f" Filtered FAILED Rows       : {failed_count}")
    print(f" Candidate Rows for Silver  : {passed_filter_count}")
    print(f" Duplicate Rows Eliminated  : {duplicates_removed}")
    print(f" Distinct Transactions      : {deduped_count}")
    print(f" Total Rows in Silver Table : {final_silver_count}")

    # Inspect Delta history version
    history_df = silver_table.history(1)
    if history_df.count() > 0:
        latest_version = history_df.select("version", "operation", "timestamp").collect()[0]
        print(f" Latest Silver Version      : {latest_version['version']} ({latest_version['operation']})")
    print("=" * 70)
    print(" JOB COMPLETED: transform_to_silver.py finished successfully (0)")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(main())
