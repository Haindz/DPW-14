# RELEASE NOTES — CampusFlow UAS Data Quality Student Package

- **Versi Paket:** `v1.1.0-uas-multi-env`
- **Tanggal Rilis:** `2026-12-02`
- **Status Paket:** Multi-Environment Group (`30` Runs) & Individual Challenges (`C01–C04`)

---

## 1. Perubahan Utama
1. **Paket Operasional Mahasiswa (`UAS-DATA-QUALITY/`):** Terstruktur `01-ENVIRONMENT` .. `08-REPORTING` untuk bukti kelompok + `INDIVIDUAL-CHALLENGES/` terpisah untuk challenge individu `C01–C04`.
2. **Protokol Multi-Mesin :** `28` mahasiswa (`7` kelompok × `4` anggota `M1..M4`) mengeksekusi alokasi `30` run kelompok (`25` Validation-Boundary + `5` Full-Stack terpisah) pada infrastruktur CampusFlow lokal masing-masing memakai `-MemberId` / `-UseAllocation`, dengan pencatatan `environment_identity` (`12` field provenance anonim).
3. **Konsolidasi Multi-Anggota (`uas-merge.ps1` & `experiments/multi_env.py`):** Menggabungkan hasil 4 mesin anggota menjadi `25` Validation + `5` Full-Stack terpisah, menolak duplikat/checksum berbeda/missing run, serta menjaga statistik Validation-Boundary tidak tercampur Full-Stack.
4. **Individual Challenges & Random Demo (`C01–C04` + `uas-collect-individual.ps1`):** Empat spesifikasi operasional lengkap, template bukti individu, panduan undian 2-tahap dosen, serta rubrik penilaian kelompok & individu terpisah.

---

## 2. Mode Eksekusi Mahasiswa (`30` Runs per Kelompok)
- **`-Mode validation` (`25` runs/kelompok, dibagi `7+6+6+6`):** Menghasilkan statistik utama, tabel, dan grafik kelompok (`uas-analyze.ps1`).
- **`-Mode fullstack` (`5` runs/kelompok, dibagi `2+1+1+1`):** Dijalankan pada container CampusFlow lokal masing-masing anggota untuk membuktikan integrasi E2E (`E0–E4 × 1`) dan dilaporkan terpisah.

---

## 3. Prasyarat Environment (Per Mahasiswa)
- Salinan lokal infrastruktur CampusFlow (`docker-compose.yml`, container `dpw-p14-campusflow`) yang telah diuji pada komputer masing-masing.
- Windows PowerShell (`ExecutionPolicy Bypass`) & Python `>= 3.12` (`pydantic`, `pytest`, `matplotlib`).
- Docker Desktop aktif pada masing-masing komputer untuk slice `-Mode fullstack`, `uas-preflight.ps1 -CheckDocker`, dan Challenge `C02`.

---

## 4. Batasan yang Diketahui (*Known Limitations*)
1. `classifier_accuracy` pada CSV/manifest mengukur akurasi keputusan valid/karantina oleh `BatchValidator`, **bukan** nilai dimensi *Data Accuracy* pada WQS.
2. `BatchValidator` kontrak baris-tunggal belum menangkap seluruh *semantic accuracy fault* pada `E1` serta tidak mendeteksi *consistency fault* (`E3`) maupun *timeliness fault* (`E4`).
3. Lima repetisi per skenario merupakan *repeatability trials* acak dan bukan deret waktu historis kronologis, sehingga `LWQS` dan `QSD` tetap berstatus `NOT_AVAILABLE`.
4. Jika bobot dimensi belum disetujui dosen, `WQS` tetap `BLOCKED_PENDING_LECTURER_APPROVAL`.
5. Pada lingkungan full-stack Docker, jika container `airflow-scheduler` dibuat ulang dari base `apache/airflow:3.4.0`, `dbt` perlu dipasang ulang sekali menggunakan `uv tool install` sesuai instruksi [`INSTRUCTOR-RUNBOOK.md`](file:///D:/Development/DPW/Pertemuan%2014/UAS-DATA-QUALITY/INSTRUCTOR-RUNBOOK.md).

---

## 5. Cara Memeriksa Integritas Paket Sebelum Mulai
1. Salin `config/group_template.json` → `config/group_config.json` lalu isi identitas kelompok.
2. Jalankan preflight dari folder root repository:
   ```powershell
   powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-preflight.ps1"
   ```
3. Pastikan seluruh cek SHA-256 terkunci, Dataset A (`43b9293f...`), dan verifikasi Python tercetak `[PASS]`.
