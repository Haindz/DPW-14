# CampusFlow — System Architecture Specification

**Project:** CampusFlow — End-to-End Distributed Data Processing Platform  
**Document ID:** ARCH-001  
**Version:** 1.0.0 (Production Verified)  
**Last Updated:** 2026-11-24  

---

## 1. Executive System Overview

**CampusFlow** adalah platform pemrosesan data analitik terdistribusi modern (*modern data platform*) yang dirancang khusus untuk memproses, memvalidasi, mentransformasi, dan memodelkan data transaksi kantin kampus secara *real-time* dan *batch* dalam arsitektur **Lakehouse** berbasis open-source.

Platform ini memadukan konsep data engineering enterprise:
- **Multi-Channel Ingestion:** Batch REST API, Batch CSV, dan Distributed Real-Time Streaming via Apache Kafka.
- **Data Contracts & Quarantining:** Validasi skema kanonikal berbasis Pydantic sebelum mendarat di storage.
- **Medallion Lakehouse Architecture:** Raw Landing $\rightarrow$ Bronze Delta Table (Append-only) $\rightarrow$ Silver Delta Table (ACID MERGE & Deduplication) berbasis Apache Spark & Delta Lake di MinIO S3 Object Storage.
- **Modern Analytical Warehouse:** Pemodelan dimensional Star Schema (Facts, Dimensions, Aggregates) menggunakan **dbt (data build tool)** di atas PostgreSQL Warehouse.
- **End-to-End Orchestration:** Orkestrasi alur kerja terpadu berbasis **Apache Airflow 3.4.0** dengan pelacakan Git-based DAG Bundles.
- **Continuous Integration & Delivery (CI/CD):** Pengujian otomatis (lint, unit tests, DAG validation) menggunakan Gitea dan `act_runner`.
- **Operational Monitoring & Incident Alerting:** Observabilitas runtime berbasis REST API dan Webhook Incident Alerting otomatis.

---

## 2. High-Level Architecture Diagram (PlantUML)

```plantuml
@startuml CampusFlow_System_Architecture
!theme plain
skinparam componentStyle uml2
skinparam backgroundColor #FAFAFA

title CampusFlow — End-to-End Platform Architecture

package "Layer 1: Data Sources & Ingestion" {
    [Mock Canteen REST API\n(:8000)] as REST_SRC
    [Canteen CSV Seed\n(/data/*.csv)] as CSV_SRC
    [POS / Student Card\nEvent Generator] as KAFKA_GEN
    queue "Apache Kafka Broker\n(:9092 / :29092 KRaft)" as KAFKA
}

package "Layer 2: Storage & Distributed Processing (Lakehouse)" {
    database "MinIO S3 Object Storage\n(:9000 API / :9001 Console)" as MINIO {
        folder "raw/ (batch & stream landing)" as S3_RAW
        folder "delta/bronze_canteen_transactions" as S3_BRONZE
        folder "delta/silver_canteen_transactions" as S3_SILVER
    }
    
    node "Apache Spark Cluster" {
        [Spark Master\n(:7077 / :8081 WebUI)] as SPARK_M
        [Spark Worker\n(:8082 WebUI)] as SPARK_W
        [Spark Runner Daemon\n(:5050 HTTP Submit)] as SPARK_RUNNER
    }
}

package "Layer 2: Data Warehouse & Analytics" {
    database "PostgreSQL Data Warehouse\n(:5432 warehouse_db)" as PG_WH {
        package "staging schema" {
            [stg_canteen_transactions] as STG_TABLE
            [stg_transactions (view)] as STG_VIEW
        }
        package "gold schema (Star Schema)" {
            [fct_canteen_transactions] as GOLD_FACT
            [dim_students] as DIM_STUDENT
            [dim_canteen_stalls] as DIM_STALL
            [dim_date] as DIM_DATE
            [dim_payment_methods] as DIM_PM
            [agg_daily_stall_revenue] as GOLD_AGG
        }
    }
    [TCP Port Forwarder\n(warehouse-proxy :5432)] as WH_PROXY
}

package "Layer 3: Orchestration & Monitoring" {
    node "Apache Airflow 3.4.0 Cluster" {
        [airflow-api-server\n(:8080)] as AF_API
        [airflow-scheduler] as AF_SCHED
        [airflow-dag-processor] as AF_DAGP
        [airflow-triggerer] as AF_TRIG
    }
    [FastAPI Webhook Receiver\n(:5001 Incident Alerting)] as WEBHOOK
}

package "Layer 4: CI/CD & Deployment" {
    [Gitea Local Git Service\n(:3000 Web / :2222 SSH)] as GITEA
    [act_runner (Gitea Actions Daemon)] as ACT_RUNNER
}

' Ingestion Flow
REST_SRC --> AF_SCHED : Polled by extract_batch_sources
CSV_SRC --> AF_SCHED : Read by extract_batch_sources
KAFKA_GEN --> KAFKA : Publishes real-time POS events
KAFKA --> AF_SCHED : Bounded consumer (consume_streaming_events)

' Landing Flow
AF_SCHED --> S3_RAW : Stages raw JSON to MinIO

' Spark Processing Flow
AF_SCHED --> SPARK_RUNNER : HTTP POST /submit (Batch ID & Input Path)
SPARK_RUNNER --> SPARK_M : Submits PySpark Jobs
SPARK_M --> SPARK_W : Dispatches tasks
SPARK_W --> S3_RAW : Reads validated raw
SPARK_W --> S3_BRONZE : Appends Bronze Delta Table
SPARK_W --> S3_SILVER : ACID MERGE to Silver Delta Table
SPARK_W --> STG_TABLE : Loads Silver to Staging via JDBC

' dbt Modeling Flow
AF_SCHED --> PG_WH : Executes dbt run & dbt test
STG_TABLE --> STG_VIEW : Referenced by staging view
STG_VIEW --> GOLD_FACT : Transforms into Fact
STG_VIEW --> DIM_STUDENT : Upserts Dimensions
STG_VIEW --> DIM_STALL
STG_VIEW --> DIM_DATE
STG_VIEW --> DIM_PM
GOLD_FACT --> GOLD_AGG : Materializes Aggregates

' Orchestration & Alerting
AF_SCHED --> WEBHOOK : on_failure_callback sends incident alerts
GITEA --> ACT_RUNNER : Triggers CI/CD on git push
GITEA --> AF_DAGP : GitDagBundle pulls latest main revision

@enduml
```

---

## 3. Technology Stack Reference

| Kategori | Teknologi | Versi | Peran dalam Platform |
|---|---|---|---|
| **Language Runtime** | Python | 3.11 / 3.12 / 3.13 | Core scripts, Spark jobs, Airflow DAG, CLI, dbt |
| **Streaming Broker** | Apache Kafka (Confluent CP) | 7.6.1 (KRaft) | Event stream messaging bus (tanpa Zookeeper) |
| **Object Storage** | MinIO (S3 Compatible) | RELEASE.2024+ | Local Cloud Object Store untuk Data Lake |
| **Table Format** | Delta Lake (delta-spark) | 3.1.0 / 3.2.0 | ACID Transactional Storage, Time-Travel, MERGE |
| **Compute Engine** | Apache Spark | 3.5.1 (Standalone) | Distributed Batch Ingestion, Standardization, Deduplication |
| **Data Warehouse** | PostgreSQL | 16-Alpine | Relational Data Warehouse (Staging & Gold Star-Schema) |
| **Data Modeling** | dbt (data build tool) | 1.12.7 (`dbt-postgres` 1.11.0) | SQL transformation, SCD, Data Quality Testing |
| **Orchestration** | Apache Airflow | 3.4.0 (LocalExecutor) | Master Workflow Orchestrator, GitDagBundle tracking |
| **CI/CD Platform** | Gitea + act_runner | 1.22 + 0.2.11 | Self-hosted GitHub Actions-compatible CI/CD |
| **Alerting Service** | FastAPI + Uvicorn | 0.111+ | Stateless Webhook Alert Receiver & Incident Registry |
| **Container Platform** | Docker Desktop + WSL2 | Engine 26+ | Microservice container isolation & orchestration |

---

## 4. Layer Responsibilities & Architecture

### Layer 1: Data Source & Ingestion
- **Mock REST API (`mock-rest-api`):** Menyediakan historical POS transactions via HTTP REST API (`/api/v1/transactions`).
- **CSV Batch Seed:** Dataset statis baseline transaksi kantin yang mencakup informasi mahasiswa, stand kantin, item, harga, dan metode pembayaran.
- **Apache Kafka (`kafka`):** Event streaming broker dengan topic tunggal `campusflow.canteen.transactions` (3 partisi) yang menerima simulasi tapping kartu mahasiswa / transaksi QRIS real-time.

### Layer 2: Processing & Storage (Lakehouse)
- **MinIO Object Storage (`minio`):** Menyimpan tiga tier data lake:
  1. `raw/`: Raw landing zone dari sumber REST, CSV, dan Kafka.
  2. `delta/bronze_canteen_transactions`: Append-only raw tabular storage dengan Delta transaction log.
  3. `delta/silver_canteen_transactions`: Cleaned, type-normalized, partitioned by `transaction_date`, dan deduplicated via ACID `MERGE`.
  4. `quarantine/`: Tempat penyimpanan transaksi yang melanggar kontrak data.
- **Apache Spark Master & Worker (`spark-master`, `spark-worker`):** Menjalankan job PySpark terdistribusi. Dilengkapi daemon HTTP `spark_runner.py` (port 5050) untuk eksekusi non-blocking dari Airflow.
- **PostgreSQL Data Warehouse (`postgres`):**
  - **Schema `staging`:** Memuat tabel staging `stg_canteen_transactions` hasil sinkronisasi dari Delta Silver.
  - **Schema `gold`:** Star schema analitik yang terdiri dari 1 tabel fakta (`fct_canteen_transactions`), 4 tabel dimensi (`dim_students`, `dim_canteen_stalls`, `dim_date`, `dim_payment_methods`), dan 1 tabel agregasi bisnis (`agg_daily_stall_revenue`).
- **Warehouse Proxy (`warehouse-proxy`):** TCP forwarder (port 5432) yang memfasilitasi akses koneksi host Windows ke PostgreSQL tanpa mengekspos network container secara destruktif (ADR-004).

### Layer 3: Orchestration & Monitoring
- **Apache Airflow 3.4.0:**
  - `airflow-api-server`: Melayani REST API v2 dan Web UI.
  - `airflow-scheduler`: Menjalankan penjadwalan DAG dan task execution state machine.
  - `airflow-dag-processor`: Melakukan compile DAG dan integrasi `GitDagBundle`.
  - `airflow-triggerer`: Menangani asynchronous deferrable operators.
- **Webhook Receiver (`webhook-receiver`):** Layanan HTTP FastAPI yang menangani payload `on_failure_callback` dari Airflow dan alert operasional.

### Layer 4: CI/CD & Deployment
- **Gitea (`gitea`):** Repositori Git internal yang menampung codebase pipeline (`campusflow/campusflow-pipeline`).
- **act_runner (`act_runner`):** Runner daemon yang mengeksekusi workflow Gitea Actions (`ci-cd.yaml`): linting, unit tests, DAG validation, dan deployment verification.

---

## 5. Network Topology & Service Port Reference

Seluruh layanan berjalan pada isolated bridge network Docker (`compute-network`, `infra-network`, `storage-network`):

| Container Name | Service | Internal Port | Host Port | Protocol | Health Probe |
|---|---|:---:|:---:|:---:|---|
| `mock-rest-api` | Mock Canteen API | 8000 | 8000 | HTTP | `GET /health` |
| `kafka` | Kafka KRaft Broker | 29092 / 9092 | 9092 | TCP / Kafka | `nc -z localhost 9092` |
| `minio` | MinIO Object Store | 9000 / 9001 | 9000 / 9001 | HTTP / S3 | `GET /minio/health/live` |
| `spark-master` | Spark Master WebUI | 8080 / 7077 | 8081 / 7077 | HTTP / Spark | `GET /` |
| `spark-master` | Spark Runner Daemon | 5050 | — | HTTP | `GET /health` |
| `spark-worker` | Spark Worker WebUI | 8081 | 8082 | HTTP | Process check |
| `postgres` | PostgreSQL Database | 5432 | — | TCP / Postgres | `pg_isready -U postgres` |
| `warehouse-proxy` | TCP Port Bridge | 5432 | 5432 | TCP | TCP socket listen |
| `airflow-api-server` | Airflow WebUI & API | 8080 | 8080 | HTTP | `GET /api/v2/monitor/health` |
| `airflow-scheduler` | Airflow Scheduler | 8080 | — | Python CLI | `airflow jobs check` |
| `airflow-dag-processor` | Airflow DAG Parser | 8080 | — | Python CLI | `airflow jobs check` |
| `airflow-triggerer` | Airflow Triggerer | 8080 | — | Python CLI | `airflow jobs check` |
| `webhook-receiver` | Incident Alert API | 5000 | 5001 | HTTP | `GET /health` |
| `gitea` | Gitea Git Server | 3000 / 22 | 3000 / 2222 | HTTP / SSH | `GET /api/healthz` |
| `act_runner` | Gitea Actions Daemon | — | — | gRPC / Poll | Process daemon loop |

---

## 6. Storage & Data Persistence Architecture

Semua layer didesain dengan persistensi data berbasis Docker Named Volumes:
1. `postgres_data`: Volume penyimpanan fisik database PostgreSQL.
2. `minio_data`: Volume penyimpanan fisik bucket S3 MinIO.
3. `gitea_data`: Volume penyimpanan Git repository dan SQLite database.
4. `airflow_dag_bundles`: Cache bundle Git DAG yang diekstrak oleh Airflow.

> [!IMPORTANT]
> Operasi shutdown atau maintenance sistem **DILARANG MENGGUNAKAN** flag `-v` (`docker compose down -v`) untuk menjaga keutuhan volume dan integritas data warehouse.

---

## 7. Known Architectural Boundaries & Accepted Deviations

1. **ADR-004: Standalone `warehouse-proxy` Bridge Container:** Jembatan port forwarder 5432 ke database PostgreSQL berjalan di luar docker-compose untuk mematuhi larangan menghapus volume atau container database utama yang sedang aktif (`ACCEPTED DEVIATION`).
2. **Ketiadaan Prometheus & Grafana TSDB (ISS-11):** Platform memanfaatkan native Health REST API, Spark Web UI, MinIO console, dan Webhook Incident Alerting service sebagai observabilitas utama (`ACCEPTED DEVIATION`).
3. **Dualisme Prefix Streaming (ISS-05):** Default CLI standalone `consumer.py` menggunakan `raw/kafka_stream/`, sedangkan DAG Airflow menggunakan `raw/stream/`. Keduanya valid dan diproses secara eksplisit oleh validator (`OPEN Non-blocking`).
