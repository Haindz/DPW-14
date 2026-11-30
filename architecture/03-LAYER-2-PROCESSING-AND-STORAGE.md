# 03 — Layer 2: Processing & Storage Contract

> **Target Folder**: `2. Processing & Storage/`  
> **DPW Pertemuan 14 — CampusFlow End-to-End Data Processing Platform**

---

## 1. Lingkup & Batasan Layer (Scope & Boundary)

Layer 2 bertanggung jawab atas validasi data contract, transactional lakehouse storage, processing skala besar, dan analytical data modeling:
1. **Data Contract & Assertion**: Memvalidasi seluruh payload transaksi sebelum diproses lebih lanjut, memisahkan data valid dan data anomali (*quarantine/dead-letter*).
2. **MinIO S3 Object Storage**: Object storage penyimpanan data mentah (*raw*), Parquet, dan transaction log Delta Lake.
3. **Apache Spark Standalone Cluster**: Spark Master & Worker untuk transformasi distributed data.
4. **Delta Lake Tables**: Implementasi transactional storage layer (ACID transactions, time-travel, partition pruning) untuk tabel **Bronze** dan **Silver**.
5. **dbt (Data Build Tool)**: Transformasi data analitik (ELT) berbasis SQL di dalam database PostgreSQL Warehouse untuk membangun star-schema **Gold**.
6. **PostgreSQL Analytics Warehouse**: Database analitik penyimpan tabel dimensi, fakta, dan agregat.

---

## 2. Dependensi Antar-Layer

- **Upstream**:
  - `1. Data Source & Ingestion`: Mengonsumsi file CSV dari `1. Data Source & Ingestion/data/batch/`, raw dump REST API, dan micro-batch dump Kafka.
- **Downstream**:
  - `3. Orchestration & Monitoring`: Airflow mengorkestrasi eksekusi validation script, Spark submit job, dan `dbt run` / `dbt test`.
  - `4. CI-CD & Deployment`: Menjalankan unit tests validator, syntax check PySpark, dan `dbt compile`.

---

## 3. Spesifikasi Komponen Layer 2

### 3.1 Komponen 1: Data Contract & Validation
- **Modul**: `validation/validator.py`
- **Engine**: Pydantic v2 (atau Great Expectations) sesuai spesifikasi [01-DATA-DICTIONARY-AND-SCHEMAS.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/01-DATA-DICTIONARY-AND-SCHEMAS.md#4-data-contract--assertion-rules-layer-2-ingestion-validator).
- **Aturan Pemisahan (Routing)**:
  - **Valid Records**: Disimpan ke `s3://campusflow/raw/validated/YYYY-MM-DD/` atau langsung diproses ke Delta Bronze.
  - **Invalid Records**: Disimpan ke `s3://campusflow/quarantine/invalid_transactions/YYYY-MM-DD/` lengkap dengan kolom `error_reasons` dan `rejected_at`.
- **Output Metrik**: Menghasilkan file JSON laporan audit validasi:
  ```json
  {
    "batch_id": "BATCH-20261121-01",
    "total_records": 1000,
    "valid_records": 995,
    "quarantined_records": 5,
    "error_rate_percent": 0.5,
    "status": "PASSED"
  }
  ```

### 3.2 Komponen 2: MinIO S3 Object Storage
- **Container Name**: `minio`
- **Image**: `minio/minio:RELEASE.2024-05-10T01-41-38Z` (atau versi pinned stabil)
- **Ports**: API `9000`, Console `9001`
- **Network**: `storage-network`
- **Bucket Inisialisasi Otomatis**: `campusflow`
- **Sub-paths**:
  - `raw/` (landing mentah)
  - `delta/bronze_canteen_transactions/`
  - `delta/silver_canteen_transactions/`
  - `quarantine/invalid_transactions/`

### 3.3 Komponen 3: Apache Spark Standalone Cluster
- **Cluster Components**:
  - `spark-master`: Image `bitnami/spark:3.5.1`, Port RPC `7077`, Port Web UI `8081:8080`.
  - `spark-worker`: Image `bitnami/spark:3.5.1`, Port Web UI `8082:8081`, Memory `1G`, Cores `1`.
- **Network**: `compute-network`, `storage-network`
- **Environment Spark S3 & Delta**:
  ```ini
  SPARK_MASTER_URL=spark://spark-master:7077
  SPARK_PACKAGES=io.delta:delta-spark_2.12:3.1.0,org.apache.hadoop:hadoop-aws:3.3.4
  AWS_ACCESS_KEY_ID=minioadmin
  AWS_SECRET_ACCESS_KEY=minioadmin123
  SPARK_HADOOP_FS_S3A_ENDPOINT=http://minio:9000
  SPARK_HADOOP_FS_S3A_PATH_STYLE_ACCESS=true
  SPARK_HADOOP_FS_S3A_IMPL=org.apache.hadoop.fs.s3a.S3AFileSystem
  ```

### 3.4 Komponen 4: Delta Lake Processing Jobs
- **Job 1**: `spark/jobs/ingest_to_bronze.py`
  - Membaca raw batch data yang sudah divalidasi.
  - Menambahkan metadata audit: `_ingested_at`, `_source_channel`, `_batch_id`.
  - Append ke Delta Table: `s3a://campusflow/delta/bronze_canteen_transactions`.
- **Job 2**: `spark/jobs/transform_to_silver.py`
  - Membaca Delta Bronze.
  - Melakukan deduplikasi transaksi berdasarkan `transaction_id` (menggunakan windowing/ranking atas timestamp).
  - Normalisasi data type, filtering transaksi `payment_status != 'FAILED'`.
  - Menulis dengan mode `upsert` (Delta merge) ke: `s3a://campusflow/delta/silver_canteen_transactions`, dipartisi berdasarkan `date(timestamp)`.

### 3.5 Komponen 5: dbt & PostgreSQL Analytics Warehouse
- **PostgreSQL Database**: `warehouse_db` (Port `5432`, User `warehouse_user`, Password `warehouse_secret123`).
- **dbt Project**: `dbt_campusflow/`
- **Adapter**: `dbt-postgres`
- **Data Flow ke Gold**:
  - Skrip loader/staging mengekspor Delta Silver ke PostgreSQL schema `staging.stg_canteen_transactions` (atau via PySpark JDBC write).
  - dbt memproses staging menjadi Star-Schema di schema `gold`:
    - `dim_students.sql`
    - `dim_canteen_stalls.sql`
    - `dim_payment_methods.sql`
    - `dim_date.sql`
    - `fct_canteen_transactions.sql`
    - `agg_daily_stall_revenue.sql`
- **dbt Tests Wajib**:
  - `not_null` pada semua primary key dan foreign keys.
  - `unique` pada primary keys (`student_key`, `stall_key`, `transaction_id`).
  - `relationships` antara `fct_canteen_transactions` dengan seluruh tabel dimensi.
  - `accepted_values` pada `item_category` (`['FOOD', 'BEVERAGE', 'SNACK']`).

---

## 4. Struktur Folder Internal yang Disetujui

```text
2. Processing & Storage/
├── validation/
│   ├── __init__.py
│   ├── contract.py             # Pydantic data contract models
│   └── validator.py            # Batch validation engine with quarantine logic
├── spark/
│   ├── conf/
│   │   └── spark-defaults.conf # Delta & S3A connector configuration
│   └── jobs/
│       ├── ingest_to_bronze.py # Raw -> Delta Bronze PySpark job
│       ├── transform_to_silver.py # Bronze -> Delta Silver PySpark job
│       └── load_silver_to_warehouse.py # Silver -> Postgres Staging JDBC job
├── dbt_campusflow/
│   ├── models/
│   │   ├── staging/
│   │   │   ├── schema.yml
│   │   │   └── stg_transactions.sql
│   │   └── gold/
│   │       ├── schema.yml
│   │       ├── dim_students.sql
│   │       ├── dim_canteen_stalls.sql
│   │       ├── dim_payment_methods.sql
│   │       ├── dim_date.sql
│   │       ├── fct_canteen_transactions.sql
│   │       └── agg_daily_stall_revenue.sql
│   ├── dbt_project.yml
│   └── profiles.yml.template
├── warehouse/
│   └── init_warehouse_ddl.sql  # Schema, tables, and indices definition
├── tests/
│   ├── test_contract.py        # Pytest for data contracts
│   └── test_spark_jobs.py      # Pytest for PySpark transformation logic
├── docker-compose.layer2.yml   # Standalone compose (MinIO, Spark, Postgres)
├── requirements.txt            # Local dev dependencies (pydantic, pyspark, delta-spark, dbt-postgres)
└── LAYER_CONTRACT.md           # Operational instructions for agy
```

---

## 5. Prosedur Verifikasi Mandiri (Self-Verification for `agy`)

```bash
# 1. Jalankan Unit Tests Kontrak Validasi
pytest tests/ -v

# 2. Uji Skrip Validasi & Dead-Letter Isolation
python validation/validator.py --input-file ../1.\ Data\ Source\ \&\ Ingestion/data/batch/canteen_transactions_seed.csv --out-valid /tmp/valid.json --out-quarantine /tmp/quarantine.json

# 3. Uji PySpark Submit Job ke Spark Standalone Cluster
spark-submit \
  --master spark://localhost:7077 \
  --packages io.delta:delta-spark_2.12:3.1.0,org.apache.hadoop:hadoop-aws:3.3.4 \
  spark/jobs/ingest_to_bronze.py --input /tmp/valid.json --output s3a://campusflow/delta/bronze_canteen_transactions

# 4. Uji dbt Run & dbt Test
cd dbt_campusflow
dbt run --profiles-dir .
dbt test --profiles-dir .
```
