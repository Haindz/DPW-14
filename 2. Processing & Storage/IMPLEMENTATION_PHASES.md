# Implementation Phases & Tracking — Layer 2: Processing & Storage

> **Petunjuk Pelaksanaan Bertahap untuk Agent `agy`**  
> **Target Folder**: `2. Processing & Storage/`  
> **Master Architecture Contract**: [03-LAYER-2-PROCESSING-AND-STORAGE.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/03-LAYER-2-PROCESSING-AND-STORAGE.md)  
> **Global Roadmap**: [GLOBAL-IMPLEMENTATION-ROADMAP.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/GLOBAL-IMPLEMENTATION-ROADMAP.md)

---

## 1. Progress State Tracker

| Phase | Modul / Komponen | Status | Target Deliverables | Gate Checkpoint / Acceptance |
|---|---|---|---|---|
| **Phase 2.1** | Data Contract & Quarantine | `COMPLETED` | `validation/contract.py`, `validation/validator.py` | Data anomali diisolasi ke dead-letter, data valid lolos. |
| **Phase 2.2** | MinIO S3 Object Storage | `COMPLETED` | `docker-compose.layer2.yml`, `scripts/init_minio.py` | Bucket `campusflow` aktif (`raw/`, `delta/`, `quarantine/`).|
| **Phase 2.3** | Spark Standalone Cluster | `COMPLETED` | `spark-master`, `spark-worker`, `spark-defaults.conf` | Master RPC 7077 & UI 8081 ready, worker terhubung. |
| **Phase 2.4** | Delta Lake Bronze & Silver | `COMPLETED` | `spark/jobs/ingest_to_bronze.py`, `transform_to_silver.py` | Delta tables terbentuk di MinIO, ACID commit pass. |
| **Phase 2.5** | dbt Models & Gold Warehouse | `COMPLETED` | `warehouse/init_warehouse_ddl.sql`, `load_silver_to_warehouse.py`, `dbt_campusflow/` | `dbt run` & `dbt test` (57 tests) pass di PostgreSQL `warehouse_db`. |
| **Phase 2.6** | Test Suite & Standalone Compose | `PENDING` | `tests/`, `docker-compose.layer2.yml` | `pytest tests/` pass, pipeline processing runnable. |

---

## 2. Rincian Eksekusi Setiap Phase

### Phase 2.1 — Data Contract & Dead-Letter Quarantine Engine
* **Tujuan**: Menerapkan assertion data contract menggunakan Pydantic v2.
* **Langkah-Langkah**:
  1. Buat direktori `validation/`.
  2. Implementasikan `validation/contract.py` dengan aturan:
     - Format `student_id` regex `^STD-\d{4}-\d{3}$`.
     - Validasi enum `item_category`, `payment_method`, `payment_status`.
     - Cross-field validator: `abs(total_amount - (quantity * unit_price)) <= 0.01`.
  3. Implementasikan `validation/validator.py`:
     - Membaca raw batch (CSV atau JSON).
     - Memisahkan data valid ke list valid, dan data anomali ke list quarantine (beserta pesan error).
     - Menghasilkan ringkasan validasi (total, valid, quarantine, status PASSED/FAILED).
* **Perintah Pengujian Mandiri**:
  ```bash
  python -m pytest tests/test_contract.py -v
  python validation/validator.py --input-file ../1.\ Data\ Source\ \&\ Ingestion/data/batch/canteen_transactions_seed.csv --out-valid /tmp/valid.json --out-quarantine /tmp/quarantine.json
  ```
* **Kriteria Selesai (DoD)**: Lolos pengujian unit test dan mampu mengisolasi baris anomali tanpa crash.

---

### Phase 2.2 — MinIO S3 Object Storage & Bucket Initialization
* **Tujuan**: Menyiapkan S3 object storage lokal untuk transactional data lake.
* **Langkah-Langkah**:
  1. Definisikan service `minio` di `docker-compose.layer2.yml` (port API `9000`, Console `9001`, volume `campusflow_minio_data`).
  2. Buat skrip provisioning bucket `scripts/init_minio.py` untuk memastikan bucket `campusflow` terbuat otomatis.
* **Perintah Pengujian Mandiri**:
  ```bash
  docker compose -f docker-compose.layer2.yml up -d minio
  python scripts/init_minio.py
  # Cek bucket via curl/boto3
  curl -s http://localhost:9000/minio/health/live
  ```
* **Kriteria Selesai (DoD)**: MinIO live, bucket `campusflow` siap menerima data.

---

### Phase 2.3 — Apache Spark Standalone Cluster Setup
* **Tujuan**: Mengonfigurasi cluster Spark standalone dengan konektor Delta Lake dan AWS S3.
* **Langkah-Langkah**:
  1. Definisikan `spark-master` (port 7077 & 8081) dan `spark-worker` di `docker-compose.layer2.yml`.
  2. Sediakan `spark/conf/spark-defaults.conf` berisi konfigurasi:
     - `spark.jars.packages=io.delta:delta-spark_2.12:3.1.0,org.apache.hadoop:hadoop-aws:3.3.4`
     - `spark.sql.extensions=io.delta.sql.DeltaSparkSessionExtension`
     - `spark.sql.catalog.spark_catalog=org.apache.spark.sql.delta.catalog.DeltaCatalog`
     - S3A endpoint ke `http://minio:9000`.
* **Perintah Pengujian Mandiri**:
  ```bash
  docker compose -f docker-compose.layer2.yml up -d spark-master spark-worker
  curl -s http://localhost:8081 | grep "Spark Master at"
  ```
* **Kriteria Selesai (DoD)**: Spark Master dan minimal 1 Spark Worker aktif dan saling terhubung.

---

### Phase 2.4 — PySpark Delta Lake Jobs (Bronze & Silver)
* **Tujuan**: Mengimplementasikan transactional Delta Lake table.
* **Langkah-Langkah**:
  1. Buat `spark/jobs/ingest_to_bronze.py`:
     - Membaca raw batch yang tervalidasi.
     - Menambahkan metadata audit (`_ingested_at`, `_batch_id`).
     - Menyimpan ke `s3a://campusflow/delta/bronze_canteen_transactions` (format Delta, mode append).
  2. Buat `spark/jobs/transform_to_silver.py`:
     - Membaca Bronze Delta table.
     - Melakukan deduplikasi berdasarkan `transaction_id`.
     - Menyimpan dengan mode merge/upsert ke `s3a://campusflow/delta/silver_canteen_transactions`, dipartisi berdasarkan `date(timestamp)`.
* **Perintah Pengujian Mandiri**:
  ```bash
  # Submit job ke Spark cluster
  docker exec -it spark-master spark-submit \
    --master spark://spark-master:7077 \
    --packages io.delta:delta-spark_2.12:3.1.0,org.apache.hadoop:hadoop-aws:3.3.4 \
    /opt/spark/jobs/ingest_to_bronze.py
  ```
* **Kriteria Selesai (DoD)**: Folder `_delta_log/` terbentuk di bucket MinIO, data dapat di-query dengan time-travel.

---

### Phase 2.5 — PostgreSQL Warehouse & dbt Modeling (Gold Layer)
* **Tujuan**: Membangun Star-Schema Gold di database PostgreSQL `warehouse_db`.
* **Langkah-Langkah**:
  1. Buat `warehouse/init_warehouse_ddl.sql` yang mendefinisikan schema `gold`, tabel dimensi (`dim_students`, `dim_canteen_stalls`, `dim_payment_methods`, `dim_date`), tabel fakta (`fct_canteen_transactions`), dan agregasi (`agg_daily_stall_revenue`).
  2. Inisialisasi dbt project di `dbt_campusflow/`.
  3. Konfigurasi `profiles.yml` untuk menghubungkan dbt ke `warehouse_db`.
  4. Implementasikan models SQL dbt dan tests schema (`unique`, `not_null`, `relationships`).
* **Perintah Pengujian Mandiri**:
  ```bash
  # Jalankan inisialisasi DDL
  docker exec -i postgres psql -U warehouse_user -d warehouse_db < warehouse/init_warehouse_ddl.sql
  # Jalankan dbt
  cd dbt_campusflow
  dbt run --profiles-dir .
  dbt test --profiles-dir .
  ```
* **Kriteria Selesai (DoD)**: Seluruh model dbt sukses terkompilasi, tabel Gold terisi data, dan seluruh dbt tests lolos (*100% pass*).

---

### Phase 2.6 — Test Suite & Standalone Integration
* **Tujuan**: Menjamin seluruh unit test pemrosesan data lolos otomatis.
* **Langkah-Langkah**:
  1. Jalankan `pytest tests/ -v`.
  2. Update status tabel progress di atas menjadi `COMPLETED`.
