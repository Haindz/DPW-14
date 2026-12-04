# 🚀 START HERE — PANDUAN OPERASIONAL UAS DATA QUALITY CAMPUSFLOW

> **Target Pengguna:** Kelompok Mahasiswa `GRP-01` s.d. `GRP-07` (`4` mahasiswa per kelompok)  
> **Alur Wajib (10 Langkah Mahasiswa):**  
> `1. START-HERE → 2. Environment Preflight → 3. Verify Dataset A → 4. Generate Dataset B → 5. Verify Dataset B → 6. Run Experiment E0–E4 → 7. Analyze Results → 8. Collect Evidence → 9. Write Final Report → 10. Submit ZIP Evidence Bundle`

---

## 1. Tujuan UAS & Kondisi Infrastruktur
UAS terdiri atas **dua komponen terpisah** bagi **`28` mahasiswa (`7` kelompok × `4` anggota `M1..M4`)**, di mana **setiap mahasiswa menjalankan paket & Docker stack CampusFlow di komputer masing-masing** (bukan satu infrastruktur bersama):
1. **Group Experiment (`30` Runs per Kelompok):** `25` run *Validation-Boundary* (`E0–E4 × 5`, statistik utama) + `5` run *Full-Stack Container* (`E0–E4 × 1`, bukti integrasi E2E terpisah), dibagi ke `M1..M4` memakai [`GROUP-EXECUTION-GUIDE.md`](file:///D:/Development/DPW/Pertemuan%2014/UAS-DATA-QUALITY/GROUP-EXECUTION-GUIDE.md) lalu digabungkan lewat `uas-merge.ps1`.
2. **Individual Challenge (`C01–C04` + Random Demo):** Setiap mahasiswa wajib mencoba sendiri keempat challenge pada folder terpisah `INDIVIDUAL-CHALLENGES/` mengikuti [`INDIVIDUAL-CHALLENGE-GUIDE.md`](file:///D:/Development/DPW/Pertemuan%2014/UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGE-GUIDE.md) dan [`RANDOM-DEMONSTRATION-GUIDE.md`](file:///D:/Development/DPW/Pertemuan%2014/UAS-DATA-QUALITY/RANDOM-DEMONSTRATION-GUIDE.md).

> **Penting:** Anda **tidak** perlu mengubah kode internal di `experiments/`, `BatchValidator`, Airflow DAG, maupun `docker-compose.yml`, dan **dilarang** mencampur statistik Full-Stack dengan Validation-Boundary atau mencampur evidence individu dengan evidence kelompok.

---

## 2. Tahap 1 — Persiapan Lingkungan Lokal & Identifikasi Kelompok
- **Tujuan:** Memastikan infrastruktur CampusFlow lokal di komputer masing-masing siap serta mendaftarkan identitas kelompok.
- **Input:** `config/group_template.json` dan alokasi anggota (`M1..M4` di `templates/group_allocation_template.json`).
- **Tindakan Mahasiswa:**
  1. Buka terminal PowerShell di folder root `Pertemuan 14`.
  2. Ketua kelompok (`M1`) menyalin template konfigurasi dan membagikan `group_config.json` yang sama ke `M2, M3, M4`:
     ```powershell
     Copy-Item "UAS-DATA-QUALITY\config\group_template.json" "UAS-DATA-QUALITY\config\group_config.json"
     ```
  3. Edit `UAS-DATA-QUALITY\config\group_config.json` **hanya pada**:
     - `group_id` (`GRP-01` .. `GRP-07`)
     - `members` (`4` NIM & nama anggota)
     - `dataset_id` (`DS-GRP-01` .. `DS-GRP-07`)
     - `group_date` (tanggal unik kelompok Anda sesuai tabel di `config/uas_locked_matrix.json`)
  4. **Jangan mengubah** `target_records` (`500`) maupun file di `config/uas_locked_matrix.json`.
  5. Sebelum memulai eksperimen pada komputer Anda, lakukan onboarding 8 langkah pada [`PHYSICAL-ONBOARDING-CHECKLIST.md`](file:///D:/Development/DPW/Pertemuan%2014/UAS-DATA-QUALITY/PHYSICAL-ONBOARDING-CHECKLIST.md). Untuk slice **Full-Stack** dan **Challenge C02** pada komputer masing-masing, nyalakan stack lokal existing tanpa rebuild (`docker compose up -d --no-build` / `START-CAMPUSFLOW.bat`). Jangan menjalankan `docker compose down -v`.
- **Output & Bukti:** File `UAS-DATA-QUALITY/config/group_config.json`.
- **Boleh Lanjut Jika:** Identitas kelompok terisi benar dan jadwal giliran environment sesuai.

---

## 3. Tahap 2 — Preflight & Verifikasi Dataset A (Common Control)
- **Tujuan:** Memvalidasi integritas file terkunci dosen, kesiapan Python/paket, dan memverifikasi bahwa **Dataset A** (`500` record kontrol bersama) utuh dan tidak berubah.
- **Input:** `config/group_config.json`, `config/uas_locked_checksums.sha256`, dan `1. Data Source & Ingestion/data/batch/canteen_transactions_seed.csv`.
- **Perintah Mahasiswa:**
  ```powershell
  powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-preflight.ps1"
  ```
  *(Tambahkan `-CheckDocker` bila Anda sedang berada pada sesi Docker aktif.)*
- **Output yang Diharapkan:** Seluruh cek bertanda `[PASS]` (termasuk `500` record Dataset A, `raw_file_sha256: 4c76492c...`, `canonical_records_sha256: 43b9293f...`, dan `25` core runs).
- **Bukti Disimpan:** `01-ENVIRONMENT/preflight_<GRP-0X>.json`.
- **Boleh Lanjut Jika:** Exit code `0` dan status preflight `PASS`.
- **Jika Gagal:** Periksa isi `group_config.json`, atau kembalikan file terkunci jika checksum gagal.

---

## 4. Tahap 3 — Generate & Verifikasi Dataset B (Group-Generated Dataset)
- **Tujuan:** Menghasilkan **1 dataset dasar kelompok (`500` transaksi)** dengan tanggal unik kelompok Anda, lalu memverifikasi skema & mengunci checksum-nya.
- **Input:** `config/group_config.json` (`group_id`, `dataset_id`, `group_date`, `target_records = 500`).
- **Perintah Mahasiswa:**
  ```powershell
  powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-generate-data.ps1"
  ```
  > **Catatan Teknis:** Generator memakai kontrak `generate_csv.py --records 500 --date <group_date> --seed <generation_seed>` yang bersifat deterministik dan menghasilkan manifest SHA-256 lengkap. Dataset dibuat **1 kali saja** per kelompok — **jangan** generate ulang pada tiap repetisi!
- **Output yang Diharapkan:** File CSV 500 baris valid (`0 quarantined`), `500` unique `transaction_id`, dan manifest JSON berisi `output_checksum` SHA-256.
- **Bukti Disimpan:**
  - `01-ENVIRONMENT/generated/<GRP-0X>/<GRP-0X>_<DS-GRP-0X>.csv`
  - `01-ENVIRONMENT/generated/<GRP-0X>/<GRP-0X>_dataset_manifest.json`
- **Boleh Lanjut Jika:** Script mencetak `[PASS] Verified 500 records (0 errors)`.
- **Jika Gagal:** Periksa format `group_date` (`YYYY-MM-DD`) pada `group_config.json`.

---

## 5. Tahap 4 — Menjalankan Eksperimen E0–E4 & Lima Repetisi
- **Tujuan:** Menjalankan kelima kondisi eksperimen (`E0`–`E4`), masing-masing **5 repetisi** (`25` run total) di atas dataset dasar kelompok yang sama tanpa mengubah fault profile atau ground truth.

| Kode | Skenario | Deskripsi Singkat | Folder Bukti |
| :---: | :--- | :--- | :--- |
| **E0** | Baseline | Data normal tanpa kesalahan (`0%` fault) | `02-BASELINE/` |
| **E1** | Accuracy | Kesalahan nilai total, harga katalog, item asing, qty, enum (`15%`) | `03-ACCURACY/` |
| **E2** | Completeness | *Missing field* (key hilang), *missing value* (`null`/`""`), *record omission* (`15%`) | `04-COMPLETENESS/` |
| **E3** | Consistency | Konflik nama stan/jurusan/menu & duplikasi `transaction_id` (`15%`) | `05-CONSISTENCY/` |
| **E4** | Timeliness | Keterlambatan kedatangan simulasi > SLA, event masa depan, beda tanggal TXN (`15%`) | `06-TIMELINESS/` |

- **Perintah Mahasiswa (Sesuai Alokasi `M1..M4` pada Mesin Lokal Sendiri):**
  ```powershell
  # 1. Cek rencana slice anggota pada komputer Anda (Dry-Run)
  powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-run.ps1" -GroupId GRP-01 -MemberId M1 -UseAllocation -Mode validation -DryRun

  # 2. Jalankan slice Validation-Boundary anggota Anda ke folder terpisah member
  powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-run.ps1" -GroupId GRP-01 -MemberId M1 -UseAllocation -Mode validation -OutputRoot "member_M1\results"

  # 3. Jalankan slice Full-Stack anggota Anda (1-2 run, pastikan Docker lokal aktif)
  powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-run.ps1" -GroupId GRP-01 -MemberId M1 -UseAllocation -Mode fullstack -OutputRoot "member_M1\results_fullstack"

  # 4. Jika terhenti di tengah jalan, lanjutkan aman tanpa menimpa run sukses:
  powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-run.ps1" -GroupId GRP-01 -MemberId M1 -UseAllocation -Resume
  ```
  > **Catatan Mode & Pembagian 30 Run :** Setiap kelompok menjalankan **`25` run `-Mode validation`** + **`5` run `-Mode fullstack`** terpisah (`1` per skenario) melintasi 4 komputer anggota (`M1..M4`), lalu digabungkan lewat `uas-merge.ps1`. Lihat rincian lengkap di [`GROUP-EXECUTION-GUIDE.md`](file:///D:/Development/DPW/Pertemuan%2014/UAS-DATA-QUALITY/GROUP-EXECUTION-GUIDE.md) — **jangan** menggabungkan hasil Full-Stack ke perhitungan mean/std Validation-Boundary.
- **Aturan 5 Repetisi:**
  - Gunakan dataset dasar `DS-GRP-0X` yang sama di seluruh anggota dan seluruh repetisi (jangan regenerate Dataset B dengan seed berbeda!).
  - Seed *fault injection* berbeda secara otomatis di setiap `(group_id, scenario_id, run_number)`.
  - Simpan output dan catat 1 log observasi (`templates/observation_log_template.md`) per skenario pada folder `02-BASELINE/` s.d. `06-TIMELINESS/`.
- **Boleh Lanjut Jika:** `uas-merge.ps1` melaporkan `25` Validation + `5` Full-Stack lengkap (`evaluation_valid = true`, `conservation_valid = true`).
- **Jika Gagal:** Jangan menjalankan ulang secara paralel di mesin yang sama atau mereset Docker volume (`docker compose down -v`); catat error pada `observation_log` lalu gunakan `-Resume`.

---

## 6. Tahap 5 — Analisis Hasil, Statistik 5-Repetisi & Quality Score
- **Tujuan:** Memvalidasi kelengkapan run, menghitung statistik 5 repetisi (`mean`, `std`, `min`, `max`, `median`), mengevaluasi status **WQS / LWQS / QSD**, dan menghasilkan grafik valid.
- **Perintah Mahasiswa:**
  ```powershell
  powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-analyze.ps1" -GroupId GRP-01
  ```
- **Output & Bukti Disimpan:** `07-QUALITY-SCORE/<GRP-0X>/` (`scenario_statistics.csv`, `quality_score_results.json`, `quality_score_summary.csv`, `score_manifest.json`, dan grafik `.png` + data `.csv/.json` di `figures/`).
- **Catatan Kejujuran Metodologis:** Jika bobot/parameter atau deret waktu historis belum disetujui dosen, `uas-analyze.ps1` menandai `WQS` sebagai `BLOCKED_PENDING_LECTURER_APPROVAL` dan `LWQS/QSD` sebagai `NOT_AVAILABLE` tanpa membuat skor fiktif atau grafik dummy.

---

## 7. Tahap 6 — Pengumpulan Evidence, Laporan Akhir & Submission Checklist
- **Tujuan:** Menyusun laporan akhir kelompok memakai data aktual dan mengemas seluruh bukti beserta manifest provenance ke `submissions/`.
- **Tindakan Mahasiswa:**
  1. Salin `templates/final_report_template.md` ke `08-REPORTING/Laporan_Akhir_<GRP-0X>.md` lalu isi seluruh bagian 1–10 dengan angka dan status aktual kelompok Anda.
  2. Jalankan pemeriksaan kelengkapan & pengemasan submission:
     ```powershell
     powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-collect.ps1" -GroupId GRP-01
     ```
- **Submission Checklist (Rincian Lengkap di [`SUBMISSION-CHECKLIST.md`](file:///D:/Development/DPW/Pertemuan%2014/UAS-DATA-QUALITY/SUBMISSION-CHECKLIST.md)):**
  - [ ] `config/group_config.json` terisi (`4` anggota) & lolos preflight (`01-ENVIRONMENT/preflight_<GRP-0X>.json`).
  - [ ] Dataset B CSV + manifest SHA-256 tersimpan di `01-ENVIRONMENT/generated/<GRP-0X>/`.
  - [ ] Bukti lengkap `25` run (`run_01` s.d. `run_05` per skenario) + `observation_log.md` tersimpan pada `02-BASELINE/` s.d. `06-TIMELINESS/`.
  - [ ] Output agregasi, manifest skor, & grafik valid tersimpan di `07-QUALITY-SCORE/<GRP-0X>/`.
  - [ ] Laporan akhir tersimpan di `08-REPORTING/Laporan_Akhir_<GRP-0X>.md`.
  - [ ] Arsip `submissions/<GRP-0X>_UAS_BUNDLE.zip` dan `.sha256` berhasil dibuat tanpa menyertakan `.env` atau password.
