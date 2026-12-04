#!/usr/bin/env python3
"""
CampusFlow — Layer 2: Processing & Storage
Phase 2.5: PySpark Job — Load Silver Delta Table to PostgreSQL Warehouse Staging
Reads canonical Delta Silver table and performs idempotent upsert into staging.stg_canteen_transactions.
"""

import argparse
import re
import sys
import uuid


def parse_args():
    parser = argparse.ArgumentParser(
        description="CampusFlow — Load Silver Delta Table to PostgreSQL Warehouse Staging"
    )
    parser.add_argument(
        "--silver-path",
        type=str,
        default="s3a://campusflow/delta/silver_canteen_transactions",
        help="Path to the Silver Delta Lake table",
    )
    parser.add_argument(
        "--target-table",
        type=str,
        default="staging.stg_canteen_transactions",
        help="Target PostgreSQL table name in format schema.table",
    )
    parser.add_argument(
        "--db-host",
        type=str,
        default="postgres",
        help="PostgreSQL host (Docker internal or reachable network name)",
    )
    parser.add_argument(
        "--db-port",
        type=str,
        default="5432",
        help="PostgreSQL port",
    )
    parser.add_argument(
        "--db-name",
        type=str,
        default="warehouse_db",
        help="PostgreSQL database name",
    )
    parser.add_argument(
        "--db-user",
        type=str,
        default="warehouse_user",
        help="PostgreSQL user name",
    )
    parser.add_argument(
        "--db-password",
        type=str,
        default="warehouse_secret123",
        help="PostgreSQL user password",
    )
    parser.add_argument(
        "--temp-suffix",
        type=str,
        default="",
        help="Optional batch suffix for unique PostgreSQL temp staging table",
    )
    parser.add_argument(
        "--reset-staging",
        action="store_true",
        help="Truncate target staging table before upsert (disallowed on warehouse_db)",
    )
    return parser.parse_args()


def get_spark(app_name="CampusFlow-LoadSilverToWarehouse"):
    from pyspark.sql import SparkSession
    return (
        SparkSession.builder.appName(app_name)
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config(
            "spark.sql.catalog.spark_catalog",
            "org.apache.spark.sql.delta.catalog.DeltaCatalog",
        )
        .getOrCreate()
    )


def load_silver_to_staging(args):
    from pyspark.sql.functions import col
    from delta.tables import DeltaTable

    print("=" * 75)
    print(" CampusFlow — PySpark Job: Load Silver to PostgreSQL Warehouse Staging")
    print("=" * 75)
    print(f" Silver Source Path : {args.silver_path}")
    print(f" Target Table       : {args.target_table}")
    print(f" Target Warehouse   : {args.db_host}:{args.db_port}/{args.db_name}")
    print("=" * 75)

    spark = get_spark()

    # 1. Verify and read Silver Delta table
    if not DeltaTable.isDeltaTable(spark, args.silver_path):
        print(f"ERROR: Target Silver path {args.silver_path} is not a valid Delta table!")
        sys.exit(1)

    silver_df = spark.read.format("delta").load(args.silver_path)
    source_row_count = silver_df.count()
    print(f"\n[1/4] Successfully read Delta Silver table. Source rows: {source_row_count}")

    if source_row_count == 0:
        print("WARNING: Silver table is empty. Nothing to load.")
        sys.exit(0)

    # 2. Schema alignment and column selection
    expected_cols = [
        "transaction_id", "timestamp", "student_id", "student_name", "campus_major",
        "canteen_stall_id", "canteen_stall_name", "item_name", "item_category",
        "quantity", "unit_price", "total_amount", "payment_method", "payment_status",
        "source_channel", "_ingested_at", "_source_channel", "_raw_source_file",
        "_batch_id", "_pipeline_batch_id", "transaction_date"
    ]
    
    # Filter available columns and cast properly
    select_exprs = []
    for c in expected_cols:
        if c in silver_df.columns:
            select_exprs.append(col(c))
        else:
            print(f"Notice: Column {c} missing from Silver table, will default to NULL")

    clean_df = silver_df.select(*select_exprs)

    # 3. Write via JDBC to unique batch-scoped staging temporary table
    jdbc_url = f"jdbc:postgresql://{args.db_host}:{args.db_port}/{args.db_name}"
    raw_suffix = args.temp_suffix or uuid.uuid4().hex[:8]
    safe_suffix = re.sub(r"[^a-zA-Z0-9_]", "_", raw_suffix)[:40]
    temp_table = f"staging.stg_tmp_{safe_suffix}"

    if args.reset_staging and args.db_name == "warehouse_db":
        raise RuntimeError("Safety guard: refusing --reset-staging on protected production warehouse_db")

    print(f"\n[2/4] Writing {source_row_count} records to temporary staging table '{temp_table}' via JDBC...")
    clean_df.write.format("jdbc") \
        .option("url", jdbc_url) \
        .option("dbtable", temp_table) \
        .option("user", args.db_user) \
        .option("password", args.db_password) \
        .option("driver", "org.postgresql.Driver") \
        .mode("overwrite") \
        .save()

    print(f"[3/4] Successfully staged data into '{temp_table}'. Executing idempotent UPSERT into '{args.target_table}'...")

    # 4. Perform atomic UPSERT using PostgreSQL Driver in JVM (already registered by Spark JDBC write)
    conn = spark._jvm.java.sql.DriverManager.getConnection(jdbc_url, args.db_user, args.db_password)
    stmt = conn.createStatement()
    if args.reset_staging:
        stmt.execute(f"TRUNCATE TABLE {args.target_table};")
        print(f"Truncated isolated experiment staging table {args.target_table} in {args.db_name}.")

    # Query target row count before
    rs_before = stmt.executeQuery(f"SELECT COUNT(*) FROM {args.target_table}")
    rs_before.next()
    target_count_before = rs_before.getInt(1)

    upsert_sql = f"""
    INSERT INTO {args.target_table} (
        transaction_id, timestamp, student_id, student_name, campus_major,
        canteen_stall_id, canteen_stall_name, item_name, item_category,
        quantity, unit_price, total_amount, payment_method, payment_status,
        source_channel, _ingested_at, _source_channel, _raw_source_file,
        _batch_id, _pipeline_batch_id, transaction_date
    )
    SELECT
        transaction_id, timestamp, student_id, student_name, campus_major,
        canteen_stall_id, canteen_stall_name, item_name, item_category,
        quantity, unit_price, total_amount, payment_method, payment_status,
        source_channel, _ingested_at, _source_channel, _raw_source_file,
        _batch_id, _pipeline_batch_id, transaction_date
    FROM {temp_table}
    ON CONFLICT (transaction_id) DO UPDATE SET
        timestamp = EXCLUDED.timestamp,
        student_id = EXCLUDED.student_id,
        student_name = EXCLUDED.student_name,
        campus_major = EXCLUDED.campus_major,
        canteen_stall_id = EXCLUDED.canteen_stall_id,
        canteen_stall_name = EXCLUDED.canteen_stall_name,
        item_name = EXCLUDED.item_name,
        item_category = EXCLUDED.item_category,
        quantity = EXCLUDED.quantity,
        unit_price = EXCLUDED.unit_price,
        total_amount = EXCLUDED.total_amount,
        payment_method = EXCLUDED.payment_method,
        payment_status = EXCLUDED.payment_status,
        source_channel = EXCLUDED.source_channel,
        _ingested_at = EXCLUDED._ingested_at,
        _source_channel = EXCLUDED._source_channel,
        _raw_source_file = EXCLUDED._raw_source_file,
        _batch_id = EXCLUDED._batch_id,
        _pipeline_batch_id = EXCLUDED._pipeline_batch_id,
        transaction_date = EXCLUDED.transaction_date;
    """
    stmt.execute(upsert_sql)

    # Clean up temporary staging table
    stmt.execute(f"DROP TABLE IF EXISTS {temp_table};")

    # Query target row count after
    rs_after = stmt.executeQuery(f"SELECT COUNT(*) FROM {args.target_table}")
    rs_after.next()
    target_count_after = rs_after.getInt(1)

    stmt.close()
    conn.close()

    print("\n[4/4] Idempotent UPSERT Completed Successfully!")
    print("=" * 75)
    print(" EXECUTION METRICS SUMMARY:")
    print(f"   Source Silver Rows Read : {source_row_count}")
    print(f"   Rows Staged             : {source_row_count}")
    print(f"   Target Rows Before Load : {target_count_before}")
    print(f"   Target Rows After Load  : {target_count_after}")
    print(f"   Net New Rows Inserted   : {target_count_after - target_count_before}")
    print("   Execution Status        : SUCCESS (0)")
    print("=" * 75)


if __name__ == "__main__":
    args = parse_args()
    load_silver_to_staging(args)
