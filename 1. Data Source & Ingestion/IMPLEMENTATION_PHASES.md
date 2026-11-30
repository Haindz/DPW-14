# Implementation Phases & Tracking — Layer 1: Data Source & Ingestion

> **Petunjuk Pelaksanaan Bertahap untuk Agent `agy`**  
> **Target Folder**: `1. Data Source & Ingestion/`  
> **Master Architecture Contract**: [02-LAYER-1-SOURCE-AND-INGESTION.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/02-LAYER-1-SOURCE-AND-INGESTION.md)  
> **Global Roadmap**: [GLOBAL-IMPLEMENTATION-ROADMAP.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/GLOBAL-IMPLEMENTATION-ROADMAP.md)

---

## 1. Progress State Tracker

| Phase | Modul / Komponen | Status | Target Deliverables | Gate Checkpoint / Acceptance |
|---|---|---|---|---|
| **Phase 1.1** | Mock REST API | `COMPLETED` | `api/app/main.py`, `models.py`, `generator.py`, `Dockerfile` | Endpoint `/health` & `/transactions` HTTP 200, unit test pass. |
| **Phase 1.2** | Batch CSV Source | `COMPLETED` | `scripts/generate_csv.py`, `data/batch/seed.csv` | Generator menghasilkan 500+ record valid, skema terverifikasi. |
| **Phase 1.3** | Kafka KRaft Broker | `COMPLETED` | `docker-compose.layer1.yml`, `kafka/init_topics.py` | Broker online, topic `campusflow.canteen.transactions` ready. |
| **Phase 1.4** | Kafka Event Producer | `COMPLETED` | `kafka/producer.py` | Mengirim batch event streaming JSON dengan key `student_id`. |
| **Phase 1.5** | Kafka Bounded Consumer | `COMPLETED` | `kafka/consumer.py` | Membaca pesan, simpan dump, exit code 0 tanpa hanging. |
| **Phase 1.6** | Test Suite & Standalone Compose | `COMPLETED` | `tests/`, `docker-compose.layer1.yml` | `pytest tests/` 100% pass, compose up running sehat. |

---

## 2. Rincian Eksekusi Setiap Phase

### Phase 1.1 — Mock REST API Implementation
* **Tujuan**: Membangun service REST API transaksi kantin dengan FastAPI.
* **Langkah-Langkah**:
  1. Buat direktori `api/app/`.
  2. Implementasikan `api/app/models.py` yang mendefinisikan skema transaksi kantin sesuai [01-DATA-DICTIONARY-AND-SCHEMAS.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/01-DATA-DICTIONARY-AND-SCHEMAS.md).
  3. Implementasikan `api/app/generator.py` untuk membangkitkan data sintetis transaksi realistis (Kantin Barokah, Soto Bu Siti, Ayam Geprek, variasi mahasiswa, variasi QRIS/KTM_PAY).
  4. Implementasikan `api/app/main.py`:
     - `GET /health`: Cek kesehatan server.
     - `GET /api/v1/transactions`: Mengambil data transaksi dengan filter `limit`, `date`, `stall_id`.
     - `POST /api/v1/transactions/generate`: Memicu pembuatan data baru.
     - `POST /api/v1/simulate/failure`: Endpoint injeksi mode `500`, `timeout`, atau `invalid_schema`.
  5. Buat `api/Dockerfile` dan `api/requirements.txt`.
* **Perintah Pengujian Mandiri**:
  ```bash
  uvicorn api.app.main:app --port 8000 &
  curl -s http://localhost:8000/health | grep '"status":"UP"'
  curl -s "http://localhost:8000/api/v1/transactions?limit=5"
  # Uji failure simulation
  curl -X POST "http://localhost:8000/api/v1/simulate/failure?mode=500"
  curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/api/v1/transactions # harus 500
  curl -X POST "http://localhost:8000/api/v1/simulate/failure?mode=reset"
  ```
* **Kriteria Selesai (DoD)**: Endpoint bekerja 100%, failure mode terbukti, file test `tests/test_api.py` lolos.

---

### Phase 1.2 — Batch CSV Generator & Static Dataset
* **Tujuan**: Menyediakan data historis berulang dalam format CSV standar.
* **Langkah-Langkah**:
  1. Buat direktori `data/batch/` dan `scripts/`.
  2. Buat skrip CLI `scripts/generate_csv.py` yang mendukung argumen `--records`, `--date`, dan `--output`.
  3. Generate dataset awal: `data/batch/canteen_transactions_seed.csv` (minimal 500 baris).
* **Perintah Pengujian Mandiri**:
  ```bash
  python scripts/generate_csv.py --records 500 --date 2026-11-21 --output data/batch/canteen_transactions_seed.csv
  python -c "
  import pandas as pd
  df = pd.read_csv('data/batch/canteen_transactions_seed.csv')
  assert len(df) == 500
  assert 'transaction_id' in df.columns
  assert 'total_amount' in df.columns
  print('CSV Schema & Count PASS!')
  "
  ```
* **Kriteria Selesai (DoD)**: File CSV terbuat, parsing sukses tanpa missing column, formula `total_amount == quantity * unit_price` valid.

---

### Phase 1.3 — Kafka KRaft Single Broker Configuration
* **Tujuan**: Menyiapkan Apache Kafka mode KRaft (tanpa Zookeeper).
* **Langkah-Langkah**:
  1. Definisikan service `kafka` di `docker-compose.layer1.yml` dengan listener internal `29092` dan external host `9092`.
  2. Buat skrip provisioning topic: `kafka/init_topics.py` untuk membuat topic `campusflow.canteen.transactions` (3 partisi, 1 replika).
* **Perintah Pengujian Mandiri**:
  ```bash
  docker compose -f docker-compose.layer1.yml up -d kafka
  # Tunggu kafka siap
  python kafka/init_topics.py --broker localhost:9092 --topic campusflow.canteen.transactions
  # Verifikasi topic terdaftar
  docker exec kafka kafka-topics --bootstrap-server localhost:9092 --list | grep "campusflow.canteen.transactions"
  ```
* **Kriteria Selesai (DoD)**: Container Kafka up healthy, topic `campusflow.canteen.transactions` terbuat.

---

### Phase 1.4 — Real-Time Kafka Producer Simulator
* **Tujuan**: Mensimulasikan aliran transaksi kantin secara berkala.
* **Langkah-Langkah**:
  1. Buat `kafka/producer.py`.
  2. Implementasikan fungsi pengiriman pesan JSON:
     - Key: `student_id`
     - Value: JSON string Canonical Transaction.
  3. Sediakan argumen CLI: `--broker`, `--topic`, `--count`, `--delay` (detik per pesan).
* **Perintah Pengujian Mandiri**:
  ```bash
  python kafka/producer.py --broker localhost:9092 --topic campusflow.canteen.transactions --count 50 --delay 0.05
  ```
* **Kriteria Selesai (DoD)**: 50 pesan terkirim ke broker tanpa connection error.

---

### Phase 1.5 — Bounded Micro-Batch Kafka Consumer
* **Tujuan**: Membaca event Kafka secara terkendali tanpa hanging di Airflow DAG.
* **Langkah-Langkah**:
  1. Buat `kafka/consumer.py`.
  2. Implementasikan loop polling dengan 2 kriteria batas keluar (*exit criteria*):
     - Kriteria A: Telah mencapai `--max-records` (e.g. 100 record).
     - Kriteria B: Tidak ada pesan baru dalam `--timeout-seconds` (e.g. 15 detik).
  3. Tulis batch yang terkumpul ke file output lokal/S3 (`--output`).
  4. Program WAJIB mengembalikan exit code `0` saat selesai.
* **Perintah Pengujian Mandiri**:
  ```bash
  # Uji konsumsi pesan yang baru dikirim producer
  python kafka/consumer.py --broker localhost:9092 --topic campusflow.canteen.transactions --max-records 50 --timeout-seconds 10 --output /tmp/kafka_batch.json
  # Verifikasi exit code 0 dan isi file
  python -c "import json; data=json.load(open('/tmp/kafka_batch.json')); assert len(data) > 0; print(f'Successfully consumed {len(data)} records!')"
  ```
* **Kriteria Selesai (DoD)**: Consumer tidak pernah hang, selalu exit 0, menghasilkan file batch dump valid.

---

### Phase 1.6 — Test Suite & Standalone Integration
* **Tujuan**: Mengintegrasikan seluruh komponen Layer 1 dalam test suite otomatis.
* **Langkah-Langkah**:
  1. Lengkapi `tests/test_api.py`, `tests/test_csv.py`, dan `tests/test_consumer.py`.
  2. Jalankan `pytest tests/ -v`.
  3. Update status tabel progress di atas menjadi `COMPLETED`.
