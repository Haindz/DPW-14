# 02 — Layer 1: Data Source & Ingestion Contract

> **Target Folder**: `1. Data Source & Ingestion/`  
> **DPW Pertemuan 14 — CampusFlow End-to-End Data Processing Platform**

---

## 1. Lingkup & Batasan Layer (Scope & Boundary)

Layer 1 bertanggung jawab atas penyediaan dan penyerapan seluruh sumber data mentah (*raw data source & ingestion*):
1. **Mock REST API Service**: Menyajikan data transaksi kantin melalui endpoint HTTP JSON.
2. **Batch CSV Source**: Menyediakan dataset historis berbasis file CSV terstruktur.
3. **Apache Kafka KRaft Broker**: Message broker event streaming tanpa Zookeeper.
4. **Kafka Event Producer**: Simulator event transaksi kantin real-time.
5. **Kafka Bounded Consumer**: Consumer micro-batch yang mengambil pesan dari Kafka dengan batas waktu/jumlah pesan terukur (tidak *blocking/hanging* di Airflow).

---

## 2. Dependensi Antar-Layer

- **Upstream**: Tidak ada (Layer 1 adalah sumber data awal).
- **Downstream**:
  - `2. Processing & Storage`: Mengambil output batch CSV, hasil dump REST API, dan micro-batch Kafka dari raw landing path (`s3://campusflow/raw/` atau shared staging volume).
  - `3. Orchestration & Monitoring`: Memanggil endpoint REST API, men-trigger producer/consumer Kafka via Airflow operator.
  - `4. CI-CD & Deployment`: Menjalankan unit tests untuk API, CSV generator, dan Kafka serialization.

---

## 3. Spesifikasi Komponen Layer 1

### 3.1 Komponen 1: Mock REST API Service
- **Framework**: FastAPI (Python 3.11)
- **Container Name**: `mock-rest-api`
- **Host Port**: `8000` | **Container Port**: `8000`
- **Network**: `source-network`
- **Endpoints Wajib**:
  1. `GET /health`:
     - Response: `{"status": "UP", "timestamp": "2026-11-21T13:00:00Z", "service": "canteen-mock-api"}`
  2. `GET /api/v1/transactions`:
     - Query params: `limit` (int, default 100), `date` (YYYY-MM-DD, optional), `stall_id` (optional).
     - Response: Mengikuti skema JSON di [01-DATA-DICTIONARY-AND-SCHEMAS.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/01-DATA-DICTIONARY-AND-SCHEMAS.md#31-mock-rest-api-payload-get-apiv1transactions).
  3. `POST /api/v1/transactions/generate`:
     - Body: `{"count": 50, "date": "2026-11-21"}`
     - Menghasilkan payload transaksi sintetis baru.
  4. `POST /api/v1/simulate/failure`:
     - Query param: `mode=500|timeout|invalid_schema|reset`
     - Digunakan untuk skenario *Failure Injection* (Task00.md Bagian 13).

### 3.2 Komponen 2: Batch CSV Generator & Data Source
- **Direktori Output**: `1. Data Source & Ingestion/data/batch/`
- **File Penamaan**: `canteen_transactions_YYYYMMDD.csv`
- **Skrip Generator**: `scripts/generate_csv.py`
  - Menerima argumen `--records 500 --date 2026-11-21 --output <path>`.
  - Format header dan delimiter koma `,` sesuai [01-DATA-DICTIONARY-AND-SCHEMAS.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/01-DATA-DICTIONARY-AND-SCHEMAS.md#32-batch-csv-format-databatchcanteen_transactions_csv).

### 3.3 Komponen 3: Apache Kafka (KRaft Single Broker)
- **Container Name**: `kafka`
- **Image**: `confluentinc/cp-kafka:7.6.1`
- **Network**: `stream-network`
- **Ports**:
  - `9092`: Host external listener (`PLAINTEXT://localhost:9092`)
  - `29092`: Internal docker listener (`PLAINTEXT://kafka:29092`)
- **KRaft Mode Environment**:
  - `KAFKA_NODE_ID=1`
  - `KAFKA_PROCESS_ROLES=broker,controller`
  - `KAFKA_CONTROLLER_QUORUM_VOTERS=1@kafka:29093`
  - `KAFKA_LISTENERS=PLAINTEXT://0.0.0.0:29092,CONTROLLER://0.0.0.0:29093,PLAINTEXT_HOST://0.0.0.0:9092`
  - `KAFKA_ADVERTISED_LISTENERS=PLAINTEXT://kafka:29092,PLAINTEXT_HOST://localhost:9092`
  - `KAFKA_CONTROLLER_LISTENER_NAMES=CONTROLLER`
  - `KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR=1`
  - `KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR=1`
  - `KAFKA_TRANSACTION_STATE_LOG_MIN_ISR=1`
  - `CLUSTER_ID=MkU3OEVBNTcwNTJENDM2Qk`
- **Default Topic**: `campusflow.canteen.transactions` (3 partisi, 1 replika).

### 3.4 Komponen 4: Kafka Event Producer
- **File**: `kafka/producer.py`
- **Tugas**: Mensimulasikan tapping pembayaran kantin secara live.
- **Argumen CLI**:
  ```bash
  python producer.py --broker localhost:9092 --topic campusflow.canteen.transactions --count 100 --delay 0.1
  ```
- **Serialization**: UTF-8 JSON.
- **Partition Key**: `student_id` (menjamin pesan per mahasiswa berada pada partisi berurutan).

### 3.5 Komponen 5: Kafka Bounded Micro-Batch Consumer
- **File**: `kafka/consumer.py`
- **Prinsip Utama (Critical Invariant)**: **HARUS MEMILIKI EXIT CONDITION**.
  - Airflow tidak boleh memanggil streaming consumer yang *block* tanpa akhir.
  - Parameter wajib:
    - `--max-records`: Jumlah pesan maksimum yang dibaca per run (default: 100).
    - `--timeout-seconds`: Waktu maksimum polling jika pesan di broker habis (default: 15 detik).
    - `--output-format`: `json` atau `parquet`.
    - `--destination`: Path lokal atau MinIO S3 (`s3://campusflow/raw/kafka_stream/YYYY-MM-DD/batch_<timestamp>.json`).
- Saat kriteria `--max-records` atau `--timeout-seconds` terpenuhi, consumer menulis batch yang terkumpul ke storage dan exit dengan exit-code `0`.

---

## 4. Struktur Folder Internal yang Disetujui

```text
1. Data Source & Ingestion/
├── api/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py             # FastAPI entrypoint
│   │   ├── models.py           # Pydantic models for API
│   │   └── generator.py        # Synthetic canteen transaction generator
│   ├── Dockerfile
│   └── requirements.txt
├── data/
│   └── batch/
│       └── canteen_transactions_seed.csv
├── kafka/
│   ├── __init__.py
│   ├── producer.py             # Event streaming publisher
│   ├── consumer.py             # Bounded micro-batch consumer
│   └── init_topics.py          # Script to pre-create Kafka topics
├── scripts/
│   └── generate_csv.py         # Batch CSV generator CLI
├── tests/
│   ├── test_api.py             # Pytest for REST API endpoints
│   ├── test_generator.py       # Pytest for transaction consistency
│   └── test_kafka_client.py    # Pytest for serialization & consumer exit
├── docker-compose.layer1.yml   # Standalone compose for Layer 1 dev
├── requirements.txt            # Local dev dependencies
└── LAYER_CONTRACT.md           # Operational instructions for agy
```

---

## 5. Prosedur Verifikasi Mandiri (Self-Verification for `agy`)

Agent `agy` yang bertugas di layer ini harus memverifikasi hal berikut sebelum menandai pekerjaannya selesai:

```bash
# 1. Jalankan Unit Tests
pytest tests/ -v

# 2. Uji Mock REST API
uvicorn api.app.main:app --port 8000 &
curl -s http://localhost:8000/health | grep '"status":"UP"'
curl -s "http://localhost:8000/api/v1/transactions?limit=5"

# 3. Uji Pembuatan Batch CSV
python scripts/generate_csv.py --records 50 --output data/batch/test_run.csv
head -n 5 data/batch/test_run.csv

# 4. Uji Kafka Producer & Bounded Consumer
python kafka/init_topics.py --broker localhost:9092
python kafka/producer.py --count 20 --topic campusflow.canteen.transactions
python kafka/consumer.py --max-records 20 --timeout-seconds 10 --output /tmp/kafka_batch.json
# Verifikasi consumer exit 0 dan file /tmp/kafka_batch.json terbentuk
```
