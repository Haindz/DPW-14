# 🎓 CampusFlow — End-to-End Smart Campus Data Platform
> **Mata Kuliah:** Desain & Pemrograman Web (DPW) — Pertemuan 14  
> **Target Project:** `dpw-p14-campusflow`  
> **Arsitektur:** Microservices Containerized Architecture (Docker Compose)

---

## 📌 1. Deskripsi Platform

**CampusFlow** adalah platform pipeline data kampus modern berskala enterprise yang mengintegrasikan ingestion data transaksi kantin secara real-time, streaming broker, batch processing, object storage, database relasional terisolasi, workflow orchestration, monitoring berbasis webhook, serta GitOps CI/CD automation.

### Arsitektur Multi-Layer:
1. **Layer 1 — Data Source & Ingestion:**
   - **Mock REST API (FastAPI):** Menyediakan endpoint transaksi kantin kampus real-time (`http://localhost:8000`).
   - **Apache Kafka (KRaft Mode):** Message broker berperforma tinggi tanpa Zookeeper untuk streaming transaksi (`localhost:9092`, Topic: `campusflow.canteen.transactions`).
2. **Layer 2 — Processing & Storage:**
   - **Apache Spark 3.5 Standalone:** Master (`localhost:8081`) dan Worker (`localhost:8082`) node untuk pemrosesan data analitik berskala besar, dilengkapi daemon Spark Job Runner (`localhost:5050`).
   - **MinIO Object Storage:** S3-compatible data lake storage untuk penyimpanan raw & processed Parquet data (`http://localhost:9001`, API: `localhost:9000`, Bucket: `campusflow`).
   - **Dedicated PostgreSQL 16:** Database relasional terisolasi (`localhost:5432`) yang menaungi database metadata Airflow (`airflow_db`), Gitea (`gitea_db`), serta data warehouse analitik (`warehouse_db`).
3. **Layer 3 — Orchestration & Monitoring:**
   - **Apache Airflow 3.4.0:** Workflow orchestrator canggih dengan `SimpleAuthManager`, API Server (`http://localhost:8080`), Scheduler, DAG Processor, dan Triggerer yang mengeksekusi DAG end-to-end (`campusflow_canteen_e2e_dag`).
   - **Webhook Receiver (FastAPI):** Service listener notifikasi alert status pipeline dan data quality (`http://localhost:5001/alert`).
4. **Layer 4 — CI/CD & GitOps:**
   - **Gitea:** On-premise Git repository hosting (`http://localhost:3000`) dengan organisasi `campusflow` dan repositori `campusflow-pipeline`.
   - **Gitea act_runner:** GitHub Actions-compatible CI/CD runner lokal yang mengotomasi validasi DAG dan testing kode secara terisolasi.

---

## ⚙️ 2. Prasyarat Sistem (Prerequisites)

Sebelum menjalankan platform, pastikan komputer telah memenuhi spesifikasi berikut:
- **Sistem Operasi:** Windows 10/11 (64-bit), Linux, atau macOS.
- **Docker Engine & Docker Compose:**
  - Docker Desktop aktif (disarankan menggunakan backend WSL2 di Windows).
  - Docker Compose v2.20+ terpasang.
- **Kebutuhan Resource Minimal:**
  - **CPU:** 4 Cores (disarankan 6 Cores).
  - **RAM:** Minimal 6 GB dialokasikan untuk Docker (disarankan 8 GB).
  - **Disk Space:** Minimal 10 GB ruang kosong pada drive instalasi.
- **Port Bebas:** Pastikan port `5432`, `8080`, `3000`, `9000`, `9001`, `8081`, `8082`, `5050`, `8000`, `5001`, `9092`, dan `2222` tidak sedang dipakai oleh aplikasi lokal lain.

---

## 🚀 3. Panduan Instalasi & Menjalankan Platform (Step-by-Step)

### Langkah 1: Kloning / Persiapan Direktori
Buka terminal (PowerShell atau Command Prompt) dan masuk ke direktori root Pertemuan 14:
```bash
cd "D:\Development\DPW\Pertemuan 14"
```

### Langkah 2: Konfigurasi File Environment (`.env`)
Salin file template `.env.example` menjadi `.env`:
```powershell
# Di PowerShell / Command Prompt
copy .env.example .env
```
> **Catatan Keamanan:** File `.env` sudah berisi kunci kriptografi (Fernet Key & Secret Key) serta kredensial bawaan yang siap pakai untuk pengujian lokal. File `.env` sudah di-exclude pada `.gitignore` dan tidak akan ter-commit ke repositori publik.

### Langkah 3: Menjalankan Platform (Pilihan Metode)

#### ▶️ Metode A: Menggunakan One-Click Launcher (SANGAT DIREKOMENDASIKAN)
Cukup jalankan script batch otomatis:
```cmd
START-CAMPUSFLOW.bat
```
Script ini akan secara otomatis:
1. Memvalidasi ketersediaan Docker Engine.
2. Memeriksa file `.env` dan memvalidasi konfigurasi Compose.
3. Menjalankan seluruh container dalam project namespace terisolasi `dpw-p14-campusflow`.
4. Menjalankan script `VERIFY-HEALTH.ps1` untuk memantau hingga semua container dan database migration selesai mencapai status `healthy`.

#### ▶️ Metode B: Menggunakan Perintah Docker Compose Manual
Jika ingin menjalankan lewat terminal secara manual:
```bash
docker compose -p dpw-p14-campusflow up -d
```
Tunggu sekitar 60–90 detik hingga seluruh container menyelesaikan inisialisasi awal.

---

## 🔑 4. Daftar Dashboard, Port, dan Kredensial Lengkap

| Layanan / Komponen | Port Host | URL Akses | Username | Password | Deskripsi / Keterangan |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **Apache Airflow UI** | `8080` | [http://localhost:8080](http://localhost:8080) | `admin` | `admin` | Workflow Orchestration & DAGs Monitor |
| **Gitea GitOps Platform** | `3000` | [http://localhost:3000](http://localhost:3000) | `campusflow_admin` | `CfAdmin#2026!Secured_k9X` | Git Repositories & Action Workflows |
| **MinIO Console (S3 UI)** | `9001` | [http://localhost:9001](http://localhost:9001) | `minioadmin` | `minioadmin123` | Object Storage UI (Bucket: `campusflow`) |
| **MinIO S3 API Endpoint** | `9000` | `http://localhost:9000` | `minioadmin` | `minioadmin123` | Endpoint koneksi S3 client/SDK |
| **Apache Spark Master** | `8081` | [http://localhost:8081](http://localhost:8081) | *(Tanpa Auth)* | *(Tanpa Auth)* | Spark Cluster Master Dashboard (RPC: `7077`) |
| **Apache Spark Worker** | `8082` | [http://localhost:8082](http://localhost:8082) | *(Tanpa Auth)* | *(Tanpa Auth)* | Status Worker Node (1 Core / 1 GB RAM) |
| **Spark Job Runner** | `5050` | [http://localhost:5050/health](http://localhost:5050/health) | *(Tanpa Auth)* | *(Tanpa Auth)* | REST Daemon eksekusi Spark Jobs |
| **Mock REST API** | `8000` | [http://localhost:8000/health](http://localhost:8000/health) | *(Tanpa Auth)* | *(Tanpa Auth)* | Generator Transaksi Kantin Real-time |
| **Webhook Receiver** | `5001` | [http://localhost:5001/health](http://localhost:5001/health) | *(Tanpa Auth)* | *(Tanpa Auth)* | Listener Notifikasi Alert (`/alert`) |
| **Kafka Broker (KRaft)** | `9092` | `localhost:9092` | *(PLAINTEXT)* | *(PLAINTEXT)* | Topic: `campusflow.canteen.transactions` |
| **PostgreSQL 16 (Root)** | `5432` | `localhost:5432` | `postgres` | `kP8mX3vN9qR2tW7yL4zB6cV5nH1sF0gD` | Dedicated Root Database Instance |

### Kredensial Database Internal (PostgreSQL):
- **Database Airflow (`airflow_db`):** User: `airflow_user` | Password: `rQ5vN8mX2wK9tL4yP7zB1cV6nH3sF0jT`
- **Database Gitea (`gitea_db`):** User: `gitea_user` | Password: `gitea_secret123`
- **Database Warehouse Analitik (`warehouse_db`):** User: `warehouse_user` | Password: `warehouse_secret123`

> **Inisialisasi Otomatis Database:** Seluruh user, role, dan database internal di atas diinisialisasi secara otomatis melalui [init-databases.sql](file:///D:/Development/DPW/Pertemuan%2014/init-databases.sql) pada volume baru, serta dilindungi mekanisme *self-healing bootstrap* pada service `airflow-init` untuk memastikan kompatibilitas penuh saat cold-boot.

---

## 🧪 5. Panduan Verifikasi & Testing Infrastruktur

Untuk memastikan seluruh infrastruktur dan sistem berjalan 100% sesuai spesifikasi yang disepakati, jalankan langkah-langkah verifikasi berikut:

### 1. Verifikasi Kesehatan Otomatis (All-in-One Healthcheck)
Cukup jalankan script verifikasi berikut di terminal:
```cmd
VERIFY-HEALTH.bat
```
*Atau via PowerShell:*
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\VERIFY-HEALTH.ps1 -TimeoutSeconds 60
```
**Ekspektasi Output:** Seluruh 14 komponen wajib bertanda `[PASS]` dengan status akhir `STATUS: READY`.

---

### 2. Pengujian Manual Layanan Utama

#### A. Uji Konektivitas Database (PostgreSQL)
Periksa apakah database `airflow_db`, `gitea_db`, dan `warehouse_db` aktif dan dapat menerima koneksi:
```bash
docker exec campusflow-postgres pg_isready -h localhost -p 5432 -U postgres
docker exec campusflow-postgres psql -U postgres -c "\l"
```

#### B. Uji Topic Streaming Kafka
Pastikan topic transaksi kantin telah terdaftar di Kafka broker:
```bash
docker exec kafka kafka-topics --bootstrap-server localhost:9092 --list
```
*Ekspektasi:* Muncul topic `campusflow.canteen.transactions`.

#### C. Uji Bucket Storage MinIO
Pastikan bucket penyimpanan data lake `campusflow` telah tersedia:
```bash
docker exec minio mc alias set local http://localhost:9000 minioadmin minioadmin123
docker exec minio mc ls local
```
*Ekspektasi:* Menampilkan folder/bucket `campusflow/`.

#### D. Uji Generator Data Mock REST API
Kirim permintaan data transaksi dummy ke Mock API:
```bash
curl -s http://localhost:8000/transactions/random
```
*Ekspektasi:* Mengembalikan payload JSON transaksi (seperti `transaction_id`, `student_id`, `amount`, `canteen_name`, dsb).

#### E. Uji Spark Job Runner Daemon
Periksa kesiapan daemon eksekusi Spark:
```bash
curl -s http://localhost:5050/health
```
*Ekspektasi:* `{"status": "healthy", "service": "spark-job-runner", ...}`

#### F. Uji Airflow DAG Registry
Periksa apakah DAG utama pipeline transaksi kantin telah terbaca oleh Scheduler:
```bash
docker exec airflow-scheduler airflow dags list
```
*Ekspektasi:* Muncul DAG `campusflow_canteen_e2e_dag` dengan status `is_paused = False`.

#### G. Uji Notifikasi Webhook Receiver
Uji pengiriman payload alert ke webhook receiver:
```bash
curl -X POST http://localhost:5001/alert -H "Content-Type: application/json" -d "{\"status\": \"test\", \"message\": \"Verifikasi Infrastruktur CampusFlow Berhasil!\"}"
```
*Ekspektasi:* HTTP 200 dengan konfirmasi penerimaan alert.

---

## 🛑 6. Cara Mematikan Platform (Graceful Shutdown)

Untuk mematikan seluruh container secara aman dan bersih tanpa menghilangkan data yang sudah tersimpan:

#### ▶️ Menggunakan Script Otomatis:
```cmd
STOP-CAMPUSFLOW.bat -y
```

#### ▶️ Atau via Docker Compose:
```bash
docker compose -p dpw-p14-campusflow down
```

> **⚠️ PENTING:** Jangan pernah menambahkan flag `-v` saat menjalankan `down` jika tidak ingin menghapus volume data database, bucket MinIO, dan repository Gitea. Script `STOP-CAMPUSFLOW.bat` telah diproteksi agar volume persisten (`campusflow_*`) selalu dipertahankan dengan aman.

---

## 📁 7. Struktur Direktori Repositori

```text
D:\Development\DPW\Pertemuan 14\
├── .env.example                               # Template konfigurasi environment & secrets
├── .gitignore                                 # Exclusion rules Git (termasuk .env & logs)
├── docker-compose.yml                         # Master consolidated Compose specification
├── README.md                                  # Dokumentasi utama platform & panduan operasional
├── START-CAMPUSFLOW.bat                       # One-click launcher platform
├── STOP-CAMPUSFLOW.bat                        # One-click shutdown platform
├── VERIFY-HEALTH.bat                          # One-click verifikasi kesehatan layanan
├── VERIFY-HEALTH.ps1                          # Engine verifikasi healthcheck platform
├── LAUNCHER-GUIDE.md                          # Panduan arsitektur launcher
├── Component-Architecture.puml                # Diagram arsitektur komponen PlantUML
├── Local-Docker-Deployment-Architecture.puml  # Diagram deployment lokal PlantUML
├── end-to-end-DAG-flow.puml                   # Diagram alur DAG end-to-end PlantUML
├── 1. Data Source & Ingestion/                # Source code Mock API & Producer Kafka
├── 2. Processing & Storage/                   # Script Spark jobs, config, & sample data
├── 3. Orchestration & Monitoring/             # Airflow DAGs, plugins, config, & Webhook
├── 4. CI-CD & Deployment/                     # Runner config & GitOps automation
├── Documentation/                             # Dokumen panduan implementasi teknis
└── architecture/                              # Arsip diagram dan catatan arsitektur
```

---
*CampusFlow — DPW Pertemuan 14 © 2026. All rights reserved.*
