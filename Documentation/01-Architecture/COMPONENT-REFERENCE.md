# CampusFlow — Component & Configuration Reference

**Project:** CampusFlow — End-to-End Distributed Data Processing Platform  
**Document ID:** ARCH-003  
**Version:** 1.0.0 (Production Verified)  
**Last Updated:** 2026-11-24  

---

## 1. Master Component Reference Matrix

Platform CampusFlow beroperasi di atas 14 kontainer microservices Docker yang dikelompokkan ke dalam empat layer arsitektur:

| # | Container Name | Layer | Base Image | Ports (Host:Container) | Volume Mounts | Health Check |
|---|---|:---:|---|:---:|---|---|
| 1 | `mock-rest-api` | Layer 1 | `python:3.11-slim` | `8000:8000` | Local code bind-mount | `GET /health` (interval: 10s) |
| 2 | `kafka` | Layer 1 | `confluentinc/cp-kafka:7.6.1` | `9092:9092` | `kafka_data:/var/lib/kafka/data` | `nc -z localhost 9092` |
| 3 | `minio` | Layer 2 | `quay.io/minio/minio:latest` | `9000:9000`, `9001:9001` | `minio_data:/data` | `GET /minio/health/live` |
| 4 | `spark-master` | Layer 2 | `apache/spark:3.5.1-python3` | `7077:7077`, `8081:8080` | `./spark/jobs:/opt/spark/jobs:ro` | Spark UI & port check |
| 5 | `spark-worker` | Layer 2 | `apache/spark:3.5.1-python3` | `8082:8081` | `./spark/jobs:/opt/spark/jobs:ro` | Worker registration check |
| 6 | `postgres` | Layer 2 | `postgres:16-alpine` | `5432:5432` (internal) | `postgres_data:/var/lib/postgresql/data` | `pg_isready -U postgres` |
| 7 | `warehouse-proxy` | Layer 2 | `alpine/socat:latest` | `5432:5432` (host) | — | TCP socket bind listen |
| 8 | `airflow-api-server` | Layer 3 | `apache/airflow:3.4.0` | `8080:8080` | `./dags:/opt/airflow/dags` | `GET /api/v2/monitor/health` |
| 9 | `airflow-scheduler` | Layer 3 | `apache/airflow:3.4.0` | — | `./dags:/opt/airflow/dags` | `airflow jobs check (timeout: 30s)` |
| 10 | `airflow-dag-processor`| Layer 3| `apache/airflow:3.4.0` | — | `./dags:/opt/airflow/dags` | `airflow jobs check (timeout: 30s)` |
| 11 | `airflow-triggerer` | Layer 3 | `apache/airflow:3.4.0` | — | `./dags:/opt/airflow/dags` | `airflow jobs check (timeout: 30s)` |
| 12 | `webhook-receiver` | Layer 3 | `python:3.11-slim` | `5001:5000` | Local code bind-mount | `GET /health` (interval: 10s) |
| 13 | `gitea` | Layer 4 | `gitea/gitea:1.22.0` | `3000:3000`, `2222:22` | `gitea_data:/data` | `GET /api/healthz` |
| 14 | `act_runner` | Layer 4 | `gitea/act_runner:0.2.11` | — | `/var/run/docker.sock` | Process daemon loop |

---

## 2. Environment Configuration Reference

### A. Shared Storage & Object Storage (MinIO)
- `MINIO_ENDPOINT`: `http://minio:9000` (internal network) / `http://localhost:9000` (host)
- `MINIO_ROOT_USER`: `minioadmin`
- `MINIO_ROOT_PASSWORD`: `minioadmin123`
- `MINIO_BUCKET`: `campusflow`
- `AWS_ACCESS_KEY_ID`: `minioadmin`
- `AWS_SECRET_ACCESS_KEY`: `minioadmin123`
- `AWS_DEFAULT_REGION`: `us-east-1`

### B. Streaming Message Bus (Kafka)
- `KAFKA_BROKER_INTERNAL`: `kafka:29092`
- `KAFKA_BROKER_EXTERNAL`: `localhost:9092`
- `KAFKA_TOPIC_TRANSACTIONS`: `campusflow.canteen.transactions`
- `KAFKA_NODE_ID`: `1`
- `KAFKA_PROCESS_ROLES`: `broker,controller` (KRaft mode)

### C. Processing Engine (Apache Spark & Delta Lake)
- `SPARK_MASTER_URL`: `spark://spark-master:7077`
- `SPARK_RUNNER_URL`: `http://spark-master:5050/submit`
- `SPARK_SUBMIT_TIMEOUT`: `600` (ditingkatkan dari 300s untuk mengantisipasi disk I/O WSL2 - ISS-10)
- Delta Lake Packages: `io.delta:delta-spark_2.12:3.1.0,org.apache.hadoop:hadoop-aws:3.3.4,org.postgresql:postgresql:42.6.0`

### D. PostgreSQL Data Warehouse & dbt
- `POSTGRES_HOST`: `postgres` (internal Docker) / `localhost` (host via warehouse-proxy)
- `POSTGRES_PORT`: `5432`
- `POSTGRES_DB`: `warehouse_db`
- `POSTGRES_USER`: `warehouse_user`
- `POSTGRES_PASSWORD`: `warehouse_secret123`
- `DBT_PROJECT_DIR`: `/opt/airflow/dags/dbt_campusflow` (di dalam container Airflow)

### E. Apache Airflow 3.4.0 Core Configuration
- `AIRFLOW__CORE__EXECUTOR`: `LocalExecutor`
- `AIRFLOW__DATABASE__SQL_ALCHEMY_CONN`: `postgresql+psycopg2://airflow:airflow@postgres:5432/airflow_db`
- `AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION`: `false`
- `AIRFLOW__CORE__LOAD_EXAMPLES`: `false`
- `AIRFLOW__API__AUTH_BACKENDS`: `airflow.api.auth.backend.basic_auth,airflow.api.auth.backend.session`
- `AIRFLOW__DAG_BUNDLES__CAMPUSFLOW_REPO__TRACKING_REF`: `main`
- `AIRFLOW__DAG_BUNDLES__CAMPUSFLOW_REPO__SUBDIR`: `3. Orchestration & Monitoring/dags`

### F. Alerting & Webhook Service
- `WEBHOOK_RECEIVER_URL`: `http://webhook-receiver:5000/alert` (internal) / `http://localhost:5001/alert` (host)
- `ALERT_STORAGE_MODE`: In-memory list dengan limit 100 insiden

---

## 3. Docker Compose Layer Architecture

Sistem diatur ke dalam beberapa berkas compose modular:
1. `docker-compose.layer1.yml`: Layanan `mock-rest-api` dan `kafka`.
2. `docker-compose.layer2.yml`: Layanan `minio`, `spark-master`, `spark-worker`, `postgres`.
3. `docker-compose.layer3.yml`: Layanan `airflow-api-server`, `airflow-scheduler`, `airflow-dag-processor`, `airflow-triggerer`, `webhook-receiver`.
4. `docker-compose.layer4.yml`: Layanan `gitea`, `act_runner`.
5. Jembatan Mandiri: `warehouse-proxy` (`socat TCP-LISTEN:5432,fork,reuseaddr TCP:postgres:5432`).
