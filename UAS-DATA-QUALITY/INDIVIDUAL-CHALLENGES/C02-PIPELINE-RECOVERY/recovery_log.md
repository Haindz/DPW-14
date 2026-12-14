# C02 — PIPELINE RECOVERY
## Controlled Pipeline Inspection, Failure Recovery & Resume Verification

**NIM:** 3324600003
**Nama:** Christine Aulina Anugrah
**Tanggal Pengerjaan:** 14 Desember 2026
**Group:** GRP-03
**Member:** M4

## 1. Tujuan

Melakukan pemeriksaan infrastruktur CampusFlow, menjalankan eksperimen validasi secara terkontrol, mensimulasikan kehilangan manifest pada salah satu run, dan memulihkan eksekusi menggunakan mekanisme `--resume` tanpa mengulang run yang telah selesai.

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

Simulasi dilakukan dengan menghapus hanya file `run_manifest.json` pada `run_04`. File artefak lainnya tetap dipertahankan.

Selanjutnya, perintah eksperimen yang sama dijalankan kembali dengan opsi `--resume`.

Hasil recovery berdasarkan `group_execution_summary.json`:

| Run | Status |
|---|---|
| run_01 | SKIPPED_ALREADY_COMPLETED |
| run_02 | SKIPPED_ALREADY_COMPLETED |
| run_03 | SKIPPED_ALREADY_COMPLETED |
| run_04 | COMPLETED |
| run_05 | SKIPPED_ALREADY_COMPLETED |

Run 04 berhasil dibuat kembali dengan waktu eksekusi baru. Empat run lainnya tidak dieksekusi ulang.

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

Hasil query read-only:

| Database | Tabel | Jumlah Baris |
|---|---|---:|
| warehouse_db | staging.stg_canteen_transactions | 91 |
| warehouse_db | gold.fct_canteen_transactions | 91 |
| warehouse_db | gold.agg_daily_stall_revenue | 5 |
| warehouse_exp_db | staging.stg_canteen_transactions | 0 |
| warehouse_exp_db | gold.fct_canteen_transactions | 0 |
| warehouse_exp_db | gold.agg_daily_stall_revenue | 0 |

Database eksperimen tidak menunjukkan adanya data pada ketiga tabel yang diperiksa.

Namun, jumlah data produksi `warehouse_db` tidak sesuai dengan baseline yang dipersyaratkan, yaitu 238 baris. Jumlah aktual pada tabel staging dan gold fact adalah 91 baris.

Ketidaksesuaian tersebut diketahui berasal dari masalah isolasi pada eksekusi Fullstack sebelumnya. Tidak dilakukan perubahan, penghapusan, reset, maupun inisialisasi ulang database karena berisiko mengubah data produksi.

## 7. Kesimpulan

Eksperimen C02 berhasil menyelesaikan simulasi interupsi dan recovery menggunakan mekanisme `--resume`. Empat run yang sudah selesai berhasil dilewati, sedangkan run_04 berhasil dipulihkan. Seluruh lima run berstatus selesai tanpa kegagalan dan integritas dataset tetap terjaga.

Infrastruktur CampusFlow juga tetap aktif dan komponen utama Airflow berstatus healthy.

Akan tetapi, persyaratan baseline produksi 238 baris belum terpenuhi karena kondisi aktual `warehouse_db` menunjukkan 91 baris pada tabel staging dan gold fact. Temuan ini perlu dikonfirmasi dan ditindaklanjuti bersama dosen atau maintainer sebelum dilakukan tindakan terhadap database produksi.

Dengan demikian, **proses recovery eksperimen berhasil, tetapi verifikasi kesesuaian baseline database produksi masih belum terpenuhi.**
