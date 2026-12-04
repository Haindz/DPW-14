# C01 — FAULT DIAGNOSIS (Individual Challenge Specification)

1. **Challenge ID:** `C01`
2. **Title:** Fault Diagnosis & Quarantine Attribution on CampusFlow Pipeline
3. **Learning Objective:** Mahasiswa mampu memeriksa hasil validasi, log eksekusi, manifest, dan catatan karantina untuk mengidentifikasi komponen terdampak, memisahkan fault yang tertangkap vs lolos, dan menyusun diagnosis berbasis bukti.
4. **Initial Condition:** Infrastruktur lokal mahasiswa aktif (Python + repo `Pertemuan 14`), `group_config.json` valid, dan Dataset B (`500` record) sudah tersedia di `01-ENVIRONMENT/generated/<GRP-0X>/`.
5. **Tools and Prerequisites:**
   - PowerShell, Python 3.12 (`experiments.run_experiment`, `experiments.collector`)
   - Folder output terisolasi individu (`INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/`) — **dilarang** menimpa folder eksperimen kelompok.
6. **Step-by-Step Instructions:**
   ```powershell
   # 1. Jalankan 1 trial terisolasi untuk E1 (Accuracy) dan E3 (Consistency) ke folder challenge C01
   python -m experiments.run_experiment --group-id <GRP-0X> --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\<GRP-0X>\<GRP-0X>_<DS-GRP-0X>.csv" --scenario E1 --repetitions 1 --mode validation --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C01-FAULT-DIAGNOSIS\work" --member-id <M1..M4>
   python -m experiments.run_experiment --group-id <GRP-0X> --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\<GRP-0X>\<GRP-0X>_<DS-GRP-0X>.csv" --scenario E3 --repetitions 1 --mode validation --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C01-FAULT-DIAGNOSIS\work" --member-id <M1..M4> --resume

   # 2. Inspeksi log, quarantine_output.json, & confusion matrix di experiment_result.json
   python -c "import json; from pathlib import Path; [print(s, json.loads(Path(f'UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/work/<GRP-0X>/{s}/run_01/experiment_result.json').read_text())['ground_truth_comparison']['record_level_evaluation']['metrics']) for s in ('SCN-E1-ACC','SCN-E3-CONS')]"
   ```
   3. Catat komponen pipeline mana yang bekerja (`BatchValidator`, quarantine writer) dan jelaskan mengapa sebagian fault `E1` dan seluruh `E3` (`FN`) lolos beserta dampaknya bila diteruskan ke Bronze/Silver/Gold.
7. **Expected Result:**
   - `SCN-E1-ACC run_01` mengkarantina sebagian fault sintaks/aritmetika (`recall` sekitar `~0.55–0.68`) namun meloloskan fault semantik katalog/nama ke `valid_output.json`.
   - `SCN-E3-CONS run_01` menghasilkan `quarantine = 0` (`recall = 0.0`, `FN = 75`) karena `BatchValidator` baris-tunggal tidak mengecek duplikasi atau konflik relasional lintas-record.
8. **Evidence Checklist:**
   - `INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/work/<GRP-0X>/SCN-E1-ACC/run_01/execution_log.txt` & `quarantine_output.json`
   - `INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/work/<GRP-0X>/SCN-E3-CONS/run_01/experiment_result.json`
   - `INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/diagnosis_report.md` (berisi tabel Expected vs Actual, komponen terdampak, dan 2 contoh payload quarantine/false-negative).
9. **Common Failure Conditions:** Salah path `--dataset-path`, lupa menambahkan `--resume` pada pemanggilan kedua untuk `<GRP-0X>` yang sama, atau mencoba mengedit `validator.py`.
10. **Recovery Instruction:** Hapus hanya folder `work/` di dalam `C01-FAULT-DIAGNOSIS/` lalu jalankan ulang perintah langkah 6 (jangan menyentuh `experiments/results/`).
11. **Demonstration Questions:**
    - Apa yang Anda lakukan untuk membedakan fault yang tertangkap vs fault yang lolos di `E1` dan `E3`?
    - Mengapa `BatchValidator` dapat menangkap error aritmetika `E1` namun menghasilkan `FN = 75` pada `E3`?
    - Bagaimana Anda membuktikan jumlah `TP`, `FN`, dan record yang masuk ke `quarantine_output.json`?
    - Apa konsekuensi hilir jika `E3` (`duplicate_conflict`) tidak terdeteksi di layer validasi?
12. **Assessment Criteria:** Mengukur ketepatan interpretasi log/quarantine, identifikasi akurat celah komponen validasi, kelengkapan bukti `run_01`, dan penalaran dampak data quality.
