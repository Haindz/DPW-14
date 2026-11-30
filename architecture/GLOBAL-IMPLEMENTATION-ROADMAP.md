# CampusFlow — Global Implementation Roadmap & Master Tracking

> **DPW Pertemuan 14 — CampusFlow End-to-End Data Processing Platform**  
> **Master Sequence, Cross-Layer Milestones, and Execution State Machine**

---

## 1. Konsep Pelaksanaan Multi-Phase & Multi-Agent (`agy`)

Membangun platform data berskala 13 kontainer dan 4 layer arsitektur tidak dapat diselesaikan sekaligus dalam satu kali jalan (*one-shot execution*). Setiap layer memiliki kompleksitas internal, state dependency, dan kriteria pengujian mandiri.

Roadmap ini membagi pembangunan menjadi **8 Global Milestones (M0 s/d M7)**. Setiap milestone memiliki kriteria masuk (*entry criteria*), sub-fase teknis, kriteria keberhasilan (*definition of done*), dan checkpoint verifikasi sebelum melangkah ke tahap berikutnya.

```
+-----------------------------------------------------------------------------------+
|                         GLOBAL IMPLEMENTATION PIPELINE                            |
|                                                                                   |
|  [M0: Environment & Shared Infra]  (Cross-Cutting: Postgres, MinIO, Networks)     |
|             │                                                                     |
|             ├───► [M1: Layer 1 Ingestion]  (API, CSV, Kafka Producer & Consumer)  |
|             │            │                                                        |
|             ├───► [M2: Layer 2 Storage]    (Validator, Spark, Delta Lake, dbt)    |
|             │            │                                                        |
|             ▼            ▼                                                        |
|  [M3: Layer 3 Orchestration & Monitoring] (Airflow 3, DAGs, Webhook Alerts)       |
|             │                                                                     |
|             ▼                                                                     |
|  [M4: Layer 4 CI/CD & GitOps]             (Gitea, act_runner, GitDagBundle)       |
|             │                                                                     |
|             ▼                                                                     |
|  [M5: End-to-End Cross-Layer Integration] (Master Compose Run, Data Flow Audit)   |
|             │                                                                     |
|             ▼                                                                     |
|  [M6: Controlled Failure Injection Testing] (Simulasi Error, Webhook Proof)       |
|             │                                                                     |
|             ▼                                                                     |
|  [M7: Final Code Review, Evidence & OBE Documentation]                            |
+-----------------------------------------------------------------------------------+
```

---

## 2. Master Progress Tracking Matrix

Tabel ini digunakan oleh koordinator, pengguna, maupun sesi `agy` untuk memantau status pengerjaan platform:

| Milestone | Layer / Komponen | Sub-Fase | Status | Owner / Agent Role | Checkpoint Verifikasi |
|---|---|---|---|---|---|
| **M0** | Global Cross-Cutting | Inisialisasi Workspace & Shared Infra | `COMPLETED` | System Architect | `.env`, shared DBs terbuat, networks up. |
| **M1** | Layer 1: Ingestion | 1.1 Mock REST API | `PENDING` | Layer 1 Agent | Endpoint `/health` & `/transactions` HTTP 200. |
| **M1** | Layer 1: Ingestion | 1.2 Batch CSV Generator | `PENDING` | Layer 1 Agent | File CSV terbuat, skema 100% valid. |
| **M1** | Layer 1: Ingestion | 1.3 Kafka KRaft Single Broker | `PENDING` | Layer 1 Agent | Broker ready, topic terinisialisasi. |
| **M1** | Layer 1: Ingestion | 1.4 Real-time Kafka Producer | `PENDING` | Layer 1 Agent | Event JSON terkirim ke topic. |
| **M1** | Layer 1: Ingestion | 1.5 Bounded Micro-batch Consumer| `PENDING` | Layer 1 Agent | Exit code 0 setelah batch/timeout. |
| **M2** | Layer 2: Processing | 2.1 Pydantic Validation & Quarantine| `COMPLETED` | Layer 2 Agent | Isolasi data anomali ke dead-letter. |
| **M2** | Layer 2: Processing | 2.2 MinIO S3 Storage & Buckets | `COMPLETED` | Layer 2 Agent | Bucket `campusflow` ready (`raw/`, `delta/`).|
| **M2** | Layer 2: Processing | 2.3 Spark Standalone Cluster | `COMPLETED` | Layer 2 Agent | Master (7077/8081) & Worker connected. |
| **M2** | Layer 2: Processing | 2.4 PySpark Delta Bronze & Silver | `COMPLETED` | Layer 2 Agent | ACID merge, deduplikasi, `_delta_log`. |
| **M2** | Layer 2: Processing | 2.5 dbt-postgres Models & Warehouse | `COMPLETED` | Layer 2 Agent | Star-schema Gold & dbt test pass. |
| **M3** | Layer 3: Orchestration | 3.1 Airflow 3.4.0 Multi-Service | `COMPLETED` | Layer 3 Agent | API Server, Scheduler, Processor up. |
| **M3** | Layer 3: Orchestration | 3.2 Webhook Receiver Alerting | `COMPLETED` | Layer 3 Agent | `/alert` menerima payload & mencatat riwayat. |
| **M3** | Layer 3: Orchestration | 3.3 Failure Callbacks Integration | `COMPLETED` | Layer 3 Agent | Task fail otomatis memicu HTTP alert. |
| **M3** | Layer 3: Orchestration | 3.4 Master E2E DAG Implementation | `COMPLETED` | Layer 3 Agent | DAG run sukses dari ingest s/d gold. |
| **M3** | Layer 3: Orchestration | 3.4.1 E2E Integration Gap Closure | `COMPLETED` | Layer 3 Agent | REST+CSV+Kafka aktif, Spark Bronze/Silver & dbt verified. |
| **M3** | Layer 3: Orchestration | 3.5 Controlled Failure Injection | `COMPLETED` | Layer 3 Agent | 5 skenario kegagalan terbukti & terekam di webhook. |
| **M3** | Layer 3: Orchestration | 3.5.1 Duplicate-Key Verification | `COMPLETED` | Layer 3 Agent | FAIL-05 duplicate transaction_id terdeteksi di dbt & webhook. |
| **M3** | Layer 3: Orchestration | 3.6 Full Test Suite & Standalone Integration | `COMPLETED` | Layer 3 Agent | 40/40 tests pass, zero import errors, E2E standalone pass. |
| **M4** | Layer 4: CI/CD | 4.1 Gitea Server & Repository | `COMPLETED` | Layer 4 Agent | Git repo `campusflow-pipeline` aktif. |
| **M4** | Layer 4: CI/CD | 4.2 act_runner Gitea Actions | `COMPLETED` | Layer 4 Agent | Runner terdaftar, dapat menjalankan container. |
| **M4** | Layer 4: CI/CD | 4.3 CI Pipeline (Ruff + Pytest) | `COMPLETED` | Layer 4 Agent | CI hijau saat push commit baru. |
| **M4** | Layer 4: CI/CD | 4.4 Airflow GitDagBundle Sync | `COMPLETED` | Layer 4 Agent | DAG Processor menarik commit terbaru. |
| **M4** | Layer 4: CI/CD | 4.5 CD Deployment Verification | `COMPLETED` | Layer 4 Agent | Skrip verifikasi commit SHA pass. |
| **M4** | Layer 4: CI/CD | 4.6 Test Suite & Standalone Integration | `COMPLETED` | Layer 4 Agent | 46 tests pass, regression gate & sync verified. |
| **M5** | Integrasi End-to-End | Full Pipeline Execution | `PENDING` | Integration Lead | Seluruh 13 service up, pipeline hijau. |
| **M6** | Observabilitas | Skenario Failure Injection | `COMPLETED` | QA & Testing Lead | 5 skenario kegagalan terbukti & terekam. |
| **M7** | Dokumentasi & Review | Evidence Chain & Runbook | `PENDING` | Documentation Lead | Evidence chain lengkap, siap demo review. |

> **Format Update Status**:
> Setiap kali agent menyelesaikan sub-fase, status diubah menjadi:
> `PENDING` ➔ `IN_PROGRESS` ➔ `COMPLETED` (atau `BLOCKED`).

---

## 3. Rincian Milestone & Kriteria Kelulusan (Gate Checkpoints)

### Milestone 0: Environment & Shared Infrastructure
* **Tujuan**: Menyiapkan pondasi kontainer bersama (Shared PostgreSQL, MinIO, Docker Networks, file `.env`).
* **Kriteria Kelulusan**:
  1. File `.env` tersedia dengan seluruh credential yang dikunci.
  2. Jaringan Docker (`gitops-network`, `database-network`, `source-network`, `stream-network`, `compute-network`, `storage-network`, `airflow-network`) terdefinisi.
  3. PostgreSQL container berjalan dan script `init-databases.sh` sukses membuat `airflow_db`, `gitea_db`, dan `warehouse_db`.

---

### Milestone 1: Layer 1 — Data Source & Ingestion
* **Tujuan**: Memastikan data mentah dapat disajikan melalui REST API, file CSV, dan streaming Kafka.
* **Kriteria Kelulusan**:
  1. Mock REST API berjalan di port `8000`, endpoint `/health` return 200, `/api/v1/transactions` mengembalikan JSON sesuai kontrak.
  2. Script generator CSV menghasilkan minimal 500 baris transaksi valid ke `data/batch/`.
  3. Kafka KRaft Broker aktif di port `9092`/`29092` tanpa error Zookeeper.
  4. Producer streaming mengirim minimal 100 record ke topic `campusflow.canteen.transactions`.
  5. Bounded consumer mengambil pesan, menulis hasil dump ke file/MinIO, dan berhenti (*exit code 0*) dalam kurun waktu `< 30` detik tanpa hanging.

---

### Milestone 2: Layer 2 — Processing & Storage
* **Tujuan**: Membangun transactional lakehouse (Delta Lake) dan data warehouse (PostgreSQL Star-Schema).
* **Kriteria Kelulusan**:
  1. Validator Pydantic memproses dataset: data valid masuk ke landing stage, data rusak masuk ke folder `quarantine/`.
  2. Spark Standalone Cluster (Master & Worker) aktif dan terhubung.
  3. PySpark job berhasil menulis ke MinIO:
     - Bronze: `s3a://campusflow/delta/bronze_canteen_transactions/`
     - Silver: `s3a://campusflow/delta/silver_canteen_transactions/` (dengan ACID merge/deduplikasi).
  4. Skrip loader memindahkan data Silver ke staging PostgreSQL.
  5. Perintah `dbt run` dan `dbt test` di database `warehouse_db` berjalan sukses tanpa error, menghasilkan tabel `dim_students`, `dim_canteen_stalls`, `dim_payment_methods`, `dim_date`, `fct_canteen_transactions`, dan `agg_daily_stall_revenue`.

---

### Milestone 3: Layer 3 — Orchestration & Monitoring
* **Tujuan**: Mengotomasi end-to-end flow dengan Airflow 3.4.0 dan menyediakan observabilitas insiden.
* **Kriteria Kelulusan**:
  1. Airflow API Server, Scheduler (LocalExecutor), DAG Processor, dan Triggerer aktif di port `8080`.
  2. Webhook Receiver aktif di port `5001:5000` dan dapat menerima payload alert.
  3. Master DAG `campusflow_canteen_e2e_dag` terdaftar di Airflow tanpa syntax error (`has_import_errors == false`).
  4. Menjalankan DAG end-to-end secara sukses dari ingestion hingga publish metrics.
  5. Saat salah satu task digagalkan secara manual, `on_failure_callback` otomatis mengirim alert JSON ke Webhook Receiver.

---

### Milestone 4: Layer 4 — CI/CD & GitOps Deployment
* **Tujuan**: Mengotomasi pengujian kualitas kode dan deployment DAG berbasis Git.
* **Kriteria Kelulusan**:
  1. Gitea aktif di port `3000`, repository `campusflow-pipeline` terbuat.
  2. act_runner terdaftar pada Gitea Actions dan dapat mengeksekusi job workflow.
  3. Workflow `.gitea/workflows/ci-cd.yaml` sukses mengeksekusi Ruff, Pytest, dan DAG validation.
  4. Airflow GitDagBundle sukses menarik DAG dari Gitea branch `main`.
  5. Skrip `verify_deployment.py` memvalidasi ketersediaan DAG di Airflow API Server paska Git Push.

---

### Milestone 5: End-to-End Cross-Layer Integration
* **Tujuan**: Mengintegrasikan seluruh 13 kontainer dalam satu master Docker Compose.
* **Kriteria Kelulusan**:
  1. Seluruh 13 container berstatus `healthy` / `running`.
  2. Alur data dari sumber (Layer 1) ➔ pemrosesan (Layer 2) ➔ analitik (Warehouse) dapat dipicu satu tombol via Airflow (Layer 3).
  3. Perubahan kode via Git Push (Layer 4) secara otomatis mengupdate DAG dan lolos verifikasi.

---

### Milestone 6: Controlled Failure Injection Testing
* **Tujuan**: Membuktikan ketahanan platform terhadap anomali sesuai indikator Sub-CPMK OBE.
* **Kriteria Kelulusan**:
  - Berhasil mengeksekusi dan mendokumentasikan 5 skenario kegagalan:
    1. REST API Down / 500
    2. Data Contract Schema Violation (Quarantine proof)
    3. Kafka Broker Interruption
    4. Spark Transformation Exception
    5. dbt Test Duplicate Key Assertion

---

### Milestone 7: Final Code Review & Evidence Collection
* **Tujuan**: Menyiapkan bukti teknis lengkap untuk sesi Code Review akhir praktikum.
* **Kriteria Kelulusan**:
  1. Evidence Chain terdokumentasi (Action ➔ Observation ➔ Diagnosis ➔ Fix ➔ Verification).
  2. Seluruh artefak dokumentasi wajib ([Task00.md Bagian 18](file:///D:/Development/DPW/Pertemuan%2014/GravityTask/Task00.md#18-dokumentasi-yang-wajib-dihasilkan)) telah terisi lengkap.
  3. Runbook demo praktikum siap diperagakan.
