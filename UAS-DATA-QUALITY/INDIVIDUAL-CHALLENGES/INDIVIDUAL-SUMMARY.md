# Individual Experiment & Challenge Summary ? Member M3

## 1. Identitas Mahasiswa & Lingkungan Eksekusi
- **Nama Mahasiswa:** Much Hafidz Indrajid
- **NRP:** 3324600012
- **Member ID:** M3
- **Group ID:** GRP-03
- **Dataset ID:** DS-GRP-03 (500 records, tanggal transaksi `2026-11-24`, batch reference `2026-11-24T20:00:00Z`)
- **Generation Seed Utama:** `202601`
- **Host / Machine ID:** `HOST-7fbf5b51e7`
- **Pipeline Version:** `campusflow-uas-v1.1.0-multi-env`
- **Experiment Matrix Checksum:** `cf06ec774f41582a7cc9f186455bd1dd7b91741fc2bcf469f2a59f803a0f0f69`
- **Dataset Canonical SHA-256 (`seed=202601`):** `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64`

## 2. Ringkasan Eksekusi Core M3 (`validation` & `fullstack`)
| Skenario | Run | Mode | Input | Valid | Quarantine | Q-Rate (%) | TP | FP | TN | FN | Precision | Recall | F1 | Completeness | Durasi (s) | Branch / Status |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| SCN-E2-COMP | 04 | validation | 472 | 425 | 47 | 9.9576 | 47 | 0 | 425 | 0 | 1.0000 | 1.0000 | 1.0000 | 0.944 (omit 28) | 0.027199 | VALID / SUCCESS |
| SCN-E2-COMP | 05 | validation | 465 | 425 | 40 | 8.6022 | 40 | 0 | 425 | 0 | 1.0000 | 1.0000 | 1.0000 | 0.930 (omit 35) | 0.024215 | VALID / SUCCESS |
| SCN-E3-CONS | 01 | validation | 500 | 500 | 0 | 0.0000 | 0 | 0 | 425 | 75 | N/A | 0.0000 | N/A | 1.000 (omit 0) | 0.027961 | VALID / SUCCESS |
| SCN-E3-CONS | 02 | validation | 500 | 500 | 0 | 0.0000 | 0 | 0 | 425 | 75 | N/A | 0.0000 | N/A | 1.000 (omit 0) | 0.016316 | VALID / SUCCESS |
| SCN-E3-CONS | 03 | validation | 500 | 500 | 0 | 0.0000 | 0 | 0 | 425 | 75 | N/A | 0.0000 | N/A | 1.000 (omit 0) | 0.020333 | VALID / SUCCESS |
| SCN-E3-CONS | 04 | validation | 500 | 500 | 0 | 0.0000 | 0 | 0 | 425 | 75 | N/A | 0.0000 | N/A | 1.000 (omit 0) | 0.016198 | VALID / SUCCESS |
| SCN-E3-CONS | 01 | fullstack | 500 | 500 | 0 | 0.0000 | 0 | 0 | 425 | 75 | N/A | 0.0000 | N/A | 1.000 (omit 0) | 656.701000 | VALID / SUCCESS |

### Analisis Perbandingan Mode `validation` vs `fullstack` (M3)
1. **Kesetaraan Logika Kontrak Data:** Pada `SCN-E3-CONS` `run_01`, baik mode `validation` maupun `fullstack` menghasilkan metrik deteksi identik (`TP=0, FP=0, TN=425, FN=75, Recall=0.0, Quarantine Rate=0.0%`), membuktikan bahwa gerbang validasi row-level bekerja konsisten di kedua mode.
2. **Overhead Orkestrasi End-to-End:** Eksekusi `validation` selesai dalam `0.027961s`, sedangkan `fullstack` membutuhkan `656.701s` (~10 menit 56.7 detik) karena melibatkan staging objek ke MinIO S3, penjadwalan serta polling DAG Apache Airflow, pemrosesan terdistribusi Apache Spark, pemuatan ke PostgreSQL, dan pencatatan audit ke Gitea.

## 3. Ringkasan Individual Challenges (`C01` ? `C04`)
- **C01 ? Fault Diagnosis (`C01-FAULT-DIAGNOSIS/C01_DIAGNOSIS_REPORT.md`):** Membandingkan blind spot deteksi antara `SCN-E1-ACC` (`TP=47, FN=28, Precision=1.0, Recall=0.6267, F1=0.7705`) dan `SCN-E3-CONS` (`TP=0, FN=75, Recall=0.0`). Kontrak row-level hanya menangkap anomali sintaktis/aritmetika lokal dan gagal mendeteksi anomali semantik katalog (`E1_SEMANTIC_*`) serta pelanggaran integritas referensial lintas entitas (`E3_*`).
- **C02 ? Pipeline Recovery (`C02-PIPELINE-RECOVERY/C02_RECOVERY_REPORT.md`):** Memverifikasi pemulihan idempoten pada 5 repetisi `SCN-E0-BASE` (`run_01`?`run_05`) dengan `input=500, valid=500, quarantine=0, FPR=0.0%, completeness=1.0` dan rata-rata durasi `0.016946s`.
- **C03 ? Data Quality Trade-off (`C03-DATA-QUALITY-TRADEOFF/C03_TRADEOFF_REPORT.md`):** Menganalisis pertukaran antara strict gatekeeping pada `SCN-E2-COMP` (2 dari 5 run berstatus `INVALID / REJECTED` saat `quarantine_rate` melewati batas 10%, yaitu `12.3711%` pada `run_01` dan `10.7143%` pada `run_03`, sementara `run_02/04/05` lolos `VALID` dengan `completeness_rate` hanya `0.930?0.944`) versus permissive timeliness pada `SCN-E4-TIME` (5/5 run lolos `VALID` dengan `0%` karantina namun meloloskan `75` pelanggaran SLA temporal per run).
- **C04 ? Reproducibility (`C04-REPRODUCIBILITY/C04_REPRODUCIBILITY_REPORT.md`):** Membuktikan determinisme penuh generator `canonical-v2-seeded` pada `seed=202601` (`run_seedA_1` vs `run_seedA_2` menghasilkan `raw_file_sha256` dan `canonical_records_sha256` yang identik bit-for-bit) serta sensitivitas terhadap perubahan seed pada `seed=202701` (`run_seedB`).
