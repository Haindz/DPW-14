# Konfigurasi Paket UAS Mahasiswa (`config/`)

Folder ini berisi konfigurasi identitas kelompok yang boleh disesuaikan mahasiswa dan konfigurasi matriks eksperimen yang dikunci oleh dosen.

---

## 1. File di Dalam `config/`

| File | Sifat | Fungsi |
| :--- | :---: | :--- |
| `group_template.json` | **Template (Salin ke `group_config.json`)** | Contoh konfigurasi untuk `GRP-01` yang disalin menjadi `config/group_config.json`. |
| `uas_locked_matrix.json` | **READ-ONLY (Terkunci)** | Matriks resmi dosen (`E0`–`E4`, `5` repetisi = `25` core runs, fault profiles, dan checksum Dataset A). |
| `uas_locked_checksums.sha256` | **READ-ONLY (Terkunci)** | Daftar hash SHA-256 resmi untuk mendeteksi perubahan tidak sah pada konfigurasi inti & Dataset A. |

---

## 2. Cara Menyalin & Mengatur Konfigurasi Kelompok (`GRP-01` .. `GRP-07`)

1. Salin `config/group_template.json` menjadi `config/group_config.json`:
   ```powershell
   Copy-Item "UAS-DATA-QUALITY\config\group_template.json" "UAS-DATA-QUALITY\config\group_config.json"
   ```
2. Buka `config/group_config.json` dan edit **HANYA** field berikut:
   - `group_id`: isi sesuai kelompok (`"GRP-01"` s.d. `"GRP-07"`).
   - `members`: isi NIM dan nama lengkap ke-4 anggota kelompok.
   - `dataset_id`: beri nama `"DS-GRP-01"` s.d. `"DS-GRP-07"` sesuai `group_id`.
   - `group_date`: gunakan tanggal unik per kelompok sesuai jadwal pelaksanaan UAS (contoh di `uas_locked_matrix.json`: `GRP-01` = `2026-11-22`, ..., `GRP-07` = `2026-11-28`, atau tanggal sesuai instruksi dosen).
   - `generation_seed`: isi angka seed deterministik kelompok Anda (contoh: `202601` untuk `GRP-01`, `202602` untuk `GRP-02`, dst. — **terpisah** dari *fault injection seed*).
3. **JANGAN MENGUBAH:**
   - `target_records` (`500`)
   - `uas_locked_matrix.json` dan `uas_locked_checksums.sha256`

---

## 3. Pemetaan `uas_locked_matrix.json` vs `experiments/configs/experiment_matrix.json`

| Aspek | `uas_locked_matrix.json` (Student View) | `experiments/configs/experiment_matrix.json` (Core Engine) |
| :--- | :--- | :--- |
| **Struktur Skenario** | Array tunggal `scenarios` berisi 5 kondisi inti (`E0`–`E4`) | Dipisah menjadi blok `baseline` (`SCN-E0-BASE`), `instructor_standard` (`SCN-E1-ACC`..`E4`), `instructor_combined`, dan `student_variations` |
| **Scope Default Mahasiswa** | Hanya 5 kondisi inti × 5 repetisi = `25` core runs | Pemanggilan default `build_run_configs_for_group()` mengembalikan tepat `25` core runs yang sama |
| **Fault Profiles & Rate** | `CLEAN_BASELINE` (0%), `E1_ACCURACY` (15%), `E2_COMPLETENESS` (15%), `E3_CONSISTENCY` (15%), `E4_TIMELINESS` (15%) | Terpetakan langsung ke `DEFAULT_FAULT_PROFILES` pada `experiments/fault_injector.py` |
| **Integritas** | Diverifikasi terhadap `source_matrix_sha256` + `uas_locked_checksums.sha256` | Diverifikasi terhadap `cf06ec77...` di `uas_locked_checksums.sha256` |
