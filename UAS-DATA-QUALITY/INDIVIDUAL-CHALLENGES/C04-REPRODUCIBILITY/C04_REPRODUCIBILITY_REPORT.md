# C04 ? Deterministic Reproducibility Verification Report (`GRP-03` / `M3`)

## 1. Tujuan & Desain Eksperimen
Memverifikasi sifat deterministik dari generator dataset `1. Data Source & Ingestion/scripts/generate_csv.py` (`canonical-v2-seeded`) untuk grup `GRP-03` (`DS-GRP-03`, `500` records, tanggal `2026-11-24`) melalui tiga eksekusi terisolasi:
1. **`run_seedA_1`:** Seed `202601` (eksekusi pertama).
2. **`run_seedA_2`:** Seed `202601` (replikasi kedua dengan seed identik pada waktu berbeda).
3. **`run_seedB`:** Seed `202701` (kontrol negatif dengan seed berbeda).

## 2. Bukti Kriptografis (`SHA-256` Manifest Comparison)
| Artefak Run | Generation Seed | Generation Timestamp (UTC) | Record Count | `raw_file_sha256` | `canonical_records_sha256` | Status |
| :--- | :---: | :---: | :---: | :--- | :--- | :--- |
| `run_seedA_1` | `202601` | `2026-12-11T21:20:18Z` | 500 | `1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889` | `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64` | Baseline Seed A |
| `run_seedA_2` | `202601` | `2026-12-11T21:20:35Z` | 500 | `1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889` | `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64` | **MATCH (100% Identical)** |
| `run_seedB` | `202701` | `2026-12-11T21:21:04Z` | 500 | `9dd66e7b4199d754f2f2d80e710ce4dba079de654a71889bd5fe8db1050a38a4` | `3759af04a867f0f2cd520227e455d287eee7cfbff833e0519d9f2df229b0b205` | **DISTINCT (Seed-Sensitive)** |

## 3. Analisis Verifikasi
1. **Bit-for-Bit Reproducibility (`run_seedA_1` vs `run_seedA_2`):** Meskipun dijalankan pada timestamp yang berbeda (`21:20:18Z` vs `21:20:35Z`), kedua file CSV menghasilkan hash `raw_file_sha256` (`1e06a836...c0d889`) dan `canonical_records_sha256` (`00ef1799...1f33e64`) yang identik sepenuhnya. Hal ini membuktikan tidak ada kebocoran entropi sistem (*system clock* atau *random OS state*) ke dalam payload dataset.
2. **Konsistensi Lintas Eksperimen:** Nilai `canonical_records_sha256` (`00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64`) tercatat identik sebagai `input_checksum_sha256` pada seluruh manifest eksekusi `CORE_M3`, `FULLSTACK_M3`, dan `C01`?`C03`, menjamin integritas *data lineage* dari tahap generasi hingga evaluasi akhir.
3. **Sensitivitas Seed (`run_seedB`):** Pengubahan seed menjadi `202701` menghasilkan pasangan hash baru yang sepenuhnya berbeda (`9dd66e7b...0a38a4` dan `3759af04...0b205`), memvalidasi bahwa PRNG terikat secara deterministik pada parameter `generation_seed`.
