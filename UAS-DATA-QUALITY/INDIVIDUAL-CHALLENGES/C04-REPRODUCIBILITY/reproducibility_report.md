# C04 – Reproducibility Report

**Status:** Checksum PASS; no-quarantine NOT VERIFIED.

## 1. Tujuan
Menguji konsistensi hasil pembangkitan Dataset B menggunakan generation seed yang sama dan membuktikan bahwa perubahan seed menghasilkan dataset berbeda.

## 2. Konfigurasi Eksperimen

| Dataset | Generation Seed | Jumlah Record |
|---|---:|---:|
| Seed A1 | 202601 | 500 |
| Seed A2 | 202601 | 500 |
| Seed B | 202701 | 500 |

Konfigurasi asli kelompok tidak diubah. Seed B dibuat melalui salinan konfigurasi dengan generation_seed ditambah 100.

## 3. Hasil Perbandingan

| Dataset | Canonical SHA-256 | Cocok dengan Dataset B Resmi |
|---|---|---|
| Seed A1 | `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64` | Ya |
| Seed A2 | `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64` | Ya |
| Seed B | `3759af04a867f0f2cd520227e455d287eee7cfbff833e0519d9f2df229b0b205` | Tidak |

## 4. Analisis

Seed A1 dan Seed A2 menggunakan generation_seed yang sama, yaitu 202601. Keduanya menghasilkan canonical SHA-256 identik dengan Dataset B resmi. Hal ini menunjukkan bahwa generator menghasilkan dataset yang konsisten ketika menggunakan konfigurasi dan seed yang sama.

Seed B menggunakan generation_seed 202701. Hasil canonical SHA-256 berbeda dari Seed A1 dan Seed A2. Hal ini menunjukkan bahwa perubahan seed menghasilkan dataset yang berbeda.

Checksum ketiga file berstatus PASS. Checksum tersebut membuktikan integritas file yang diperiksa, bukan otomatis membuktikan klaim no-quarantine. Klaim no-quarantine berstatus **NOT VERIFIED** karena tidak tersedia artefak pemeriksaan pipeline atau quarantine yang memadai.

## 5. Kesimpulan

Eksperimen C04 membuktikan konsistensi checksum file Dataset B dan pengaruh perubahan seed terhadap checksum. Seed yang sama menghasilkan checksum identik, sedangkan seed yang berbeda menghasilkan checksum berbeda. Dataset Seed A juga sesuai dengan Dataset B resmi berdasarkan canonical SHA-256. Checksum PASS tidak dengan sendirinya membuktikan klaim no-quarantine; status klaim tersebut adalah NOT VERIFIED.

## 6. Bukti

- `seedB_config.json`
- `run_seedA_1/GRP-03_DS-GRP-03.csv`
- `run_seedA_1/GRP-03_dataset_manifest.json`
- `run_seedA_2/GRP-03_DS-GRP-03.csv`
- `run_seedA_2/GRP-03_dataset_manifest.json`
- `run_seedB/GRP-03_DS-GRP-03.csv`
- `run_seedB/GRP-03_dataset_manifest.json`
