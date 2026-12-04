# GROUP EXECUTION GUIDE — Multi-Environment 30-Run Protocol (Task 9.0)

> **Audiens:** Kelompok Mahasiswa (`GRP-01` s.d. `GRP-07`, `4` anggota `M1..M4`)  
> **Lingkungan Eksekusi:** Masing-masing anggota memakai **infrastruktur CampusFlow lokal di komputer sendiri** (`1` Dataset B kelompok identik across `4` komputer).

---

## 1. Struktur Total 30 Run per Kelompok

| Mode | Skenario | Repetisi | Total | Peran Metodologis |
|---|---|---:|---:|---|
| **Validation-Boundary** (`-Mode validation`) | `E0–E4` | `5` per skenario | **25** | Sumber utama statistik, tabel & grafik kelompok (`uas-analyze.ps1`) |
| **Full-Stack Container** (`-Mode fullstack`) | `E0–E4` | `1` per skenario (`R01`) | **5** | Bukti integrasi E2E Airflow/Spark/Delta/dbt/Postgres/webhook (**terpisah**) |
| **TOTAL KELOMPOK** | | | **30** | **Dilarang menggabungkan Full-Stack ke mean/std Validation-Boundary** |

---

## 2. Tabel Pembagian Eksekusi 4 Anggota (`STANDARD_30_RUN_ALLOCATION`)

Sesuai [`templates/group_allocation_template.json`](file:///D:/Development/DPW/Pertemuan%2014/UAS-DATA-QUALITY/templates/group_allocation_template.json):

| Anggota | Slice Validation-Boundary (`25` runs) | Slice Full-Stack (`5` runs) | Total |
| :---: | :--- | :--- | :---: |
| **M1** | `E0` (`R01–R05`) + `E1` (`R01–R02`) [`7` runs] | `FS E0 (R01)` + `FS E1 (R01)` [`2` runs] | **9** |
| **M2** | `E1` (`R03–R05`) + `E2` (`R01–R03`) [`6` runs] | `FS E2 (R01)` [`1` run] | **7** |
| **M3** | `E2` (`R04–R05`) + `E3` (`R01–R04`) [`6` runs] | `FS E3 (R01)` [`1` run] | **7** |
| **M4** | `E3` (`R05`) + `E4` (`R01–R05`) [`6` runs] | `FS E4 (R01)` [`1` run] | **7** |

---

## 3. Langkah Operasional per Kelompok & Anggota

### Tahap 1 — Konsistensi Dataset B (Ketua / `M1` → Distribusi ke `M2–M4`)
1. `M1` mengisi `config/group_config.json`, menjalankan `uas-preflight.ps1`, dan menjalankan `uas-generate-data.ps1` **1 kali saja** (`500` record).
2. `M1` membagikan **`config/group_config.json`** dan folder **`01-ENVIRONMENT/generated/<GRP-0X>/`** (CSV + `_dataset_manifest.json`) ke `M2, M3, M4`.
3. `M2, M3, M4` **DILARANG** menjalankan ulang generator dengan seed lain — masing-masing wajib memverifikasi kecocokan SHA-256 file Dataset B sebelum menjalankan slice run miliknya:
   ```powershell
   (Get-FileHash "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\<GRP-0X>\<GRP-0X>_<DS-GRP-0X>.csv" -Algorithm SHA256).Hash.ToLower()
   ```

### Tahap 2 — Eksekusi Terdistribusi pada Mesin Masing-Masing (`M1..M4`)
Setiap anggota menjalankan kedua mode sesuai `MemberId` (`M1`, `M2`, `M3`, atau `M4`):
```powershell
# A. Validation-Boundary slice milik anggota (mis. M2 menjalankan 6 run miliknya)
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-run.ps1" -GroupId <GRP-0X> -Mode validation -MemberId M2 -UseAllocation -OutputRoot "<LOCAL_MEMBER_DIR>\results"

# B. Full-Stack slice milik anggota (nyalakan Docker lokal dengan docker compose up -d --no-build)
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-run.ps1" -GroupId <GRP-0X> -Mode fullstack -MemberId M2 -UseAllocation -OutputRoot "<LOCAL_MEMBER_DIR>\results_fullstack"
```
Setiap run otomatis mencatat `environment_identity` (`group_id`, `member_id`, `machine_id` anonim, `execution_id`, `execution_mode`, `scenario_id`, `repetition`, `dataset_checksum`, `experiment_matrix_checksum`, `execution_timestamp`, `pipeline_version`, `execution_status`) di `run_manifest.json` & `experiment_result.json`.

### Tahap 3 — Konsolidasi Hasil 4 Anggota (`uas-merge.ps1`)
Koordinator mengumpulkan folder output 4 anggota (`member_M1/`, `member_M2/`, `member_M3/`, `member_M4/`) dan menggabungkannya dengan validasi ketat (menolak run duplikat, run hilang, checksum tidak cocok, atau percampuran mode):
```powershell
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-merge.ps1" -GroupId <GRP-0X> -MemberDirs ".\member_M1",".\member_M2",".\member_M3",".\member_M4" -ExpectedDatasetChecksum "<CANON_SHA256_DS_B>"
```
Skrip otomatis:
- Menggabungkan `25` Validation-Boundary runs ke `experiments/results/<GRP-0X>/` + `multi_env_consolidation_manifest.json`
- Menggabungkan `5` Full-Stack runs secara terpisah ke `experiments/results_fullstack/<GRP-0X>/` + `fullstack_run_summary.csv`
- Menjalankan `uas-analyze.ps1` **hanya** terhadap `25` run Validation-Boundary.
