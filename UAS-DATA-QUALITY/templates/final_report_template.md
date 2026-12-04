# LAPORAN AKHIR EKSPERIMEN UAS DATA QUALITY — CAMPUSFLOW

> **Penting:** Seluruh angka, checksum, tabel, dan grafik dalam laporan ini **wajib berasal dari hasil eksekusi aktual** kelompok Anda (`02-BASELINE/` s.d. `07-QUALITY-SCORE/`). Dilarang menyalin angka contoh, mengarang bobot, atau mengisi skor `NOT_AVAILABLE` dengan angka fiktif.

---

## 1. Identitas Kelompok & Informasi Reproduksibilitas
- **Group ID:** `<GRP-0X>`
- **Tanggal Pelaksanaan:** `<YYYY-MM-DD>`
- **Generation Seed & Formula Version:** `<generation_seed>` | `<formula_version & configuration_checksum dari score_manifest.json>`
- **Daftar Anggota (4 Mahasiswa):**
  1. `<NIM> — <Nama Lengkap>`
  2. `<NIM> — <Nama Lengkap>`
  3. `<NIM> — <Nama Lengkap>`
  4. `<NIM> — <Nama Lengkap>`

---

## 2. Dataset Identity & Checksum (Dataset A & Dataset B)

| Atribut | Dataset A (Common Control) | Dataset B (Group-Generated) |
| :--- | :--- | :--- |
| **Dataset ID** | `seed_csv_l1` (`DS-CTRL-500`) | `<DS-GRP-0X>` |
| **Lokasi File** | `1. Data Source & Ingestion/data/batch/canteen_transactions_seed.csv` | `<01-ENVIRONMENT/generated/...>` |
| **Jumlah Record** | `500` | `<AKTUAL>` |
| **Tanggal Transaksi** | `2026-11-21` | `<group_date>` |
| **Generation Seed** | *(Statis)* | `<generation_seed>` |
| **Raw File SHA-256** | `<4c76492c...>` | `<SHA-256 AKTUAL>` |
| **Canonical SHA-256** | `<43b9293f...>` | `<SHA-256 AKTUAL>` |

---

## 3. Environment Verification & Experiment Execution Summary
- **Hasil `uas-preflight.ps1`:** `<PASS/FAIL & timestamp>` (`01-ENVIRONMENT/preflight_<GRP-0X>.json`)
- **Status Layanan / Mode Eksekusi:** `<validation / fullstack note>`
- **Ringkasan Eksekusi (`group_execution_summary.json`):** `<Completed / Planned / Failed runs, Dataset Immutability True/False>`

---

## 4. Ringkasan Statistik Skenario E0–E4 (5 Repetisi)
*(Salin ringkasan Mean, Std, Min, Max, Median dari `07-QUALITY-SCORE/<GRP-0X>/scenario_statistics.csv`. Jangan mengubah `N/A` menjadi `0`.)*

| Scenario | Kategori Metrik | Metrik | Valid Runs | Mean | Std | Min | Max |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| `SCN-E0-BASE` | — | `<...>` | `5` | `<...>` | `<...>` | `<...>` | `<...>` |
| `SCN-E1-ACC` | — | `<...>` | `5` | `<...>` | `<...>` | `<...>` | `<...>` |
| `SCN-E2-COMP` | — | `<...>` | `5` | `<...>` | `<...>` | `<...>` | `<...>` |
| `SCN-E3-CONS` | — | `<...>` | `5` | `<...>` | `<...>` | `<...>` | `<...>` |
| `SCN-E4-TIME` | — | `<...>` | `5` | `<...>` | `<...>` | `<...>` | `<...>` |

---

## 5. Validator Performance Analysis (`E0`–`E4`)
*(Bahasan kinerja deteksi `BatchValidator` berdasarkan TP, FP, TN, FN, Precision, Recall, F1, Confusion-Matrix Accuracy, dan Quarantine Rate pada 5 skenario. Catatan: metrik ini mengukur kinerja classifier validator, bukan langsung nilai WQS dimensi kualitas data.)*

- **E0 (Baseline):** `<Valid, Quarantined, TNR, FPR — catat mengapa P/R/F1 bernilai N/A>`
- **E1 (Accuracy):** `<Fault terdeteksi vs lolos semantik, Precision/Recall/F1>`
- **E2 (Completeness):** `<Missing field/value tertangkap vs variansi gate 10% karantina>`
- **E3 (Consistency):** `<Pelanggaran relasional & duplikat — jelaskan deteksi vs FN pada validator boundary>`
- **E4 (Timeliness):** `<Range event_ts, arrival lag, SLA breach — jelaskan deteksi vs FN pada validator boundary>`

---

## 6. Data Quality Dimension Analysis
*(Bahasan observasi dimensi kualitas data aktual per skenario: `completeness_rate` Eq. 3, `content_completeness_ratio` Eq. 2, `eq7_completeness_ratio`, `omission_count`, `post_quarantine_purity`, dan `sla_breach_count`.)*

---

## 7. Weighted Quality Score (`WQS`) Calculation & Interpretation
- **Status Konfigurasi (`score_manifest.json`):** `<COMPUTED atau BLOCKED_PENDING_LECTURER_APPROVAL>`
- **Referensi Sumber (`quality_score_summary.csv`):** `07-QUALITY-SCORE/<GRP-0X>/quality_score_summary.csv`
- **Bobot & Formula:** `<Jika status BLOCKED, tuliskan apa adanya bahwa bobot dimensi menunggu persetujuan dosen; JANGAN mengarang angka WQS>`

---

## 8. Longitudinal Analysis (`LWQS` & `QSD`)
- **Status (`score_manifest.json`):** `<COMPUTED atau NOT_AVAILABLE>`
- **Alasan / Interpretasi (jika valid):** `<Jika status NOT_AVAILABLE karena 5 repetisi merupakan repeatability trials bukan deret waktu historis, jelaskan keterbatasan tersebut apa adanya>`

---

## 9. Graphs & Evidence References
- **Grafik Skenario & Variasi Repetisi:**
  - `07-QUALITY-SCORE/<GRP-0X>/figures/scenario_comparison.png` (`scenario_comparison_data.csv`)
  - `07-QUALITY-SCORE/<GRP-0X>/figures/repetition_variation.png` (`repetition_variation_data.csv`)
- **Grafik Longitudinal (`jika valid`):** `<Path PNG jika COMPUTED atau status NOT_AVAILABLE>`
- **Bundle & SHA-256 Archive:** `submissions/<GRP-0X>_UAS_BUNDLE.zip` & `.sha256`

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
- **Informasi Reproduksibilitas:** `dataset_id`, `generation_seed`, `fault_injection_seed` per run, `formula_version`, `configuration_checksum`, `score_manifest.json`.
- **Ringkasan Observasi Empiris:** `<Tuliskan hanya fakta terukur dari hasil kelompok Anda tanpa menyimpulkan hal di luar data.>`
