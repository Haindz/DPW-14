# Observation Log ? Member M3 (`GRP-03`)

## Identitas Eksekusi
- **Mahasiswa:** Much Hafidz Indrajid (`3324600012`)
- **Peran Anggota:** `M3` (Completeness & Consistency Core Runs + Individual Challenges `C01`?`C04`)
- **Kelompok / Dataset:** `GRP-03` / `DS-GRP-03` (`seed=202601`, `500` records)
- **Host:** `HOST-7fbf5b51e7` (`campusflow-uas-v1.1.0-multi-env`)

## Log Observasi Kronologis (UTC)
1. **`2026-12-11T21:13:14Z` ? Core M3 (`SCN-E2-COMP` `run_04` & `run_05`, mode `validation`):**
   - `run_04`: `in=472, val=425, quar=47` (`qrate=9.9576%`), `TP=47, FN=0` (`P=1.0, R=1.0, F1=1.0`), `completeness_rate=0.944` (`28` omitted), durasi `0.027199s`, status `VALID / SUCCESS`.
   - `run_05`: `in=465, val=425, quar=40` (`qrate=8.6022%`), `TP=40, FN=0` (`P=1.0, R=1.0, F1=1.0`), `completeness_rate=0.930` (`35` omitted), durasi `0.024215s`, status `VALID / SUCCESS`.
2. **`2026-12-11T21:13:15Z` ? Core M3 (`SCN-E3-CONS` `run_01`?`run_04`, mode `validation`):**
   - Keempat repetisi memproses `500` baris dengan `val=500, quar=0` (`qrate=0.0%`), `TP=0, TN=425, FN=75` (`Recall=0.0`), durasi `0.016198s`?`0.027961s`, status `VALID / SUCCESS`. Mengonfirmasi bahwa pelanggaran konsistensi relasional E3 tidak terdeteksi oleh validator row-level.
3. **`2026-12-11T21:15:12Z` ? `21:15:21Z` ? Challenge C01 (`C01-FAULT-DIAGNOSIS`):**
   - Perbandingan langsung `SCN-E1-ACC` `run_01` (`TP=47, FN=28, Precision=1.0, Recall=0.6267, F1=0.7705, dur=0.099184s`) dan `SCN-E3-CONS` `run_01` (`TP=0, FN=75, Recall=0.0, dur=0.067080s`) memetakan secara presisi perbedaan antara anomali sintaktis/aritmetika yang tertangkap kontrak versus anomali semantik/referensial yang lolos.
4. **`2026-12-11T21:17:02Z` ? `21:17:17Z` ? Challenge C03 (`C03-DATA-QUALITY-TRADEOFF`):**
   - Eksekusi 5 repetisi `SCN-E2-COMP` memperlihatkan fenomena ambang karantina 10%: `run_01` (`qrate=12.3711%`) dan `run_03` (`qrate=10.7143%`) berstatus `INVALID / REJECTED`, sedangkan `run_02` (`9.9576%`), `run_04` (`9.9576%`), dan `run_05` (`8.6022%`) lolos `VALID / SUCCESS` karena porsi `E2_RECORD_OMISSION` lebih besar (`28`?`35` baris).
   - Eksekusi 5 repetisi `SCN-E4-TIME` meloloskan seluruh `500` baris (`qrate=0.0%`, `VALID / SUCCESS`) dengan `75` SLA breach temporal per run (`22`?`30` *future event violations* dan `45`?`53` *delayed arrival violations*).
5. **`2026-12-11T21:20:18Z` ? `21:21:04Z` ? Challenge C04 (`C04-REPRODUCIBILITY`):**
   - Verifikasi determinisme seed: `run_seedA_1` dan `run_seedA_2` (`seed=202601`) menghasilkan `raw_file_sha256` (`1e06a836...c0d889`) dan `canonical_records_sha256` (`00ef1799...1f33e64`) yang identik, sedangkan `run_seedB` (`seed=202701`) menghasilkan hash berbeda (`9dd66e7b...0a38a4` / `3759af04...0b205`).
6. **`2026-12-11T22:32:26Z` ? Full-Stack Execution M3 (`SCN-E3-CONS` `run_01`, mode `fullstack`):**
   - Eksekusi end-to-end MinIO -> Airflow -> Spark -> PostgreSQL -> Gitea berjalan sukses (`dur=656.701s`, `in=500, val=500, quar=0, TP=0, FN=75`), menunjukkan konsistensi hasil validasi dengan mode `validation` dan latensi orkestrasi ~11 menit.
7. **`2026-12-11T22:47:32Z` ? `22:47:53Z` ? Challenge C02 (`C02-PIPELINE-RECOVERY`):**
   - Eksekusi 5 repetisi `SCN-E0-BASE` (`run_01`?`run_05`) memvalidasi pemulihan pipeline yang bersih dan idempoten (`in=500, val=500, quar=0, FPR=0.0%, completeness=1.0`, durasi rata-rata `0.016946s`).
