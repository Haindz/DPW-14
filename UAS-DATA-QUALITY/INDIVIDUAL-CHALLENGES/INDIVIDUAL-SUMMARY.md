# INDIVIDUAL CHALLENGE SUMMARY — `332460013 (Randi Nandika Danendra)`

- **Group ID:** `GRP-03` | **Member Role:** `M2`
- **Tanggal Penyelesaian:** `2026-12-14 (C01–C04 selesai)`
- **Status Kesiapan Random Demonstration:** `SIAP — C01, C02, C03, C04 selesai dengan bukti`

---

## Ringkasan Pelaksanaan C01–C04 (Infrastruktur Lokal Sendiri)

| Challenge | Judul | Status Eksekusi | Path Bukti Utama | Temuan Kunci & Checksum / Angka Aktual |
| :---: | :--- | :---: | :--- | :--- |
| **C01** | Fault Diagnosis & Quarantine Attribution on CampusFlow Pipeline | `DONE` | `C01-FAULT-DIAGNOSIS/diagnosis_report.md` + `work/GRP-03/` | Sesuai `challenges/C01-FAULT-DIAGNOSIS.md`: E1 `recall 0,6267` (target ~0,55–0,68 → cocok), `quarantined 47/75`, `TP 47 / FN 28`; E3 `quarantine = 0`, `recall 0,0`, `FN 75` (persis target). Komponen bekerja: `BatchValidator` + quarantine writer. |
| **C02** | Controlled Pipeline Inspection, Failure Recovery & Resume Verification | `DONE` | `C02-PIPELINE-RECOVERY/recovery_log.md` + `work/GRP-03/` | Preflight `-CheckDocker` → `PASS`, `READY`, 13 container, Airflow `HEALTHY`, dbt `READY`. E0 5/5 `COMPLETED`; manifest `run_04` dihapus, `--resume` → 4 `SKIPPED_ALREADY_COMPLETED` + `run_04 COMPLETED`. `warehouse_db = 238` sebelum & sesudah, dataset hash tidak berubah. |
| **C03** | Threshold Gate & Detection Trade-Off Analysis | `DONE` | `C03-DATA-QUALITY-TRADEOFF/tradeoff_analysis.md` + `work/GRP-03/` | E2 5 run: `qrate` 8,60%–12,37% → 2 `INVALID_REJECT` (`run_01` 12,37%, `run_03` 10,71%) + 3 `VALID_PASS` (`run_02`/`run_04` 9,96%, `run_05` 8,60%); `completeness` 0,93–0,97. E4 5 run: `qrate 0%` semua, tetapi 75 SLA breach/run (26 future + 49 delayed), `recall 0,0`. Threshold `10.0` & `uas_locked_matrix.json` tidak berubah. |
| **C04** | Deterministic Dataset Generation & SHA-256 Reproducibility | `DONE` | `C04-REPRODUCIBILITY/reproducibility_report.md` + `run_seedA_1/`, `run_seedA_2/`, `run_seedB/` | Seed A `202601` dua run + Dataset B resmi semuanya `00ef1799…` (identik walau `generation_timestamp` beda 3 hari); seed B `202701` → `3759af04…` (beda total), 500 record, 0 error. `group_config.json` tetap `202601`; seed B hanya di `seedB_config.json`. |

---

## Refleksi Teknis Singkat per Challenge

1. **C01 (Fault Diagnosis):** Komponen yang bekerja: `BatchValidator` (kontrak Pydantic per baris) dan quarantine writer (tiap penolakan tercatat dengan `record`, `error_reasons`, `rejected_at`, `source_record` — jadi atribusi bisa ditelusuri). Seluruh fault struktural tertangkap (`E1_INVALID_ENUM` 17, `E1_ARITHMETIC_TOTAL_MISMATCH` 17, `E1_OUT_OF_RANGE_QTY` 13 = 47/47, precision 1,0), tetapi fault semantik lolos: 12 `E1_SEMANTIC_UNKNOWN_ITEM` (contoh `TXN-20261124-39XSM`, `item_name = "Menu Khusus Tidak Terdaftar"`) dan 16 `E1_SEMANTIC_PRICE_MISMATCH`. Pada E3 validator buta relasi antar baris: 75 fault (`DUPLICATE_CONFLICT` 21, `MENU_STALL_MISMATCH` 25, `STALL_NAME_MISMATCH` 18, `STUDENT_MAJOR_MISMATCH` 11) menghasilkan `quarantine = 0`, `recall = 0,0`, sehingga data ganda/konflik akan menggandakan KPI di hilir. Komponen yang hilang: pengecekan lintas-record (duplikasi/konflik) dan referensi katalog/menu untuk validasi makna.
2. **C02 (Pipeline Recovery):** `--resume` bekerja karena manifest per run dipakai sebagai penanda "selesai". Setelah `run_04/run_manifest.json` dihapus, hanya `run_04` yang terlihat belum selesai: runner melewati `run_01/02/03/05` (`SKIPPED_ALREADY_COMPLETED`) dan menjalankan tepat satu run. `-Force` justru salah karena menimpa semua run sah sehingga seed/timestamp bukti lama hilang. Uji berjalan di `mode validation` dengan `--output-root` terisolasi, `down -v` tidak dipakai, sehingga `warehouse_db` tetap `238` baris dan dataset `immutable = true`.
3. **C03 (Data Quality Trade-off):** Gerbang 10% mengukur `invalid/input`, bukan tingkat kerusakan dataset. Karena fault E2 memuat *record omission*, baris yang dibuang ikut membawa fault-nya: `invalid = 75 − omitted`, `input = 500 − omitted`. Omitted 15–35 menyebar rasio ke 8,60% (lolos) sampai 12,37% (ditolak) padahal profil fault sama 15% — jadi batch paling bolong (`completeness 0,93`) justru paling mudah lolos. E4 menunjukkan sisi lain: 0% karantina tetapi 75 SLA breach (26 timestamp masa depan, 49 delay hingga 4 hari) tetap masuk Gold karena validator tidak memeriksa waktu. Kesimpulan: satu rasio tidak cukup; perlu gate tambahan berbasis completeness minimum dan SLA breach maksimum.
4. **C04 (Reproducibility):** Generator ter-seed penuh: `202601` menghasilkan `00ef1799…` di `run_seedA_1`, `run_seedA_2`, **dan** manifest Dataset B resmi yang dibuat 3 hari sebelumnya — `generation_timestamp` berbeda, isi identik. Seed `202701` mengubah seluruh deret PRNG → `3759af04…` (canonical) dan `9dd66e7b…` (raw), tetap 500 record 0 error. `generation_seed` mengunci isi dataset, `fault_injection_seed` mengatur variasi fault per run; keduanya dipisah supaya dataset stabil sementara 5 repetisi E0–E4 tetap bervariasi.

---

## Lampiran Bukti C01 (angka aktual, bukan estimasi)

Identitas run:

| Item | Nilai |
|---|---|
| Dataset | `DS-GRP-03`, 500 record, `generation_seed 202601` |
| `canonical_records_sha256` | `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64` |
| `dataset_immutability_verified` | `true` (hash sebelum = sesudah) |
| Mode | `validation`, 2 run, 0 gagal, `overall_status COMPLETED` |
| Python | 3.14.4 (spec C01 menyebut 3.12; `uas-preflight.ps1` melaporkan `[PASS]`, dependency pydantic 2.13.3) |

Metrik (`experiment_result.json` → `ground_truth_comparison.record_level_evaluation.metrics`):

| Metrik | E1 (`SCN-E1-ACC`) | E3 (`SCN-E3-CONS`) |
|---|---|---|
| precision | 1,0 | null (tidak ada yang ditolak) |
| recall / detection_rate | 0,6267 | 0,0 |
| f1_score | 0,7705 | null |
| accuracy | 0,944 | 0,85 |
| specificity_tnr | 1,0 | 1,0 |
| false_positive_rate | 0,0 | 0,0 |
| quarantine_rate_percent | 9,4 | 0,0 |
| record lolos (`valid_output.json`) | 453 | 500 |
| record ditolak (`quarantine_output.json`) | 47 | 0 |
| ground truth invalid | 75 | 75 |
| **false negative** | **28** | **75** |

Confusion matrix (dihitung dari 75 invalid + 425 valid per run):

| Komponen | E1 | E3 |
|---|---:|---:|
| TP (invalid ditolak) | 47 | 0 |
| FN (invalid lolos) | 28 | 75 |
| FP (valid ditolak) | 0 | 0 |
| TN (valid lolos) | 425 | 425 |

Cocok dengan `Expected Result` pada `challenges/C01-FAULT-DIAGNOSIS.md`:

| Butir yang diminta | Target spec | Aktual |
|---|---|---|
| E1 mengkarantina sebagian fault sintaks/aritmetika | `recall` ~0,55–0,68 | `0,6267` ✔ |
| E1 meloloskan fault semantik katalog/nama | ada record lolos | 12 `UNKNOWN_ITEM` + 16 `PRICE_MISMATCH` lolos ✔ |
| E3 `quarantine = 0`, `recall = 0,0`, `FN = 75` | persis | `0 / 0,0 / 75` ✔ |
| Sebab E3: validator baris-tunggal | duplikasi/konflik tak dicek | 21 `DUPLICATE_CONFLICT` + 54 mismatch relasional lolos ✔ |

Rincian fault E1 (75) dan hasil validator:

| Fault type | Jumlah | Tertangkap |
|---|---:|---:|
| `E1_INVALID_ENUM` | 17 | 17 |
| `E1_ARITHMETIC_TOTAL_MISMATCH` | 17 | 17 |
| `E1_OUT_OF_RANGE_QTY` | 13 | 13 |
| `E1_SEMANTIC_PRICE_MISMATCH` | 16 | **0 (FN)** |
| `E1_SEMANTIC_UNKNOWN_ITEM` | 12 | **0 (FN)** |

Rincian fault E3 (75, semua lolos):

| Fault type | Jumlah | Tertangkap |
|---|---:|---:|
| `E3_MENU_STALL_MISMATCH` | 25 | 0 |
| `E3_DUPLICATE_CONFLICT` | 21 | 0 |
| `E3_STALL_NAME_MISMATCH` | 18 | 0 |
| `E3_STUDENT_MAJOR_MISMATCH` | 11 | 0 |

Contoh record yang **benar ditolak** (`quarantine_output.json`):

```json
{"record": {"transaction_id": "TXN-20261124-NW2IX", "quantity": 999, "item_name": "Tempe Mendoan",
            "payment_status": "FAILED"},
 "error_reasons": [{"field": "quantity", "message": "Input should be less than or equal to 50",
                    "type": "less_than_equal"}],
 "source_record": 28}
```

Contoh **false negative** (`valid_output.json`, seharusnya ditolak):

```json
{"transaction_id": "TXN-20261124-39XSM", "item_name": "Menu Khusus Tidak Terdaftar",
 "quantity": 2, "unit_price": 10000.0, "total_amount": 20000.0, "payment_status": "SUCCESS"}
```

File bukti di `C01-FAULT-DIAGNOSIS/`:

| File | Isi |
|---|---|
| `work/GRP-03/SCN-E1-ACC/run_01/experiment_result.json` | metrik + confusion matrix E1 |
| `work/GRP-03/SCN-E1-ACC/run_01/quarantine_output.json` | 47 record ditolak + `error_reasons` |
| `work/GRP-03/SCN-E1-ACC/run_01/valid_output.json` | 453 record lolos (termasuk 28 FN) |
| `work/GRP-03/SCN-E1-ACC/run_01/ground_truth_manifest.json` | label asli 500 record |
| `work/GRP-03/SCN-E3-CONS/run_01/` | struktur sama; `quarantine_output.json` = `[]` |
| `work/GRP-03/group_execution_summary.json` | status run + verifikasi dataset tidak berubah |
| `INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/evidence/1. Metrik E1 vs E3.png` (+ `.txt`) | tabel metrik E1 vs E3 dan kesimpulan |
| `INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/evidence/2. Quarantine E1 record ditolak.png` (+ `.txt`) | 47 record ditolak, sebaran field, contoh + `error_reasons` |
| `INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/evidence/3. False negative E1.png` (+ `.txt`) | 28 record lolos, rincian tipe fault, 2 contoh record |

Cek `Evidence Checklist` spec C01:

| Item wajib (spec C01 butir 8) | Status | Path |
|---|---|---|
| `SCN-E1-ACC/run_01/execution_log.txt` | ADA | `C01-FAULT-DIAGNOSIS/work/GRP-03/SCN-E1-ACC/run_01/execution_log.txt` |
| `SCN-E1-ACC/run_01/quarantine_output.json` | ADA | `.../SCN-E1-ACC/run_01/quarantine_output.json` (47 record) |
| `SCN-E3-CONS/run_01/experiment_result.json` | ADA | `.../SCN-E3-CONS/run_01/experiment_result.json` |
| `C01-FAULT-DIAGNOSIS/diagnosis_report.md` | **ADA** | tabel Expected vs Actual, komponen terdampak, 2 contoh payload |

Jawaban singkat `Demonstration Questions` (spec C01 butir 11):

1. **Membedakan fault tertangkap vs lolos:** cocokkan `ground_truth_manifest.json` (`expected_valid=false`, 75 record) dengan isi `quarantine_output.json` (47) dan `valid_output.json` (453). Yang ada di ground truth tapi ada di `valid_output` = FN (28).
2. **Kenapa aritmetika tertangkap tapi E3 `FN = 75`:** `E1_ARITHMETIC_TOTAL_MISMATCH` melanggar kontrak numerik per record (`total_amount ≠ quantity × unit_price`), sementara fault E3 baru terlihat saat dua record dibandingkan (duplikasi/konflik), dan `BatchValidator` tidak menyimpan state antar baris.
3. **Cara membuktikan TP, FN, dan isi quarantine:** `TP = 47` (record invalid yang muncul di `quarantine_output.json`), `FN = 75 − 47 = 28`, `FP = 0` (semua isi quarantine ada di ground truth), `TN = 425`. Isi quarantine diverifikasi dengan `len(q) = 47` dan tiap entri punya `error_reasons`.
4. **Konsekuensi E3 tak terdeteksi:** 21 `DUPLICATE_CONFLICT` masuk Bronze/Silver/Gold, `gold.fct_canteen_transactions` menghitung transaksi ganda → revenue/porsi harian membengkak, laporan SLA dan keputusan restock salah, tanpa ada alert karena pipeline dianggap sukses.

Cara mereproduksi angka:

```powershell
cd "C:\Users\Lenovo\OneDrive - Politeknik Elektronika Negeri Surabaya\PENS ANJAY\SEMESTER 5\DATA PROCESSING WORKFLOW\DPW-14"
python -m experiments.run_experiment --group-id GRP-03 `
  --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_DS-GRP-03.csv" `
  --scenario E1 --repetitions 1 --mode validation `
  --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C01-FAULT-DIAGNOSIS\work" --member-id M2
python -m experiments.run_experiment --group-id GRP-03 `
  --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_DS-GRP-03.csv" `
  --scenario E3 --repetitions 1 --mode validation `
  --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C01-FAULT-DIAGNOSIS\work" --member-id M2 --resume
```

---

## Lampiran Bukti C02 (angka aktual)

Preflight `-CheckDocker` (`preflight_before/01-ENVIRONMENT/preflight_GRP-03.json`, `2026-12-14T11:21:07Z`):

| Field | Nilai |
|---|---|
| `status` | `PASS` |
| `onboarding_classification` | `READY` |
| `docker_status` | `ACTIVE_CONTAINERS=13` |
| `airflow_api_status` | `HEALTHY` |
| `dbt_runtime_status` | `READY` |
| `experiment_db_status` | `READY (warehouse_exp_db)` |
| `disk_free_gb` | `277.93` |

Eksekusi E0 + recovery (`work/GRP-03/group_execution_summary.json`):

| Item | Nilai |
|---|---|
| `planned_runs` / `completed_runs` | `5` / `5` |
| `failed_runs_count` | `0` |
| `overall_status` | `COMPLETED` |
| `execution_mode` | `validation` |
| `dataset_immutability_verified` | `true` |
| `dataset_raw_sha256` sebelum = sesudah | `1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889` |
| `dataset_canonical_sha256` | `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64` |
| `gold.fct_canteen_transactions` | `238` baris (sebelum & sesudah) |

Status per run setelah `--resume`:

| Run | Status | Start (UTC) |
|---|---|---|
| `run_01` | `SKIPPED_ALREADY_COMPLETED` | `2026-12-14T11:21:19Z` |
| `run_02` | `SKIPPED_ALREADY_COMPLETED` | `2026-12-14T11:21:19Z` |
| `run_03` | `SKIPPED_ALREADY_COMPLETED` | `2026-12-14T11:21:19Z` |
| `run_04` | `COMPLETED` (dipulihkan) | `2026-12-14T11:21:41Z` |
| `run_05` | `SKIPPED_ALREADY_COMPLETED` | `2026-12-14T11:21:19Z` |

Cek `Evidence Checklist` spec C02:

| Item wajib (spec C02 butir 8) | Status | Path |
|---|---|---|
| `preflight_GRP-03.json` | ADA | `C02-PIPELINE-RECOVERY/preflight_before/01-ENVIRONMENT/preflight_GRP-03.json` |
| `group_execution_summary.json` pasca `--resume` | ADA | `.../work/GRP-03/group_execution_summary.json` |
| Log `warehouse_db = 238` | ADA | `INDIVIDUAL-CHALLENGES/C02-PIPELINE-RECOVERY/evidence/4. Warehouse 238 baris.png` + `.txt` |
| `recovery_log.md` | ADA | `C02-PIPELINE-RECOVERY/recovery_log.md` |

File bukti visual di `INDIVIDUAL-CHALLENGES/C02-PIPELINE-RECOVERY/evidence/`:

| File | Isi |
|---|---|
| `1. Docker 13 container healthy.png` (+ `.txt`) | `docker ps` 13 container stack `dpw-p14-campusflow` |
| `2. Preflight READY.png` (+ `.txt`) | ringkasan `preflight_GRP-03.json`: `PASS`/`READY`, 13 container, Airflow `HEALTHY`, dbt `READY`, `warehouse_exp_db` siap |
| `3. Resume summary.png` (+ `.txt`) | `overall COMPLETED`, `5/5`, `failed 0`, status 5 run |
| `4. Warehouse 238 baris.png` (+ `.txt`) | `SELECT COUNT(*) FROM gold.fct_canteen_transactions` → `238` |

Cara mereproduksi:

```powershell
cd "C:\Users\Lenovo\OneDrive - Politeknik Elektronika Negeri Surabaya\PENS ANJAY\SEMESTER 5\DATA PROCESSING WORKFLOW\DPW-14"
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-preflight.ps1" -CheckDocker `
  -StudentUasRoot "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\preflight_before"
python -m experiments.run_experiment --group-id GRP-03 `
  --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_DS-GRP-03.csv" `
  --scenario E0 --repetitions 5 --mode validation `
  --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\work" --member-id M2
Remove-Item "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\work\GRP-03\SCN-E0-BASE\run_04\run_manifest.json" -Force
python -m experiments.run_experiment --group-id GRP-03 `
  --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_DS-GRP-03.csv" `
  --scenario E0 --repetitions 5 --mode validation `
  --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\work" --member-id M2 --resume
docker compose exec -T postgres psql -U postgres -d warehouse_db -t -A -c "SELECT COUNT(*) FROM gold.fct_canteen_transactions;"
```

---

## Lampiran Bukti C03 (angka aktual)

Perbandingan 10 run, dibaca dari `SCN-*/run_*/experiment_result.json`:

| Skenario | Run | input | valid | invalid | `quarantine_rate` | gate 10% | `completeness` | SLA breach |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| `SCN-E2-COMP` | 1 | 485 | 425 | 60 | 12,3711% | `INVALID_REJECT` | 0,97 | 0 |
| `SCN-E2-COMP` | 2 | 472 | 425 | 47 | 9,9576% | `VALID_PASS` | 0,944 | 0 |
| `SCN-E2-COMP` | 3 | 476 | 425 | 51 | 10,7143% | `INVALID_REJECT` | 0,952 | 0 |
| `SCN-E2-COMP` | 4 | 472 | 425 | 47 | 9,9576% | `VALID_PASS` | 0,944 | 0 |
| `SCN-E2-COMP` | 5 | 465 | 425 | 40 | 8,6022% | `VALID_PASS` | 0,93 | 0 |
| `SCN-E4-TIME` | 1–5 | 500 | 500 | 0 | 0,0% | `VALID_PASS` | 1,0 | 75 |

Mekanisme gate E2 (`invalid = 75 − omitted`, `input = 500 − omitted`):

| Run | omitted | invalid | input | `invalid/input` | keputusan |
|---|---:|---:|---:|---:|---|
| 1 | 15 | 60 | 485 | 12,37% | `INVALID_REJECT` |
| 2 | 28 | 47 | 472 | 9,96% | `VALID_PASS` |
| 3 | 24 | 51 | 476 | 10,71% | `INVALID_REJECT` |
| 4 | 28 | 47 | 472 | 9,96% | `VALID_PASS` |
| 5 | 35 | 40 | 465 | 8,60% | `VALID_PASS` |

Rincian fault E4 (per run, identik di 5 run):

| Klasifikasi | Jumlah |
|---|---:|
| `on_time` | 425 |
| `simulated_delayed_arrival_violation` | 49 |
| `future_event_violation` | 26 |
| **SLA breach** | **75** |
| `max_staleness_seconds` | 86400 (24 jam) |
| delay maksimum | 345.600 detik (4 hari) |
| `recall` / `accuracy` | 0,0 / 0,85 |

Cek `Evidence Checklist` spec C03:

| Item wajib (spec C03 butir 8) | Status | Path |
|---|---|---|
| `work/GRP-03/experiment_summary.csv` | ADA (5 run E4; lihat catatan) | `.../work/GRP-03/experiment_summary.csv` |
| Potongan `valid_output.json` & `quarantine_output.json` satu run E2 | ADA | `.../SCN-E2-COMP/run_01/quarantine_output.json`, `.../run_05/valid_output.json` |
| `tradeoff_analysis.md` | ADA | `C03-DATA-QUALITY-TRADEOFF/tradeoff_analysis.md` |

> **Catatan CSV:** `experiment_summary.csv` ditulis ulang tiap invokasi eksperimen dan hanya
> memuat run invokasi tersebut. Karena E4 dijalankan sebagai invokasi kedua (`--resume`),
> CSV hanya berisi 5 run E4; run E2 tetap lengkap di `SCN-E2-COMP/run_01..run_05/`.
> Tabel 10 run pada bukti dibaca langsung dari `experiment_result.json` per run.

File bukti visual di `INDIVIDUAL-CHALLENGES/C03-DATA-QUALITY-TRADEOFF/evidence/`:

| File | Isi |
|---|---|
| `1. Tabel gate 10 persen.png` (+ `.txt`) | 10 run: `qrate`, `gate_10_percent`, `completeness`, `sla_breach` |
| `2. E2 ditolak vs lolos.png` (+ `.txt`) | `run_01` 12,37% reject vs `run_05` 8,60% pass + sebaran tipe error |
| `3. E4 SLA breach tanpa karantina.png` (+ `.txt`) | `measured 500`, `sla_breach 75`, klasifikasi 425/49/26, `recall 0,0` |
| `4. Threshold 10 persen tidak diubah.png` (+ `.txt`) | `max_error_rate_percent: 10.0` + hash `uas_locked_matrix.json` `264449bb…` |

Cara mereproduksi:

```powershell
cd "C:\Users\Lenovo\OneDrive - Politeknik Elektronika Negeri Surabaya\PENS ANJAY\SEMESTER 5\DATA PROCESSING WORKFLOW\DPW-14"
& {
  $root = "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C03-DATA-QUALITY-TRADEOFF\work\GRP-03"
  Get-ChildItem "$root\SCN-*\run_*\experiment_result.json" | ForEach-Object {
    $r = Get-Content $_.FullName -Raw | ConvertFrom-Json
    [pscustomobject]@{
      scenario        = $r.scenario_id
      run             = $r.run_number
      input           = $r.input_records
      valid           = $r.valid_records
      invalid         = $r.invalid_records
      qrate_percent   = $r.quarantine_rate_percent
      gate_10_percent = if ($r.quarantine_rate_percent -gt 10.0) { "INVALID_REJECT" } else { "VALID_PASS" }
      completeness    = $r.dataset_level_reconciliation.completeness_rate
      sla_breach      = $r.timeliness_summary.sla_breach_count
    }
  } | Sort-Object scenario, run | Format-Table -AutoSize
}
```

---

## Lampiran Bukti C04 (angka aktual)

Perbandingan manifest (semua 500 record, `reproducibility_status = DETERMINISTIC_SEEDED`):

| Folder | `generation_seed` | `canonical_records_sha256` | `raw_file_sha256` | `generation_timestamp` |
|---|---:|---|---|---|
| `run_seedA_1` | 202601 | `00ef1799…33e64` | `1e06a836…c0d889` | `2026-12-14T14:34:47Z` |
| `run_seedA_2` | 202601 | `00ef1799…33e64` | `1e06a836…c0d889` | `2026-12-14T14:34:51Z` |
| Dataset B resmi | 202601 | `00ef1799…33e64` | `1e06a836…c0d889` | `2026-12-11T14:54:54Z` |
| `run_seedB` | **202701** | **`3759af04a867f0f2cd520227e455d287eee7cfbff833e0519d9f2df229b0b205`** | `9dd66e7b4199d754f2f2d80e710ce4dba079de654a71889bd5fe8db1050a38a4` | `2026-12-14T14:34:55Z` |

Hash penuh seed A: `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64`
(`raw`: `1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889`).

| Butir | Expected | Actual |
|---|---|---|
| seed A run 1 vs run 2 | identik | identik |
| seed A vs Dataset B resmi | identik | identik (beda timestamp 3 hari) |
| seed B | beda | `3759af04…` |
| record seed B | 500, 0 error | 500, `[PASS] Verified 500 records (0 errors)` |
| `group_config.json` utama | tetap 202601 | tetap 202601 (`LastWriteTime 2026-12-11`) |
| Salinan config uji | ada | `seedB_config.json` (`generation_seed 202701`) |

Cek `Evidence Checklist` spec C04:

| Item wajib (spec C04 butir 8) | Status | Path |
|---|---|---|
| Manifest & CSV `run_seedA_1/` | ADA | `C04-REPRODUCIBILITY/run_seedA_1/` |
| Manifest & CSV `run_seedA_2/` | ADA | `C04-REPRODUCIBILITY/run_seedA_2/` |
| Manifest & CSV `run_seedB/` | ADA | `C04-REPRODUCIBILITY/run_seedB/` |
| `seedB_config.json` | ADA | `C04-REPRODUCIBILITY/seedB_config.json` |
| `reproducibility_report.md` | ADA | tabel 3 hash + `generation_seed` vs `fault_injection_seed` |

File bukti visual di `INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/evidence/`:

| File | Isi |
|---|---|
| `1. Seed A dua kali identik.png` (+ `.txt`) | generate 2× seed 202601, keduanya `[PASS] Canonical SHA-256: 00ef1799…` |
| `2. Seed B beda hash.png` (+ `.txt`) | config seed `202701`, hasil `[PASS] ... 3759af04…` |
| `3. Bandingkan hash dengan Dataset B.png` (+ `.txt`) | 4 manifest: 3× `00ef1799…` + seed B `3759af04…` beserta `raw_file_sha256` |
| `4. Config utama tidak berubah.png` (+ `.txt`) | `group_config.json` seed `202601` vs `seedB_config.json` seed `202701` |

Cara mereproduksi:

```powershell
cd "C:\Users\Lenovo\OneDrive - Politeknik Elektronika Negeri Surabaya\PENS ANJAY\SEMESTER 5\DATA PROCESSING WORKFLOW\DPW-14"
& {
  $d = "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C04-REPRODUCIBILITY"
  foreach ($m in @(
      "$d\run_seedA_1\GRP-03_dataset_manifest.json",
      "$d\run_seedA_2\GRP-03_dataset_manifest.json",
      "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_dataset_manifest.json",
      "$d\run_seedB\GRP-03_dataset_manifest.json")) {
    $j = Get-Content $m -Raw | ConvertFrom-Json
    "{0,-8} {1,-14} {2}  records={3}" -f $j.generation_seed, (Split-Path (Split-Path $m -Parent) -Leaf), $j.canonical_records_sha256, $j.record_count
  }
}
```
