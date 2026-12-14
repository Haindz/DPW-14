# CHALLENGE OBSERVATION & EXECUTION LOG (INDIVIDUAL) — C04 Reproducibility

- **Student ID (NIM):** `332600010`
- **Group ID:** `GRP-03` | **Member Slot:** `M1` (Faiz Raditya Hadi)
- **Challenge ID:** `C04`
- **Tanggal & Waktu Eksekusi (UTC):** `2026-12-13T14:30:52Z` (seed A_1), `2026-12-13T14:30:55Z` (seed A_2), `2026-12-13T14:31:05Z` (seed B)
- **Infrastruktur Lokal:** `CampusFlow local copy (Docker / Python 3.12)` — generator deterministik `generate_csv.py`
- **Branch:** `uas/faizrh-individual`

## 1. Kondisi Awal & Perintah yang Dijalankan

Kondisi awal: `group_config.json` utuh (`generation_seed 202601`), Dataset B resmi kelompok ada di `01-ENVIRONMENT/generated/GRP-03/`. Folder C04 kosong sebelum eksekusi.

```bash
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY/scripts/uas-generate-data.ps1" -GroupConfigPath "UAS-DATA-QUALITY/config/group_config.json" -OutputDir "UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/run_seedA_1"
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY/scripts/uas-generate-data.ps1" -GroupConfigPath "UAS-DATA-QUALITY/config/group_config.json" -OutputDir "UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/run_seedA_2"
python3 -c "import json; from pathlib import Path; cfg=json.loads(Path('UAS-DATA-QUALITY/config/group_config.json').read_text()); cfg['generation_seed']=int(cfg['generation_seed'])+100; Path('UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/seedB_config.json').write_text(json.dumps(cfg, indent=2))"
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY/scripts/uas-generate-data.ps1" -GroupConfigPath "UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/seedB_config.json" -OutputDir "UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/run_seedB"
python3 -c "import json; from pathlib import Path; dirs=['run_seedA_1','run_seedA_2','run_seedB']; [print(d, json.loads(Path(f'UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/{d}/GRP-03_dataset_manifest.json').read_text())['canonical_records_sha256']) for d in dirs]"
```

Kepatuhan: `group_config.json` utama tidak pernah diedit; hanya `seedB_config.json` (salinan uji, `generation_seed 202701 = 202601 + 100`) yang berubah. Output selalu ke `-OutputDir` terisolasi, sehingga Dataset B resmi tidak ditimpa.

## 2. Expected vs Actual Result

### Tabel perbandingan 3 SHA-256 (ditambah Dataset B resmi)

| Dataset | Seed | `raw_file_sha256` | `canonical_records_sha256` | Record | Status |
|---|---:|---|---|---:|---|
| **Official** (`01-ENVIRONMENT/generated/GRP-03/`) | `202601` | `1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889` | `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64` | 500, 500 unique txn | `DETERMINISTIC_SEEDED` |
| **run_seedA_1** | `202601` | `1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889` | `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64` | 500, 500 unique txn | `DETERMINISTIC_SEEDED` |
| **run_seedA_2** | `202601` | `1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889` | `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64` | 500, 500 unique txn | `DETERMINISTIC_SEEDED` |
| **run_seedB** | `202701` | `9dd66e7b4199d754f2f2d80e710ce4dba079de654a71889bd5fe8db1050a38a4` | `3759af04a867f0f2cd520227e455d287eee7cfbff833e0519d9f2df229b0b205` | 500, 500 unique txn | `DETERMINISTIC_SEEDED` |

- **Expected (C04):** `run_seedA_1` dan `run_seedA_2` 100% identik dengan Dataset B resmi; `run_seedB` berbeda namun tetap 500 record valid dengan 0 quarantine.
- **Actual:** tepat sesuai expected. Kedua run seed A identik byte-for-byte dengan resmi pada kedua hash; run_seedB memiliki kedua hash berbeda dan tetap `500` record, `500` unique `transaction_id`.

## 3. Penjelasan Singkat & Diagnosis / Trade-off

### Mengapa empat anggota wajib menghasilkan SHA-256 yang sama persis

Seluruh 25 run validation dan 5 run full-stack kelompok memakai Dataset B yang sama. Jika satu anggota menggenerate dengan seed atau parameter lain, SHA-256 akan berbeda dan `uas-merge.ps1` menolak menggabungkan hasil tersebut (checksum mismatch tidak bisa dibedakan dari data rusak). Generator `canonical-v2-seeded` bersifat deterministik, sehingga seed yang sama di empat komputer berbeda menghasilkan dataset identik; kesamaan SHA-256 menjadi cara membuktikan itu tanpa membandingkan isi 500 baris secara manual.

### Perbedaan `raw_file_sha256` dengan `canonical_records_sha256`

- `raw_file_sha256` = hash byte CSV utuh, termasuk urutan kolom, urutan baris, dan end-of-line. File yang sama ada di run_seedA identik dengan officialnya.
- `canonical_records_sha256` = hash representasi kanonis record yang dipakai eksperimen untuk membandingkan dataset antar run. Ia yang tercantum di manifest dan di `ground_truth_manifest.json` sebagai `input_checksum_sha256`.
- Perbedaan keduanya penting: perubahan kecil seperti end-of-line bisa menggeser `raw_file_sha256` tanpa mengubah isi transaksi, sedangkan `canonical_records_sha256` mengisolasi perbedaan itu untuk keputusan eksperimen.

### Mengapa `generation_seed` dipisahkan dari `fault_injection_seed`

- `generation_seed` (saat ini `202601`) hanya dipakai **satu kali** untuk membangkitkan Dataset B kelompok.
- `fault_injection_seed` (di C01 run_01: E1 `854364876`, E3 `1035920641`; di C02 run_01–05: `4030618070`, `954712278`, `716904335`, `1549516483`, `83472518`) dipakai **per `(scenario, run_number)`** untuk memilih record mana yang difault.
- Jika keduanya digabung, variasi seed injection akan ikut mengubah Dataset B basis, membuat ground truth tidak bisa dibandingkan antar repetisi. Pemisahan ini membuat 25 validation run memulai dari dataset yang sama tetapi injected payload yang berbeda.

### Bukti kriptografis perubahan seed menghasilkan dataset berbeda

Seed `202601` menghasilkan canonical `00ef1799...`; seed `202701` menghasilkan `3759af04...`. Hash full-length keduanya (64 hex) tidak memiliki satupun byte yang sama sebagai fragmen yang mudah ditebak. SHA-256 bersifat avalanche: perubahan 1 angka pada seed menghasilkan hash yang tak terprediksi, sehingga perbandingan hash adalah bukti kriptografis bahwa dataset benar-benar berbeda, bukan hanya berbeda label.

## 4. Referensi Bukti & Checksum (jika relevan)

- **Log / Artifact Path:**
  - `INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/seedB_config.json`
  - `INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/run_seedA_1/GRP-03_dataset_manifest.json` dan `GRP-03_DS-GRP-03.csv`
  - `INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/run_seedA_2/GRP-03_dataset_manifest.json` dan `GRP-03_DS-GRP-03.csv`
  - `INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/run_seedB/GRP-03_dataset_manifest.json` dan `GRP-03_DS-GRP-03.csv`
  - Pembanding resmi: `01-ENVIRONMENT/generated/GRP-03/GRP-03_dataset_manifest.json`
- **Checksum / Hash:** sesuai tabel di bagian 2; `group_config.json` utama tetap `generation_seed 202601`, `group_date 2026-11-24`.

## Catatan Kepatuhan

- Tidak mengedit Dataset A (500 record kontrol, tanggal `2026-11-21`), mac terminator tetap default, dan marvest terpisah dari hasil kelompok `02-BASELINE/..07-QUALITY-SCORE/`.
