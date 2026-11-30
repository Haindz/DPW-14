# 04 — Layer 3: Orchestration & Monitoring Contract

> **Target Folder**: `3. Orchestration & Monitoring/`  
> **DPW Pertemuan 14 — CampusFlow End-to-End Data Processing Platform**

---

## 1. Lingkup & Batasan Layer (Scope & Boundary)

Layer 3 bertindak sebagai konduktor orkestrasi dan sentral observabilitas platform:
1. **Apache Airflow 3.4.0 Multi-Service Architecture**: Menjalankan API Server, Scheduler (LocalExecutor), DAG Processor mandiri, dan Triggerer.
2. **Master End-to-End DAG**: Mengorkestrasi urutan eksekusi Ingestion (Batch & Stream), Validasi Kontrak, Spark Submit, Delta Lake, dan dbt modeling sesuai alur [end-to-end-DAG-flow.puml](file:///D:/Development/DPW/Pertemuan%2014/end-to-end-DAG-flow.puml).
3. **Webhook Receiver Alerting Service**: Service mandiri penerima notifikasi insiden pipeline HTTP POST.
4. **Failure Callbacks**: Mekanisme `on_failure_callback` otomatis saat task Airflow mengalami kegagalan.
5. **Controlled Failure Injection Playbook**: Skenario teruji untuk membuktikan kehandalan alert sistem saat terjadi anomali.

---

## 2. Dependensi Antar-Layer

- **Upstream**:
  - `1. Data Source & Ingestion`: Airflow men-trigger penarikan REST API, CSV, dan bounded Kafka consumer.
  - `2. Processing & Storage`: Airflow men-trigger validator Pydantic, Spark Master (`spark://spark-master:7077`), dan dbt models.
  - `4. CI-CD & Deployment`: Airflow DAG Processor mengambil versi DAG terbaru dari Gitea via GitDagBundle.
- **Downstream**:
  - Mengirim HTTP alert ke Webhook Receiver dan menyediakan status pipeline untuk Deployment Verification test di Layer 4.

---

## 3. Spesifikasi Apache Airflow 3.4.0

### 3.1 Komponen Service Airflow
1. `airflow-api-server`:
   - Image: `apache/airflow:3.4.0`
   - Port: `8080:8080` (Web UI & REST API)
   - Auth: Basic Auth & Session (`AIRFLOW__API__AUTH_BACKENDS`)
2. `airflow-scheduler`:
   - Executor: `LocalExecutor`
   - Mengelola antrean task dan menjalankan proses lokal/Docker.
3. `airflow-dag-processor`:
   - Terpisah dari scheduler (arsitektur Airflow 3).
   - Men-scan file DAG dari direktori lokal atau mount GitDagBundle.
4. `airflow-triggerer`:
   - Mendukung task asinkron dan deferrable operators.

### 3.2 Metadata Database
- Terkoneksi ke container shared `postgres`:
  ```ini
  AIRFLOW__DATABASE__SQL_ALCHEMY_CONN=postgresql+psycopg2://airflow_user:airflow_secret123@postgres:5432/airflow_db
  ```

### 3.3 Airflow Connections Standar
Airflow harus dikonfigurasi dengan koneksi berikut:
- `conn_postgres_warehouse`: `postgres://warehouse_user:warehouse_secret123@postgres:5432/warehouse_db`
- `conn_spark_cluster`: `spark://spark-master:7077`
- `conn_minio_s3`: S3 connection ke `http://minio:9000` dengan key `minioadmin` / `minioadmin123`
- `conn_webhook_alert`: HTTP connection ke `http://webhook-receiver:5000/alert`

---

## 4. Master DAG Contract: `campusflow_canteen_e2e_dag`

DAG harus mengimplementasikan alur dari [end-to-end-DAG-flow.puml](file:///D:/Development/DPW/Pertemuan%2014/end-to-end-DAG-flow.puml):

```text
                  +---------------------------+
                  |    init_pipeline_run      |
                  +-------------+-------------+
                                |
             +------------------+------------------+
             |                                     |
             v                                     v
+-------------------------+           +-------------------------+
|   extract_batch_sources |           | consume_streaming_events|
|     (REST API & CSV)    |           |     (Kafka Bounded)     |
+------------+------------+           +------------+------------+
             |                                     |
             +------------------+------------------+
                                |
                                v
                  +---------------------------+
                  |  validate_data_contract   |
                  +-------------+-------------+
                                |
                   [ Data Contract Passed? ]
                                |
                 +--------------+--------------+
                 |                             |
             (Yes)                            (No)
                 |                             |
                 v                             v
+---------------------------------+   +---------------------------------+
|  stage_and_write_raw_data       |   | reject_invalid_data             |
+----------------+----------------+   +----------------+----------------+
                 |                                     |
                 v                                     v
+---------------------------------+   +---------------------------------+
|  run_spark_transformations      |   | send_validation_webhook_alert   |
|  (Bronze & Silver Delta Lake)   |   +---------------------------------+
+----------------+----------------+                    |
                 |                                     v
                 v                            [ HALT PIPELINE ]
+---------------------------------+
|  execute_dbt_models             |
|  (Postgres Gold Star-Schema)    |
+----------------+----------------+
                 |
                 v
+---------------------------------+
|  run_data_quality_checks        |
|  (dbt test / Table Assertions)  |
+----------------+----------------+
                 |
                   [ Quality Checks Passed? ]
                 |                             |
             (Yes)                            (No)
                 |                             |
                 v                             v
+---------------------------------+   +---------------------------------+
|  publish_pipeline_metrics       |   | record_quality_failure          |
+----------------+----------------+   +----------------+----------------+
                 |                                     |
                 v                                     v
+---------------------------------+   +---------------------------------+
|     pipeline_success            |   | send_quality_webhook_alert      |
+---------------------------------+   +---------------------------------+
```

### Aturan Teknis Task DAG:
1. **Idempotensi**: Setiap task menggunakan partisi tanggal eksekusi `{{ ds }}` atau batch run ID. Menjalankan ulang DAG dengan tanggal yang sama tidak menghasilkan data duplikat di Delta Lake atau Warehouse.
2. **XCom Discipline**: Dilarang melempar DataFrame atau record data mentah melalui XCom. Hanya simpan path S3, jumlah baris (*row count*), status flag (`SUCCESS`/`FAILED`), dan execution metadata.
3. **Timeouts & Retries**:
   - Ingestion tasks: `retries=2`, `retry_delay=timedelta(seconds=20)`, `execution_timeout=timedelta(minutes=3)`.
   - Spark & dbt tasks: `retries=1`, `retry_delay=timedelta(seconds=30)`, `execution_timeout=timedelta(minutes=10)`.
   - Streaming consumer: WAJIB memiliki batas waktu (`timeout-seconds=15`).

---

## 5. Webhook Receiver & Alerting Contract

### 5.1 Service Webhook Receiver
- **Container Name**: `webhook-receiver`
- **Framework**: FastAPI / Flask
- **Host Port**: `5001` | **Container Port**: `5000`
- **Network**: `source-network`, `airflow-network`
- **Endpoints**:
  - `POST /alert`: Menerima payload JSON notifikasi error.
  - `GET /alerts`: Mengembalikan daftar histori alert yang tersimpan di memori/file.
  - `GET /health`: Healthcheck status.

### 5.2 Skema JSON Alert Payload
```json
{
  "alert_id": "ALT-20261121-001",
  "timestamp": "2026-11-21T13:50:00Z",
  "severity": "CRITICAL",
  "dag_id": "campusflow_canteen_e2e_dag",
  "task_id": "validate_data_contract",
  "execution_date": "2026-11-21T13:00:00Z",
  "error_message": "Data contract validation failed: 15% error rate exceeded threshold (5%)",
  "log_url": "http://localhost:8080/log?dag_id=campusflow_canteen_e2e_dag&task_id=validate_data_contract&execution_date=2026-11-21T13:00:00Z"
}
```

### 5.3 Airflow Callback Implementation (`callbacks/alerts.py`)
```python
import requests
import json
import logging

WEBHOOK_URL = "http://webhook-receiver:5000/alert"

def send_airflow_failure_alert(context):
    task_instance = context.get('task_instance')
    dag_id = context.get('dag').dag_id if context.get('dag') else "unknown_dag"
    task_id = task_instance.task_id if task_instance else "unknown_task"
    execution_date = str(context.get('execution_date'))
    exception = str(context.get('exception'))
    log_url = task_instance.log_url if task_instance else ""

    payload = {
        "timestamp": execution_date,
        "severity": "ERROR",
        "dag_id": dag_id,
        "task_id": task_id,
        "error_message": exception,
        "log_url": log_url
    }

    try:
        response = requests.post(WEBHOOK_URL, json=payload, timeout=5)
        logging.info(f"Alert sent to webhook receiver, status: {response.status_code}")
    except Exception as e:
        logging.error(f"Failed to deliver webhook alert: {e}")
```

---

## 6. Skenario Failure Injection (Simulasi Kegagalan Terkendali)

Sesuai indikator OBE (Sub-CPMK) Pertemuan 14, sistem harus dapat diuji dengan skenario kegagalan:

| ID Skenario | Titik Kegagalan | Cara Injeksi | Perilaku yang Diharapkan |
|---|---|---|---|
| **FAIL-01** | Mock REST API Mati / 500 | `curl -X POST http://localhost:8000/api/v1/simulate/failure?mode=500` | Task `extract_batch_sources` retry 2x, lalu gagal. Webhook menerima alert kegagalan REST API. |
| **FAIL-02** | Pelanggaran Data Contract | Injeksi baris CSV dengan `quantity=-5` atau `item_category='INVALID'` | Task `validate_data_contract` menangkap anomali, mengisolasi baris ke MinIO Quarantine, dan trigger webhook alert. |
| **FAIL-03** | Kafka Broker Mati | Matikan container Kafka (`docker stop kafka`) | Consumer timeout tanpa hanging, task retry lalu gagal secara anggun (*graceful failure*). |
| **FAIL-04** | Spark Job Error | Parameter memori atau path S3 salah di job submit | Task Spark gagal, log detail tercatat di Airflow, callback webhook terpicu. |
| **FAIL-05** | dbt Test Assertion Failure | Injeksi duplicate ID pada tabel warehouse sebelum `dbt test` | `dbt test` mengembalikan exit code 1, task Airflow gagal, webhook alert terkirim. |

---

## 7. Struktur Folder Internal yang Disetujui

```text
3. Orchestration & Monitoring/
├── dags/
│   ├── campusflow_canteen_e2e_dag.py # Master DAG
│   └── subdag_ingestion.py           # Reusable task groups
├── plugins/
│   ├── __init__.py
│   ├── operators/                    # Custom Airflow operators (if any)
│   └── callbacks/
│       ├── __init__.py
│       └── alerts.py                 # Failure callback logic
├── webhook/
│   ├── app/
│   │   ├── __init__.py
│   │   └── main.py                   # FastAPI Webhook Receiver
│   ├── Dockerfile
│   └── requirements.txt
├── config/
│   └── airflow.cfg.template          # Base configuration template
├── tests/
│   ├── test_dag_integrity.py        # Pytest ensuring DAG loads with zero syntax errors
│   ├── test_dag_dependencies.py     # Checks task upstream/downstream topology
│   └── test_webhook_receiver.py     # Pytest for alert receiving endpoint
├── docker-compose.layer3.yml         # Standalone compose for Layer 3 dev
├── requirements.txt                  # Local dependencies (apache-airflow, requests, pytest)
└── LAYER_CONTRACT.md                 # Operational instructions for agy
```

---

## 8. Prosedur Verifikasi Mandiri (Self-Verification for `agy`)

```bash
# 1. Jalankan Unit Tests DAG & Webhook
pytest tests/ -v

# 2. Uji Integritas Syntax DAG (No Import Errors)
python -m pytest tests/test_dag_integrity.py

# 3. Uji Webhook Receiver Standalone
uvicorn webhook.app.main:app --port 5000 &
curl -X POST http://localhost:5000/alert \
     -H "Content-Type: application/json" \
     -d '{"dag_id":"test","task_id":"test_task","severity":"HIGH","error_message":"Test alert"}'
curl -s http://localhost:5000/alerts | grep "Test alert"

# 4. Uji Trigger DAG via Airflow CLI
airflow dags test campusflow_canteen_e2e_dag 2026-11-21
```
