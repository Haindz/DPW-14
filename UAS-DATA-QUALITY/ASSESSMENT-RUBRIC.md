# ASSESSMENT RUBRIC — UAS DATA QUALITY CAMPUSFLOW (Task 9.0)

> **Prinsip Tata Kelola Nilai:** Nilai **Group Experiment** dan **Individual Challenge** dinilai dengan dua rubrik **terpisah**. Nilai kelompok yang baik **tidak otomatis** menandakan kompetensi individu. Usulan bobot akhir bersifat **rekomendasi** dan memerlukan persetujuan eksplisit dosen.

---

## 1. Rubrik A — Group Experiment (30 Runs + Konsolidasi Kelompok)

| Kriteria | Bobot Usulan* | Indikator Penilaian Terukur |
| :--- | :---: | :--- |
| **1. Ketepatan Eksekusi Eksperimen (`30` Runs)** | `25%` | Terpenuhi `25` Validation-Boundary (`E0–E4 × 5`) + `5` Full-Stack (`E0–E4 × 1`) secara terpisah (`modes_strictly_separated_in_statistics = true`), status `COMPLETED`, `conservation_valid = true`. |
| **2. Konsistensi Dataset & Provenance Multi-Mesin** | `20%` | Satu `Dataset B` identik di `4` mesin (`dataset_checksum` konsisten), pembagian operator `M1–M4` jelas, tiap run mencatat `environment_identity` tanpa duplikasi atau overwrite historis. |
| **3. Kelengkapan & Integritas Evidence** | `20%` | Seluruh folder `01-ENVIRONMENT` .. `08-REPORTING` lengkap, bundle ZIP valid (`uas-collect.ps1` lolos) dan `.sha256` cocok tanpa memodifikasi Dataset A atau matrix terkunci. |
| **4. Kualitas Analisis Hasil & Statistik** | `20%` | Menggunakan Validation-Boundary sebagai statistik utama, menyajikan Full-Stack secara terpisah, menjaga `N/A` tetap `N/A`, serta tidak mencampur `classifier_accuracy` dengan *Data Accuracy* maupun mengarang WQS/LWQS/QSD. |
| **5. Ketepatan Kesimpulan & Pengungkapan Batasan** | `15%` | Menjelaskan secara akurat celah deteksi `E1/E3/E4`, perilaku gerbang `10%` pada `E2`, deduplikasi Spark vs konflik relasional, dan batasan `dbt test PASS`. |

---

## 2. Rubrik B — Individual Challenge (`C01–C04` & Random Demonstration, Skala `1–4`)

| Level | Definisi Umum |
| :---: | :--- |
| **4 — Excellent** | Mampu menjalankan, menjelaskan, dan membuktikan proses secara mandiri dengan tepat beserta dampak bisnis/teknisnya. |
| **3 — Good** | Mampu menjalankan dan menjelaskan sebagian besar proses secara tepat dengan sedikit arahan. |
| **2 — Developing** | Memahami sebagian konsep/proses namun masih memerlukan banyak arahan dan pembuktian artefak masih lemah. |
| **1 — Needs Improvement** | Tidak mampu menunjukkan proses, bukti aktual, atau menjelaskan hasil eksekusi secara memadai. |

### Indikator Terukur (5 Aspek Utama per Challenge)

| Aspek Penilaian | Level 4 (Excellent) | Level 3 (Good) | Level 2 (Developing) | Level 1 (Needs Improvement) |
| :--- | :--- | :--- | :--- | :--- |
| **1. Operational Execution** | Menjalankan perintah di environment lokal sendiri dengan bersih, terisolasi, & tanpa error | Menjalankan perintah utama benar dengan sedikit koreksi path/flag | Membutuhkan bimbingan langkah demi langkah agar perintah berjalan | Tidak mampu menjalankan skrip/perintah challenge |
| **2. Technical Understanding** | Memahami akurat komponen terdampak (Airflow, Spark, BatchValidator, MinIO, Postgres) & alasan desainnya | Memahami peran komponen utama namun kurang detail pada keterkaitan antar-layer | Pemahaman bersifat hafalan atau tertukar antar-komponen | Penjelasan teknis keliru atau tidak relevan |
| **3. Diagnosis & Reasoning** | Menalar tepat *expected vs actual*, akar masalah (`FN`, threshold `10%`, determinisme), dan konsekuensi hilir | Mengidentifikasi akar masalah utama meski analisis dampak masih umum | Hanya menyebut gejala error tanpa menghubungkan ke penyebab teknis | Tidak mampu mendiagnosis atau hanya menebak |
| **4. Evidence Interpretation** | Membaca langsung angka, log, manifest, dan SHA-256 aktual tanpa fabrikasi atau salah tafsir `N/A` | Membaca metrik utama dengan benar meski perlu bantuan mencari beberapa field | Kesulitan mencocokkan metrik dengan file sumber JSON/CSV/log | Tidak ada bukti valid atau menyalahartikan angka |
| **5. Communication & Explanation** | Menjelaskan runtut, jujur sesuai bukti, & menjawab pertanyaan lanjutan dosen dengan meyakinkan | Menjelaskan cukup jelas namun sesekali membutuhkan klarifikasi | Penjelasan terputus-putus & kurang didukung argumen berbasis bukti | Tidak mampu menjelaskan hasil pekerjaan sendiri |

---

## 3. Lembar Penilaian Dosen (Isian Sesi Demonstrasi / Audit)

- **Tanggal Sesi:** `<YYYY-MM-DD>` | **Dosen / Asisten:** `<Nama>`
- **Student ID:** `<NIM>` | **Group ID / Member Slot:** `<GRP-0X / M#>`
- **Challenge Terundi:** `<C01 | C02 | C03 | C04>` | **Demo Status:** `<COMPLETED / RETEST / FAIL>`

| Aspek Individu | Skor (`1–4`) | Bukti / Catatan Singkat Observasi |
| :--- | :---: | :--- |
| 1. Operational Execution | `<1..4>` | `<...>` |
| 2. Technical Understanding | `<1..4>` | `<...>` |
| 3. Diagnosis & Reasoning | `<1..4>` | `<...>` |
| 4. Evidence Interpretation | `<1..4>` | `<...>` |
| 5. Communication & Explanation | `<1..4>` | `<...>` |
| **Rata-rata Skor Individu (1–4)** | **`<...>`** | *(Kelengkapan folder `INDIVIDUAL-CHALLENGES/` C01–C04: `<COMPLETE/INCOMPLETE>`)* |

### Rekomendasi Skema Pembobotan Akhir *(PENDING_LECTURER_APPROVAL)*
> **Status:** Pilihan di bawah hanyalah rekomendasi rancangan; silakan dosen pilih/tetapkan secara resmi sebelum konversi nilai akhir:
> - **Opsi A (Seimbang 50/50):** `50%` Group Experiment + `50%` Individual Challenge (`C01–C04` + Random Demo)
> - **Opsi B (Individual-Dominant 40/60):** `40%` Group Experiment + `60%` Individual Challenge (direkomendasikan apabila evaluasi kemampuan operator mandiri diprioritaskan)
