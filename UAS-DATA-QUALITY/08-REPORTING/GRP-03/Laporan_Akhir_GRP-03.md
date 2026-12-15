# LAPORAN AKHIR EKSPERIMEN UAS DATA QUALITY — CAMPUSFLOW

> **Penting:** Seluruh angka, checksum, tabel, dan grafik dalam laporan ini **wajib berasal dari hasil eksekusi aktual** kelompok Anda (`02-BASELINE/` s.d. `07-QUALITY-SCORE/`). Dilarang menyalin angka contoh, mengarang bobot, atau mengisi skor `NOT_AVAILABLE` dengan angka fiktif.

---

## 1. Identitas Kelompok & Informasi Reproduksibilitas
- **Group ID:** `GRP-03`
- **Tanggal Pelaksanaan:** `2026-12-11` — `2026-12-15`
- **Generation Seed & Formula Version:** `202601` | `peixoto2025-v1 / 52cda3cbb7281e4a0cdc0c1dd69e1b65d4ab260340d2019b3862bdae2375350e`
- **Daftar Anggota (4 Mahasiswa):**
  1. `332600010 — Faiz Raditya Hadi`
  2. `332460013 — Randi Nandika Danendra`
  3. `332460012 — Much. Hafidz Indrajid`
  4. `332460003 — Christine Aulina Anugrah`

---

## 2. Dataset Identity & Checksum (Dataset A & Dataset B)

| Atribut | Dataset A (Common Control) | Dataset B (Group-Generated) |
| :--- | :--- | :--- |
| **Dataset ID** | `seed_csv_l1` (`DS-CTRL-500`) | `DS-GRP-03` |
| **Lokasi File** | `1. Data Source & Ingestion/data/batch/canteen_transactions_seed.csv` | `UAS-DATA-QUALITY/01-ENVIRONMENT/generated/GRP-03/GRP-03_DS-GRP-03.csv` |
| **Jumlah Record** | `500` | `500` |
| **Tanggal Transaksi** | `2026-11-21` | `2026-11-24` |
| **Generation Seed** | *(Statis)* | `202601` |
| **Raw File SHA-256** | `4c76492c66757744f02203c9819d37344fbbd5baaec9af826461adf611828494` | `1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889` |
| **Canonical SHA-256** | `43b9293f72c668c5e6b51eccd3e35520ab3b06c961517be7e4acaa650ecc3d54` | `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64` |

Dataset immutability terverifikasi di `group_execution_summary.json` (`dataset_immutability_verified: true`). Experiment matrix checksum konsisten di semua member: `cf06ec774f41582a7cc9f186455bd1dd7b91741fc2bcf469f2a59f803a0f0f69`.

---

## 3. Environment Verification & Experiment Execution Summary
- **Hasil `uas-preflight.ps1`:** `PASS / READY` (`2026-12-12T16:24:44Z`, `01-ENVIRONMENT/preflight_GRP-03.json`). Python 3.12.3, Pydantic 2.14.1, Dataset A 500 records, `ACTIVE_CONTAINERS=13`, Airflow API `HEALTHY`, dbt runtime `READY`, `warehouse_exp_db READY`.
- **Status Layanan / Mode Eksekusi:** Validation mode `READY`, Fullstack mode `READY`.
- **Ringkasan Eksekusi (`group_execution_summary.json`):** `Completed 25 / Planned 25 / Failed 0`, `Dataset Immutability True`.

Fullstack runs (5 run, E0–E4 × R01) dieksekusi terpisah dan dilaporkan di `experiments/results_fullstack/GRP-03/` (tidak dicampur ke statistik validation). Merge 30 run terverifikasi oleh `uas-merge.ps1` pada `2026-12-15T02:58:53Z` dengan 0 missing dan mode terpisah.

---

## 4. Ringkasan Statistik Skenario E0–E4 (5 Repetisi)
*(Sumber: `07-QUALITY-SCORE/GRP-03/scenario_statistics.csv`. Nilai `N/A` tidak diubah menjadi `0`.)*

| Scenario | Kategori Metrik | Metrik | Valid Runs | Mean | Std | Min | Max | Median |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| `SCN-E0-BASE` | validator_performance | precision | 0 | N/A | N/A | N/A | N/A | N/A |
| `SCN-E0-BASE` | validator_performance | recall | 0 | N/A | N/A | N/A | N/A | N/A |
| `SCN-E0-BASE` | validator_performance | f1_score | 0 | N/A | N/A | N/A | N/A | N/A |
| `SCN-E0-BASE` | validator_performance | confusion_matrix_accuracy | 5 | 1.0 | 0.0 | 1.0 | 1.0 | 1.0 |
| `SCN-E0-BASE` | validator_performance | specificity_tnr | 5 | 1.0 | 0.0 | 1.0 | 1.0 | 1.0 |
| `SCN-E0-BASE` | validator_performance | false_positive_rate | 5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `SCN-E0-BASE` | validator_performance | quarantine_rate_percent | 5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `SCN-E1-ACC` | validator_performance | precision | 5 | 1.0 | 0.0 | 1.0 | 1.0 | 1.0 |
| `SCN-E1-ACC` | validator_performance | recall | 5 | 0.64 | 0.031255 | 0.6133 | 0.6933 | 0.6267 |
| `SCN-E1-ACC` | validator_performance | f1_score | 5 | 0.78014 | 0.022814 | 0.7603 | 0.8189 | 0.7705 |
| `SCN-E1-ACC` | validator_performance | confusion_matrix_accuracy | 5 | 0.946 | 0.00469 | 0.942 | 0.954 | 0.944 |
| `SCN-E1-ACC` | validator_performance | specificity_tnr | 5 | 1.0 | 0.0 | 1.0 | 1.0 | 1.0 |
| `SCN-E1-ACC` | validator_performance | false_positive_rate | 5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `SCN-E1-ACC` | validator_performance | quarantine_rate_percent | 5 | 9.6 | 0.469042 | 9.2 | 10.4 | 9.4 |
| `SCN-E2-COMP` | validator_performance | precision | 5 | 1.0 | 0.0 | 1.0 | 1.0 | 1.0 |
| `SCN-E2-COMP` | validator_performance | recall | 5 | 1.0 | 0.0 | 1.0 | 1.0 | 1.0 |
| `SCN-E2-COMP` | validator_performance | f1_score | 5 | 1.0 | 0.0 | 1.0 | 1.0 | 1.0 |
| `SCN-E2-COMP` | validator_performance | confusion_matrix_accuracy | 5 | 1.0 | 0.0 | 1.0 | 1.0 | 1.0 |
| `SCN-E2-COMP` | validator_performance | specificity_tnr | 5 | 1.0 | 0.0 | 1.0 | 1.0 | 1.0 |
| `SCN-E2-COMP` | validator_performance | false_positive_rate | 5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `SCN-E2-COMP` | validator_performance | quarantine_rate_percent | 5 | 10.32056 | 1.376225 | 8.6022 | 12.3711 | 9.9576 |
| `SCN-E3-CONS` | validator_performance | precision | 0 | N/A | N/A | N/A | N/A | N/A |
| `SCN-E3-CONS` | validator_performance | recall | 5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `SCN-E3-CONS` | validator_performance | f1_score | 0 | N/A | N/A | N/A | N/A | N/A |
| `SCN-E3-CONS` | validator_performance | confusion_matrix_accuracy | 5 | 0.85 | 0.0 | 0.85 | 0.85 | 0.85 |
| `SCN-E3-CONS` | validator_performance | specificity_tnr | 5 | 1.0 | 0.0 | 1.0 | 1.0 | 1.0 |
| `SCN-E3-CONS` | validator_performance | false_positive_rate | 5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `SCN-E3-CONS` | validator_performance | quarantine_rate_percent | 5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `SCN-E4-TIME` | validator_performance | precision | 0 | N/A | N/A | N/A | N/A | N/A |
| `SCN-E4-TIME` | validator_performance | recall | 5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `SCN-E4-TIME` | validator_performance | f1_score | 0 | N/A | N/A | N/A | N/A | N/A |
| `SCN-E4-TIME` | validator_performance | confusion_matrix_accuracy | 5 | 0.85 | 0.0 | 0.85 | 0.85 | 0.85 |
| `SCN-E4-TIME` | validator_performance | specificity_tnr | 5 | 1.0 | 0.0 | 1.0 | 1.0 | 1.0 |
| `SCN-E4-TIME` | validator_performance | false_positive_rate | 5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| `SCN-E4-TIME` | validator_performance | quarantine_rate_percent | 5 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

Perhitungan std memakai `sample_std_ddof_1`. Metrik di atas merepresentasikan kinerja classifier validator, bukan Data Accuracy untuk WQS.

---

## 5. Validator Performance Analysis (`E0`–`E4`)
*(Bahasan kinerja deteksi `BatchValidator` berdasarkan TP, FP, TN, FN, Precision, Recall, F1, Confusion-Matrix Accuracy, dan Quarantine Rate pada 5 skenario.)*

- **E0 (Baseline):** `Valid 500, Quarantined 0, TN 425, FP 0` pada tiap run. TNR `1.0`, FPR `0.0`. Precision/Recall/F1 bernilai `N/A` karena tidak ada satu pun fault yang disuntikkan (TP dan FN keduanya 0), sehingga rasio tidak terdefinisi.
- **E1 (Accuracy):** Validator menangkap seluruh fault sintaks/aritmetika (arithmetic total mismatch, out-of-range qty, invalid enum) dengan `precision 1.0` dan 0 FP. Fault semantik (semantic price mismatch, unknown item) lolos kontrak baris-tunggal sehingga recall mean hanya `0.64` (min `0.6133`, max `0.6933`). Confusion-matrix accuracy mean `0.946`, quarantine rate mean `9.6%`. Dalam 5 repetisi, TP per run bervariasi 46–52 dari 75 fault, FN 23–29.
- **E2 (Completeness):** Validator mendeteksi 100% fault yang masuk input: `precision 1.0`, `recall 1.0`, `F1 1.0`, accuracy `1.0` pada semua 5 run. Quarantine rate bervariasi (`8.6022%`–`12.3711%`, mean `10.32056%`) karena input yang teramati berubah oleh omission. Valid output selalu `425` per run; omission mean `26` (min `15`, max `35`).
- **E3 (Consistency):** Validator stateless tidak mendeteksi satu pun fault relasional: `TP 0, FN 75` pada setiap run, `recall 0.0`, `quarantine_rate 0.0%`, `precision/F1 N/A`. Accuracy terukur `0.85` berasal dari `TN 425` saja, bukan dari deteksi. Seluruh conflict (stall name, student major, menu-stall mismatch, duplicate conflict) lolos ke valid output.
- **E4 (Timeliness):** Validator tidak memblokir fault timeliness: `TP 0, FN 75`, `recall 0.0`, `quarantine_rate 0.0%`. `sla_breach_count` konstan `75` pada semua 5 run; range `event_ts` di E4 meluas sampai `2026-11-25T20:00:00Z` padahal `batch_reference_time` adalah `2026-11-24T20:00:00Z`. Fault timeliness mencapai Gold karena tidak terblokir di validasi maupun skema hilir.

---

## 6. Data Quality Dimension Analysis
*(Bahasan observasi dimensi kualitas data aktual per skenario: `completeness_rate` Eq. 3, `content_completeness_ratio` Eq. 2, `eq7_completeness_ratio`, `omission_count`, `post_quarantine_purity`, dan `sla_breach_count`.)*

- **E0:** `completeness_rate 1.0`, `content_completeness_ratio 1.0`, `eq7_completeness_ratio 1.0`, `omission_count 0`, `post_quarantine_purity 1.0`, `sla_breach_count 0`.
- **E1:** `completeness_rate 1.0`, `content_completeness_ratio 1.0`, `eq7_completeness_ratio 1.0`, `omission_count 0`. `valid_output_ratio` mean `0.904` (min `0.896`, max `0.908`) dan `post_quarantine_purity` mean `0.940286` menunjukkan 28 fault semantik lolos dari validator. `sla_breach_count 0`.
- **E2:** `completeness_rate` mean `0.948` (min `0.93`, max `0.97`), `content_completeness_ratio` mean `0.896794`, `eq7_completeness_ratio 0.85`, `omission_count` mean `26` (min `15`, max `35`). `post_quarantine_purity 1.0` karena validator berhasil mengkarantina semua record rusak yang masuk input, tetapi banyak record awal hilang sebelum input. `sla_breach_count 0`.
- **E3:** `completeness_rate 1.0`, `content_completeness_ratio 1.0`, `eq7_completeness_ratio 1.0`, `omission_count 0`. `valid_output_ratio 1.0` dan `post_quarantine_purity 0.85` refleksi bahwa 75 conflict relasional lolos sebagai valid, sehingga output valid tercampur. `sla_breach_count 0`.
- **E4:** `completeness_rate 1.0`, `content_completeness_ratio 1.0`, `eq7_completeness_ratio 1.0`, `omission_count 0`. `valid_output_ratio 1.0` dan `post_quarantine_purity 0.85` juga menunjukkan 75 fault timeliness lolos. `sla_breach_count` konstan `75` pada semua run.

---

## 7. Weighted Quality Score (`WQS`) Calculation & Interpretation
- **Status Konfigurasi (`score_manifest.json`):** `BLOCKED_PENDING_LECTURER_APPROVAL`
- **Referensi Sumber (`quality_score_summary.csv`):** `07-QUALITY-SCORE/GRP-03/quality_score_summary.csv`
- **Bobot & Formula:** Status konfigurasi menunggu persetujuan dosen pada `formula_version peixoto2025-v1` dan `configuration_checksum 52cda3cbb7281e4a0cdc0c1dd69e1b65d4ab260340d2019b3862bdae2375350e`. Nilai angka WQS tidak dibuatkan sesuai instruksi jujur metodologis (bobot dimensi, historical window, dan exponential decay menunggu persetujuan dosen).

---

## 8. Longitudinal Analysis (`LWQS` & `QSD`)
- **Status (`score_manifest.json`):** `LWQS NOT_AVAILABLE`, `QSD NOT_AVAILABLE`
- **Alasan / Interpretasi (jika valid):** `LWQS` dan `QSD` membutuhkan deret waktu historis kronologis, bukan 5 repetisi repeatability pada hari yang sama. Skrip `uas-analyze.ps1` tidak membuat grafik longitudinal karena keterbatasan itu. `skipped_charts.longitudinal_trend` mencatat bahwa repeatability runs (`run_01..run_05`) dan experimental scenarios (`E0..E4`) bukan chronological historical time blocks.

---

## 9. Graphs & Evidence References
- **Grafik Skenario & Variasi Repetisi:**
  - `07-QUALITY-SCORE/GRP-03/figures/scenario_comparison.png` (`scenario_comparison_data.csv`)
  - `07-QUALITY-SCORE/GRP-03/figures/repetition_variation.png` (`repetition_variation_data.csv`)
- **Grafik Longitudinal (`jika valid`):** `NOT_AVAILABLE` (skipped charts `longitudinal_trend`)
- **Bundle & SHA-256 Archive:** `submissions/GRP-03_UAS_BUNDLE.zip` & `.sha256`

---

## 10. Limitations, Research Findings & Conclusions
- **Tata Kelola Evidence:**
  - *Validation-Boundary Evidence* dipakai untuk membandingkan `E0–E4`, mengukur kinerja deteksi (`TP/FP/TN/FN`, `Recall`), dan mengamati metrik `completeness`, `consistency`, & `timeliness`.
  - Metrik `classifier_accuracy` mengukur akurasi klasifikasi validator dan **bukan** merupakan nilai *Data Accuracy* untuk perhitungan WQS; 5 repetisi adalah *repeatability trials* dan bukan deret waktu longitudinal (`LWQS/QSD = NOT_AVAILABLE`).
- **Temuan Keterbatasan Teknis yang Wajib Dianalisis Mahasiswa (Jangan Mengubah Kode Internal):**
  1. Sebagian *fault accuracy* semantik masih lolos melewati validator kontrak baris-tunggal.
  2. Validator stateless belum mendeteksi *fault consistency* (`E3`) maupun *fault timeliness* (`E4`).
  3. Ambang error karantina `10%` memengaruhi keputusan cabang `VALID`/`INVALID` pada skenario `E2` (run di atas 10% ditolak ke webhook, run `<= 10%` diteruskan ke hilir).
  4. Pada integrasi pipeline penuh, Spark mampu melakukan deduplikasi `transaction_id`, tetapi tidak menyelesaikan seluruh konflik relasional antar-kolom/tabel.
  5. *Fault timeliness* (`E4`) dapat mencapai lapisan *Gold* warehouse karena tidak terblokir di validasi maupun skema hilir.
  6. Kelulusan `dbt test` (misalnya `57/57 PASS`) pada data yang lolos filter tidak otomatis menjamin seluruh dimensi kualitas data terpenuhi.
- **Informasi Reproduksibilitas:** `dataset_id DS-GRP-03`, `generation_seed 202601`, `fault_injection_seed` per run (tercatat di `ground_truth_manifest.json` tiap run), `formula_version peixoto2025-v1`, `configuration_checksum 52cda3cbb7281e4a0cdc0c1dd69e1b65d4ab260340d2019b3862bdae2375350e`, `score_manifest.json` terverifikasi.
- **Ringkasan Observasi Empiris:** E0 bersih pada semua run. E1 menunjukkan presisi sempurna tetapi recall semantik terbatas (`0.64` mean). E2 mencapai deteksi sempurna pada input yang tersisa tetapi kehilangan 15–35 record oleh omission sehingga quarantine rate sensitif terhadap komposisi. E3 dan E4 tidak terdeteksi sama sekali oleh validator (`recall 0.0`, `FN 75` persisten), dan E4 menyumbang `SLA breach 75` per run yang lolos ke valid output.
