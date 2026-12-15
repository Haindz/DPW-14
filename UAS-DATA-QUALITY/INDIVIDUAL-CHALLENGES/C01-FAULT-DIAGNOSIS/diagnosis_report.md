# CHALLENGE OBSERVATION & EXECUTION LOG (INDIVIDUAL)

- **Student ID (NIM):** `332460013`
- **Group ID:** `GRP-03` | **Member Slot:** `M2`
- **Challenge ID:** `C01`
- **Tanggal & Waktu Eksekusi (UTC):** `E1 2026-12-14T05:42:01Z`, `E3 2026-12-14T05:47:51Z`
- **Infrastruktur Lokal:** `CampusFlow local copy (Python 3.14.4 + pydantic 2.13.3, mode validation, tanpa Docker)`

---

## 1. Kondisi Awal & Perintah yang Dijalankan

Kondisi awal: Dataset B `GRP-03_DS-GRP-03.csv` (500 record, `generation_seed 202601`,
`canonical_records_sha256 00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64`)
tersedia; folder `work/` C01 masih kosong; `BatchValidator` tidak diubah.

```powershell
cd "C:\Users\Lenovo\OneDrive - Politeknik Elektronika Negeri Surabaya\PENS ANJAY\SEMESTER 5\DATA PROCESSING WORKFLOW\DPW-14"

# E1 (Accuracy), 1 repetisi, folder terisolasi C01
python -m experiments.run_experiment --group-id GRP-03 `
  --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_DS-GRP-03.csv" `
  --scenario E1 --repetitions 1 --mode validation `
  --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C01-FAULT-DIAGNOSIS\work" `
  --member-id M2

# E3 (Consistency), folder yang sama, dilanjutkan
python -m experiments.run_experiment --group-id GRP-03 `
  --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_DS-GRP-03.csv" `
  --scenario E3 --repetitions 1 --mode validation `
  --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C01-FAULT-DIAGNOSIS\work" `
  --member-id M2 --resume

# inspeksi metrik kedua run
python -c "import json; from pathlib import Path; [print(s, json.loads(Path(f'UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/work/GRP-03/{s}/run_01/experiment_result.json').read_text())['ground_truth_comparison']['record_level_evaluation']['metrics']) for s in ('SCN-E1-ACC','SCN-E3-CONS')]"
```

Kedua run `COMPLETED` (1/1, `Failed=0`), `dataset_immutability_verified = true`.
`fault_injection_seed`: E1 `854364876`, E3 `1035920641`.

---

## 2. Expected vs Actual Result

- **Expected (spec C01):** `SCN-E1-ACC` mengarantina sebagian fault sintaks/aritmetika
  (`recall` ~0,55–0,68) tetapi meloloskan fault semantik katalog/nama; `SCN-E3-CONS`
  menghasilkan `quarantine = 0`, `recall = 0,0`, `FN = 75`.
- **Actual:** sama dengan expected, tanpa penyimpangan.

| Butir | Expected | Actual | Verdict |
|---|---|---|---|
| E1 recall | ~0,55–0,68 | `0,6267` | sesuai |
| E1 quarantined | sebagian | `47` dari `75` invalid | sesuai |
| E1 fault semantik lolos | ada | 12 `UNKNOWN_ITEM` + 16 `PRICE_MISMATCH` | sesuai |
| E1 precision | tidak salah tolak | `1,0`, `FP 0` | sesuai |
| E3 `quarantine` | `0` | `0` | sesuai |
| E3 `recall` | `0,0` | `0,0` | sesuai |
| E3 `FN` | `75` | `75` | sesuai |

Metrik aktual:

| Metrik | E1 (`SCN-E1-ACC`) | E3 (`SCN-E3-CONS`) |
|---|---:|---:|
| precision | 1,0 | n/a |
| recall / detection_rate | 0,6267 | 0,0 |
| f1_score | 0,7705 | n/a |
| accuracy | 0,944 | 0,85 |
| specificity_tnr | 1,0 | 1,0 |
| false_positive_rate | 0,0 | 0,0 |
| quarantine_rate_percent | 9,4 | 0,0 |

Confusion matrix (basis 75 invalid + 425 valid per run):

| Komponen | E1 | E3 |
|---|---:|---:|
| TP — invalid ditolak | 47 | 0 |
| FN — invalid lolos | 28 | 75 |
| FP — valid ditolak | 0 | 0 |
| TN — valid lolos | 425 | 425 |

Rincian fault per tipe:

| Fault type | Jumlah | Tertangkap | Skenario |
|---|---:|---:|---|
| `E1_INVALID_ENUM` | 17 | 17 | E1 |
| `E1_ARITHMETIC_TOTAL_MISMATCH` | 17 | 17 | E1 |
| `E1_OUT_OF_RANGE_QTY` | 13 | 13 | E1 |
| `E1_SEMANTIC_PRICE_MISMATCH` | 16 | **0 (FN)** | E1 |
| `E1_SEMANTIC_UNKNOWN_ITEM` | 12 | **0 (FN)** | E1 |
| `E3_MENU_STALL_MISMATCH` | 25 | 0 | E3 |
| `E3_DUPLICATE_CONFLICT` | 21 | 0 | E3 |
| `E3_STALL_NAME_MISMATCH` | 18 | 0 | E3 |
| `E3_STUDENT_MAJOR_MISMATCH` | 11 | 0 | E3 |

---

## 3. Penjelasan Singkat & Diagnosis / Trade-off

**Komponen yang bekerja.** `BatchValidator` memeriksa satu record terhadap kontrak Pydantic:
tipe field, rentang nilai, himpunan enum, dan kesetaraan aritmetika dasar. Seluruh fault
struktural E1 (17 enum + 17 aritmetika + 13 rentang = 47) tertangkap, dengan `precision 1,0`
dan `FP 0` — tidak ada record sah yang ikut ditolak. Quarantine writer juga bekerja penuh:
tiap penolakan mencatat `record`, `error_reasons` (field, message, type), `rejected_at`, dan
`source_record`, sehingga atribusi bisa ditelusuri sampai nomor baris sumber
(contoh: `source_record 28`, `field quantity`, `less_than_equal`).

**Mengapa separuh E1 lolos.** Dua kelompok fault E1 bersifat semantik, bukan struktural:
`E1_SEMANTIC_UNKNOWN_ITEM` (12) dan `E1_SEMANTIC_PRICE_MISMATCH` (16). Nilainya tetap sah
menurut tipe dan rentang; kesalahannya hanya terlihat jika dibandingkan dengan katalog menu
dan harga acuan, yang tidak dimiliki layer validasi. Jadi 28 record masuk `valid_output.json`.

**Mengapa seluruh E3 lolos.** Keempat fault E3 (`DUPLICATE_CONFLICT` 21, `MENU_STALL_MISMATCH`
25, `STALL_NAME_MISMATCH` 18, `STUDENT_MAJOR_MISMATCH` 11 = 75) tidak merusak keabsahan satu
record; yang salah adalah relasi antar record atau relasi ke tabel dimensi. `BatchValidator`
bersifat stateless per baris, tidak menyimpan state untuk mendeteksi duplikasi/konflik, dan
tidak melakukan join ke dimensi. Karena itu `quarantine = 0` dan `FN = 75`. Ini batas desain
validator, bukan bug input.

**Konsekuensi hilir.** Ke-103 record rusak (28 E1 + 75 E3) lolos ke Bronze apa adanya.
Di Silver, 21 `DUPLICATE_CONFLICT` berpotensi tetap ganda dan 16 harga salah ikut
dinormalisasi. Di Gold, `gold.fct_canteen_transactions` menghitung transaksi ganda sehingga
revenue, jumlah porsi, dan rata-rata transaksi membengkak, sedangkan dashboard dan keputusan
restock memakai angka tersebut. Pipeline tetap melaporkan `SUCCESS`, jadi kerusakannya
senyap: tidak ada alert yang memicu investigasi.

**Trade-off.** Menaikkan cakupan tanpa mengubah validator hanya bisa lewat pemeriksaan
lintas-record (duplikasi/konflik) dan validasi referensial (katalog menu/harga). Konsekuensinya
biaya komputasi dan dependensi data bertambah; C03 akan mengukur sisi trade-off threshold
karantina.

---

## 4. Referensi Bukti & Checksum (jika relevan)

- **Log / Artifact Path:**
  - `C01-FAULT-DIAGNOSIS/work/GRP-03/SCN-E1-ACC/run_01/execution_log.txt`
  - `C01-FAULT-DIAGNOSIS/work/GRP-03/SCN-E1-ACC/run_01/quarantine_output.json` (47 entri)
  - `C01-FAULT-DIAGNOSIS/work/GRP-03/SCN-E1-ACC/run_01/valid_output.json` (453 entri)
  - `C01-FAULT-DIAGNOSIS/work/GRP-03/SCN-E1-ACC/run_01/ground_truth_manifest.json` (label 500 record)
  - `C01-FAULT-DIAGNOSIS/work/GRP-03/SCN-E3-CONS/run_01/experiment_result.json`
  - `C01-FAULT-DIAGNOSIS/work/GRP-03/group_execution_summary.json`
  - `INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/evidence/1..3` (PNG + TXT bukti tampilan)
- **Checksum / Hash:**
  - Dataset B `canonical_records_sha256`: `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64`
  - Dataset B `raw_file_sha256`: `1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889`
  - Hash sebelum = sesudah eksekusi (`dataset_immutability_verified = true`)

### Lampiran A — payload yang benar ditolak (`quarantine_output.json` entri pertama)

```json
{
  "record": {
    "transaction_id": "TXN-20261124-NW2IX",
    "timestamp": "2026-11-24T08:17:31Z",
    "student_id": "STD-2024-009",
    "student_name": "Aditya Wijaya",
    "campus_major": "Sains Data Terapan",
    "canteen_stall_id": "STALL-01",
    "canteen_stall_name": "Kantin Barokah",
    "item_name": "Tempe Mendoan",
    "item_category": "SNACK",
    "quantity": 999,
    "unit_price": 5000.0,
    "total_amount": 15000.0,
    "payment_method": "QRIS",
    "payment_status": "FAILED",
    "source_channel": "CSV_BATCH"
  },
  "error_reasons": [
    { "field": "quantity", "message": "Input should be less than or equal to 50", "type": "less_than_equal" }
  ],
  "rejected_at": "2026-12-14T05:42:01Z",
  "source_record": 28
}
```

### Lampiran B — payload false negative (`valid_output.json`, ground truth `expected_valid=false`)

```json
{
  "transaction_id": "TXN-20261124-39XSM",
  "timestamp": "2026-11-24T11:09:29Z",
  "student_id": "STD-2024-001",
  "student_name": "Rizky Pratama",
  "campus_major": "Sains Data Terapan",
  "canteen_stall_id": "STALL-04",
  "canteen_stall_name": "Kedai Kopi Mahasiswa",
  "item_name": "Menu Khusus Tidak Terdaftar",
  "item_category": "BEVERAGE",
  "quantity": 2,
  "unit_price": 10000.0,
  "total_amount": 20000.0,
  "payment_method": "QRIS",
  "payment_status": "SUCCESS",
  "source_channel": "CSV_BATCH"
}
```

Ground truth: `fault_type E1_SEMANTIC_UNKNOWN_ITEM`, `expected_error_fields ["item_name"]`.
Record lolos karena `item_name` tetap string sah dan tidak ada katalog menu sebagai acuan.

### Lampiran C — keterbatasan

- `--repetitions 1`; variasi antar seed dibahas di C03, bukan di sini.
- `omitted = 0` pada kedua manifest, sehingga perilaku validator terhadap baris hilang
  tidak dapat disimpulkan dari C01.
- `BatchValidator` tidak diubah (aturan modul: baseline tidak boleh disentuh).
