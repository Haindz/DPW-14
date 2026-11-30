# Implementation Phases & Tracking — Layer 3: Orchestration & Monitoring

> **Petunjuk Pelaksanaan Bertahap untuk Agent `agy`**  
> **Target Folder**: `3. Orchestration & Monitoring/`  
> **Master Architecture Contract**: [04-LAYER-3-ORCHESTRATION-AND-MONITORING.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/04-LAYER-3-ORCHESTRATION-AND-MONITORING.md)  
> **DAG Flowchart**: [end-to-end-DAG-flow.puml](file:///D:/Development/DPW/Pertemuan%2014/end-to-end-DAG-flow.puml)  
> **Global Roadmap**: [GLOBAL-IMPLEMENTATION-ROADMAP.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/GLOBAL-IMPLEMENTATION-ROADMAP.md)

---

## 1. Progress State Tracker

| Phase | Modul / Komponen | Status | Target Deliverables | Gate Checkpoint / Acceptance |
|---|---|---|---|---|
| **Phase 3.1** | Airflow 3.4.0 Multi-Service | `COMPLETED` | `docker-compose.layer3.yml`, `airflow.cfg` | API Server, Scheduler, Processor, Triggerer online. |
| **Phase 3.2** | Webhook Receiver Service | `COMPLETED` | `webhook/app/main.py`, `webhook/Dockerfile` | HTTP 5001:5000 aktif, endpoint `/alert` return 200. |
| **Phase 3.3** | Failure Callback Module | `COMPLETED` | `plugins/callbacks/alerts.py` | Task fail otomatis memicu POST JSON ke Webhook. |
| **Phase 3.4** | Master End-to-End DAG | `COMPLETED` | `dags/campusflow_canteen_e2e_dag.py` | DAG valid tanpa error, eksekusi sukses end-to-end. |
| **Phase 3.4.1** | E2E Integration Gap Closure | `COMPLETED` | `spark_runner.py`, `campusflow_canteen_e2e_dag.py` | REST+CSV+Kafka aktif, aktual Spark Bronze/Silver & dbt verified. |
| **Phase 3.5** | Controlled Failure Injection | `COMPLETED` | `tests/test_failure_injection.py` | 5 skenario error tertangkap & terkirim ke webhook. |
| **Phase 3.5.1** | Duplicate-Key Assertion Check | `COMPLETED` | `tests/test_failure_injection.py` | FAIL-05 duplicate-key violation terdeteksi di dbt & webhook. |
| **Phase 3.6** | Test Suite & Standalone Integration | `COMPLETED` | `tests/`, `docker-compose.layer3.yml` | `pytest tests/` pass (40/40), syntax Airflow 100% clean. |

---

## 2. Rincian Eksekusi Setiap Phase

### Phase 3.1 — Airflow 3.4.0 Multi-Service Setup
* **Tujuan**: Menjalankan 4 service inti Airflow 3.4.0 menggunakan LocalExecutor dan shared PostgreSQL.
* **Langkah-Langkah**:
  1. Buat `docker-compose.layer3.yml` yang mendefinisikan:
     - `airflow-api-server` (port `8080`)
     - `airflow-scheduler`
     - `airflow-dag-processor`
     - `airflow-triggerer`
  2. Konfigurasi `AIRFLOW__DATABASE__SQL_ALCHEMY_CONN` ke database `airflow_db`.
  3. Siapkan skrip inisialisasi DB Airflow (`airflow db migrate` dan pembuatan user admin).
* **Perintah Pengujian Mandiri**:
  ```bash
  docker compose -f docker-compose.layer3.yml up -d
  curl -s http://localhost:8080/health | grep '"status":"healthy"'
  ```
* **Kriteria Selesai (DoD)**: Seluruh 4 service Airflow berstatus healthy, UI dapat diakses di `http://localhost:8080`.

---

### Phase 3.2 — Webhook Receiver Service
* **Tujuan**: Menyediakan target HTTP webhook penerima notifikasi insiden pipeline.
* **Langkah-Langkah**:
  1. Buat direktori `webhook/app/`.
  2. Implementasikan `webhook/app/main.py` menggunakan FastAPI:
     - `POST /alert`: Memvalidasi payload JSON alert, mencatat ke log dan array riwayat di memori.
     - `GET /alerts`: Mengembalikan daftar riwayat alert yang pernah diterima.
     - `GET /health`: Cek kesehatan service.
  3. Buat `webhook/Dockerfile`.
* **Perintah Pengujian Mandiri**:
  ```bash
  uvicorn webhook.app.main:app --port 5000 &
  curl -X POST http://localhost:5000/alert -H "Content-Type: application/json" \
       -d '{"dag_id":"test","task_id":"t1","severity":"HIGH","error_message":"Unit test alert"}'
  curl -s http://localhost:5000/alerts | grep "Unit test alert"
  ```
* **Kriteria Selesai (DoD)**: Service menerima dan menyimpan alert JSON dengan sukses.

---

### Phase 3.3 — Airflow Failure Callback Integration
* **Tujuan**: Menghubungkan Airflow task failure ke Webhook Receiver.
* **Langkah-Langkah**:
  1. Buat direktori `plugins/callbacks/`.
  2. Implementasikan `plugins/callbacks/alerts.py`:
     - Fungsi `send_failure_alert(context)` yang mengekstrak `dag_id`, `task_id`, `execution_date`, `exception`, dan `log_url` dari context Airflow.
     - Mengirimkan POST request ke `http://webhook-receiver:5000/alert` dengan timeout 5 detik.
* **Perintah Pengujian Mandiri**:
  ```bash
  pytest tests/test_webhook_receiver.py -v
  ```
* **Kriteria Selesai (DoD)**: Callback dapat dieksekusi secara terisolasi dan berhasil mengirim alert HTTP.

---

### Phase 3.4 — Master End-to-End DAG (`campusflow_canteen_e2e_dag`)
* **Tujuan**: Mengimplementasikan master pipeline orkestrasi sesuai alur [end-to-end-DAG-flow.puml](file:///D:/Development/DPW/Pertemuan%2014/end-to-end-DAG-flow.puml).
* **Langkah-Langkah**:
  1. Buat `dags/campusflow_canteen_e2e_dag.py`.
  2. Rangkai task dependency:
     - `init_pipeline`
     - `extract_batch_sources` & `consume_streaming_events` (fork/parallel)
     - `validate_data_contract`
     - `branch_validation_decision`:
       - Jika valid -> `write_raw_data` -> `run_spark_transformations` -> `execute_dbt_models` -> `run_data_quality_checks` -> `publish_pipeline_metrics` -> `pipeline_success`.
       - Jika tidak valid -> `quarantine_invalid_data` -> `send_validation_alert` -> halt.
  3. Pasang parameter `on_failure_callback=send_failure_alert` pada default_args DAG.
  4. Atur retry (`retries=2`) dan execution timeout pada setiap task.
* **Perintah Pengujian Mandiri**:
  ```bash
  docker exec -it airflow-scheduler airflow dags list-import-errors
  docker exec -it airflow-scheduler airflow dags test campusflow_canteen_e2e_dag 2026-11-21
  ```
* **Kriteria Selesai (DoD)**: Zero import errors, visual DAG di Airflow UI sesuai dengan diagram PlantUML, test run sukses hingga finish.

---

### Phase 3.5 — Controlled Failure Injection Testing
* **Tujuan**: Menguji perilaku sistem saat terjadi error dan memvalidasi rekaman alert di Webhook.
* **Langkah-Langkah**:
  1. Buat script `tests/test_failure_injection.py`.
  2. Jalankan simulasi FAIL-01 (Mock REST API dimatikan) -> Buktikan task retry lalu gagal dan webhook menerima alert.
  3. Jalankan simulasi FAIL-02 (Data contract violation) -> Buktikan data masuk karantina dan webhook menerima alert.
* **Kriteria Selesai (DoD)**: Seluruh alert tercatat di Webhook Receiver dengan status code yang benar.

---

### Phase 3.6 — Test Suite & Standalone Integration
* **Tujuan**: Memastikan integritas DAG dan modul testing 100% pass.
* **Langkah-Langkah**:
  1. Jalankan `pytest tests/ -v`.
  2. Update status tabel progress di atas menjadi `COMPLETED`.
