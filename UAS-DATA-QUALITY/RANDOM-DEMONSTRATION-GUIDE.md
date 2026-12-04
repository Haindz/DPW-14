# RANDOM INDIVIDUAL DEMONSTRATION GUIDE (Work Package E)

> **Prinsip:** Setiap dari `28` mahasiswa telah mengerjakan keempat challenge (`C01–C04`) di infrastrukturnya sendiri dan **tidak mengetahui** challenge mana yang akan diundi hingga momen demonstrasi dimulai.

---

## 1. Mekanisme Undian Dua Tahap (Transparan & Terbuka)

1. **Tahap 1 — Undian Mahasiswa:** Dosen memilih secara acak **1 mahasiswa** dari kelas (misalnya menggunakan skrip PowerShell acak di layar dosen):
   ```powershell
   $pool = @("GRP-01:M1","GRP-01:M2",...) # 28 slot Student ID / Group:Member
   $pickedStudent = $pool | Get-Random
   $pickedChallenge = @("C01-FAULT-DIAGNOSIS","C02-PIPELINE-RECOVERY","C03-DATA-QUALITY-TRADEOFF","C04-REPRODUCIBILITY") | Get-Random
   Write-Host "TERPILIH => Student=$pickedStudent | Challenge=$pickedChallenge"
   ```
2. **Tahap 2 — Undian Challenge (`C01–C04`):** Baru diumumkan **setelah** mahasiswa terpilih berada di depan environment CampusFlow miliknya agar keaslian pengerjaan mandiri tetap terjaga.

---

## 2. Alur Eksekusi Sesi Demonstrasi (`5–8 Menit per Mahasiswa`)

1. Dosen mengumumkan **Student ID** terpilih (hindari menayangkan data pribadi sensitif secara publik; gunakan NIM/kode member kelompok).
2. Mahasiswa membuka environment CampusFlow lokal miliknya beserta folder `UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/`.
3. Dosen mengumumkan **Selected Challenge (`C01 | C02 | C03 | C04`)** yang terundi.
4. Mahasiswa mendemonstrasikan bukti aktual & menjalankan langkah verifikasi/operasi kunci di layar.
5. Mahasiswa menjelaskan alur teknis, expected vs actual result, dan bukti yang ditunjukkan.
6. Dosen mengajukan 2–3 pertanyaan lanjutan dari **Bank Pertanyaan Pengujian**.
7. Dosen mencatat hasil ke **Lembar Penilaian Demonstrasi Individu** (`ASSESSMENT-RUBRIC.md`).

---

## 3. Bank Pertanyaan Pengujian (Non-Definisi)

Setiap pertanyaan wajib menguji tindakan aktual, alasan teknis, ekspektasi, fakta teramati, bukti konkret, dan risiko bila diabaikan:

### C01 — Fault Diagnosis
- Langkah apa yang Anda jalankan untuk menginspeksi fault `E1` vs `E3`, dan mengapa hal tersebut perlu diperiksa?
- Apa yang diharapkan dari validator pada `E3`, apa yang terjadi sebenarnya (`FN`), dan file log/JSON mana yang membuktikannya?
- Apa konsekuensinya pada warehouse jika `duplicate_conflict` atau `semantic mismatch` terus dibiarkan lolos?

### C02 — Pipeline Recovery
- Kondisi awal apa yang Anda periksa sebelum memulihkan pipeline, dan mengapa Anda memilih `--resume` ketimbang `-Force` atau `down -v`?
- Tunjukkan bukti pada `group_execution_summary.json` / Postgres bahwa run yang gagal pulih sedangkan run sebelumnya dan `warehouse_db` (`238` rows) tidak rusak.
- Apa risikonya jika seseorang menjalankan `docker compose down -v` saat troubleshooting?

### C03 — Data Quality Trade-Off
- Mengapa dalam `E2` satu repetisi bisa berstatus `VALID` sementara repetisi lain `INVALID` terhadap gerbang `10%`, padahal profil fault sama-sama `15%`?
- Buktikan dari `experiment_summary.csv` bagaimana angka `quarantine_rate` dan `completeness_rate` saling memengaruhi.
- Apa konsekuensi bisnis jika operator menurunkan threshold terlalu rendah (`1%`) vs menaikkannya terlalu tinggi (`30%`)?

### C04 — Reproducibility
- Mengapa keempat komputer di kelompok Anda harus menghasilkan `canonical_records_sha256` yang sama persis?
- Tunjukkan perbandingan langsung `run_seedA_1` vs `run_seedA_2` vs `run_seedB` dan jelaskan perbedaan `generation_seed` dengan `fault_injection_seed`.
- Apa konsekuensinya pada eksperimen `E0–E4` jika satu anggota membangkitkan ulang Dataset B memakai seed berbeda?

---

## 4. Format Pencatatan Sesi Demonstrasi (Privacy-Safe)

| Timestamp UTC | Student ID (NIM/Slot) | Group ID | Selected Challenge | Demo Status | Skor Rubrik (1–4) | Catatan Singkat Dosen |
| :--- | :--- | :---: | :--- | :---: | :---: | :--- |
| `<YYYY-MM-DDTHH:MM:SSZ>` | `<NIM / M#>` | `<GRP-0X>` | `<C01..C04>` | `<COMPLETED / ABSENT / FAIL>` | `<1..4>` | `<Ringkas berbasis bukti>` |
