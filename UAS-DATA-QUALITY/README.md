# 🎓 UAS DATA QUALITY EXPERIMENT — CAMPUSFLOW

Paket ini merupakan **antarmuka operasional resmi mahasiswa** untuk melaksanakan UAS Data Quality Experiment pada platform **CampusFlow** (`dpw-p14-campusflow`).

---

## 1. Hubungan Paket Mahasiswa dengan `experiments/`

- **`UAS-DATA-QUALITY/`** hanya menyimpan panduan, konfigurasi kelompok, template laporan, script wrapper PowerShell, dan folder bukti output mahasiswa.
- Seluruh mesin eksperimen inti (*fault injector*, *ground truth evaluator*, *experiment matrix*, dan *result collector*) tetap berada di folder **[experiments/](file:///D:/Development/DPW/Pertemuan%2014/experiments/__init__.py)** dan **tidak diduplikasi** ke folder ini.
- Mahasiswa **dilarang** mengubah kode internal di `experiments/`, `1. Data Source & Ingestion/`, `2. Processing & Storage/`, `3. Orchestration & Monitoring/`, maupun `docker-compose.yml`.

---

## 2. Struktur Direktori

| Folder / File | Fungsi |
| :--- | :--- |
| `START-HERE.md` | Panduan langkah demi langkah (wajib dibaca pertama kali). |
| `PHYSICAL-ONBOARDING-CHECKLIST.md` | Onboarding 8 langkah komputer mahasiswa (`READY` / `READY_WITH_LIMITATION` / `NOT_READY`). |
| `GROUP-EXECUTION-GUIDE.md` | Protokol 30 run kelompok (`25` Validation + `5` Full-Stack) lintas 4 mesin `M1..M4`. |
| `INDIVIDUAL-CHALLENGE-GUIDE.md` | Panduan wajib individual `C01–C04` dan bukti terpisah `INDIVIDUAL-CHALLENGES/`. |
| `RANDOM-DEMONSTRATION-GUIDE.md` | Mekanisme undian 2-tahap dan bank pertanyaan demonstrasi individu. |
| `ASSESSMENT-RUBRIC.md` | Rubrik terpisah Group Experiment & Individual Challenge (skala 1–4). |
| `SUBMISSION-CHECKLIST.md` | Daftar periksa kelengkapan bundle kelompok dan bundle individu. |
| `RELEASE-NOTES.md` | Versi paket rilis, arsitektur multi-mesin, prasyarat, & batasan yang diketahui. |
| `INSTRUCTOR-RUNBOOK.md` | Runbook operasional dosen/asisten (infrastruktur individual, dbt check, demo acak). |
| `instructor-pack/` | Paket formulir/tracker dosen (`UAS-EXECUTION-CHECKLIST`, `GROUP-EXECUTION-TRACKER`, `INDIVIDUAL-READINESS-TRACKER`, `LECTURER-DECISION-RECORD`, `RANDOM-DEMONSTRATION-RECORD`, `UAS-FINAL-SUBMISSION-REGISTER`). |
| `challenges/` | Spesifikasi teknis `C01-FAULT-DIAGNOSIS.md` s.d. `C04-REPRODUCIBILITY.md`. |
| `INDIVIDUAL-CHALLENGES/` | Folder terisolasi tempat menyimpan bukti individu `C01–C04`. |
| `config/` | Konfigurasi kelompok (`group_template.json` → `group_config.json`) dan matriks terkunci dosen (`uas_locked_matrix.json`, `uas_locked_checksums.sha256`). |
| `scripts/` | Wrapper PowerShell (`uas-preflight.ps1`, `uas-generate-data.ps1`, `uas-run.ps1`, `uas-merge.ps1`, `uas-analyze.ps1`, `uas-collect.ps1`, `uas-collect-individual.ps1`). |
| `templates/` | Template log observasi, manifest dataset, dan laporan akhir. |
| `01-ENVIRONMENT/` | Bukti preflight environment, verifikasi Dataset A, dan Dataset B kelompok. |
| `02-BASELINE/` | Artefak & log observasi skenario **E0** (Baseline, 5 repetisi). |
| `03-ACCURACY/` | Artefak & log observasi skenario **E1** (Accuracy, 5 repetisi). |
| `04-COMPLETENESS/` | Artefak & log observasi skenario **E2** (Completeness, 5 repetisi). |
| `05-CONSISTENCY/` | Artefak & log observasi skenario **E3** (Consistency, 5 repetisi). |
| `06-TIMELINESS/` | Artefak & log observasi skenario **E4** (Timeliness, 5 repetisi). |
| `07-QUALITY-SCORE/` | Tabel & grafik perhitungan **WQS, LWQS, QSD** (integrasi Task 8.4.3). |
| `08-REPORTING/` | Laporan akhir eksperimen kelompok. |
| `submissions/` | Arsip ZIP submission final + file checksum `.sha256`. |

---

## 3. Dataset A vs Dataset B

1. **Dataset A — Common Control (`DS-CTRL-500`):**
   - Lokasi: `1. Data Source & Ingestion/data/batch/canteen_transactions_seed.csv` (`500` record, tanggal `2026-11-21`).
   - Bersifat **READ-ONLY** dan menjadi patokan verifikasi awal bagi seluruh 7 kelompok.
2. **Dataset B — Group-Generated Dataset (`DS-GRP-01` .. `DS-GRP-07`):**
   - Dibangkitkan 1 kali per kelompok menggunakan `uas-generate-data.ps1` (`500` record dengan `group_date` unik per kelompok).
   - Identitas dan checksum SHA-256 dicatat di manifest dan digunakan tetap across 25 run (`E0–E4 × 5 repetisi`).

---

## 4. Ringkasan Skenario E0–E4

| Kode | Dimensi | Target Fault Rate | Fokus Uji |
| :---: | :--- | :---: | :--- |
| **E0** | Baseline | `0%` | Kondisi normal tanpa kesalahan (uji *false positive* & TNR). |
| **E1** | Accuracy | `15%` | Total aritmetika salah, harga menu salah, item asing, qty & enum tidak valid. |
| **E2** | Completeness | `15%` | Key field dihapus (*missing field*), nilai `null`/kosong (*missing value*), & baris hilang (*omission*). |
| **E3** | Consistency | `15%` | Ketidakcocokan nama stan/jurusan/menu dan duplikasi `transaction_id`. |
| **E4** | Timeliness | `15%` | Simulated arrival delay melewati SLA (`24` jam), future timestamp, & beda tanggal TXN. |

---

## 5. Ketentuan Lingkungan Individual (`28` Mahasiswa / `4` Mesin per Kelompok)

- Setiap mahasiswa memakai **salinan infrastruktur CampusFlow miliknya sendiri** di komputernya masing-masing (`7` kelompok × `4` anggota = `28` lingkungan lokal terpisah).
- **Group Experiment (`30` Runs):** `25` Validation-Boundary + `5` Full-Stack dijalankan terdistribusi oleh `M1..M4` di mesin masing-masing menggunakan **satu Dataset B kelompok yang identik** (`uas-merge.ps1` menolak checksum berbeda, duplikat, atau pencampuran mode).
- **Individual Challenge (`C01–C04`):** Wajib dicoba mandiri oleh setiap mahasiswa pada folder `INDIVIDUAL-CHALLENGES/` (terpisah dari folder kelompok) sebagai kesiapan *Random Individual Demonstration*.
- **Dilarang keras** menjalankan perintah destruktif (`docker compose down -v`, `docker volume rm`), mengubah `BatchValidator`, atau menimpa hasil historis `GRP-01`.
- Tidak ada kredensial atau rahasia sistem yang disimpan di dalam folder `UAS-DATA-QUALITY/`.

---

## 6. FAQ & Troubleshooting Dasar

- **`uas-preflight.ps1` gagal dengan error *"Konfigurasi kelompok tidak ditemukan"*?**  
  Salin `config/group_template.json` menjadi `config/group_config.json` lalu isi `group_id` dan daftar anggota.
- **`uas-preflight.ps1` gagal karena *"Hash mismatch"*?**  
  File `uas_locked_matrix.json`, `experiment_matrix.json`, atau Dataset A berubah. Kembalikan file tersebut ke versi asli dari repositori dosen.
- **Kapan menggunakan `-Mode validation` vs `-Mode fullstack`?**  
  `-Mode validation` (`25` runs/kelompok) menghasilkan statistik utama, tabel, dan grafik kelompok. `-Mode fullstack` (`5` runs/kelompok, `E0–E4 × 1`) dijalankan di mesin anggota sesuai alokasi menggunakan container lokal aktif (`uas-preflight.ps1 -CheckDocker`) dan **dilaporkan terpisah** tanpa dicampur ke statistik Validation-Boundary.
- **Bagaimana jika salah satu run gagal di tengah jalan?**  
  Jalankan ulang `uas-run.ps1 -GroupId <GRP-0X> -Resume` — run yang sudah `COMPLETED` tidak ditimpa, dan hanya run yang gagal atau belum dijalankan yang diproses.
- **Mengapa `07-QUALITY-SCORE/` menandai `WQS` sebagai `BLOCKED_PENDING_LECTURER_APPROVAL` atau `LWQS/QSD` sebagai `NOT_AVAILABLE`?**  
  Skrip `uas-analyze.ps1` (Task 8.4.3) menghasilkan statistik 5-repetisi (`scenario_statistics.csv`), grafik valid, dan `score_manifest.json` penuh; namun angka komposit `WQS` tidak dihitung sebelum bobot resmi disetujui dosen, dan `LWQS/QSD` membutuhkan deret waktu historis kronologis (bukan 5 pengulangan acak pada hari yang sama). Jangan mengisi angka skor dummy.
