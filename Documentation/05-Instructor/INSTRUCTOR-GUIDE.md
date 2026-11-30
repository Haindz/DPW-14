# CampusFlow — Panduan Dosen & Instruktur (Instructor Guide)

**Mata Kuliah:** Arsitektur Basis Data Terdistribusi & Rekayasa Data (Data Engineering)  
**Tingkat:** S1 / D4 Teknik Informatika, Ilmu Komputer, Sistem Informasi  
**Penyusun:** Tim Instruktur CampusFlow Platform  
**Target:** Dosen Pengampu, Asisten Praktikum, Laboran  

---

## 1. Teaching Preparation & Lab Setup

Panduan ini dirancang untuk membantu dosen dan asisten instruktur dalam merencanakan sesi perkuliahan, memandu praktikum laboratorium, melakukan demonstrasi live, dan mengevaluasi hasil kerja mahasiswa pada modul **CampusFlow Data Platform**.

### Persiapan Laboratorium Komputer
Sebelum mahasiswa memulai praktikum di laboratorium atau laptop masing-masing:
1. Pastikan fitur **Virtualization** (VT-x / AMD-V) telah aktif di BIOS/UEFI.
2. Pastikan **WSL2** dan **Docker Desktop** telah terinstal dengan baik.
3. Alokasikan resource WSL2 di file `%USERPROFILE%\.wslconfig`:
   ```ini
   [wsl2]
   memory=8GB
   processors=4
   swap=4GB
   ```
4. Pastikan kapasitas penyimpanan pada Drive host memiliki sisa minimal **25 GB** agar tidak memicu insiden SIGKILL pada Docker daemon saat proses kompilasi atau ekstrak image.

---

## 2. Rencana Pembelajaran & Alur Pengajaran (Suggested Teaching Flow)

Modul ini dirancang untuk durasi **3 pertemuan (3 x 150 menit)** atau 1 sesi intensif workshop:

| Sesi | Topik Utama | Aktivitas Dosen | Aktivitas Mahasiswa |
|:---:|---|---|---|
| **Sesi 1** | Modern Lakehouse Architecture & Multi-Source Ingestion | Kuliah pengantar: Medallion Architecture, Event Streaming vs Batch Ingestion, Data Contracts. Live Demo Layer 1 & 2. | Setup environment, clone repository, verifikasi startup 14 kontainer via Docker CLI. |
| **Sesi 2** | Processing Engine, Delta Lake & dbt Warehouse Modeling | Penjelasan deep-dive: Spark Distributed Compute, Delta ACID Log & MERGE, Star Schema Modeling via dbt. | Menjalankan pipeline, inspeksi commit JSON di MinIO, query tabel fakta & dimensi di PostgreSQL. |
| **Sesi 3** | Workflow Orchestration, Failure Recovery & Testing | Penjelasan Airflow DAG, conditional branching, incident alerting via Webhooks, dan CI/CD pipeline. | Menyelesaikan latihan praktikum, melakukan simulasi failure-recovery, mengumpulkan screenshot bukti. |

---

## 3. Poin Kunci Penjelasan Setiap Layer (Pedagogical Concepts)

Saat menjelaskan arsitektur platform di depan kelas, tekankan konsep-konsep kunci berikut:

### Layer 1: Ingestion & Streaming
- **Mengapa Kafka KRaft?** Tunjukkan bahwa Kafka modern tidak lagi membutuhkan ZooKeeper terpisah, sehingga arsitektur deployment lebih ringkas dan konsumsi RAM lebih efisien.
- **Data Contracts vs Data Quality:** Jelaskan bahwa *Data Contracts* adalah penjaga gerbang di hulu (sebelum mendarat di storage) agar data sampah (*garbage in, garbage out*) tidak mencemari data lake.

### Layer 2: Lakehouse & Storage
- **Mengapa Delta Lake di atas Parquet biasa?** Buka folder `_delta_log/` di MinIO Console. Tunjukkan bahwa setiap transaksi (`Append`, `MERGE`) dicatat secara atomik dalam file JSON. Jelaskan bahwa inilah yang memungkinkan ACID transactions dan Time-Travel di atas object storage.
- **Deduplikasi 200 Input vs 238 Records:** Gunakan studi kasus ini untuk menjelaskan mengapa data yang di-ingest (200 baris) tidak langsung menambah 200 baris ke warehouse. Tunjukkan mekanisme `MERGE` PySpark yang memadukan data baru dengan data historis.

### Layer 3: Orchestration & Modeling
- **Peran dbt:** Bedakan peran Spark dan dbt. Spark bertugas untuk *heavy distributed extraction & raw cleaning*, sedangkan dbt bertugas untuk *business semantic modeling & relational star-schema* di warehouse.
- **Airflow 3.4.0 Features:** Tunjukkan penggunaan `GitDagBundle` di mana perubahan DAG di Git repository disinkronkan secara otomatis ke Airflow tanpa perlu me-restart kontainer scheduler.

---

## 4. Troubleshooting Masalah Umum Mahasiswa (Common Student Pitfalls)

Instruktur dan asisten laboratorium wajib mengenali kendala-kendala umum berikut:

1. **Kasus: Docker Desktop macet / kontainer mati tiba-tiba (Exit Code 137).**
   - *Penyebab:* Disk C: mahasiswa penuh atau alokasi RAM WSL2 habis.
   - *Solusi:* Arahkan mahasiswa menjalankan `docker builder prune -f` dan restart WSL2 via `wsl --shutdown`.
2. **Kasus: Airflow Scheduler error `ModuleNotFoundError: confluent_kafka`.**
   - *Penyebab:* Mahasiswa menggunakan base image Airflow standar tanpa dependensi tambahan.
   - *Solusi:* Arahkan mahasiswa menjalankan perintah darurat: `docker exec airflow-scheduler uv pip install confluent-kafka==2.16.2`.
3. **Kasus: dbt gagal koneksi `connection to server on socket failed`.**
   - *Penyebab:* Mahasiswa mencoba memanggil dbt dari host Windows tanpa port forwarder atau tanpa `$env:POSTGRES_HOST='localhost'`.
   - *Solusi:* Pastikan kontainer `warehouse-proxy` aktif di port 5432 atau jalankan dbt langsung di dalam container Airflow.

---

## 5. Rubrik Penilaian Mahasiswa (Assessment Rubric)

| Komponen Penilaian | Bobot | Kriteria Skor Sempurna (100) | Kriteria Skor Kurang (<60) |
|---|:---:|---|---|
| **Kesiapan Infrastruktur** | 15% | Seluruh 14 kontainer beroperasi sehat dan seluruh UI web dapat diakses. | Sebagian kontainer tidak menyala atau mengalami crash loop. |
| **Eksekusi Pipeline End-to-End** | 25% | Master DAG Airflow berhasil dieksekusi 100% hijau (`success`) tanpa retry. | DAG gagal di tengah jalan (misal di tahap Spark atau dbt). |
| **Integritas & Lineage Data** | 25% | Mampu membuktikan data flow dari Kafka/REST ke MinIO, Silver Delta, dan Warehouse. | Tidak dapat menunjukkan bukti mendaratnya data di MinIO atau Delta Lake. |
| **Pemodelan & Query Analitik** | 20% | Menghasilkan output query tabel fakta dan dimensi yang konsisten (0 orphan records). | Query menghasilkan data kosong atau relasi foreign key rusak. |
| **Laporan & Pemahaman Konsep** | 15% | Laporan sistematis, screenshot aktual lengkap, dan analisis rekonsiliasi tepat. | Laporan tidak lengkap, menggunakan ilustrasi palsu, atau konsep salah. |

---

## 6. Bahan Diskusi & Pertanyaan Kelas (Discussion Questions)

1. *Mengapa kita memisahkan layer Bronze dan Silver di MinIO alih-alih langsung mentransformasi data mentah ke PostgreSQL?*
   - **Kunci Jawaban:** Agar data mentah tersimpan permanen (*immutable historical archive*) sehingga jika terjadi perubahan aturan bisnis di masa depan, kita dapat memproses ulang data dari awal tanpa kehilangan jejak sumber asli.
2. *Apa perbedaan konsekuensi antara operasi append biasa dengan Delta MERGE saat pipeline mengalami kegagalan di tengah jalan?*
   - **Kunci Jawaban:** Append biasa akan menduplikasi baris jika pipeline dijalankan ulang (*re-run*), sedangkan Delta MERGE bersifat idempoten karena mencocokkan `transaction_id`.
3. *Bagaimana jembatan `warehouse-proxy` membantu keamanan arsitektur container?*
   - **Kunci Jawaban:** Memungkinkan database PostgreSQL tetap berada di private Docker network internal, sementara host hanya mengaksesnya melalui proxy terkontrol tanpa mengekspos network daemon host.
