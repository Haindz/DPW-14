# Operational Contract — Layer 3: Orchestration & Monitoring

> **Petunjuk untuk Agent `agy` yang berjalan di folder ini**  
> **Phase Execution Guide**: [IMPLEMENTATION_PHASES.md](file:///D:/Development/DPW/Pertemuan%2014/3.%20Orchestration%20%26%20Monitoring/IMPLEMENTATION_PHASES.md)  
> **Master Architecture Contract**: [04-LAYER-3-ORCHESTRATION-AND-MONITORING.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/04-LAYER-3-ORCHESTRATION-AND-MONITORING.md)  
> **DAG Flowchart**: [end-to-end-DAG-flow.puml](file:///D:/Development/DPW/Pertemuan%2014/end-to-end-DAG-flow.puml)  
> **Global Tracking & Debugging**: [GLOBAL-IMPLEMENTATION-ROADMAP.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/GLOBAL-IMPLEMENTATION-ROADMAP.md) | [DEBUGGING-AND-TRACKING-PLAYBOOK.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/DEBUGGING-AND-TRACKING-PLAYBOOK.md)

---

## 1. Misi Anda di Folder Ini

Anda adalah agent spesialis **Data Orchestration & Monitoring** untuk platform CampusFlow. Tugas Anda:
1. Mengonfigurasi arsitektur **Apache Airflow 3.4.0** (API Server port `8080`, Scheduler LocalExecutor, DAG Processor, Triggerer).
2. Membangun master DAG `campusflow_canteen_e2e_dag` yang mengorkestrasi Ingestion, Validasi, Spark Submit, Delta Lake, dan dbt modeling sesuai alur resmi di `end-to-end-DAG-flow.puml`.
3. Mengimplementasikan **Webhook Receiver Alerting Service** berbasis FastAPI/Flask pada port `5001:5000`.
4. Mengimplementasikan **Airflow Failure Callbacks** (`on_failure_callback`) yang mengirim JSON payload alert ke Webhook Receiver saat task gagal.
5. Menyiapkan skenario uji coba **Failure Injection Playbook** (membuktikan notifikasi kegagalan bekerja).

---

## 2. Alur Pelaksanaan Bertahap (Phased Execution)

Jangan membuat semua komponen sekaligus! Ikuti panduan rinci di [IMPLEMENTATION_PHASES.md](file:///D:/Development/DPW/Pertemuan%2014/3.%20Orchestration%20%26%20Monitoring/IMPLEMENTATION_PHASES.md):

1. **Phase 3.1**: Airflow 3.4.0 Multi-Service Setup (`docker-compose.layer3.yml`, `airflow.cfg`)
2. **Phase 3.2**: Webhook Receiver Service (`webhook/app/main.py`, `webhook/Dockerfile`)
3. **Phase 3.3**: Failure Callback Integration (`plugins/callbacks/alerts.py`)
4. **Phase 3.4**: Master End-to-End DAG (`dags/campusflow_canteen_e2e_dag.py`)
5. **Phase 3.5**: Controlled Failure Injection Testing (`tests/test_failure_injection.py`)
6. **Phase 3.6**: Test Suite & Standalone Integration (`tests/`, `pytest`)

---

## 3. Batasan (Boundaries)

- **Dilarang**: Menggunakan XCom untuk data berat (DataFrame/raw records), membuat task streaming yang menggantung tanpa batas (*infinite loop*), atau melewatkan penanganan kegagalan (*failure callbacks*).
- **Metadata Database**: Harus tersambung ke `postgresql://airflow_user:airflow_secret123@postgres:5432/airflow_db`.
- **Integrasi DAG**: Harus kompatibel dengan mekanisme `GitDagBundle` yang disediakan oleh Layer 4.

---

## 4. Perintah Validasi Mandiri

```bash
# 1. Jalankan unit test integritas DAG
pytest tests/ -v

# 2. Uji Webhook Receiver lokal
python -m uvicorn webhook.app.main:app --port 5000

# 3. Uji syntax DAG dengan Airflow CLI
airflow dags list-import-errors
airflow dags show campusflow_canteen_e2e_dag
```
