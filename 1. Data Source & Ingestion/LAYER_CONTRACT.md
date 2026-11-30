# Operational Contract — Layer 1: Data Source & Ingestion

> **Petunjuk untuk Agent `agy` yang berjalan di folder ini**  
> **Phase Execution Guide**: [IMPLEMENTATION_PHASES.md](file:///D:/Development/DPW/Pertemuan%2014/1.%20Data%20Source%20%26%20Ingestion/IMPLEMENTATION_PHASES.md)  
> **Master Architecture Contract**: [02-LAYER-1-SOURCE-AND-INGESTION.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/02-LAYER-1-SOURCE-AND-INGESTION.md)  
> **Data Schemas**: [01-DATA-DICTIONARY-AND-SCHEMAS.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/01-DATA-DICTIONARY-AND-SCHEMAS.md)  
> **Global Tracking & Debugging**: [GLOBAL-IMPLEMENTATION-ROADMAP.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/GLOBAL-IMPLEMENTATION-ROADMAP.md) | [DEBUGGING-AND-TRACKING-PLAYBOOK.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/DEBUGGING-AND-TRACKING-PLAYBOOK.md)

---

## 1. Misi Anda di Folder Ini

Anda adalah agent spesialis **Data Source & Ingestion** untuk platform CampusFlow. Tugas Anda:
1. Mengimplementasikan **Mock REST API** berbasis FastAPI pada port `8000` (termasuk mode failure injection).
2. Menyediakan generator dan dataset **Batch CSV** transaksi kantin.
3. Mengonfigurasi **Apache Kafka KRaft Broker** (single broker, port `9092`/`29092`).
4. Mengimplementasikan **Kafka Producer** (streaming event simulator).
5. Mengimplementasikan **Kafka Bounded Consumer** (micro-batch consumer yang WAJIB memiliki exit condition terukur agar Airflow tidak hanging).

---

## 2. Alur Pelaksanaan Bertahap (Phased Execution)

Jangan membuat semua komponen sekaligus! Ikuti panduan rinci di [IMPLEMENTATION_PHASES.md](file:///D:/Development/DPW/Pertemuan%2014/1.%20Data%20Source%20%26%20Ingestion/IMPLEMENTATION_PHASES.md):

1. **Phase 1.1**: Mock REST API (`api/app/main.py`, `models.py`, `generator.py`, `Dockerfile`)
2. **Phase 1.2**: Batch CSV Source (`scripts/generate_csv.py`, `data/batch/seed.csv`)
3. **Phase 1.3**: Kafka KRaft Broker (`docker-compose.layer1.yml`, `kafka/init_topics.py`)
4. **Phase 1.4**: Kafka Event Producer (`kafka/producer.py`)
5. **Phase 1.5**: Kafka Bounded Consumer (`kafka/consumer.py`)
6. **Phase 1.6**: Test Suite & Standalone Integration (`tests/`, `pytest`)

---

## 3. Batasan (Boundaries)

- **Dilarang**: Mengubah nama folder, mengubah nama topic Kafka (`campusflow.canteen.transactions`), mengubah format data di luar spesifikasi di `01-DATA-DICTIONARY-AND-SCHEMAS.md`, atau memodifikasi file di luar folder `1. Data Source & Ingestion/`.
- **Output Landing Path**:
  - CSV Batch: `1. Data Source & Ingestion/data/batch/*.csv`
  - Dump Output untuk downstream: Disimpan ke path lokal yang disepakati atau diunggah ke `s3://campusflow/raw/` jika MinIO aktif.

---

## 4. Perintah Validasi Mandiri

```bash
# 1. Jalankan unit test
pytest tests/ -v

# 2. Uji endpoint API
python -m uvicorn api.app.main:app --port 8000

# 3. Uji CSV generator
python scripts/generate_csv.py --records 100 --output data/batch/test.csv

# 4. Uji Kafka consumer termination (harus exit code 0)
python kafka/consumer.py --max-records 10 --timeout-seconds 5
```
