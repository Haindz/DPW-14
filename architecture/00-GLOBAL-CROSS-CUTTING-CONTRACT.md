# 00 — Global & Cross-Cutting Architecture Contract

> **DPW Pertemuan 14 — CampusFlow End-to-End Data Processing Platform**  
> **Source of Truth for Shared Infrastructure, Ports, Networks, Databases, and Environment Variables**

---

## 1. Ikhtisar Cross-Cutting

Sesuai dengan keputusan arsitektur di [Task00.md](file:///D:/Development/DPW/Pertemuan%2014/GravityTask/Task00.md) dan diagram [Local-Docker-Deployment-Architecture.puml](file:///D:/Development/DPW/Pertemuan%2014/Local-Docker-Deployment-Architecture.puml), platform CampusFlow menggunakan pendekatan **Local-First Containerized Architecture**.

Agar setiap layer dapat dikembangkan secara independen oleh agent `agy`, seluruh dependensi silang (shared services, jaringan, port, dan user database) dikunci di dalam dokumen ini sebagai kontrak tak berubah (*immutable contract*).

---

## 2. Shared Database Contract (PostgreSQL 16)

Untuk efisiensi resource laptop/PC lokal (RAM & CPU), platform menggunakan **satu container PostgreSQL 16**, namun dipartisi secara ketat menjadi **3 database dan user terpisah**.

```
PostgreSQL Container (Host: postgres, Internal Port: 5432, Host Port: 5432)
├── Database: airflow_db   | User: airflow_user   | Owner: Layer 3 (Airflow Metadata)
├── Database: gitea_db     | User: gitea_user     | Owner: Layer 4 (GitOps Source of Truth)
└── Database: warehouse_db | User: warehouse_user | Owner: Layer 2 (Analytical Warehouse / Gold)
```

### 2.1 Kredensial & Detail Koneksi Database

| Database Name | User | Default Password | Port | Scope / Layer | Keterangan |
|---|---|---|---|---|---|
| `airflow_db` | `airflow_user` | `airflow_secret123` | `5432` | Layer 3 (Orchestration) | Menyimpan metadata scheduler, DAG runs, task instances, triggerer, dsb. |
| `gitea_db` | `gitea_user` | `gitea_secret123` | `5432` | Layer 4 (CI/CD) | Menyimpan repository git, users, commit records, action logs. |
| `warehouse_db` | `warehouse_user` | `warehouse_secret123` | `5432` | Layer 2 & 3 (Storage & Analytics) | Target DDL star-schema dbt (`dim_`, `fct_`, `agg_`). |
| `postgres` (Admin) | `postgres` | `postgres_root123` | `5432` | Infrastructure Init | User superuser untuk provisioning database di awal. |

### 2.2 Skrip Inisialisasi Database Otomatis (`/docker-entrypoint-initdb.d/init-databases.sh`)
Container PostgreSQL harus menjalankan inisialisasi skrip otomatis saat startup pertama:
```bash
#!/bin/bash
set -e

function create_user_and_database() {
    local database=$1
    local user=$2
    local password=$3
    echo "Creating database '$database' and user '$user'"
    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" <<-EOSQL
        CREATE USER $user WITH PASSWORD '$password';
        CREATE DATABASE $database OWNER $user;
        GRANT ALL PRIVILEGES ON DATABASE $database TO $user;
EOSQL
}

create_user_and_database "airflow_db" "airflow_user" "$AIRFLOW_DB_PASSWORD"
create_user_and_database "gitea_db" "gitea_user" "$GITEA_DB_PASSWORD"
create_user_and_database "warehouse_db" "warehouse_user" "$WAREHOUSE_DB_PASSWORD"
```

---

## 3. Shared Object Storage Contract (MinIO S3)

MinIO bertindak sebagai object storage kompatibel AWS S3 untuk menyimpan data mentah (*raw landing*), transaction log, dan tabel data Parquet Delta Lake.

- **Container Name**: `minio`
- **S3 API Port**: `9000` (Host & Container)
- **MinIO Web Console Port**: `9001` (Host & Container)
- **Root User**: `minioadmin`
- **Root Password**: `minioadmin123`
- **Region**: `us-east-1` (default S3 compatible)
- **S3 Endpoint URI (internal Docker)**: `http://minio:9000`
- **S3 Endpoint URI (host)**: `http://localhost:9000`

### 3.1 Struktur Bucket & Direktori Standar

```text
s3://campusflow/
├── raw/
│   ├── rest_api/YYYY-MM-DD/     # Batch payload mentah hasil ingest REST API
│   ├── csv_batch/YYYY-MM-DD/    # Batch data mentah CSV
│   └── kafka_stream/YYYY-MM-DD/ # Micro-batch dumped events dari Kafka
├── delta/
│   ├── bronze_canteen_transactions/ # Delta bronze table (raw + ingestion metadata)
│   └── silver_canteen_transactions/ # Delta silver table (cleaned, deduplicated, validated)
└── quarantine/
    └── invalid_transactions/    # Data anomali yang gagal validasi data contract
```

---

## 4. Port Allocation Matrix (Bebas Konflik)

Seluruh 13 service utama telah dipetakan ke port unik pada host Windows untuk mencegah konflik port:

| Service | Container Port | Host Port | Protocol | Layer | Akses Web / Client |
|---|---|---|---|---|---|
| **Mock REST API** | `8000` | `8000` | HTTP | Layer 1 | `http://localhost:8000/docs` (Swagger) |
| **Kafka KRaft Broker** | `9092` (Host), `29092` (Docker) | `9092` | TCP | Layer 1 | `localhost:9092` (Client) |
| **MinIO S3 API** | `9000` | `9000` | HTTP | Layer 2 | `http://localhost:9000` |
| **MinIO Web Console** | `9001` | `9001` | HTTP | Layer 2 | `http://localhost:9001` |
| **Spark Master RPC** | `7077` | `7077` | RPC | Layer 2 | `spark://localhost:7077` |
| **Spark Master Web UI** | `8080` | `8081` | HTTP | Layer 2 | `http://localhost:8081` (UI di-remap ke 8081) |
| **Spark Worker Web UI** | `8081` | `8082` | HTTP | Layer 2 | `http://localhost:8082` |
| **PostgreSQL 16** | `5432` | `5432` | TCP | Shared / Layer 2 | `localhost:5432` (psql/DBeaver) |
| **Airflow Web / API Server** | `8080` | `8080` | HTTP | Layer 3 | `http://localhost:8080` (Airflow 3 UI) |
| **Webhook Receiver** | `5000` | `5001` | HTTP | Layer 3 | `http://localhost:5001/alerts` (UI/Logs) |
| **Gitea Web UI** | `3000` | `3000` | HTTP | Layer 4 | `http://localhost:3000` |
| **Gitea SSH** | `22` | `2222` | SSH | Layer 4 | `ssh://git@localhost:2222` |
| **act_runner** | N/A (Daemon) | None | Daemon | Layer 4 | Internal worker |

> [!IMPORTANT]
> Port Spark Master Web UI sengaja di-remap ke `8081` di sisi host agar tidak bertabrakan dengan Airflow Web UI yang menggunakan port `8080`.

---

## 5. Docker Networks Topology

Sesuai diagram [Local-Docker-Deployment-Architecture.puml](file:///D:/Development/DPW/Pertemuan%2014/Local-Docker-Deployment-Architecture.puml), platform mendefinisikan jaringan isolasi per fungsi, dengan **Airflow Network** dan **Integration Bridge** yang menghubungkan komponen:

```text
+---------------------------------------------------------------------------------------------------+
|                                      CAMPUSFLOW BRIDGES                                           |
|                                                                                                   |
| [gitops-network]   ─── Gitea, act_runner                                                          |
| [source-network]   ─── Mock REST API, Webhook Receiver                                            |
| [stream-network]   ─── Kafka Broker                                                               |
| [compute-network]  ─── Spark Master, Spark Worker                                                 |
| [storage-network]  ─── MinIO S3                                                                   |
| [database-network] ─── PostgreSQL (Shared: airflow_db, gitea_db, warehouse_db)                    |
| [airflow-network]  ─── Airflow API, Scheduler, DAG Processor, Triggerer                          |
+---------------------------------------------------------------------------------------------------+
```

### Aturan Jaringan Container:
1. **Airflow Services** (Scheduler, DAG Processor, API) harus dihubungkan ke:
   - `airflow-network`
   - `database-network` (akses `postgres`)
   - `source-network` (akses `mock-api` & `webhook-receiver`)
   - `stream-network` (akses `kafka`)
   - `compute-network` (akses `spark-master`)
   - `storage-network` (akses `minio`)
   - `gitops-network` (akses `gitea` untuk GitDagBundle)
2. **Spark Worker** harus dihubungkan ke `compute-network` dan `storage-network` (untuk membaca/menulis ke `minio`).
3. **act_runner** harus dihubungkan ke `gitops-network` dan `airflow-network` (untuk deployment verification test ke Airflow API).

---

## 6. Standar Penamaan Environment Variables (`.env.example`)

Seluruh layer harus menggunakan standard keys berikut:

```ini
# ==========================================
# CAMPUSFLOW GLOBAL CONFIGURATION
# ==========================================
COMPOSE_PROJECT_NAME=campusflow
ENVIRONMENT=development

# ------------------------------------------
# SHARED POSTGRESQL
# ------------------------------------------
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres_root123

AIRFLOW_DB_NAME=airflow_db
AIRFLOW_DB_USER=airflow_user
AIRFLOW_DB_PASSWORD=airflow_secret123

GITEA_DB_NAME=gitea_db
GITEA_DB_USER=gitea_user
GITEA_DB_PASSWORD=gitea_secret123

WAREHOUSE_DB_NAME=warehouse_db
WAREHOUSE_DB_USER=warehouse_user
WAREHOUSE_DB_PASSWORD=warehouse_secret123

# ------------------------------------------
# MINIO S3 OBJECT STORAGE
# ------------------------------------------
MINIO_ENDPOINT=http://minio:9000
MINIO_ROOT_USER=minioadmin
MINIO_ROOT_PASSWORD=minioadmin123
MINIO_BUCKET_NAME=campusflow
AWS_ACCESS_KEY_ID=minioadmin
AWS_SECRET_ACCESS_KEY=minioadmin123
AWS_DEFAULT_REGION=us-east-1

# ------------------------------------------
# KAFKA STREAMING
# ------------------------------------------
KAFKA_BROKER_INTERNAL=kafka:29092
KAFKA_BROKER_EXTERNAL=localhost:9092
KAFKA_TOPIC_TRANSACTIONS=campusflow.canteen.transactions

# ------------------------------------------
# SPARK CLUSTER
# ------------------------------------------
SPARK_MASTER_URL=spark://spark-master:7077
SPARK_DRIVER_MEMORY=1g
SPARK_EXECUTOR_MEMORY=1g

# ------------------------------------------
# AIRFLOW 3.4.0
# ------------------------------------------
AIRFLOW_IMAGE_NAME=apache/airflow:3.4.0
AIRFLOW_UID=50000
AIRFLOW__CORE__EXECUTOR=LocalExecutor
AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION=false
AIRFLOW__CORE__LOAD_EXAMPLES=false
AIRFLOW__API__AUTH_BACKENDS=airflow.api.auth.backend.basic_auth,airflow.api.auth.backend.session

# ------------------------------------------
# MONITORING & ALERTING
# ------------------------------------------
WEBHOOK_RECEIVER_URL=http://webhook-receiver:5000/alert

# ------------------------------------------
# GITOPS / GITEA
# ------------------------------------------
GITEA_HOST=http://gitea:3000
GITEA_ADMIN_USER=campusflow_admin
GITEA_ADMIN_PASSWORD=CampusAdmin123!
GITEA_REPO_NAME=campusflow-pipeline
```

---

## 7. Persistent Volume Naming Standard

Untuk menjaga agar data tidak hilang saat restart (*volume persistence*), gunakan named volumes:

- `campusflow_postgres_data` -> volume storage PostgreSQL.
- `campusflow_minio_data` -> volume storage MinIO.
- `campusflow_kafka_data` -> volume commit log Kafka KRaft.
- `campusflow_gitea_data` -> volume repository Git Gitea.
- `campusflow_airflow_logs` -> volume persistent logs Airflow.
- `campusflow_act_runner_data` -> volume cache & workspace act_runner.
