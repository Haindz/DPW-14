#!/usr/bin/env python3
"""
CampusFlow — Layer 2: Processing & Storage
Phase 2.4: PySpark Delta Lake Jobs (Bronze)
Job 1: Ingest Validated Raw Transactions into Delta Bronze Table

Contract & Schema Reference:
- 01-DATA-DICTIONARY-AND-SCHEMAS.md (Section 2 & 5.1)
- 03-LAYER-2-PROCESSING-AND-STORAGE.md (Section 3.4)
- Task 2.4 (Section 5)
"""

import argparse
import os
import sys
from datetime import datetime, timezone


CANONICAL_COLUMNS = [
    "transaction_id",
    "timestamp",
    "student_id",
    "student_name",
    "campus_major",
    "canteen_stall_id",
    "canteen_stall_name",
    "item_name",
    "item_category",
    "quantity",
    "unit_price",
    "total_amount",
    "payment_method",
    "payment_status",
    "source_channel",
]

DEFAULT_BRONZE_PATH = "s3a://campusflow/delta/bronze_canteen_transactions"


def parse_args():
    parser = argparse.ArgumentParser(
        description="CampusFlow PySpark Delta Bronze Ingestion Job"
    )
    parser.add_argument(
        "--input",
        required=True,
        help="Input path to validated raw transactions (JSON or CSV file/directory, local or s3a://)",
    )
    parser.add_argument(
        "--batch-id",
        required=True,
        help="Unique identifier for the ingestion batch (e.g. BATCH-20261121-001)",
    )
    parser.add_argument(
        "--source-channel",
        default=None,
        help="Optional source channel (REST_API, CSV_BATCH, KAFKA_STREAM). Inferred if omitted.",
    )
    parser.add_argument(
        "--input-format",
        default="json",
        choices=["json", "csv", "auto"],
        help="Input data format: json or csv (default: json)",
    )
    parser.add_argument(
        "--output-path",
        default=DEFAULT_BRONZE_PATH,
        help=f"Target Delta Bronze path (default: {DEFAULT_BRONZE_PATH})",
    )
    return parser.parse_args()


def get_spark_session(batch_id: str):
    """Initialize or retrieve SparkSession with Delta Lake extensions."""
    from pyspark.sql import SparkSession
    builder = (
        SparkSession.builder.appName(f"CampusFlow-IngestToBronze-{batch_id}")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config(
            "spark.sql.catalog.spark_catalog",
            "org.apache.spark.sql.delta.catalog.DeltaCatalog",
        )
    )
    return builder.getOrCreate()


def is_batch_already_ingested(spark, bronze_path: str, batch_id: str) -> bool:
    """Check if the given batch_id has already been committed to the Delta Bronze table."""
    try:
        from delta.tables import DeltaTable
        from pyspark.sql.functions import col, lit
        if DeltaTable.isDeltaTable(spark, bronze_path):
            existing_count = (
                spark.read.format("delta")
                .load(bronze_path)
                .filter(col("_batch_id") == lit(batch_id))
                .limit(1)
                .count()
            )
            return existing_count > 0
    except Exception:
        # If path does not exist yet or table not created, batch has not been ingested
        return False
    return False


def main():
    args = parse_args()
    from pyspark.sql.functions import (
        col,
        current_timestamp,
        lit,
        coalesce,
    )
    from pyspark.sql.types import (
        DoubleType,
        IntegerType,
        StringType,
    )
    from delta.tables import DeltaTable
    print("=" * 70)
    print(" CampusFlow — PySpark Job: Ingest To Bronze (Delta Lake)")
    print("=" * 70)
    print(f" Input Path     : {args.input}")
    print(f" Batch ID       : {args.batch_id}")
    print(f" Source Channel : {args.source_channel}")
    print(f" Input Format   : {args.input_format}")
    print(f" Output Path    : {args.output_path}")
    print("=" * 70)

    spark = get_spark_session(args.batch_id)

    # 1. Idempotency Check
    print("\n[Step 1/4] Checking Delta Bronze idempotency...")
    if is_batch_already_ingested(spark, args.output_path, args.batch_id):
        print(f" IDEMPOTENCY TRIGGERED: Batch '{args.batch_id}' has already been ingested into {args.output_path}.")
        print(" Skipping duplicate append to guarantee idempotent ingestion.")
        print(" Job finished successfully with exit code 0.")
        return 0

    print(" Batch ID has not been ingested. Proceeding with raw data read...")

    # 2. Read Input Data
    print("\n[Step 2/4] Reading validated input data...")
    input_format = args.input_format
    if input_format == "auto":
        input_format = "csv" if args.input.lower().endswith(".csv") else "json"

    if input_format == "csv":
        df = (
            spark.read.option("header", "true")
            .option("inferSchema", "true")
            .csv(args.input)
        )
    else:
        # Default JSON (supports multiline JSON array, single JSON object, or JSON lines)
        df = spark.read.option("multiline", "true").json(args.input)

    input_count = df.count()
    print(f" Successfully loaded {input_count} records from '{args.input}'.")
    if input_count == 0:
        print(" Input contains 0 records. Nothing to ingest.")
        return 0

    # 3. Canonical Schema Alignment & Audit Metadata Enrichment
    print("\n[Step 3/4] Aligning canonical schema and enriching audit metadata...")
    # Verify canonical columns exist or fill nulls
    for col_name in CANONICAL_COLUMNS:
        if col_name not in df.columns:
            df = df.withColumn(col_name, lit(None).cast(StringType()))

    # Ensure quantity is integer, prices are numeric
    df = (
        df.withColumn("quantity", col("quantity").cast(IntegerType()))
        .withColumn("unit_price", col("unit_price").cast(DoubleType()))
        .withColumn("total_amount", col("total_amount").cast(DoubleType()))
    )

    # Inferred source channel fallback
    source_channel_val = args.source_channel
    if source_channel_val:
        channel_expr = lit(source_channel_val)
    else:
        channel_expr = coalesce(col("source_channel"), lit("UNKNOWN"))

    raw_file_name = os.path.basename(args.input)

    # Enrich audit metadata
    enriched_df = (
        df.withColumn("_ingested_at", current_timestamp())
        .withColumn("_source_channel", channel_expr)
        .withColumn("_raw_source_file", lit(raw_file_name))
        .withColumn("_batch_id", lit(args.batch_id))
        .withColumn("_pipeline_batch_id", lit(args.batch_id))  # Fulfills Data Dictionary metadata
    )

    # Reorder columns: Canonical 15 fields first, then audit metadata
    audit_cols = [
        "_ingested_at",
        "_source_channel",
        "_raw_source_file",
        "_batch_id",
        "_pipeline_batch_id",
    ]
    final_cols = CANONICAL_COLUMNS + audit_cols
    enriched_df = enriched_df.select(*final_cols)

    # 4. Append to Delta Bronze Table
    print(f"\n[Step 4/4] Appending {input_count} records to Delta Bronze table at '{args.output_path}'...")
    (
        enriched_df.write.format("delta")
        .mode("append")
        .save(args.output_path)
    )

    print(" Ingestion append committed successfully.")

    # Verification read
    bronze_table = DeltaTable.forPath(spark, args.output_path)
    current_total = bronze_table.toDF().count()
    print(f" Current total rows in Delta Bronze: {current_total}")
    print("=" * 70)
    print(" JOB COMPLETED: ingest_to_bronze.py finished successfully (0)")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(main())
