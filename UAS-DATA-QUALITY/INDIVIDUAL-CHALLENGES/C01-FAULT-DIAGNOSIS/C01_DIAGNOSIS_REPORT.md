# C01 ? Fault Diagnosis Report (`GRP-03` / `M3`)

## 1. Tujuan & Skenario Uji
Mendiagnosis batas kemampuan (*validation boundary*) dari validator kontrak data terhadap dua dimensi kesalahan berbeda pada dataset `DS-GRP-03` (`500` records, `seed=202601`):
1. **Dimensi Akurasi (`SCN-E1-ACC`, `run_01`):** Injeksi `75` fault E1 (`fault_rate = 0.15`).
2. **Dimensi Konsistensi (`SCN-E3-CONS`, `run_01`):** Injeksi `75` fault E3 (`fault_rate = 0.15`).

## 2. Hasil Pengukuran Aktual
| Skenario | Run | Input | Valid | Quarantine | Q-Rate (%) | TP | FP | TN | FN | Precision | Recall | F1-Score | Durasi (s) | Status |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| SCN-E1-ACC | 01 | 500 | 453 | 47 | 9.4000 | 47 | 0 | 425 | 28 | 1.0000 | 0.6267 | 0.7705 | 0.099184 | VALID / SUCCESS |
| SCN-E3-CONS | 01 | 500 | 500 | 0 | 0.0000 | 0 | 0 | 425 | 75 | N/A | 0.0000 | N/A | 0.067080 | VALID / SUCCESS |

## 3. Analisis Akar Masalah (*Root Cause Analysis*)
1. **Partial Blind Spot pada `SCN-E1-ACC` (`47 TP`, `28 FN`, `Recall = 62.67%`):**
   - Seluruh anomali yang dikarantina (`47` record) merupakan **True Positive** (`Precision = 1.0000`, `False Positive Rate = 0.0%`). Validator berhasil menangkap pelanggaran berbasis aturan lokal pada satu baris, seperti `E1_OUT_OF_RANGE_QTY`, `E1_INVALID_ENUM`, dan `E1_ARITHMETIC_TOTAL_MISMATCH` (`quantity * unit_price != total_amount`).
   - Sebanyak `28` record lolos sebagai **False Negative** karena merupakan pelanggaran semantik berbasis katalog (`E1_SEMANTIC_PRICE_MISMATCH` dan `E1_SEMANTIC_UNKNOWN_ITEM`). Validator stateless tidak melakukan *lookup* ke tabel referensi harga/menu master sehingga harga yang secara aritmetika konsisten tetap dianggap valid.
2. **Total Blind Spot pada `SCN-E3-CONS` (`0 TP`, `75 FN`, `Recall = 0.0%`):**
   - Seluruh `75` fault konsistensi (`E3_STALL_NAME_MISMATCH`, `E3_STUDENT_MAJOR_MISMATCH`, `E3_MENU_STALL_MISMATCH`, dan `E3_DUPLICATE_CONFLICT`) lolos tanpa karantina (`quarantined_records = 0`).
   - Akar masalahnya adalah desain validator yang bersifat *single-row stateless*: validator tidak menyimpan indeks kunci transaksi untuk mendeteksi duplikasi (`E3_DUPLICATE_CONFLICT`) dan tidak melakukan *foreign-key / cross-attribute join* terhadap master data mahasiswa, tenant kantin, maupun relasi menu-tenant.

## 4. Rekomendasi Perbaikan Arsitektur
- Menambahkan **Reference Lookup Layer** (cache Redis/tabel dimensi di PostgreSQL) pada tahap validasi untuk memverifikasi kesesuaian `item_name -> unit_price`, `stall_id -> stall_name`, `menu_item -> stall_id`, dan `student_id -> major`.
- Menambahkan **Stateful Batch Deduplication** berbasis `transaction_id` sebelum data dipromosikan ke layer warehouse.
