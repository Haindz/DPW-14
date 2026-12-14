# C02 — PIPELINE RECOVERY
## Controlled Pipeline Inspection, Failure Recovery & Resume Verification

**NIM:** 3324600003
**Nama:** Christine Aulina Anugrah
**Tanggal Pengerjaan:** 14 Desember 2026
**Group:** GRP-03
**Member:** M4

## 1. Tujuan

Melakukan pemeriksaan infrastruktur CampusFlow, menjalankan eksperimen validasi secara terkontrol, melakukan prosedur simulasi kehilangan manifest pada salah satu run, dan mengevaluasi pemulihan eksekusi menggunakan mekanisme `--resume` tanpa mengulang run yang telah selesai.

## 2. Pemeriksaan Awal Lingkungan

Preflight berhasil dengan klasifikasi mesin `READY`.

Hasil pemeriksaan:
- Docker CampusFlow: 13 container aktif.
- Airflow API: tersedia.
- dbt runtime: tersedia pada airflow-scheduler.
- Database eksperimen `warehouse_exp_db`: dapat diakses.
- Dataset A: 500 records dan integritas checksum sesuai.
- Ruang disk drive C: 87,27 GB.

Instalasi dbt tidak diperlukan karena runtime sudah tersedia.

## 3. Persiapan Dataset

Dataset B asli memiliki perbedaan line ending Windows CRLF terhadap manifest yang menggunakan LF. Akibatnya, raw SHA-256 file asli tidak cocok dengan manifest.

Untuk menjaga file asli tetap utuh, dibuat salinan dengan line ending LF pada:

`work/input/GRP-03_DS-GRP-03.csv`

Hasil verifikasi salinan:
- Jumlah data: 500 records.
- Raw SHA-256: `1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889`
- Canonical SHA-256: `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64`

Kedua checksum sesuai dengan manifest. Dataset asli dan manifest tidak diubah.

## 4. Eksekusi Awal

Eksperimen dijalankan menggunakan skenario E0 dengan mode `validation` dan lima repetisi.

Hasil:
- Planned runs: 5.
- Completed runs: 5.
- Failed runs: 0.
- Dataset immutable: True.
- Setiap run memproses 500 records.
- Conservation dan evaluation validation: True.

Seluruh hasil tersimpan pada direktori `work/GRP-03/SCN-E0-BASE/`.

## 5. Simulasi Interupsi dan Recovery

Prosedur simulasi yang dicatat adalah penghapusan hanya file `run_manifest.json` pada `run_04`, sementara artefak lainnya dipertahankan. Namun, tidak tersedia log atau artefak pendukung yang merekam langkah penghapusan tersebut. Oleh karena itu, penghapusan manifest tidak dapat dinyatakan terbukti secara independen.

Selanjutnya, perintah eksperimen yang sama dijalankan kembali dengan opsi `--resume`.

Hasil recovery berdasarkan `group_execution_summary.json`:

| Run | Status |
|---|---|
| run_01 | SKIPPED_ALREADY_COMPLETED |
| run_02 | SKIPPED_ALREADY_COMPLETED |
| run_03 | SKIPPED_ALREADY_COMPLETED |
| run_04 | COMPLETED |
| run_05 | SKIPPED_ALREADY_COMPLETED |

Run_04 tercatat `COMPLETED` dan dieksekusi ulang dengan waktu eksekusi baru; empat run lainnya tidak dieksekusi ulang dan tercatat `SKIPPED_ALREADY_COMPLETED`. Berdasarkan artefak yang tersedia, recovery dinilai **LIMITED PASS**: eksekusi ulang run_04 terbukti, sedangkan langkah penghapusan manifest sebelum resume tidak terdokumentasi.

Hasil akhir:
- Completed runs: 5.
- Failed runs: 0.
- Overall status: COMPLETED.
- Dataset immutability: True.

## 6. Pemeriksaan Pasca-Recovery

Hasil pemeriksaan infrastruktur:
- 13 container CampusFlow aktif.
- Airflow Web UI menghasilkan HTTP 200.
- Airflow monitoring endpoint `/api/v2/monitor/health` menghasilkan HTTP 200.
- Metadatabase, scheduler, triggerer, dan DAG processor berstatus healthy.

Endpoint `/health` dan `/api/v1/health` menghasilkan HTTP 404. Namun, endpoint monitoring Airflow 3 berhasil memberikan status kesehatan seluruh komponen.

### Pemeriksaan Database

Ringkasan pemeriksaan read-only yang dicatat dalam laporan adalah sebagai berikut. Angka pada tabel tidak didukung oleh artefak query atau snapshot mentah yang tersimpan di C02.

| Database | Tabel | Jumlah Baris |
|---|---|---:|
| warehouse_db | staging.stg_canteen_transactions | 91 |
| warehouse_db | gold.fct_canteen_transactions | 91 |
| warehouse_db | gold.agg_daily_stall_revenue | 5 |
| warehouse_exp_db | staging.stg_canteen_transactions | 0 |
| warehouse_exp_db | gold.fct_canteen_transactions | 0 |
| warehouse_exp_db | gold.agg_daily_stall_revenue | 0 |

Database eksperimen tidak menunjukkan adanya data pada ketiga tabel yang diperiksa.

Angka `warehouse_db` 91 pada staging dan gold fact serta 5 pada aggregate berasal dari ringkasan pemeriksaan read-only tersebut. Karena tidak tersedia artefak query atau snapshot mentah, angka 91 berstatus **NOT VERIFIED**.

Angka baseline 238 hanya disebut sebagai angka acuan. Tidak ada sumber, definisi, atau artefak yang membuktikannya di C02, sehingga baseline 238 berstatus **NOT VERIFIED**. Selisih `238 - 91 = 147` berstatus **UNEXPLAINED** dan belum dapat dijelaskan dari bukti yang tersedia.

Dugaan bahwa selisih berasal dari masalah isolasi pada eksekusi Full-Stack sebelumnya berstatus **UNPROVEN** karena tidak didukung bukti di C02. Tidak dilakukan perubahan, penghapusan, reset, maupun inisialisasi ulang database karena berisiko mengubah data produksi.

### Status Verifikasi

- Baseline 238: **NOT VERIFIED**.
- Jumlah 91 pada `warehouse_db`: **NOT VERIFIED**.
- Selisih 147: **UNEXPLAINED**.
- Dugaan isolation issue: **UNPROVEN**.
- Recovery run_04: **LIMITED PASS** (run_04 `COMPLETED`; empat run lain `SKIPPED_ALREADY_COMPLETED`).

## 7. Kesimpulan

Recovery C02 berstatus **LIMITED PASS**. Berdasarkan `group_execution_summary.json`, run_04 tercatat `COMPLETED`, sedangkan empat run lainnya tercatat `SKIPPED_ALREADY_COMPLETED`. Langkah penghapusan `run_manifest.json` sebelum resume tidak memiliki log atau artefak pendukung, sehingga tidak dapat dinyatakan terbukti secara independen. Seluruh lima run berstatus selesai tanpa kegagalan dan integritas dataset tetap terjaga.

Infrastruktur CampusFlow juga tetap aktif dan komponen utama Airflow berstatus healthy.

Status baseline dan angka database tidak dapat diverifikasi. Baseline 238 berstatus **NOT VERIFIED**, jumlah 91 pada `warehouse_db` berstatus **NOT VERIFIED**, dan selisih 147 berstatus **UNEXPLAINED**. Dugaan isolation issue berstatus **UNPROVEN**. Angka 91/5/0 berasal dari ringkasan pemeriksaan read-only tanpa artefak query atau snapshot mentah. Tidak ada pernyataan bahwa baseline 238 telah terpenuhi.
