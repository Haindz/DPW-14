# CampusFlow — End-to-End Data Flow & Reconciliation Architecture

**Project:** CampusFlow — End-to-End Distributed Data Processing Platform  
**Document ID:** ARCH-002  
**Version:** 1.0.0 (Production Verified)  
**Last Updated:** 2026-11-24  

---

## 1. End-to-End Data Flow Overview

Platform CampusFlow menerapkan metodologi **Medallion Lakehouse Architecture** yang dipadukan dengan **Dimensional Modeling (Star Schema)** di relational data warehouse:

```text
┌────────────────┐     ┌────────────────┐     ┌────────────────┐
│ Mock REST API  │     │ CSV Batch Seed │     │  Kafka Stream  │
│  (50 records)  │     │  (50 records)  │     │ (100 records)  │
└───────┬────────┘     └───────┬────────┘     └───────┬────────┘
        │                      │                      │
        └──────────────────────┼──────────────────────┘
                               ▼
           ┌────────────────────────────────────────┐
           │        MinIO Raw Landing Zone          │
           │  (raw/batch/*.json & raw/stream/*.json)│
           │           Total: 200 records           │
           └───────────────────┬────────────────────┘
                               ▼
           ┌────────────────────────────────────────┐
           │        Data Contract Validation        │
           │       (Canonical Pydantic Schema)      │
           │   200 Valid | 0 Quarantined (0.0% Err) │
           └───────────────────┬────────────────────┘
                               ▼
           ┌────────────────────────────────────────┐
           │        Delta Lake Bronze Table         │
           │   (delta/bronze_canteen_transactions)  │
           │       Append-Only: +200 Rows           │
           │      Cumulative: 958 Total Rows        │
           └───────────────────┬────────────────────┘
                               ▼
           ┌────────────────────────────────────────┐
           │         Spark Silver MERGE Job         │
           │   (delta/silver_canteen_transactions)  │
           │   Deduplication across Bronze Table    │
           │   Source: 238 Distinct Transactions    │
           │   - Matched & Updated : 193 records    │
           │   - New Inserted      :  45 records    │
           │   -----------------------------------  │
           │   Total Silver Rows   : 238 records    │
           └───────────────────┬────────────────────┘
                               ▼
           ┌────────────────────────────────────────┐
           │     PostgreSQL Warehouse Staging       │
           │      (staging.stg_canteen_trans)       │
           │     Loaded: 238 Records via JDBC       │
           └───────────────────┬────────────────────┘
                               ▼
           ┌────────────────────────────────────────┐
           │         dbt Star-Schema Models         │
           │  (Dimensions, Facts & Aggregates)      │
           │  - dim_students         : 25 rows      │
           │  - dim_canteen_stalls   :  5 rows      │
           │  - dim_date             :  1 row       │
           │  - dim_payment_methods  :  4 rows      │
           │  - fct_canteen_trans    : 238 rows     │
           │  - agg_daily_stall_rev  :  5 rows      │
           └────────────────────────────────────────┘
```

---

## 2. Canonical Data Contract Schema

Semua data yang masuk ke dalam platform divalidasi menggunakan skema kanonikal Pydantic (`CanteenTransaction`). Struktur ini memastikan kontrak antarmuka (*interface contract*) yang seragam di antara berbagai sumber:

| Field Name | Type | Allowed Values / Constraints | Keterangan |
|---|---|---|---|
| `transaction_id` | String | Format: `TXN-YYYYMMDD-[A-Z0-9]{5}` | Primary business key unik |
| `timestamp` | ISO-8601 Timestamp | Valid UTC timestamp string | Waktu terjadinya transaksi |
| `student_id` | String | Format: `STD-YYYY-[0-9]{3}` | ID Mahasiswa pembeli |
| `student_name` | String | Max 100 characters | Nama lengkap mahasiswa |
| `campus_major` | String | Controlled list (Informatika, Elektro, dll) | Program studi mahasiswa |
| `canteen_stall_id`| String | Format: `STALL-0[1-5]` | ID Stand kantin kampus |
| `canteen_stall_name`| String| Max 100 characters | Nama stand kantin |
| `item_name` | String | Max 100 characters | Nama makanan / minuman |
| `item_category` | Enum | `FOOD`, `BEVERAGE`, `SNACK` | Kategori item transaksi |
| `quantity` | Integer | Min: 1, Max: 20 | Jumlah item yang dibeli |
| `unit_price` | Decimal(12,2) | Min: 1000.00 | Harga satuan per item (IDR) |
| `total_amount` | Decimal(12,2) | Equal to `quantity * unit_price` | Total nilai transaksi (IDR) |
| `payment_method` | Enum | `CASH`, `QRIS`, `STUDENT_CARD`, `E_WALLET` | Saluran pembayaran |
| `payment_status` | Enum | `SUCCESS`, `PENDING`, `FAILED` | Status keberhasilan bayar |
| `source_channel` | Enum | `REST_API`, `CSV_BATCH`, `KAFKA_STREAM` | Asal saluran data masuk |

---

## 3. Resolusi Rekonsiliasi Data: Analisis 200 Input vs 238 Records

Pada laporan penerimaan (*Report 5.8*), dicatat bahwa **200 records di-ingest**, namun tabel Silver dan Staging berisi **238 records**. Bagian ini menguraikan analisis teknis faktual yang mendasari relasi angka tersebut:

### A. Komposisi Ingesti Batch Acceptance (200 Records)
Pada DAG Run acceptance `manual__2026-11-24T03:42:22.736232+00:00`:
- **REST API:** 50 records diekstraksi dari endpoint `http://mock-rest-api:8000/api/v1/transactions?limit=50`.
- **CSV Batch Seed:** 50 records diekstraksi dari `canteen_transactions_seed.csv`.
- **Kafka Stream:** 100 records dikonsumsi dari broker Kafka (mencakup 50 records pesan baru bertanggal `2026-11-24` dan 50 pesan terdahulu).
- **Total Ingestion Batch:** $50 + 50 + 100 = \mathbf{200 \text{ records}}$.

### B. Perilaku Bronze Delta Table (Append-Only)
- Sesuai prinsip Medallion Architecture, tabel Bronze (`delta/bronze_canteen_transactions`) bersifat **append-only raw history**.
- Job `ingest_to_bronze.py` menambahkan (*appended*) tepat 200 baris ke dalam Bronze pada Commit v7 (`delta/.../00000000000000000007.json`).
- Metrik transaksi Commit 7: `numOutputRows = 200`.
- Akumulasi total baris fisik di Bronze mencapai **958 rows** (menggabungkan dataset pengujian historis Task 5.2, 5.3, 5.4, 5.7, dan acceptance batch).

### C. Lingkup Kerja Deduplikasi Silver (`transform_to_silver.py`)
- Job `transform_to_silver.py` membaca **seluruh tabel Bronze kumulatif** (958 baris).
- Langkah deduplikasi menerapkan fungsi window PySpark:
  ```python
  window_spec = Window.partitionBy("transaction_id").orderBy(
      col("timestamp").desc(),
      col("_ingested_at").desc(),
  )
  deduped_df = normalized_df.withColumn("_row_num", row_number().over(window_spec)).filter(col("_row_num") == 1)
  ```
- Evaluasi deduplikasi terhadap seluruh histori Bronze menghasilkan tepat **238 transaksi bisnis unik (*distinct transaction_id*)**.
- DataFrame inilah yang menjadi `source` pada operasi Delta MERGE (`numSourceRows = 238`).

### D. Eksekusi Delta Lake ACID MERGE (Commit v9)
Tabel Silver target sebelum eksekusi telah memiliki 193 baris unik dari siklus pengujian integrasi sebelumnya. Pada Commit v9, Spark Delta Lake mengeksekusi:
```sql
MERGE INTO delta_silver AS target
USING deduped_source AS source
ON target.transaction_id = source.transaction_id
WHEN MATCHED AND source.timestamp >= target.timestamp THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *
```
Metrik transaksi resmi dari Delta transaction log (`00000000000000000009.json`):
- `numSourceRows`: **238** (seluruh record distinct dari Bronze kumulatif).
- `numTargetRowsMatchedUpdated`: **193** (record yang sudah ada di Silver diperbarui / dipertahankan tanpa duplikasi).
- `numTargetRowsInserted`: **45** (transaksi unik baru dari Kafka streaming bertanggal `2026-11-24` disisipkan ke Silver).
- `numOutputRows`: **238** (total row count Silver paska-merge).

### E. Sinkronisasi PostgreSQL Staging & Star Schema
Job `load_silver_to_warehouse.py` memuat isi tabel Silver (238 records) ke `staging.stg_canteen_transactions`. Komposisi saluran sumber pada warehouse adalah:
- `CSV_BATCH`: **47 records**
- `KAFKA_STREAM`: **97 records**
- `REST_API`: **94 records**
- **Total:** $47 + 97 + 94 = \mathbf{238 \text{ records}}$.

Model dbt mentransformasi 238 record ini menjadi `gold.fct_canteen_transactions` (238 baris) dan mengagregasi 238 order ke dalam `gold.agg_daily_stall_revenue`.

### F. Kesimpulan Rekonsiliasi
$$\mathbf{Total \ Ingested \ (200) \ \xrightarrow{\text{Bronze Append}} \ +200 \ (Total \ 958) \ \xrightarrow{\text{Deduplication}} \ 238 \ Distinct \ \xrightarrow{\text{MERGE}} \ 193 \ Updated + 45 \ Inserted = 238}$$

Tidak ada data yang hilang atau bertambah tanpa alasan. Hubungan antara 200 record yang di-ingest dan 238 record di Silver merupakan konsekuensi logis dari arsitektur Bronze kumulatif dan deduplikasi idempoten Silver.

---

## 4. Analisis Idempotensi: By Design vs Verified Replay

Sesuai arahan Task 6.0 Section 2.C, berikut adalah pemisahan tegas antara prinsip desain dan pembuktian empiris:

### A. Idempotency By Design (Arsitektural)
1. **Delta Silver Layer:** Penerapan klausa `MERGE INTO ... ON target.transaction_id = source.transaction_id` memastikan bahwa pemrosesan ulang batch yang berisi `transaction_id` yang sama hanya akan memicu `whenMatchedUpdate` dan menghasilkan `numTargetRowsInserted = 0`.
2. **PostgreSQL Staging Layer:** Skrip `load_silver_to_warehouse.py` menggunakan mode `overwrite` pada tabel `staging.stg_canteen_transactions`, sehingga selalu merefleksikan snapshot Silver terkini tanpa duplikasi.
3. **dbt Warehouse Layer:** Model `gold.fct_canteen_transactions` dikonfigurasi dengan materialisasi `incremental` dan `unique_key = 'transaction_id'`, sehingga baris baru di-insert dan baris yang sudah ada di-update tanpa memicu pelanggaran `UNIQUE CONSTRAINT`.

### B. Idempotency Verified Through Actual Replay (Bukti Uji)
- **Terbukti pada Task 5.7 (Controlled Recovery Test C):** PySpark job mengeksekusi ulang transformasi data pada isolated Delta Lake table. Delta log membuktikan bahwa replay menghasilkan jumlah baris yang konsisten (5 records) dengan status commit ACID atomik.
- **Batasan Bukti pada Jalur Produksi:** Pada DAG Run acceptance Task 5.8, pipeline dijalankan 1 kali secara end-to-end dengan penambahan 45 data baru. Belum dilakukan eksekusi replay kedua secara identik pada batch yang sama di pipeline produksi DAG (untuk mematuhi *Data Safety Rule* dan larangan *destructive operations*).
- **Status Evaluasi:** Karakteristik idempotensi platform **TERVALIDASI MELALUI DESAIN DAN PENGUJIAN TERISOLASI TASK 5.7**.
