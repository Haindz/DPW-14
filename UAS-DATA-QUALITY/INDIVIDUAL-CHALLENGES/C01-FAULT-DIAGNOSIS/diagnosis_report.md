# CHALLENGE OBSERVATION & EXECUTION LOG (INDIVIDUAL) — C01 Fault Diagnosis

- **Student ID (NIM):** `332600010`
- **Group ID:** `GRP-03` | **Member Slot:** `M1` (Faiz Raditya Hadi)
- **Challenge ID:** `C01`
- **Tanggal & Waktu Eksekusi (UTC):** `2026-12-13T13:24:50Z` (E1), `2026-12-13T13:25:04Z` (E3)
- **Infrastruktur Lokal:** `CampusFlow local copy (Docker / Python 3.12)` — mode `validation`, bukan full-stack
- **Branch:** `uas/faizrh-individual`

## 1. Kondisi Awal & Perintah yang Dijalankan

Kondisi awal: `group_config.json` valid (`GRP-03`, `DS-GRP-03`, `group_date 2026-11-24`, `generation_seed 202601`), Dataset B 500 record tersedia di `01-ENVIRONMENT/generated/GRP-03/GRP-03_DS-GRP-03.csv` dengan `canonical_sha256 00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64`.

```bash
python -m experiments.run_experiment --group-id GRP-03 --dataset-path "UAS-DATA-QUALITY/01-ENVIRONMENT/generated/GRP-03/GRP-03_DS-GRP-03.csv" --scenario E1 --repetitions 1 --mode validation --output-root "UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/work" --member-id M1
python -m experiments.run_experiment --group-id GRP-03 --dataset-path "UAS-DATA-QUALITY/01-ENVIRONMENT/generated/GRP-03/GRP-03_DS-GRP-03.csv" --scenario E3 --repetitions 1 --mode validation --output-root "UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/work" --member-id M1 --resume
python3 -c "import json; from pathlib import Path; [print(s, json.loads(Path(f'UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/work/GRP-03/{s}/run_01/experiment_result.json').read_text())['ground_truth_comparison']['record_level_evaluation']['metrics']) for s in ('SCN-E1-ACC','SCN-E3-CONS')]"
```

Catatan path: percobaan pertama memakai backslash gaya Windows di terminal Bash dan gagal dengan `Group dataset not found`; perintah di atas dengan slash `/` berjalan normal. `--resume` pada pemanggilan kedua wajib agar run E1 yang sudah `COMPLETED` tidak ditimpa.

## 2. Expected vs Actual Result

### E1 — SCN-E1-ACC run_01 (`BATCH-GRP-03-SCN-E1-ACC-R01`, seed `854364876`)

- **Expected:** mengkarantina sebagian fault sintaks/aritmetika (`recall` sekitar `0.55–0.68`) namun meloloskan fault semantik katalog/nama ke `valid_output.json`.
- **Actual:** `input 500, valid 453, quarantine 47, quarantine_rate 9.4%`, `pipeline_status SUCCESS`, `evaluation_valid true`, `conservation_valid true`. Confusion matrix: `TP 47, FP 0, TN 425, FN 28`. Metrik: `precision 1.0, recall 0.6267, f1 0.7705, accuracy 0.944, specificity_tnr 1.0, false_positive_rate 0.0`.
- **Disuntikkan:** `payload 75` — `E1_ARITHMETIC_TOTAL_MISMATCH 17`, `E1_INVALID_ENUM 17`, `E1_SEMANTIC_PRICE_MISMATCH 16`, `E1_OUT_OF_RANGE_QTY 13`, `E1_SEMANTIC_UNKNOWN_ITEM 12`.
- **Tertangkap 47:** seluruh aritmetika (17), enum (17), dan out-of-range qty (13). Rincian `error_reasons` di quarantine: `record/value_error 17`, `payment_method/enum 7`, `payment_status/enum 6`, `item_category/enum 4`, `quantity/less_than_equal 7`, `quantity/greater_than_equal 6`.
- **Lolos (FN) 28:** `E1_SEMANTIC_PRICE_MISMATCH 16` + `E1_SEMANTIC_UNKNOWN_ITEM 12`, semuanya beralasan `passed_existing_contract`. Karena quarantine rate `9.4% <= 10%`, branch tetap `VALID`, jadi FN tersebut ikut masuk ke valid output.

### E3 — SCN-E3-CONS run_01 (`BATCH-GRP-03-SCN-E3-CONS-R01`, seed `1035920641`)

- **Expected:** `quarantine = 0`, `recall = 0.0`, `FN = 75`, karena `BatchValidator` baris-tunggal tidak mengecek duplikasi atau konflik relasional lintas-record.
- **Actual:** `input 500, valid 500, quarantine 0, quarantine_rate 0.0%`, `pipeline_status SUCCESS`, `evaluation_valid true`, `conservation_valid true`. Confusion matrix: `TP 0, FP 0, TN 425, FN 75`. Metrik: `precision null, recall 0.0, f1 null, accuracy 0.85, specificity_tnr 1.0, false_positive_rate 0.0`.
- **Disuntikkan:** `payload 75` — `E3_MENU_STALL_MISMATCH 25`, `E3_DUPLICATE_CONFLICT 21`, `E3_STALL_NAME_MISMATCH 18`, `E3_STUDENT_MAJOR_MISMATCH 11`. Seluruhnya lolos; tidak ada satu pun yang masuk `quarantine_output.json` (file kosong).

## 3. Penjelasan Singkat & Diagnosis / Trade-off

### Cara membedakan fault tertangkap vs lolos

Bandingkan tiga artefak per run dengan ground truth yang tidak pernah dilihat validator:

1. `ground_truth_manifest.json` — daftar 75 record rusak hasil injeksi (`injection_id`, `fault_type`).
2. `quarantine_output.json` — record yang ditolak validator beserta `error_reasons` per field.
3. `experiment_result.json` → `ground_truth_comparison.record_level_evaluation` — confusion matrix, metrik, dan daftar `missed_faults` (FN) yang sudah difilter evaluator.

`TP` = irisan ground-truth rusak dengan quarantine; `FN` = ground-truth rusak yang tetap ada di `valid_output.json`. Pembuktian angka dilakukan dengan menghitung panjang ketiga file: E1 quarantine 47 baris dan valid 453 baris dari 500 input; E3 quarantine 0 baris dan valid 500 baris, padahal ground truth menyatakan 75 rusak. `evaluation_valid` dan `conservation_valid` dua-duanya `true` membuktikan evaluasi ini sah dan tidak ada record hilang.

### Mengapa E1 tertangkap sebagian, E3 seluruhnya lolos

Komponen yang bekerja adalah `BatchValidator` (kontrak Pydantic per-field) dan quarantine writer di `experiments/run_experiment`. Validator baris-tunggal bisa menangkap kesalahan yang terlihat dari satu record saja:

- aritmetika: `total_amount != quantity * unit_price` → `record/value_error`;
- enum: `payment_method`, `payment_status`, `item_category` di luar daftar sah;
- range: `quantity` di luar `1..50`.

Kontrak itu tidak berisi referensi katalog menu/harga, dan tidak memeriksa relasi antar-record. Akibatnya:

- `E1_SEMANTIC_PRICE_MISMATCH` dan `E1_SEMANTIC_UNKNOWN_ITEM` tetap lolos karena nilai per-field sah (quantity dan total konsisten secara internal), hanya tidak cocok dengan katalog. Inilah 28 FN di E1.
- Seluruh E3 lolos karena fault-nya lintas-record: nama stan/jurusan yang tidak cocok dengan `student_id`, menu yang bukan milik `canteen_stall_id`, dan `transaction_id` duplikat. Validator per-baris tidak punya state untuk memeriksa hal itu, jadi `FN = 75`, `recall = 0.0`, dan `precision`/`f1` menjadi `null` (tidak ada TP maupun FP untuk dibagi).

### Dampak hilir bila diteruskan ke Bronze/Silver/Gold

- **E1 FN semantik:** menu yang tidak terdaftar dan harga katalog yang salah tetap masuk Bronze/Silver. Harga dan item tetap terlihat masuk akal secara format, sehingga kesalahan harga menjadi pendapatan yang salah di `fct_canteen_transactions` dan `agg_daily_stall_revenue` tanpa peringatan.
- **E3 FN relasional:** row duplikat dengan `transaction_id` yang sama dan donor conflict lolos ke layer berikutnya. Di staging主键 `transaction_id` berisiko bentrok atau menimpa, dimensi `dim_canteen_stalls`/`dim_students` bisa berisi nama dan jurusan yang bertentangan, dan agregasi pendapatan menduplikasi transaksi. Inilah sebabnya kontrol konsistensi relasional harus ditambahkan di layer setelah validasi per-baris, bukan hanya memperketat Pydantic.

### Jawaban pertanyaan demonstrasi

- **Beda tertangkap vs lolos:** tertangkap ada di `quarantine_output.json` dengan `error_reasons`; lolos terdaftar di `missed_faults` dan tetap muncul di `valid_output.json`.
- **Mengapa aritmetika E1 tertangkap tetapi E3 menghasilkan FN 75:** lihat penjelasan komponen di atas.
- **Bukti jumlah:** `TP 47/FN 28` dari confusion matrix E1 cocok dengan `len(quarantine)=47`; E3 `TP 0/FN 75` cocok dengan quarantine kosong dan 21 `transaction_id` duplikat yang masih berada di valid output.
- **Konsekuensi duplicate conflict:** potensi bentrok primary key di staging, nilai dimensi yang tidak konsisten, dan pendapatan agregat yang terhitung ganda.

## 4. Referensi Bukti & Checksum (jika relevan)

- **Log / Artifact Path:**
  - `INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/work/GRP-03/SCN-E1-ACC/run_01/execution_log.txt`
  - `INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/work/GRP-03/SCN-E1-ACC/run_01/quarantine_output.json`
  - `INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/work/GRP-03/SCN-E1-ACC/run_01/experiment_result.json`
  - `INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/work/GRP-03/SCN-E3-CONS/run_01/experiment_result.json`
  - `INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/work/GRP-03/SCN-E3-CONS/run_01/valid_output.json`
  - `INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/work/GRP-03/group_execution_summary.json`
- **Contoh payload quarantine (tertangkap):** `TXN-20261124-NW2IX`, `quantity 999` → `less_than_equal`. `TXN-20261124-YODOY`, `total_amount 65000.0 != 5 * 12000.0 = 60000.0` → `record/value_error`.
- **Contoh payload FN (lolos):** `TXN-20261124-39XSM` (`Menu Khusus Tidak Terdaftar`, `E1_SEMANTIC_UNKNOWN_ITEM`) dan `TXN-20261124-DAA4O` (`unit_price 10500.0`, `E1_SEMANTIC_PRICE_MISMATCH`); keduanya ada di valid output E1. Di E3, `TXN-20261124-LJWN1` muncul dua kali dengan mahasiswa dan stan berbeda (`E3_DUPLICATE_CONFLICT`), keduanya lolos ke valid output.
- **Checksum:** input Dataset B `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64`; payload E1 `5dba989f3b1524733795ae67e19cef5a72c909767194e9c938828df11af3a7d1`; payload E3 `07ece7a6750353b2af8183b1bf00d6ba5cd4d1aa9479fc11a59fc8f7ebc1e420`; matrix `cf06ec774f41582a7cc9f186455bd1dd7b91741fc2bcf469f2a59f803a0f0f69`.
