# Kafka KRaft Single Broker — Layer 1 Operations

Dokumentasi operasional Apache Kafka KRaft Single Broker untuk platform CampusFlow.

---

## 1. Arsitektur & Parameter Kunci

- **Mode**: KRaft (ZooKeeper-less)
- **Image**: `confluentinc/cp-kafka:7.6.1`
- **Container Name**: `kafka`
- **Cluster ID**: `MkU3OEVBNTcwNTJENDM2Qk`
- **Node ID**: `1`
- **Process Roles**: `broker,controller`
- **Network**: `stream-network` (bridge)
- **Named Volume**: `campusflow_kafka_data` (mount ke `/var/lib/kafka/data`)
- **Default Topic**: `campusflow.canteen.transactions` (3 partitions, replication factor 1)

### Dual-Listener Mapping
| Listener | Endpoint | Target Pengguna |
|---|---|---|
| `PLAINTEXT_HOST` | `localhost:9092` | Host Windows, aplikasi lokal, unit tests |
| `PLAINTEXT` | `kafka:29092` | Container lain dalam `stream-network` (Airflow, Consumer) |
| `CONTROLLER` | `kafka:29093` | Komunikasi internal KRaft quorum controller |

---

## 2. Cara Menjalankan Kafka

Jalankan service Kafka di latar belakang menggunakan Compose file Layer 1:

```powershell
docker-compose -f docker-compose.layer1.yml up -d kafka
```

---

## 3. Cara Memeriksa Status Container & Health

Periksa status container dan healthcheck broker:

```powershell
docker ps --filter "name=kafka"
```

Pastikan status menampilkan `Up (healthy)`. Untuk memeriksa log inisialisasi KRaft:

```powershell
docker logs --tail 50 kafka
```

---

## 4. Cara Menginisialisasi Topic

Gunakan skrip Python idempotensi `kafka/init_topics.py`:

```powershell
# Dari Host Windows (default broker localhost:9092)
python kafka/init_topics.py --broker localhost:9092 --topic campusflow.canteen.transactions --partitions 3 --replication-factor 1
```

*Catatan:* Skrip bersifat idempoten. Jika topic sudah ada dengan konfigurasi yang sama, skrip akan mengonfirmasi kecocokan tanpa error. Jika terjadi ketidaksesuaian partisi/replika, skrip akan melaporkan mismatch secara eksplisit.

---

## 5. Cara Memeriksa Topic & Partisi

Gunakan perintah bawaan Kafka CLI di dalam container:

```powershell
# Deskripsi detail partisi dan replica
docker exec kafka kafka-topics --bootstrap-server localhost:9092 --describe --topic campusflow.canteen.transactions

# Menampilkan seluruh topic terdaftar
docker exec kafka kafka-topics --bootstrap-server localhost:9092 --list
```

---

## 6. Akses Kafka dari Host Windows

Dari host Windows, arahkan client Kafka ke:
`localhost:9092`

Contoh menggunakan Python `confluent-kafka`:
```python
from confluent_kafka import Producer

producer = Producer({"bootstrap.servers": "localhost:9092"})
```

---

## 7. Akses Kafka dari Container dalam `stream-network`

Container lain (seperti Airflow worker, Spark streaming, atau Kafka consumer container) yang terhubung ke network `stream-network` dapat mengakses broker melalui:
`kafka:29092`

Contoh pengujian dari container sementara:
```powershell
docker run --rm --network stream-network confluentinc/cp-kafka:7.6.1 kafka-broker-api-versions --bootstrap-server kafka:29092
```

---

## 8. Cara Menghentikan Service Tanpa Menghapus Volume

Untuk menghentikan container tanpa kehilangan data atau commit log pada named volume:

```powershell
# Menghentikan container
docker-compose -f docker-compose.layer1.yml stop kafka

# Atau mematikan container sambil mempertahankan volume
docker-compose -f docker-compose.layer1.yml down
# JANGAN menambahkan flag -v karena akan menghapus volume!
```

---

## 9. Menjalankan Real-Time Event Producer Simulator

Gunakan skrip `kafka/producer.py` untuk mensimulasikan transaksi kantin secara real-time ke broker Kafka:

```powershell
# Menjalankan streaming 100 event dengan interval 0.05 detik
python kafka/producer.py --broker localhost:9092 --topic campusflow.canteen.transactions --count 100 --delay 0.05
```

### Parameter CLI Producer:
| Parameter | Default | Keterangan |
|---|---|---|
| `--broker` | `localhost:9092` | Alamat bootstrap server broker Kafka |
| `--topic` | `campusflow.canteen.transactions` | Nama target topic Kafka |
| `--count` | `100` | Jumlah transaksi sintetis yang akan dikirim |
| `--delay` | `0.05` | Delay/interval antar pesan dalam detik |
| `--date` | `None` (today UTC) | Filter tanggal transaksi (YYYY-MM-DD) |

### Kontrak Pesan Producer:
- **Key**: String `student_id` di-encode ke bytes UTF-8 (menjamin pesan per mahasiswa berada pada partisi konsisten).
- **Value**: UTF-8 JSON String dengan 15 field canonical sesuai `01-DATA-DICTIONARY-AND-SCHEMAS.md`.
- **Source Channel**: `KAFKA_STREAM`.
- **Delivery Confirmation**: Menggunakan delivery callback dan buffer `flush()` dengan verifikasi status acknowledgment broker.

---

## 10. Menjalankan Bounded Micro-Batch Kafka Consumer

Gunakan skrip `kafka/consumer.py` untuk mengonsumsi transaksi dari topic Kafka secara terukur tanpa hanging (*bounded micro-batch*):

```powershell
# Contoh 1: Mengonsumsi hingga 50 pesan ke file JSON (timeout idle 10s)
python kafka/consumer.py --broker localhost:9092 --topic campusflow.canteen.transactions --max-records 50 --timeout-seconds 10 --output output/kafka_batch.json

# Contoh 2: Mengonsumsi hingga 100 pesan ke format Parquet
python kafka/consumer.py --broker localhost:9092 --topic campusflow.canteen.transactions --max-records 100 --timeout-seconds 10 --output-format parquet --output output/kafka_batch.parquet
```

### Parameter CLI Consumer:
| Parameter | Default | Keterangan |
|---|---|---|
| `--broker` | `localhost:9092` | Alamat bootstrap server broker Kafka |
| `--topic` | `campusflow.canteen.transactions` | Target Kafka topic |
| `--max-records` | `100` | Batas maksimum record per batch (Condition A) |
| `--timeout-seconds` | `15.0` | Waktu tunggu idle maksimum jika tidak ada event baru (Condition B) |
| `--output-format` | `json` | Format serialisasi output (`json` atau `parquet`) |
| `--destination` / `--output` | `output/kafka_batch.json` | Path file lokal atau URI `s3://` |
| `--group-id` | `campusflow-bounded-consumer` | Consumer group ID |
| `--auto-offset-reset` | `earliest` | Kebijakan offset awal jika group baru (`earliest` atau `latest`) |

### Bounded Exit Invariant:
1. **Condition A (`MAX_RECORDS`)**: Consumer berhenti begitu mencapai `--max-records`.
2. **Condition B (`IDLE_TIMEOUT`)**: Consumer berhenti secara terukur jika tidak ada pesan baru selama `--timeout-seconds` (mencegah Airflow DAG blocking tanpa akhir).
3. **Commit Safety**: Offset Kafka hanya di-commit secara sinkron setelah file batch berhasil disimpan ke storage. Exit code `0` saat selesai normal.


