# INDIVIDUAL CHALLENGE SUMMARY — `332600010 (Faiz Raditya Hadi)`

- **Group ID:** `GRP-03` | **Member Role:** `M1`
- **Tanggal Penyelesaian:** `2026-12-13`
- **Status Kesiapan Random Demonstration:** `SIAP UNTUK SEMUA C01–C04`

---

## Ringkasan Pelaksanaan C01–C04 (Infrastruktur Lokal Sendiri)

| Challenge | Judul | Status Eksekusi | Path Bukti Utama | Temuan Kunci & Checksum / Angka Aktual |
| :---: | :--- | :---: | :--- | :--- |
| **C01** | Fault Diagnosis | `DONE` | `C01-FAULT-DIAGNOSIS/diagnosis_report.md` | E1 `TP 47, FP 0, TN 425, FN 28`, `precision 1.0, recall 0.6267, f1 0.7705, accuracy 0.944`; E3 `TP 0, FN 75, recall 0.0, precision/f1 null`; validator per-baris (`BatchValidator`) |
| **C02** | Pipeline Recovery | `DONE` | `C02-PIPELINE-RECOVERY/recovery_log.md` | Preflight `PASS / READY`, `ACTIVE_CONTAINERS=13`, Airflow `HEALTHY`; `--resume` memulihkan tepat run_04 (`COMPLETED`), run_01/02/03/05 `SKIPPED_ALREADY_COMPLETED`; `warehouse_db = 238` |
| **C03** | Data Quality Trade-off | `DONE` | `C03-DATA-QUALITY-TRADEOFF/tradeoff_analysis.md` | E2: run_01 `12.3711%`, run_03 `10.7143%` ditolak; run_02/run_04 `9.9576%`, run_05 `8.6022%` lolos; E4 `0% / 500 valid` tetapi `SLA breach 75` |
| **C04** | Reproducibility | `DONE` | `C04-REPRODUCIBILITY/reproducibility_report.md` | Seed A (`202601`) `raw 1e06a836...`, `canonical 00ef1799...` identik dengan resmi; Seed B (`202701`) `raw 9dd66e7b...`, `canonical 3759af04...` berbeda |

---

## Refleksi Teknis Singkat per Challenge

1. **C01 (Fault Diagnosis):** Bukti dari `quarantine_output.json`, `experiment_result.json`, dan `valid_output.json` menunjukkan validator menangkap 47 dari 75 fault E1 (aritmetika 17, enum 17, out-of-range 13) dengan `error_reasons` per field, tetapi 28 fault semantik (price mismatch 16, unknown item 12) lolos karena kontrak tidak memakai katalog menu. Seluruh 75 fault E3 (menu/stall mismatch 25, duplicate conflict 21, stall name 18, major mismatch 11) lolos ke valid output karena validator tidak memeriksa relasi lintas-record. Konsekuensi hilir: harga katalog salah masuk ke Gold, dan duplikat `transaction_id` berisiko bentrok di staging.
2. **C02 (Pipeline Recovery):** `--resume` membuktikan pemulihan tepat sasaran: run_04 yang manifest-nya dihapus (`BATCH-GRP-03-SCN-E0-BASE-R04`) pulih `COMPLETED` pada `2026-12-13T14:17:29Z`, sedangkan run_01/02/03/05 dilewati sebagai `SKIPPED_ALREADY_COMPLETED` tanpa ditimpa. Verifikasi dua lapis menjaga keselamatan: preflight `-CheckDocker` memastikan `ACTIVE_CONTAINERS=13` dan Airflow sehat sebelum run, dan hitungan `warehouse_db` tetap `238` sesudah run membuktikan mode validation tidak mencemari database produksi.
3. **C03 (Data Quality Trade-off):** Gate `10%` menjadi acuan yang terbaca dari CSV: quarantine rate E2 bergerak dari `12%` sampai `8%` bergantung komposisi inclusion vs omission, bukan hanya rate target 15%. Pada E4, 0% quarantine dan `completeness 1.0` bukan berarti aman, karena 75 SLA breach (49 delayed arrival violation, 26 future event violation) tetap masuk valid output. Trade-off eksplisit: threshold 2% menolak batch sehat (latency dan alert fatigue), threshold 25% membiarkan batch rusak masuk, dan 10% adalah keseimbangan produksi yang memang menghasilkan keputusan yang bisa diverifikasi dari file.
4. **C04 (Reproducibility):** Generator `canonical-v2-seeded` terbukti deterministik: seed `202601` menghasilkan byte CSV sama persis di run_seedA_1 dan run_seedA_2 (`canonical 00ef1799...`), sedangkan seed `202701` menghasilkan canonical berbeda (`3759af04...`) tanpa mengubah file konfigurasi kelompok. `raw_file_sha256` mengikat konten byte CSV; `canonical_records_sha256` mengikat representasi transaksi untuk eksperimen. Pemisahan seed ini memungkinkan 4 anggota kelompok bekerja di 4 komputer berbeda dengan Dataset B identik.
