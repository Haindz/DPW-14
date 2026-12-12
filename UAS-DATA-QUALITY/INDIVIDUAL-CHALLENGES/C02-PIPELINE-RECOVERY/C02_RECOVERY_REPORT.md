# C02 ? Pipeline Recovery & Baseline Stability Report (`GRP-03` / `M3`)

## 1. Tujuan & Prosedur Pemulihan
Memverifikasi bahwa setelah eksekusi skenario injeksi anomali berat dan status penolakan batch (`INVALID / REJECTED`), pipeline mampu pulih ke kondisi bersih (*clean baseline state*) secara deterministik dan idempoten tanpa residual state, kebocoran karantina, maupun kegagalan konservasi data melalui 5 repetisi `SCN-E0-BASE` (`run_01` ? `run_05`) pada dataset `DS-GRP-03` (`seed=202601`).

## 2. Hasil Eksekusi 5 Repetisi `SCN-E0-BASE`
| Run | Timestamp (UTC) | Input | Valid | Quarantine | Q-Rate (%) | TP | FP | TN | FN | Completeness | Durasi (s) | Branch / Status |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| run_01 | 2026-12-11T22:47:32Z | 500 | 500 | 0 | 0.0000 | 0 | 0 | 500 | 0 | 1.000 | 0.007524 | VALID / SUCCESS |
| run_02 | 2026-12-11T22:47:32Z | 500 | 500 | 0 | 0.0000 | 0 | 0 | 500 | 0 | 1.000 | 0.017887 | VALID / SUCCESS |
| run_03 | 2026-12-11T22:47:32Z | 500 | 500 | 0 | 0.0000 | 0 | 0 | 500 | 0 | 1.000 | 0.023502 | VALID / SUCCESS |
| run_04 | 2026-12-11T22:47:53Z | 500 | 500 | 0 | 0.0000 | 0 | 0 | 500 | 0 | 1.000 | 0.011320 | VALID / SUCCESS |
| run_05 | 2026-12-11T22:47:33Z | 500 | 500 | 0 | 0.0000 | 0 | 0 | 500 | 0 | 1.000 | 0.024498 | VALID / SUCCESS |

## 3. Verifikasi Invarian Pemulihan
1. **Konservasi Record 100%:** Pada seluruh 5 run, persamaan `valid_records (500) + quarantined_records (0) == input_records (500)` terpenuhi tanpa kehilangan transaksi (`omission_count = 0`, `completeness_rate = 1.0`).
2. **Zero False Positives (`FPR = 0.0%`):** Tidak ada satu pun transaksi normal yang salah dikarantina (`TN = 500`, `FP = 0` di seluruh repetisi).
3. **Stabilitas Latensi Pemrosesan:** Waktu pemrosesan berada pada rentang `0.007524s` hingga `0.024498s` (rata-rata `0.016946s` untuk 500 baris atau ~`0.0339 ms/record`), menunjukkan tidak ada degradasi performa maupun kontensi I/O pasca-pemulihan.
