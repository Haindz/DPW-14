# CampusFlow — Presentation & Live Demo Runbook

**Project:** CampusFlow — End-to-End Distributed Data Processing Platform  
**Document ID:** DEMO-001  
**Target Duration:** 30–45 Menit  
**Target Audience:** Dosen Penguji, Instruktur, Arsitek Solusi Data, Mahasiswa  
**Platform Version:** 1.0.0 (Production Verified)  

---

## 1. Demo Overview & Ground Rules

Runbook ini adalah panduan langkah-demi-langkah bagi presenter untuk mendemonstrasikan kapabilitas arsitektur **CampusFlow** secara langsung (*live execution*) dalam sesi presentasi atau evaluasi akhir.

### Aturan Keselamatan Demo (Demo Safety Rules)
1. **Zero Destructive Operations:** Jangan pernah mengeksekusi `docker compose down -v` saat sesi demo berlangsung.
2. **Deterministic Data:** Gunakan parameter `--count 20` jika ingin mendemonstrasikan pengiriman event streaming langsung agar tidak membebani memori presentasi.
3. **Prepared Tabs:** Buka seluruh tab browser yang diperlukan sebelum presentasi dimulai.

---

## 2. Pre-Demo Checklist (T-5 Menit)

Sebelum presentasi dimulai, buka tab-tab browser berikut:
- **Tab 1 (Airflow UI):** `http://localhost:8080` (login: `airflow` / `airflow`)
- **Tab 2 (MinIO Console):** `http://localhost:9001` (login: `minioadmin` / `minioadmin123`)
- **Tab 3 (Spark Master UI):** `http://localhost:8081`
- **Tab 4 (Gitea Actions):** `http://localhost:3000/campusflow/campusflow-pipeline/actions`
- **Tab 5 (Mock REST API Docs):** `http://localhost:8000/docs`
- **Tab 6 (Webhook Alerts):** `http://localhost:5001/alerts`

Buka satu jendela **PowerShell** dan satu jendela database client (**DBeaver / pgAdmin**).

---

## 3. Live Demonstration Sequence (35 Menit)

### Tahap 1: Pembukaan & Pengenalan Arsitektur (Menit 00:00 – 05:00)
- **Tujuan:** Menjelaskan visi platform CampusFlow dan 4 layer arsitekturnya.
- **Tindakan:** Tampilkan diagram arsitektur PlantUML dari [SYSTEM-ARCHITECTURE.md](file:///D:/Development/DPW/Pertemuan%2014/Documentation/01-Architecture/SYSTEM-ARCHITECTURE.md).
- **Narasi Presenter:** *"CampusFlow adalah platform data Lakehouse terdistribusi untuk analitik transaksi kantin kampus. Arsitektur ini memadukan Kafka untuk streaming, MinIO & Delta Lake untuk storage transaksional ACID, PySpark untuk distributed compute, PostgreSQL & dbt untuk dimensional modeling, dan Apache Airflow 3.4.0 sebagai master orchestrator."*

---

### Tahap 2: Pembuktian Kesehatan 14 Kontainer (Menit 05:00 – 08:00)
- **Tujuan:** Membuktikan bahwa platform berjalan di atas 14 kontainer microservices yang sehat tanpa simulasi tiruan.
- **Perintah CLI:**
  ```powershell
  docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
  ```
- **Output yang Diharapkan:** 14 kontainer berstatus `Up (healthy)`.
- **Narasi Presenter:** *"Dapat kita lihat di terminal, seluruh 14 kontainer aktif dan terintegrasi dalam isolated bridge network Docker. Airflow Health API juga merespons HTTP 200 OK dengan metadatabase, scheduler, dan triggerer yang sehat."*
- **Fallback:** Jika satu layanan offline, jalankan `docker start <nama_container>`.

---

### Tahap 3: Pemicuan Aliran Ingestion Streaming & Batch (Menit 08:00 – 14:00)
- **Tujuan:** Menunjukkan bagaimana transaksi kartu mahasiswa dikirim secara real-time ke Kafka dan ketersediaan data pada REST API.
- **Tindakan 1:** Buka `http://localhost:8000/docs`, tunjukkan endpoint `GET /api/v1/transactions`.
- **Tindakan 2 (Streaming Event Simulation):**
  ```powershell
  python "1. Data Source & Ingestion/kafka/producer.py" --count 20 --delay 0.05
  ```
- **Output yang Diharapkan:** Ringkasan konfirmasi pengiriman 20 event ke topic `campusflow.canteen.transactions` dengan throughput ~20 msgs/sec.
- **Narasi Presenter:** *"Simulator baru saja menembakkan 20 transaksi tapping kartu mahasiswa ke Kafka KRaft broker. Transaksi ini memiliki payload JSON kanonikal lengkap dengan identitas mahasiswa, stand kantin, dan nominal pembelian."*

---

### Tahap 4: Orkestrasi Master DAG di Apache Airflow (Menit 14:00 – 22:00)
- **Tujuan:** Memperlihatkan eksekusi workflow terpusat di Apache Airflow 3.4.0.
- **Tindakan:** Buka Airflow UI `http://localhost:8080`, buka DAG `campusflow_canteen_e2e_dag`, dan tunjukkan Graph View.
- **Perintah Trigger:**
  ```powershell
  docker exec airflow-scheduler airflow dags trigger campusflow_canteen_e2e_dag
  ```
- **Hal yang Ditunjukkan ke Audiens:**
  1. Task `extract_batch_sources` dan `consume_streaming_events` berjalan paralel.
  2. Task `validate_data_contract` mengevaluasi validitas skema (0 quarantined records).
  3. `branch_validation_decision` mengarahkan aliran ke cabang valid dan melompati (*skipping*) task alert kegagalan.
  4. Task `run_spark_transformations` memicu eksekusi Spark Bronze, Silver MERGE, dan staging load.
  5. Task `execute_dbt_models` dan `run_data_quality_checks` menjalankan transformasi dan 57 tes relasional.
- **Narasi Presenter:** *"Airflow mengorkestrasi seluruh tahapan secara otomatis. Jika terjadi kegagalan data contract, alur akan dialihkan ke cabang karantina dan mengirimkan webhook alert. Namun karena data memenuhi kontrak, pipeline berjalan mulus hingga sukses 100%."*

---

### Tahap 5: Inspeksi Lakehouse MinIO & Delta Transaction Logs (Menit 22:00 – 27:00)
- **Tujuan:** Membuktikan persistensi objek dan format tabel Delta Lake di MinIO.
- **Tindakan:** Buka MinIO Console di `http://localhost:9001`, telusuri bucket `campusflow`:
  - Perlihatkan folder `raw/batch/` dan `raw/stream/`.
  - Buka folder `delta/silver_canteen_transactions/_delta_log/`.
  - Tunjukkan file commit JSON terbaru (misal `00000000000000000009.json`).
- **Narasi Presenter:** *"Ini adalah bukti format Medallion Lakehouse. Di folder Silver, data dipartisi berdasarkan tanggal transaksi. Delta log membuktikan bahwa operasi yang dilakukan adalah ACID MERGE, yang memperbarui data lama dan hanya menyisipkan transaksi unik baru tanpa duplikasi."*

---

### Tahap 6: Query PostgreSQL Gold Warehouse & Hasil Analitik (Menit 27:00 – 32:00)
- **Tujuan:** Menunjukkan hasil akhir analisis bisnis transaksi kantin pada PostgreSQL Data Warehouse.
- **Perintah SQL di DBeaver atau CLI:**
  ```sql
  SELECT 
      s.canteen_stall_name,
      a.total_orders,
      a.total_items_sold,
      a.gross_revenue,
      a.successful_revenue
  FROM gold.agg_daily_stall_revenue a
  JOIN gold.dim_canteen_stalls s ON a.stall_key = s.stall_key
  ORDER BY a.successful_revenue DESC;
  ```
- **Output yang Diharapkan:** Tabel pendapatan 5 stand kantin kampus (*Kantin Barokah*, *Ayam Geprek Kampus*, dll).
- **Tunjukkan Integritas Relasional:**
  ```sql
  SELECT COUNT(*) FROM gold.fct_canteen_transactions; -- 238 baris
  ```
- **Narasi Presenter:** *"Data staging telah diubah oleh dbt menjadi model Star Schema Gold. Tabel agregasi pendapatan siap dikonsumsi langsung oleh dashboard BI seperti Tableau, PowerBI, atau Superset dengan performa query yang sangat cepat."*

---

### Tahap 7: Penutupan & Tanya Jawab (Menit 32:00 – 35:00)
- **Tujuan:** Menyimpulkan keberhasilan platform dan membuka sesi tanya jawab.
- **Narasi Presenter:** *"Sebagai kesimpulan, CampusFlow membuktikan bahwa pipeline end-to-end terdistribusi dari streaming ingestion, data contracts, medallion lakehouse Delta Lake, orkestrasi Airflow, hingga dbt modeling di PostgreSQL berhasil berjalan secara harmonis, idempoten, dan andal di lingkungan lokal Docker & WSL2. Terima kasih."*
