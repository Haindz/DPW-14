# CampusFlow — Final Acceptance Evidence Index

**Project:** CampusFlow — End-to-End Distributed Data Processing Platform  
**Document ID:** EVD-001  
**Version:** 1.0.0 (Production Verified)  
**Last Updated:** 2026-11-24  

---

## 1. Acceptance Verification Summary

Indeks ini memetakan seluruh kriteria penerimaan teknis (*Acceptance Criteria*) terhadap bukti eksekusi faktual (*actual execution artifacts*) yang dihasilkan selama pelaksanaan **Step 5 (Task 5.0 — 5.8)** dan diverifikasi pada **Step 6**:

| Acceptance Criteria (AC) | Deskripsi Kriteria | Target Verifikasi | Bukti Faktual Aktual | Status |
|:---:|---|---|---|:---:|
| **AC-01** | Multi-Channel Ingestion | REST (50) + CSV (50) + Kafka (100) | MinIO S3 raw objects & XCom ingestion metadata | **PASS** |
| **AC-02** | Schema Contract & Quarantining | Pydantic Canonical Validation | 200 Valid, 0 Quarantined, Error Rate 0.00% | **PASS** |
| **AC-03** | Bronze Delta Lake Ingestion | Append-only raw tabular ingestion | Delta Commit v7 (`00000000000000000007.json`, +200 rows) | **PASS** |
| **AC-04** | Silver Deduplication & MERGE | ACID MERGE on `transaction_id` | Delta Commit v9 (`00000000000000000009.json`, 193 updated, 45 inserted, total 238 rows) | **PASS** |
| **AC-05** | Warehouse Staging Load | JDBC Load to PostgreSQL Staging | `staging.stg_canteen_transactions` = 238 records | **PASS** |
| **AC-06** | dbt Star-Schema Transformation | 6 incremental models + 1 view model | `dbt run` output: PASS=7 WARN=0 ERROR=0 (23.71s) | **PASS** |
| **AC-07** | Data Quality Test Assertions | 57 automated tests across schema | `dbt test` output: PASS=57 WARN=0 ERROR=0 (3.45s) | **PASS** |
| **AC-08** | Referential Integrity (Star Schema)| Foreign keys Fact $\rightarrow$ Dims | 238/238 matched on students, stalls, date, payment (0 orphan records) | **PASS** |
| **AC-09** | Business Metrics Aggregation | Aggregated revenue across stalls | `gold.agg_daily_stall_revenue` = 5 rows, Rp 3.985.000,00 net revenue | **PASS** |
| **AC-10** | End-to-End Orchestration | Airflow DAG Run status & state machine | DagRun `manual__2026-11-24T03:42:22.736232+00:00` state = `success` (310.05s) | **PASS** |
| **AC-11** | CI/CD Automated Deployment | Gitea Actions & act_runner | Workflow Run #7: 4/4 jobs passed (`lint`, `unit-tests`, `dag-val`, `verify-deploy`) | **PASS** |
| **AC-12** | Controlled Failure & Recovery | Airflow retry, Kafka resume, Delta replay | 5/5 failure scenarios passed (Test A–E on Task 5.7) | **PASS** |
| **AC-13** | Platform Operational Health | 14 services uptime & health probes | 14/14 containers Up & Healthy, Airflow Health API HTTP 200 OK | **PASS** |

---

## 2. Actual Telemetry & Execution Artifacts

### Artifact 1: Airflow Acceptance DAG Run Metadata
- **DAG ID:** `campusflow_canteen_e2e_dag`
- **Run ID:** `manual__2026-11-24T03:42:22.736232+00:00`
- **Logical Date:** `2026-11-24 03:42:22.736232+00:00`
- **Start Date:** `2026-11-24 03:42:24.587923+00:00`
- **End Date:** `2026-11-24 03:47:34.641625+00:00`
- **Duration:** `310.05 seconds`
- **State:** `success`
- **Active Tasks:** 11 tasks succeeded, 2 skipped, 0 failed, 0 retried.

```text
publish_pipeline_metrics       | success    | try: 1 | duration: 1.65s
init_pipeline_run              | success    | try: 1 | duration: 39.14s
consume_streaming_events       | success    | try: 1 | duration: 6.55s
extract_batch_sources          | success    | try: 1 | duration: 7.20s
validate_data_contract         | success    | try: 1 | duration: 0.83s
run_spark_transformations      | success    | try: 1 | duration: 141.62s
branch_validation_decision     | success    | try: 1 | duration: 0.97s
stage_and_write_raw_data       | success    | try: 1 | duration: 0.51s
execute_dbt_models             | success    | try: 1 | duration: 41.41s
reject_invalid_data            | skipped    | try: 0 | duration: N/A
send_validation_webhook_alert  | skipped    | try: 0 | duration: 0.00s
run_data_quality_checks        | success    | try: 1 | duration: 31.71s
pipeline_success               | success    | try: 1 | duration: 0.00s
```

### Artifact 2: Published Pipeline Metrics (XCom Output)
```json
{
  "batch_id": "BATCH-20261124-manual__2026-11-24T03_42_22_736232_00_00",
  "execution_date": "2026-11-24 03:43:31.609629+00:00",
  "rest_api_records": 50,
  "csv_batch_records": 50,
  "kafka_stream_records": 100,
  "total_input_records": 200,
  "valid_records": 200,
  "quarantined_records": 0,
  "error_rate_percent": 0.0,
  "latest_bronze_commit": "delta/bronze_canteen_transactions/_delta_log/00000000000000000007.json",
  "latest_silver_commit": "delta/silver_canteen_transactions/_delta_log/00000000000000000009.json",
  "spark_status": "SUCCESS",
  "dbt_models_status": "SUCCESS",
  "data_quality_status": "PASSED",
  "completed_at": "2026-11-24T03:47:33.011322+00:00",
  "pipeline_result": "SUCCESS"
}
```

### Artifact 3: Delta Lake Commit v7 (Bronze Table Append)
- **Path:** `s3://campusflow/delta/bronze_canteen_transactions/_delta_log/00000000000000000007.json`
- **Operation:** `WRITE (Append)`
- **Engine:** `Apache-Spark/3.5.1 Delta-Lake/3.1.0`
```json
{
  "commitInfo": {
    "timestamp": 1795491897148,
    "operation": "WRITE",
    "operationParameters": {
      "mode": "Append",
      "partitionBy": "[]"
    },
    "readVersion": 6,
    "isolationLevel": "Serializable",
    "isBlindAppend": true,
    "operationMetrics": {
      "numFiles": "1",
      "numOutputRows": "200",
      "numOutputBytes": "13356"
    }
  }
}
```

### Artifact 4: Delta Lake Commit v9 (Silver Table MERGE)
- **Path:** `s3://campusflow/delta/silver_canteen_transactions/_delta_log/00000000000000000009.json`
- **Operation:** `MERGE`
- **Engine:** `Apache-Spark/3.5.1 Delta-Lake/3.1.0`
```json
{
  "commitInfo": {
    "timestamp": 1795491934420,
    "operation": "MERGE",
    "operationParameters": {
      "predicate": "[\"(transaction_id#847 = transaction_id#39)\"]",
      "matchedPredicates": "[{\"predicate\":\"(timestamp#545 >= timestamp#848)\",\"actionType\":\"update\"}]",
      "notMatchedPredicates": "[{\"actionType\":\"insert\"}]"
    },
    "readVersion": 8,
    "isolationLevel": "Serializable",
    "operationMetrics": {
      "numSourceRows": "238",
      "numTargetRowsMatchedUpdated": "193",
      "numTargetRowsInserted": "45",
      "numOutputRows": "238",
      "executionTimeMs": "8808"
    }
  }
}
```

### Artifact 5: dbt Execution Telemetry
```text
03:46:50  Finished running 6 incremental models, 1 view model in 0 hours 0 minutes and 23.71 seconds (23.71s).
03:46:51  Completed successfully
03:46:51  Done. PASS=7 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=7

03:47:27  Finished running 57 data tests in 0 hours 0 minutes and 3.45 seconds (3.45s).
03:47:27  Completed successfully
03:47:27  Done. PASS=57 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=57
```

### Artifact 6: PostgreSQL Referential Integrity Query Result
```text
psql -U warehouse_user -d warehouse_db:
 total_fact_rows | matched_students | matched_stalls | matched_payment_methods | matched_dates 
-----------------+------------------+----------------+-------------------------+---------------
             238 |              238 |            238 |                     238 |           238
(1 row)
```

### Artifact 7: Business Revenue Aggregation Table Result
```text
psql -U warehouse_user -d warehouse_db:
  canteen_stall_name  | total_orders | total_items_sold | gross_revenue | successful_revenue 
----------------------+--------------+------------------+---------------+--------------------
 Kantin Barokah       |           59 |               87 |    1019000.00 |          985000.00
 Ayam Geprek Kampus   |           48 |               71 |     823000.00 |          795000.00
 Warung Soto Lamongan |           48 |               68 |     844000.00 |          786000.00
 Kedai Kopi Mahasiswa |           42 |               67 |     804000.00 |          774000.00
 Dapur Mbak Sri       |           41 |               66 |     668000.00 |          645000.00
----------------------+--------------+------------------+---------------+--------------------
 TOTAL                |          238 |              359 |    4158000.00 |         3985000.00
```
