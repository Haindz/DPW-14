# CampusFlow — Panduan Mahasiswa (Student Guide)

**Mata Kuliah:** Data Engineering / Distributed Data Processing  
**Praktikum:** Modul End-to-End Enterprise Data Platform  
**Target Pembaca:** Mahasiswa Ilmu Komputer, Sistem Informasi, dan Teknik Informatika  
**Platform:** CampusFlow — Canteen Analytics Lakehouse  

---

## 1. Project Overview & Learning Objectives

Selamat datang di platform **CampusFlow**! Platform ini menyimulasikan arsitektur pemrosesan data skala perusahaan (*enterprise data platform*) yang memproses data transaksi kantin kampus secara terpadu.

### Capaian Pembelajaran (Learning Outcomes)
Setelah menyelesaikan praktikum dengan panduan ini, Anda diharapkan mampu:
1. Memahami arsitektur modern **Lakehouse** berbasis open-source (Kafka, MinIO, Spark, Delta Lake, PostgreSQL, dbt, Airflow).
2. Memahami perbedaan alur kerja **Batch Ingestion** (REST API, CSV) dan **Stream Ingestion** (Kafka).
3. Menerapkan **Data Contracts** dan validasi skema sebelum data disimpan di penyimpanan persisten.
4. Memahami konsep **Medallion Architecture**: Raw $\rightarrow$ Bronze (Append-Only) $\rightarrow$ Silver (ACID MERGE & Deduplication) $\rightarrow$ Gold (Analytical Star Schema).
5. Menggunakan **dbt (data build tool)** untuk melakukan pemodelan data dimensional (Fact & Dimension) serta menjalankan automated testing.
6. Memantau orkestrasi workflow terdistribusi menggunakan **Apache Airflow 3.4.0**.

---

## 2. Persiapan Lingkungan (System Preparation)

Pastikan komputer/laptop Anda memenuhi spesifikasi minimum:
- **RAM:** Minimum 16 GB (karena menjalankan 14 kontainer Docker sekaligus).
- **Disk Free Space:** Minimum 20 GB free space pada Drive C:.
- **Software:** Docker Desktop (dengan WSL2 aktif), Windows PowerShell atau Terminal, Git, browser (Chrome/Edge/Firefox).

### Langkah Menyalakan Stack CampusFlow
Buka PowerShell sebagai Administrator atau user aktif, lalu masuk ke direktori repository:

```powershell
cd "D:\Development\DPW\Pertemuan 14"

# 1. Nyalakan Layer 2 (Storage & Compute Core)
docker compose -f "2. Processing & Storage/docker-compose.layer2.yml" up -d

# 2. Nyalakan Warehouse Proxy (Jembatan port 5432)
docker run -d --name warehouse-proxy --network compute-network -p 5432:5432 --restart always alpine/socat TCP-LISTEN:5432,fork,reuseaddr TCP:postgres:5432

# 3. Nyalakan Layer 1 (Data Source & Kafka)
docker compose -f "1. Data Source & Ingestion/docker-compose.layer1.yml" up -d

# 4. Nyalakan Layer 3 (Airflow Orchestration)
docker compose -f "3. Orchestration & Monitoring/docker-compose.layer3.yml" up -d

# 5. Nyalakan Layer 4 (Gitea & CI/CD Runner)
docker compose -f "4. CI-CD & Deployment/docker-compose.layer4.yml" up -d

# 6. Aktifkan Spark Runner Daemon
docker exec -d spark-master python3 /opt/spark/jobs/spark_runner.py
```

### Dashboard Web User Interface
Anda dapat mengakses seluruh layanan melalui browser:
- **Airflow Web UI:** [http://localhost:8080](http://localhost:8080) (username: `airflow`, password: `airflow`)
- **MinIO Console:** [http://localhost:9001](http://localhost:9001) (username: `minioadmin`, password: `minioadmin123`)
- **Spark Master UI:** [http://localhost:8081](http://localhost:8081)
- **Spark Worker UI:** [http://localhost:8082](http://localhost:8082)
- **Gitea Git Server:** [http://localhost:3000](http://localhost:3000)
- **Mock REST API Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Webhook Alerts:** [http://localhost:5001/alerts](http://localhost:5001/alerts)

---

## 3. Menjalankan Pipeline End-to-End

Untuk memproses transaksi kantin secara utuh dari hulu ke hilir:

### Langkah A: Kirim Event Streaming ke Kafka
Jalankan simulator pengirim event kartu mahasiswa ke Kafka topic:
```powershell
python "1. Data Source & Ingestion/kafka/producer.py" --count 50 --delay 0.01
```
Output akan menunjukkan konfirmasi bahwa 50 pesan berhasil dikirim ke broker Kafka.

### Langkah B: Trigger Master DAG di Apache Airflow
Buka Airflow Web UI di [http://localhost:8080](http://localhost:8080), cari DAG dengan ID `campusflow_canteen_e2e_dag`, lalu klik tombol **Trigger DAG (tombol Play di pojok kanan)**.

Atau jalankan melalui CLI PowerShell:
```powershell
docker exec airflow-scheduler airflow dags trigger campusflow_canteen_e2e_dag
```

### Langkah C: Amati Status Alur Kerja
Buka menu **Grid View** atau **Graph View** di Airflow. Anda akan melihat tahapan berjalan berurutan:
1. `init_pipeline_run` $\rightarrow$ Membuat ID Batch unik.
2. `extract_batch_sources` & `consume_streaming_events` $\rightarrow$ Mengekstrak REST, CSV, dan Kafka secara paralel.
3. `validate_data_contract` $\rightarrow$ Memvalidasi schema Pydantic.
4. `branch_validation_decision` $\rightarrow$ Memutuskan routing (Valid vs Invalid).
5. `stage_and_write_raw_data` $\rightarrow$ Menyimpan data ke landing S3 MinIO.
6. `run_spark_transformations` $\rightarrow$ Memproses Bronze, Silver (MERGE), dan Warehouse Loader.
7. `execute_dbt_models` $\rightarrow$ Menjalankan dbt transformasi ke star schema.
8. `run_data_quality_checks` $\rightarrow$ Menjalankan 57 data quality test assertions.
9. `publish_pipeline_metrics` $\rightarrow$ Menampilkan ringkasan metrik batch.
10. `pipeline_success` $\rightarrow$ Penanda pipeline selesai dengan sukses!

---

## 4. Memeriksa Hasil di MinIO Object Storage & Delta Lake

1. Buka browser ke [http://localhost:9001](http://localhost:9001).
2. Login dengan `minioadmin` / `minioadmin123`.
3. Buka bucket `campusflow`:
   - `raw/batch/`: Berisi file JSON hasil gabungan REST API dan CSV Batch.
   - `raw/stream/`: Berisi file JSON hasil konsumsi bounded Kafka streaming.
   - `delta/bronze_canteen_transactions/`: Tabel Delta Bronze (perhatikan folder `_delta_log/` yang berisi histori commit JSON transaksi).
   - `delta/silver_canteen_transactions/`: Tabel Delta Silver (dipartisi berdasarkan tanggal `transaction_date=YYYY-MM-DD`).

---

## 5. Query Analitik ke PostgreSQL Data Warehouse

Gunakan aplikasi database client (seperti DBeaver, pgAdmin, atau CLI psql) untuk menghubungkan ke warehouse:
- **Host:** `localhost`
- **Port:** `5432`
- **Database:** `warehouse_db`
- **Username:** `warehouse_user`
- **Password:** `warehouse_secret123`

### Contoh Query 1: Analisis Pendapatan per Stand Kantin
```sql
SELECT 
    s.canteen_stall_name,
    a.total_orders,
    a.total_items_sold,
    a.gross_revenue,
    a.successful_revenue
FROM gold.agg_daily_stall_revenue a
JOIN gold.dim_canteen_stalls s ON a.stall_key = s.stall_key
ORDER BY a.successful_revenue DESC;
```

### Contoh Query 2: Transaksi Berdasarkan Metode Pembayaran
```sql
SELECT 
    pm.payment_method_code,
    pm.payment_method_name,
    COUNT(f.transaction_key) AS total_transaksi,
    SUM(f.total_amount) AS total_nominal
FROM gold.fct_canteen_transactions f
JOIN gold.dim_payment_methods pm ON f.payment_method_key = pm.payment_method_key
GROUP BY pm.payment_method_code, pm.payment_method_name
ORDER BY total_nominal DESC;
```

---

## 6. Latihan Mandiri Mahasiswa (Hands-on Exercises)

1. **Latihan 1 (Data Lineage Tracing):** Temukan satu `transaction_id` pada tabel fakta `gold.fct_canteen_transactions`, lalu telusuri keberadaan record tersebut di tabel Delta Silver, Bronze, dan raw JSON di MinIO.
2. **Latihan 2 (Data Contract Violation):** Buat satu file JSON transaksi yang memiliki nilai `total_amount` tidak sesuai dengan perkalian `quantity * unit_price`, kirim ke sistem, dan buktikan bahwa validator menangkap error tersebut ke folder `quarantine/`.
3. **Latihan 3 (Custom dbt Test):** Buka file `schema.yml` di dbt, tambahkan satu data quality test baru (misalnya `accepted_values` pada `payment_status`), jalankan `dbt test`, dan amati hasilnya.

---

## 7. Submission Checklist

Untuk laporan praktikum, kumpulkan bukti-bukti berikut:
- [ ] Screenshot Docker Desktop yang menunjukkan 14 kontainer aktif (*healthy*).
- [ ] Screenshot Airflow Graph View yang menunjukkan seluruh task berstatus hijau (`success`).
- [ ] Screenshot MinIO Console yang menampilkan folder `delta/silver_canteen_transactions/`.
- [ ] Screenshot hasil query analitik PostgreSQL di DBeaver atau terminal.
- [ ] Ringkasan tertulis yang menjelaskan alur data dari Kafka hingga Gold Warehouse.
