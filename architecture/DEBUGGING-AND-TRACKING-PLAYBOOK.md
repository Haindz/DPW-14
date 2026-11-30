# CampusFlow — Global Debugging & Tracking Playbook

> **DPW Pertemuan 14 — CampusFlow End-to-End Data Processing Platform**  
> **Source of Truth for Cross-Layer Tracing, Diagnostics, and Evidence Collection**

---

## 1. Ikhtisar Debugging & Tracing

Berdasarkan tiga diagram arsitektur acuan:
1. [Component-Architecture.puml](file:///D:/Development/DPW/Pertemuan%2014/Component-Architecture.puml)
2. [Local-Docker-Deployment-Architecture.puml](file:///D:/Development/DPW/Pertemuan%2014/Local-Docker-Deployment-Architecture.puml)
3. [end-to-end-DAG-flow.puml](file:///D:/Development/DPW/Pertemuan%2014/end-to-end-DAG-flow.puml)

Playbook ini menyediakan panduan operasional langkah-demi-langkah bagi pengembang maupun agent `agy` untuk melakukan:
- Pemeriksaan status kesehatan seluruh 13 kontainer.
- Pelacakan (*tracing*) aliran data dari sumber hingga warehouse.
- Diagnostik cepat per-komponen saat terjadi kegagalan (*root cause analysis*).
- Pengisian rantai bukti (*Evidence Chain*) sesuai standar OBE Pertemuan 14.

---

## 2. Pemeriksaan Kesehatan 13 Container (Global Healthcheck)

Gunakan perintah satu baris berikut di PowerShell host untuk memeriksa status seluruh kontainer:

```powershell
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
```

### Tabel Status Target & Kriteria Sehat:
| No | Container Name | Target Status | Perintah Uji Cepat (CLI / HTTP) |
|---|---|---|---|
| 1 | `mock-rest-api` | Up (healthy) | `curl -s http://localhost:8000/health` |
| 2 | `kafka` | Up (healthy) | `docker exec kafka kafka-topics --bootstrap-server localhost:9092 --list` |
| 3 | `minio` | Up (healthy) | `curl -s http://localhost:9000/minio/health/live` |
| 4 | `spark-master` | Up (healthy) | `curl -s http://localhost:8081` (Web UI) |
| 5 | `spark-worker` | Up (healthy) | `curl -s http://localhost:8082` (Worker UI) |
| 6 | `postgres` | Up (healthy) | `docker exec -it postgres pg_isready -U postgres` |
| 7 | `airflow-api-server` | Up (healthy) | `curl -s http://localhost:8080/health` |
| 8 | `airflow-scheduler` | Up | `docker exec -it airflow-scheduler airflow jobs check --job-type SchedulerJob` |
| 9 | `airflow-dag-processor` | Up | Periksa log: `docker logs airflow-dag-processor --tail 30` |
| 10 | `airflow-triggerer` | Up | Periksa log: `docker logs airflow-triggerer --tail 30` |
| 11 | `webhook-receiver` | Up (healthy) | `curl -s http://localhost:5001/health` |
| 12 | `gitea` | Up (healthy) | `curl -s http://localhost:3000/api/v1/version` |
| 13 | `act_runner` | Up | Periksa log: `docker logs act_runner --tail 30` |

---

## 3. Pelacakan Alur Data End-to-End (Data Flow Tracing)

Untuk membuktikan data mengalir tanpa hambatan dari Layer 1 hingga Layer 4:

```text
[Step 1: REST / CSV / Kafka] ──► [Step 2: Pydantic Validator] ──► [Step 3: MinIO S3 Landing]
                                                                            │
[Step 6: Postgres Gold Warehouse] ◄── [Step 5: dbt Run] ◄── [Step 4: Spark Delta Lake]
```

### Step-by-Step Tracing Commands:

#### Step 1: Trace Ingestion Layer 1
* **Mock REST API**:
  ```bash
  curl -s "http://localhost:8000/api/v1/transactions?limit=2" | jq .
  ```
* **Kafka Event Stream**:
  ```bash
  # Tampilkan pesan live dari topic Kafka
  docker exec kafka kafka-console-consumer \
    --bootstrap-server localhost:9092 \
    --topic campusflow.canteen.transactions \
    --from-beginning --max-messages 2
  ```

#### Step 2: Trace Data Contract & Quarantine Layer 2
* Periksa apakah data anomali masuk ke dead-letter quarantine:
  ```bash
  # MinIO CLI (mc) atau via Python script
  python -c "
  import boto3
  s3 = boto3.client('s3', endpoint_url='http://localhost:9000', aws_access_key_id='minioadmin', aws_secret_access_key='minioadmin123')
  objs = s3.list_objects_v2(Bucket='campusflow', Prefix='quarantine/')
  print('Quarantine records:', [x['Key'] for x in objs.get('Contents', [])])
  "
  ```

#### Step 3: Trace Delta Lake Tables Layer 2
* Periksa Delta transaction log untuk memastikan penulisan ACID berhasil:
  ```bash
  python -c "
  import boto3
  s3 = boto3.client('s3', endpoint_url='http://localhost:9000', aws_access_key_id='minioadmin', aws_secret_access_key='minioadmin123')
  logs = s3.list_objects_v2(Bucket='campusflow', Prefix='delta/silver_canteen_transactions/_delta_log/')
  print('Delta Commits:', [x['Key'] for x in logs.get('Contents', [])])
  "
  ```

#### Step 4: Trace Gold Warehouse Star-Schema
* Query data mart PostgreSQL untuk memastikan agregasi terisi:
  ```bash
  docker exec -it postgres psql -U warehouse_user -d warehouse_db -c "
  SELECT d.full_date, s.canteen_stall_name, a.total_orders, a.successful_revenue 
  FROM gold.agg_daily_stall_revenue a
  JOIN gold.dim_date d ON a.date_key = d.date_key
  JOIN gold.dim_canteen_stalls s ON a.stall_key = s.stall_key
  LIMIT 5;
  "
  ```

#### Step 5: Trace Airflow Orchestration & Webhook Alerts Layer 3
* Periksa status eksekusi task DAG:
  ```bash
  docker exec -it airflow-scheduler airflow dags list-runs -d campusflow_canteen_e2e_dag
  ```
* Periksa riwayat alert yang diterima Webhook Receiver:
  ```bash
  curl -s http://localhost:5001/alerts | jq .
  ```

#### Step 6: Trace GitOps CI/CD Layer 4
* Verifikasi commit SHA terkini pada Gitea:
  ```bash
  curl -s http://localhost:3000/api/v1/repos/campusflow/campusflow-pipeline/commits | jq '.[0].sha'
  ```
* Uji verifikasi deployment ke Airflow API:
  ```bash
  python "4. CI-CD & Deployment/scripts/verify_deployment.py" --commit-sha <latest-sha>
  ```

---

## 4. Diagnostik Masalah Umum (Troubleshooting Matrix)

### Masalah 1: Airflow DAG Menggantung (*Hanging Task*)
* **Gejala**: Task Kafka consumer atau extraction tidak kunjung selesai (*running indefinitely*).
* **Penyebab**: Consumer Kafka tidak memiliki batas waktu (*timeout*) atau menunggu pesan baru tanpa akhir.
* **Solusi**: Pastikan script consumer menggunakan parameter batas wajib (`--max-records 100 --timeout-seconds 15`) dan task Airflow memiliki `execution_timeout=timedelta(minutes=3)`.

### Masalah 2: Delta Lake S3A Filesystem Error pada Spark
* **Gejala**: Spark gagal menulis dengan error `java.lang.ClassNotFoundException: org.apache.hadoop.fs.s3a.S3AFileSystem`.
* **Penyebab**: Missing package JAR Hadoop-AWS atau Delta-Spark saat `spark-submit`.
* **Solusi**: Pastikan argumen `--packages` menyertakan `io.delta:delta-spark_2.12:3.1.0,org.apache.hadoop:hadoop-aws:3.3.4` dan konfigurasi `spark.hadoop.fs.s3a.endpoint=http://minio:9000`.

### Masalah 3: Bentrokan Port (Port Collision)
* **Gejala**: Container gagal start dengan error `bind: address already in use`.
* **Penyebab**: Service lokal lain (seperti PostgreSQL lokal atau aplikasi web) menggunakan port default.
* **Solusi**: Periksa port dengan `netstat -ano | findstr :<port>` lalu cocokkan dengan [Port Matrix di Kontrak Global](file:///D:/Development/DPW/Pertemuan%2014/architecture/00-GLOBAL-CROSS-CUTTING-CONTRACT.md#4-port-allocation-matrix-bebas-konflik). Ingat: Spark Master Web UI di-remap ke host `8081` agar port `8080` khusus untuk Airflow.

### Masalah 4: act_runner Gagal Menjalankan Workflow
* **Gejala**: Job Gitea Actions berstatus `waiting for runner` atau error `/var/run/docker.sock permission denied`.
* **Penyebab**: Daemon socket Docker Desktop di host belum termount atau token registrasi kadaluwarsa.
* **Solusi**: Jalankan registrasi ulang runner menggunakan `runner/register_runner.sh` dan pastikan volume Docker socket terdefinisi dengan hak akses yang benar.

---

## 5. Rantai Bukti (Evidence Chain Standard)

Sesuai instruksi Task00.md Bagian 16 & 19, setiap eksperimen atau perbaikan harus didokumentasikan dengan format standar berikut:

```markdown
### Evidence Report: [NAMA_PHASE_ATAU_SKENARIO]
* **Action**: [Perintah atau perubahan konfigurasi yang dijalankan]
* **Observation**: [Output terminal aktual / HTTP status code / log error]
* **Diagnosis**: [Analisis akar masalah (root cause analysis)]
* **Fix**: [File dan baris kode yang diperbaiki]
* **Verification**: [Perintah uji ulang dan bukti bahwa sistem telah kembali normal / pass]
* **Evidence Snippet**:
  ```text
  [Salin log terminal atau output JSON aktual di sini]
  ```
```
