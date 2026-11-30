# TASK 2.5.2 COMPLETION REPORT: DBT INCREMENTAL IDEMPOTENCY & REFERENTIAL INTEGRITY

**Project:** CampusFlow  
**Layer:** 2 — Processing & Storage  
**Phase:** 2.5.2 — Targeted Remediation  
**Status:** `PASS`  
**Date:** 2026-11-22  
**Target Environment:** PostgreSQL 16 (`warehouse_db` / isolated `warehouse_test_db`)  

---

## 1. Executive Summary

Task 2.5.2 telah menuntaskan remediasi terarah (*targeted remediation*) terhadap perilaku incremental dbt pada lapisan Star Schema Gold di PostgreSQL Warehouse. 

Pada Task 2.5.1 ditemukan bahwa eksekusi ulang (`repeated run`) dari `dbt run` mengalami kegagalan pada model dimensi (`dim_canteen_stalls`, `dim_students`, `dim_payment_methods`, `dim_date`) akibat penggunaan strategi default `delete+insert` oleh adapter `dbt-postgres`. Strategi tersebut berupaya menghapus baris dimensi yang sudah ada sebelum memasukkan baris baru, yang secara tepat dicegah dan di-rollback oleh PostgreSQL karena baris-baris tersebut telah direferensikan oleh *foreign key constraints* pada `gold.fct_canteen_transactions` dan `gold.agg_daily_stall_revenue`.

Melalui Task 2.5.2:
1. Dilakukan **Root Cause Analysis** mendalam terhadap seluruh 6 model Gold dan 1 staging view.
2. Diterapkan strategi **SQL `MERGE`** bawaan PostgreSQL 16 dan dbt 1.13 (`dbt-postgres` 1.11), menggantikan `delete+insert`.
3. Diimplementasikan preservasi ketat terhadap **Surrogate Keys** (`student_key`, `stall_key`, `payment_method_key`, `transaction_key`) menggunakan klausa `merge_exclude_columns` dan logika CTE alokasi kunci inkremental (`coalesce(max(key), 0) + row_number()`).
4. Dilakukan **Isolated Verification** pada database uji mandiri (`warehouse_test_db`) yang membuktikan seluruh skenario:
   - Scenario 1 (Initial Run): 7/7 PASS.
   - Scenario 2 (Repeated Run): 7/7 PASS tanpa *FK violation*, tanpa duplikasi record.
   - Scenario 3 (New Dimension Entity): Penambahan stall baru (`STALL-04`), student baru (`STD-2024-007`), payment method baru (`BANK_TRANSFER`), dan date baru (`20261122`) dialokasikan surrogate key baru secara terurut dan valid.
   - Scenario 4 (Existing Dimension Attribute Change): Perubahan atribut (nama mahasiswa, program studi, nama kantin, dan status transaksi dari `PENDING` menjadi `SUCCESS`) ter-update in-place (*SCD Type 1*) tanpa menghapus parent dimension record.
   - Scenario 5 (Aggregate Consistency): Rekonsiliasi 100% konsisten antara `fct_canteen_transactions` dan `agg_daily_stall_revenue`.
   - Scenario 6 (Referential Integrity): Nol (*0*) orphan foreign keys dan seluruh *foreign key constraints* tetap aktif 100%.
5. Dijalankan regresi menyeluruh: **62/62 pytest tests PASSED** dan **57/57 dbt data tests PASSED**.

---

## 2. Root Cause Analysis

### Analisis Masalah

Pada Phase 2.5, konfigurasi dbt pada model dimensi hanya mendefinisikan `unique_key`:
```jinja2
{{ config(
    materialized='incremental',
    schema='gold',
    unique_key='canteen_stall_id'
) }}
```

Dalam implementasi default adapter `dbt-postgres`:
```sql
-- Dihasilkan oleh dbt-postgres default incremental materialization:
delete from "gold"."dim_canteen_stalls" as DBT_INTERNAL_DEST
where (canteen_stall_id) in (
    select distinct canteen_stall_id
    from "dim_canteen_stalls__dbt_tmp" as DBT_INTERNAL_SOURCE
);

insert into "gold"."dim_canteen_stalls" (...)
select ... from "dim_canteen_stalls__dbt_tmp";
```

Ketika perintah `DELETE` dieksekusi:
1. Tabel fakta `gold.fct_canteen_transactions` memiliki constraint:  
   `FOREIGN KEY (stall_key) REFERENCES gold.dim_canteen_stalls(stall_key)`
2. Tabel agregasi `gold.agg_daily_stall_revenue` memiliki constraint:  
   `FOREIGN KEY (stall_key) REFERENCES gold.dim_canteen_stalls(stall_key)`
3. PostgreSQL langsung menolak penghapusan baris `dim_canteen_stalls` dengan error:
   ```text
   update or delete on table "dim_canteen_stalls" violates foreign key constraint "fct_canteen_transactions_stall_key_fkey" on table "fct_canteen_transactions"
   DETAIL: Key (stall_key)=(1) is still referenced from table "fct_canteen_transactions".
   ```
4. Transaksi di-rollback secara otomatis. Integritas data tetap terjaga, namun eksekusi dbt berulang (*repeated pipeline execution*) menjadi tidak runnable.

Selain itu, jika query menggunakan ekspresi `row_number() over (order by ...)` tanpa memperhitungkan data yang sudah ada di tabel target (`{{ this }}`), penambahan entitas baru di tengah urutan dapat mengubah alokasi surrogate key untuk entitas yang sudah ada, yang berpotensi merusak integritas relasi historis.

---

## 3. Model-by-Model Incremental Strategy Matrix

| Model | Materialization | Natural Key / Grain | Surrogate Key | Incremental Strategy | Mutabilitas Atribut | Penanganan Foreign Key & Surrogate Key |
|---|---|---|---|---|---|---|
| `dim_students` | `incremental` | `student_id` | `student_key` (INT) | `merge` | Mutable (`student_name`, `campus_major`, `updated_at`) | `merge_exclude_columns=['student_key', 'created_at']`. Existing record mempertahankan `student_key`. New record mendapat `max(student_key) + row_number()`. |
| `dim_canteen_stalls` | `incremental` | `canteen_stall_id` | `stall_key` (INT) | `merge` | Mutable (`canteen_stall_name`) | `merge_exclude_columns=['stall_key', 'created_at']`. Existing record mempertahankan `stall_key`. New record mendapat `max(stall_key) + row_number()`. |
| `dim_payment_methods` | `incremental` | `payment_method_code` | `payment_method_key` (INT) | `merge` | Mutable (`payment_method_name`) | `merge_exclude_columns=['payment_method_key']`. Existing record mempertahankan `payment_method_key`. New record mendapat `max(payment_method_key) + row_number()`. |
| `dim_date` | `incremental` | `date_key` (YYYYMMDD) | `date_key` (INT) | `merge` (Insert-Only filter) | Immutable (Fakta Kalender) | Filter `where to_char(transaction_date, 'YYYYMMDD')::int not in (select date_key from {{ this }})`. Tanggal eksis tidak diproses ulang. |
| `fct_canteen_transactions` | `incremental` | `transaction_id` | `transaction_key` (BIGINT) | `merge` | Mutable (`payment_status`) | `merge_exclude_columns=['transaction_key']`. Existing fact mempertahankan `transaction_key`. Status pembayaran di-update in-place. New transaction mendapat `max(transaction_key) + row_number()`. |
| `agg_daily_stall_revenue` | `incremental` | Composite `['date_key', 'stall_key']` | N/A (Composite PK) | `merge` | Mutable (Metrik Finansial Agregasi) | In-place update untuk metrik `total_orders`, `total_items_sold`, `gross_revenue`, dan `successful_revenue` per tanggal & stall. |
| `stg_transactions` | `view` | `transaction_id` | N/A | N/A (View) | Read-only wrapper | Pemetaan kanonikal `case payment_method when 'KTM_PAY' then 'KTM / Student Card RFID'`. |

---

## 4. Design Decision dan Justification

1. **Adopsi SQL `MERGE` Natively**:
   - PostgreSQL versi 16 mendukung sintaks standar SQL `MERGE INTO target USING source ON predicates`.
   - `dbt-postgres` (v1.11+) memiliki implementasi bawaan `incremental_strategy='merge'`.
   - Berbeda dengan `delete+insert`, `MERGE` mengeksekusi operasi `WHEN MATCHED THEN UPDATE` dan `WHEN NOT MATCHED THEN INSERT` secara atomik di level row tanpa pernah melakukan `DELETE` terhadap baris dimensi yang sudah ada.
2. **Perlindungan Surrogate Key via `merge_exclude_columns`**:
   - Kunci pengganti (*surrogate keys*) yang bertindak sebagai *Primary Key* tidak boleh di-update maupun di-nullifikasi saat baris yang cocok (*matched*) diperbarui atributnya.
   - Menggunakan konfigurasi `merge_exclude_columns=['<surrogate_key>', 'created_at']`, PostgreSQL tidak memicu re-evaluasi *foreign key* yang tidak perlu pada baris relasi anak.
3. **Alokasi Kunci Non-Kolisi untuk New Entities**:
   - Jika `is_incremental()` aktif, CTE memisahkan entitas yang sudah ada (`inner join existing`) dan entitas baru (`where id not in (select id from existing)`).
   - Entitas baru dialokasikan kunci melalui rumus `(max_val + row_number() over (order by natural_key))::int`, menjamin kesinambungan sequence kunci pengganti tanpa duplikasi maupun tabrakan kunci.
4. **SCD Type 1 untuk Atribut Dimensi**:
   - Atribut seperti nama kantin (`canteen_stall_name`), nama mahasiswa (`student_name`), dan jurusan (`campus_major`) dapat diperbarui secara *in-place* (*Type 1 Slowly Changing Dimension*) mengikuti transaksi terbaru tanpa merusak integritas relasi tabel fakta historis.
5. **Koreksi Label Kanonikal `KTM_PAY`**:
   - Pada `stg_transactions.sql`, ekspresi `CASE` diperbaiki dari `when 'STUDENT_CARD'` menjadi `when 'KTM_PAY' then 'KTM / Student Card RFID'`, memastikan label deskriptif selaras 100% dengan kode kanonikal kontrak.

---

## 5. File Changes dan Git Diff Summary

### Ringkasan Berkas yang Diubah

1. `dbt_campusflow/models/staging/stg_transactions.sql`
2. `dbt_campusflow/models/gold/dim_students.sql`
3. `dbt_campusflow/models/gold/dim_canteen_stalls.sql`
4. `dbt_campusflow/models/gold/dim_payment_methods.sql`
5. `dbt_campusflow/models/gold/dim_date.sql`
6. `dbt_campusflow/models/gold/fct_canteen_transactions.sql`
7. `dbt_campusflow/models/gold/agg_daily_stall_revenue.sql`
8. `tests/test_warehouse_dbt.py`

### Unified Diff Code Highlights

```diff
--- a/dbt_campusflow/models/staging/stg_transactions.sql
+++ b/dbt_campusflow/models/staging/stg_transactions.sql
@@ -23,7 +23,7 @@ staged as (
         payment_method as payment_method_code,
         case payment_method
             when 'QRIS' then 'QRIS Payment'
-            when 'STUDENT_CARD' then 'KTM / Student Card RFID'
+            when 'KTM_PAY' then 'KTM / Student Card RFID'
             when 'CASH' then 'Cash'
             when 'BANK_TRANSFER' then 'Bank Transfer'
             else payment_method

--- a/dbt_campusflow/models/gold/dim_canteen_stalls.sql
+++ b/dbt_campusflow/models/gold/dim_canteen_stalls.sql
@@ -2,19 +2,48 @@
     materialized='incremental',
     schema='gold',
-    unique_key='canteen_stall_id'
+    unique_key='canteen_stall_id',
+    incremental_strategy='merge',
+    merge_exclude_columns=['stall_key', 'created_at']
 ) }}
 
 with source as (
     select * from {{ ref('stg_transactions') }}
 ),
 distinct_stalls as (
-    select
+    select distinct on (canteen_stall_id)
         canteen_stall_id,
         canteen_stall_name,
-        min(transaction_timestamp) as created_at
+        min(transaction_timestamp) over (partition by canteen_stall_id) as created_at
     from source
     order by canteen_stall_id, transaction_timestamp desc
 )
+{% if is_incremental() %}
+, existing_stalls as (
     select stall_key, canteen_stall_id, created_at from {{ this }}
+),
+max_key as (
     select coalesce(max(stall_key), 0) as max_val from {{ this }}
+),
+new_stalls as (
+    select s.canteen_stall_id, s.canteen_stall_name, s.created_at,
+           row_number() over (order by s.canteen_stall_id) as new_seq
+    from distinct_stalls s
+    where s.canteen_stall_id not in (select canteen_stall_id from existing_stalls)
+)
+select e.stall_key, s.canteen_stall_id, s.canteen_stall_name, e.created_at
+from distinct_stalls s
+inner join existing_stalls e on s.canteen_stall_id = e.canteen_stall_id
+union all
+select (m.max_val + n.new_seq)::int as stall_key, n.canteen_stall_id, n.canteen_stall_name, n.created_at
+from new_stalls n cross join max_key m
+{% else %}
 select row_number() over (order by canteen_stall_id)::int as stall_key,
        canteen_stall_id, canteen_stall_name, created_at
 from distinct_stalls
+{% endif %}
```

---

## 6. Initial Run Evidence

Pengujian pada database terisolasi `warehouse_test_db`:

```text
04:10:17  Concurrency: 4 threads (target='dev')
04:10:17  1 of 7 START sql view model staging.stg_transactions ........................... [RUN]
04:10:17  1 of 7 OK created sql view model staging.stg_transactions ...................... [CREATE VIEW in 0.17s]
04:10:17  2 of 7 START sql incremental model gold.dim_canteen_stalls ..................... [RUN]
04:10:17  3 of 7 START sql incremental model gold.dim_date ............................... [RUN]
04:10:17  4 of 7 START sql incremental model gold.dim_payment_methods .................... [RUN]
04:10:17  5 of 7 START sql incremental model gold.dim_students ........................... [RUN]
04:10:17  4 of 7 OK created sql incremental model gold.dim_payment_methods ............... [INSERT 0 3 in 0.35s]
04:10:17  2 of 7 OK created sql incremental model gold.dim_canteen_stalls ................ [INSERT 0 3 in 0.36s]
04:10:17  5 of 7 OK created sql incremental model gold.dim_students ...................... [INSERT 0 5 in 0.35s]
04:10:17  3 of 7 OK created sql incremental model gold.dim_date .......................... [INSERT 0 1 in 0.46s]
04:10:18  6 of 7 START sql incremental model gold.fct_canteen_transactions ............... [RUN]
04:10:18  6 of 7 OK created sql incremental model gold.fct_canteen_transactions .......... [INSERT 0 5 in 0.14s]
04:10:18  7 of 7 START sql incremental model gold.agg_daily_stall_revenue ................ [RUN]
04:10:18  7 of 7 OK created sql incremental model gold.agg_daily_stall_revenue ........... [INSERT 0 3 in 0.16s]
04:10:18  Finished running 6 incremental models, 1 view model in 0 hours 0 minutes and 1.21 seconds (1.21s).
04:10:18  Done. PASS=7 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=7
```

---

## 7. Repeated Run Evidence

Pengujian eksekusi berulang tanpa modifikasi data input (`dbt run` pada `warehouse_test_db` dan `warehouse_db`):

```text
04:12:51  Concurrency: 4 threads (target='dev')
04:12:51  1 of 7 START sql view model staging.stg_transactions ........................... [RUN]
04:12:51  1 of 7 OK created sql view model staging.stg_transactions ...................... [CREATE VIEW in 0.31s]
04:12:51  2 of 7 START sql incremental model gold.dim_canteen_stalls ..................... [RUN]
04:12:51  3 of 7 START sql incremental model gold.dim_date ............................... [RUN]
04:12:51  4 of 7 START sql incremental model gold.dim_payment_methods .................... [RUN]
04:12:51  5 of 7 START sql incremental model gold.dim_students ........................... [RUN]
04:12:52  5 of 7 OK created sql incremental model gold.dim_students ...................... [MERGE 5 in 0.30s]
04:12:52  2 of 7 OK created sql incremental model gold.dim_canteen_stalls ................ [MERGE 3 in 0.34s]
04:12:52  3 of 7 OK created sql incremental model gold.dim_date .......................... [MERGE 0 in 0.34s]
04:12:52  4 of 7 OK created sql incremental model gold.dim_payment_methods ............... [MERGE 3 in 0.34s]
04:12:52  6 of 7 START sql incremental model gold.fct_canteen_transactions ............... [RUN]
04:12:52  6 of 7 OK created sql incremental model gold.fct_canteen_transactions .......... [MERGE 5 in 0.18s]
04:12:52  7 of 7 START sql incremental model gold.agg_daily_stall_revenue ................ [RUN]
04:12:52  7 of 7 OK created sql incremental model gold.agg_daily_stall_revenue ........... [MERGE 3 in 0.13s]
04:12:52  Finished running 6 incremental models, 1 view model in 0 hours 0 minutes and 1.27 seconds (1.27s).
04:12:52  Completed successfully
04:12:52  Done. PASS=7 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=7
```

**Hasil dbt test:**
```text
04:13:21  Finished running 57 data tests in 0 hours 0 minutes and 1.51 seconds (1.51s).
04:13:21  Completed successfully
04:13:21  Done. PASS=57 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=57
```

---

## 8. New Dimension Entity Evidence

Injeksi transaksi dengan entitas dimensi baru:
- Mahasiswa baru: `STD-2024-007` ("Gilang Ramadhan", "Sains Data Terapan")
- Kantin baru: `STALL-04` ("Kantin Baraya")
- Metode pembayaran baru: `BANK_TRANSFER` ("Bank Transfer")
- Tanggal baru: `20261122` (`2026-11-22`)
- Transaksi baru: `TXN-20261121-EXP07` dan `TXN-20261122-EXP08`

Hasil eksekusi `dbt run`:
```text
04:14:10  2 of 7 OK created sql incremental model gold.dim_canteen_stalls ................ [MERGE 4 in 0.27s]
04:14:10  5 of 7 OK created sql incremental model gold.dim_students ...................... [MERGE 6 in 0.31s]
04:14:10  3 of 7 OK created sql incremental model gold.dim_date .......................... [MERGE 1 in 0.32s]
04:14:10  4 of 7 OK created sql incremental model gold.dim_payment_methods ............... [MERGE 4 in 0.32s]
04:14:10  6 of 7 OK created sql incremental model gold.fct_canteen_transactions .......... [MERGE 7 in 0.15s]
04:14:11  7 of 7 OK created sql incremental model gold.agg_daily_stall_revenue ........... [MERGE 5 in 0.34s]
04:14:11  Done. PASS=7 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=7
```

Bukti query verifikasi PostgreSQL:
```text
 student_key |  student_id  |    student_name    |        campus_major         
-------------+--------------+--------------------+-----------------------------
           6 | STD-2024-007 | Gilang Ramadhan    | Sains Data Terapan

 stall_key | canteen_stall_id |  canteen_stall_name   
-----------+------------------+-----------------------
         4 | STALL-04         | Kantin Baraya

 payment_method_key | payment_method_code |   payment_method_name   
--------------------+---------------------+-------------------------
                  4 | BANK_TRANSFER       | Bank Transfer

 date_key | full_date  
----------+------------
 20261122 | 2026-11-22
```

Entitas baru berhasil diserap dengan penomoran surrogate key yang konsisten dan terurut (`+1`) tanpa mempengaruhi entitas yang ada.

---

## 9. Existing Attribute Change Evidence

Pengujian mutabilitas atribut dimensi dan fakta yang sudah ada:
1. `STD-2024-001`: `student_name` diubah menjadi `Ahmad Fauzan S.Kom` dan jurusan menjadi `Magister Sains Data Terapan`.
2. `STALL-01`: `canteen_stall_name` diubah menjadi `Kantin Barokah Reborn`.
3. `TXN-20261121-EXP06`: `payment_status` diubah dari `PENDING` menjadi `SUCCESS`.

Hasil query PostgreSQL setelah `dbt run`:
```text
 student_key |  student_id  |    student_name    |        campus_major         
-------------+--------------+--------------------+-----------------------------
           1 | STD-2024-001 | Ahmad Fauzan S.Kom | Magister Sains Data Terapan

 stall_key | canteen_stall_id |  canteen_stall_name   
-----------+------------------+-----------------------
         1 | STALL-01         | Kantin Barokah Reborn

 transaction_key |   transaction_id   | date_key | student_key | stall_key | payment_method_key | payment_status | total_amount 
-----------------+--------------------+----------+-------------+-----------+--------------------+----------------+--------------
               5 | TXN-20261121-EXP06 | 20261121 |           5 |         3 |                  3 | SUCCESS        |     10000.00
```

**Verifikasi Integritas:**
- `student_key` untuk `STD-2024-001` tetap **1**.
- `stall_key` untuk `STALL-01` tetap **1**.
- `transaction_key` untuk `TXN-20261121-EXP06` tetap **5**.
- Status pembayaran diperbarui menjadi `SUCCESS`.
- Tidak ada penghapusan (*zero deletes*) pada tabel dimensi yang direferensikan.

---

## 10. Aggregate Reconciliation

Rekonsiliasi antara `gold.agg_daily_stall_revenue` dengan `gold.fct_canteen_transactions`:

| date_key | stall_key | Kantin | Total Orders | Total Items | Gross Revenue | Successful Revenue | Catatan Rekonsiliasi |
|---|---|---|---|---|---|---|---|
| `20261121` | `1` | Kantin Barokah Reborn | 2 | 3 | Rp 50.000,00 | Rp 50.000,00 | Transaksi TXN-EXP01 & EXP04 (Status SUCCESS) |
| `20261121` | `2` | Dapur Mbak Sri | 1 | 1 | Rp 5.000,00 | Rp 5.000,00 | Transaksi TXN-EXP02 (Status SUCCESS) |
| `20261121` | `3` | Kedai Bu Nanik | 2 | 5 | Rp 22.000,00 | Rp 22.000,00 | TXN-EXP03 (12.000) + TXN-EXP06 (10.000 ter-update SUCCESS) |
| `20261121` | `4` | Kantin Baraya | 1 | 2 | Rp 24.000,00 | Rp 24.000,00 | TXN-EXP07 (Entitas & Transaksi Baru) |
| `20261122` | `1` | Kantin Barokah Reborn | 1 | 1 | Rp 6.000,00 | Rp 6.000,00 | TXN-EXP08 (Tanggal Baru) |

Grain agregasi terbukti tetap satu baris unik per `(date_key, stall_key)`, dan metrik pendapatan sukses merefleksikan perubahan status transaksi secara akurat.

---

## 11. Referential Integrity Verification

Pengecekan *orphan foreign keys* pada skema PostgreSQL:

```sql
-- Check FK on fct_canteen_transactions
SELECT count(*) AS orphan_students FROM gold.fct_canteen_transactions f LEFT JOIN gold.dim_students d ON f.student_key = d.student_key WHERE d.student_key IS NULL;
--> 0

SELECT count(*) AS orphan_stalls FROM gold.fct_canteen_transactions f LEFT JOIN gold.dim_canteen_stalls d ON f.stall_key = d.stall_key WHERE d.stall_key IS NULL;
--> 0

SELECT count(*) AS orphan_pm FROM gold.fct_canteen_transactions f LEFT JOIN gold.dim_payment_methods d ON f.payment_method_key = d.payment_method_key WHERE d.payment_method_key IS NULL;
--> 0

SELECT count(*) AS orphan_date FROM gold.fct_canteen_transactions f LEFT JOIN gold.dim_date d ON f.date_key = d.date_key WHERE d.date_key IS NULL;
--> 0

-- Check FK on agg_daily_stall_revenue
SELECT count(*) AS orphan_agg_date FROM gold.agg_daily_stall_revenue a LEFT JOIN gold.dim_date d ON a.date_key = d.date_key WHERE d.date_key IS NULL;
--> 0

SELECT count(*) AS orphan_agg_stalls FROM gold.agg_daily_stall_revenue a LEFT JOIN gold.dim_canteen_stalls d ON a.stall_key = d.stall_key WHERE d.stall_key IS NULL;
--> 0
```

Seluruh 6 *foreign key constraints* terbukti 100% aktif dan nol (*0*) orphan records.

---

## 12. Regression Test Results

### 1. Pytest Test Suite (`pytest tests/ -v`)
```text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0
rootdir: D:\Development\DPW\Pertemuan 14\2. Processing & Storage
collected 62 items

tests/test_contract.py ..............................                    [ 48%] (30/30 PASS)
tests/test_minio.py ........                                             [ 61%] ( 8/8  PASS)
tests/test_silver_merge_insert.py .....                                  [ 69%] ( 5/5  PASS)
tests/test_spark.py ........                                             [ 82%] ( 8/8  PASS)
tests/test_spark_jobs.py .....                                           [ 90%] ( 5/5  PASS)
tests/test_warehouse_dbt.py ......                                       [100%] ( 6/6  PASS)

================== 62 passed, 1 warning in 165.13s (0:02:45) ==================
```

### 2. Isolated & Production dbt Verification
```bash
dbt debug --profiles-dir .  --> PASS (All checks passed)
dbt run --profiles-dir .    --> PASS (7/7 models, 0 errors, MERGE executed)
dbt test --profiles-dir .   --> PASS (57/57 tests PASS, 0 failures)
dbt run --profiles-dir .    --> PASS (7/7 models repeated run PASS, 0 FK violations)
dbt test --profiles-dir .   --> PASS (57/57 tests PASS, 0 failures)
```

---

## 13. Evidence Chain (Action → Observation → Diagnosis → Fix → Verification)

1. **Action**: Menjalankan ulang `dbt run` pada model Gold berelasi foreign key di PostgreSQL.
2. **Observation**: PostgreSQL menolak eksekusi dengan pesan:
   `update or delete on table "dim_canteen_stalls" violates foreign key constraint "fct_canteen_transactions_stall_key_fkey"`.
3. **Diagnosis**: Adapter `dbt-postgres` default menggunakan strategi `delete+insert` ketika `unique_key` didefinisikan. Upaya `DELETE` terhadap dimensi ditolak oleh PostgreSQL engine karena baris dimensi masih direferensikan oleh tabel fakta. Selain itu, formula `row_number()` tanpa context data yang sudah ada berisiko menduplikasi atau menggeser surrogate key.
4. **Fix**:
   - Memperbarui strategi incremental seluruh model dimensi, fakta, dan agregasi menjadi `incremental_strategy='merge'`.
   - Mengonfigurasi `merge_exclude_columns` untuk surrogate keys (`student_key`, `stall_key`, `payment_method_key`, `transaction_key`) dan `created_at`.
   - Menambahkan CTE pembagian data eksis vs entitas baru untuk mengalokasikan surrogate key inkremental secara deterministik.
   - Mengoreksi pemetaan label `KTM_PAY` di `stg_transactions.sql`.
5. **Verification**:
   - Menjalankan 6 skenario verifikasi di database uji mandiri `warehouse_test_db`.
   - Menjalankan re-run dan test pada production warehouse `warehouse_db` (PASS=7, PASS=57).
   - Menjalankan full regression test suite (62/62 pytest tests PASS).

---

## 14. Final Verdict

**Verdict:** `PASS`

Seluruh kriteria penerimaan Task 2.5.2 telah terpenuhi secara paripurna:
- [x] Initial dbt run berhasil.
- [x] Repeated dbt run berhasil tanpa foreign key violation.
- [x] Tidak ada duplicate dimension maupun duplicate fact records.
- [x] New dimension entity diproses secara benar dengan alokasi surrogate key baru.
- [x] Existing attribute changes mengikuti strategi SCD Type 1 in-place update tanpa penghapusan record parent.
- [x] Foreign key constraints tetap aktif 100% dan terbukti nol orphan foreign keys.
- [x] Aggregate reconciliation 100% presisi terhadap tabel fakta.
- [x] Seluruh regression tests (62/62 unit/integration pytest tests dan 57/57 dbt schema tests) lulus 100%.
- [x] Nol operasi destruktif pada warehouse aktif.

---

> **STOP CONDITION COMPLIANCE**:
> Task 2.5.2 telah selesai secara menyeluruh. Tidak ada perubahan dilakukan pada Task 2.6 atau global contracts. Sesuai instruksi, implementasi berhenti di sini untuk menunggu review dan persetujuan dari pengguna.
