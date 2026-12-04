# SUBMISSION CHECKLIST — UAS DATA QUALITY CAMPUSFLOW

Gunakan daftar periksa ini sebelum menjalankan `uas-collect.ps1` dan menyerahkan file ZIP final kelompok Anda.

---

## 1. Struktur Folder Submission Wajib (`UAS-DATA-QUALITY/`)

```text
<GRP-0X>_UAS_BUNDLE.zip
├── group_config.json
├── evidence_bundle_manifest.json
├── 01-ENVIRONMENT/
│   ├── preflight_<GRP-0X>.json
│   └── generated/<GRP-0X>/
│       ├── <GRP-0X>_<DS-GRP-0X>.csv
│       └── <GRP-0X>_dataset_manifest.json
├── 02-BASELINE/<GRP-0X>/SCN-E0-BASE/run_01 .. run_05 (+ observation_log)
├── 03-ACCURACY/<GRP-0X>/SCN-E1-ACC/run_01 .. run_05 (+ observation_log)
├── 04-COMPLETENESS/<GRP-0X>/SCN-E2-COMP/run_01 .. run_05 (+ observation_log)
├── 05-CONSISTENCY/<GRP-0X>/SCN-E3-CONS/run_01 .. run_05 (+ observation_log)
├── 06-TIMELINESS/<GRP-0X>/SCN-E4-TIME/run_01 .. run_05 (+ observation_log)
├── 07-QUALITY-SCORE/<GRP-0X>/
│   ├── scenario_statistics.csv
│   ├── quality_score_results.json
│   ├── quality_score_summary.csv
│   ├── score_manifest.json
│   └── figures/
│       ├── scenario_comparison.png (+ .csv/.json)
│       └── repetition_variation.png (+ .csv/.json)
└── 08-REPORTING/
    └── Laporan_Akhir_<GRP-0X>.md
```

---

## 2. Aturan Penamaan File
- **Konfigurasi Kelompok:** `UAS-DATA-QUALITY/config/group_config.json` (`group_id`: `GRP-01`..`GRP-07`).
- **Dataset B:** `01-ENVIRONMENT/generated/<GRP-0X>/<GRP-0X>_<DS-GRP-0X>.csv` & `<GRP-0X>_dataset_manifest.json`.
- **Laporan Akhir:** `08-REPORTING/Laporan_Akhir_<GRP-0X>.md` (disalin dari `templates/final_report_template.md`).
- **Bundle & Checksum Kelompok:**
  - `UAS-DATA-QUALITY/submissions/<GRP-0X>_UAS_BUNDLE.zip` & `.sha256`
- **Bundle & Checksum Individu (Terpisah untuk setiap mahasiswa `M1..M4`):**
  - `UAS-DATA-QUALITY/submissions/<GRP-0X>_<NIM>_INDIVIDUAL_CHALLENGE.zip` & `.sha256`

---

## 3. Acceptance Checklist Mahasiswa (Kelompok + Individu)

- [ ] **Identitas & Config Identik:** `config/group_config.json` terisi (`4` NIM/nama, `target_records = 500`) dan sama pada keempat mesin `M1..M4`.
- [ ] **Preflight:** `uas-preflight.ps1` lulus (`status = PASS`) dan `01-ENVIRONMENT/preflight_<GRP-0X>.json` tersimpan.
- [ ] **Dataset A & B Konsisten:** Dataset B (`500` record, `0` quarantine) dibangkitkan 1 kali dan SHA-256 diverifikasi sama oleh `M1..M4`.
- [ ] **Eksperimen Kelompok (`30` Runs Terpisah):** `25` Validation-Boundary + `5` Full-Stack dijalankan sesuai alokasi (`-MemberId M1..M4 -UseAllocation`), lalu dikonsolidasikan via `uas-merge.ps1` (`multi_env_consolidation_manifest.json` mencatat 4 operator & pemisahan mode).
- [ ] **Log Observasi Kelompok:** Terisi pada `02-BASELINE/` s.d. `06-TIMELINESS/` menggunakan data aktual kelompok Anda.
- [ ] **Analisis & Tata Kelola Skor (`uas-analyze.ps1`):** `score_manifest.json` menghitung statistik hanya dari `25` run Validation-Boundary; `N/A` dipertahankan apa adanya; tidak ada WQS/LWQS/QSD fiktif.
- [ ] **Laporan Akhir Kelompok:** Bagian 1–10 pada `08-REPORTING/Laporan_Akhir_<GRP-0X>.md` terisi angka aktual Validation-Boundary & temuan Full-Stack secara terpisah.
- [ ] **Individual Challenges (`C01–C04`):** Keempat challenge dikerjakan mandiri di folder terpisah `INDIVIDUAL-CHALLENGES/` + `INDIVIDUAL-SUMMARY.md`, lalu dikemas dengan `uas-collect-individual.ps1`.
- [ ] **Validasi Bundle & SHA-256 (`uas-collect.ps1` & `uas-collect-individual.ps1`):** Exit code `0`, bebas `.env` / password, dan checksum `.sha256` cocok tanpa BOM:
  ```powershell
  (Get-FileHash "UAS-DATA-QUALITY\submissions\<GRP-0X>_UAS_BUNDLE.zip" -Algorithm SHA256).Hash.ToLower()
  Get-Content "UAS-DATA-QUALITY\submissions\<GRP-0X>_UAS_BUNDLE.sha256"
  ```
