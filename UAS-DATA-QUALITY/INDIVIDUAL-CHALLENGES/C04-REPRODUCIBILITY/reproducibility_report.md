# CHALLENGE OBSERVATION & EXECUTION LOG (INDIVIDUAL)

- **Student ID (NIM):** `332460013`
- **Group ID:** `GRP-03` | **Member Slot:** `M2`
- **Challenge ID:** `C04`
- **Tanggal & Waktu Eksekusi (UTC):** `2026-12-14T14:34:47Z` (seed A run 1) – `2026-12-14T14:34:55Z` (seed B)
- **Infrastruktur Lokal:** `CampusFlow local copy (Python 3.14.4, generator canonical-v2-seeded, tanpa Docker)`

---

## 1. Kondisi Awal & Perintah yang Dijalankan

Kondisi awal: `config/group_config.json` berisi `group_id GRP-03`, `group_date 2026-11-24`,
`generation_seed 202601`, `target_records 500`; Dataset B resmi sudah ada di
`01-ENVIRONMENT/generated/GRP-03/`; folder `C04-REPRODUCIBILITY/` hanya berisi `.gitkeep`.

```powershell
cd "C:\Users\Lenovo\OneDrive - Politeknik Elektronika Negeri Surabaya\PENS ANJAY\SEMESTER 5\DATA PROCESSING WORKFLOW\DPW-14"

# 1. seed A dua kali di folder terisolasi (jalankan 2x, hash harus sama)
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-generate-data.ps1" -GroupConfigPath "UAS-DATA-QUALITY\config\group_config.json" -OutputDir "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C04-REPRODUCIBILITY\run_seedA_1"
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-generate-data.ps1" -GroupConfigPath "UAS-DATA-QUALITY\config\group_config.json" -OutputDir "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C04-REPRODUCIBILITY\run_seedA_2"

# 2. salinan config uji dengan seed berbeda (202601 + 100 = 202701)
python -c "import json; from pathlib import Path; cfg=json.loads(Path('UAS-DATA-QUALITY/config/group_config.json').read_text()); cfg['generation_seed']=int(cfg['generation_seed'])+100; Path('UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/seedB_config.json').write_text(json.dumps(cfg, indent=2))"
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-generate-data.ps1" -GroupConfigPath "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C04-REPRODUCIBILITY\seedB_config.json" -OutputDir "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C04-REPRODUCIBILITY\run_seedB"

# 3. bandingkan 3 manifest + manifest Dataset B resmi
python -c "import json; from pathlib import Path; dirs=['run_seedA_1','run_seedA_2','run_seedB']; [print(d, json.loads(Path(f'UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/{d}/GRP-03_dataset_manifest.json').read_text())['canonical_records_sha256']) for d in dirs]"
```

`group_config.json` utama tidak diedit; hanya `seedB_config.json` (salinan) yang diubah.
Generator menolak menimpa dataset yang sudah ada (`[BLOCKED]`), jadi run ulang memakai
`-Overwrite` atau menghapus folder run lebih dulu.

## 2. Expected vs Actual Result

- **Expected (spec C04):** `run_seedA_1` = `run_seedA_2` = Dataset B resmi (hash identik),
  `run_seedB` berbeda hash tetapi tetap 500 record valid tanpa error.
- **Actual:** sesuai seluruhnya.

| Folder | `generation_seed` | `canonical_records_sha256` | `raw_file_sha256` | record | `generation_timestamp` |
|---|---:|---|---|---:|---|
| `run_seedA_1` | 202601 | `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64` | `1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889` | 500 | `2026-12-14T14:34:47Z` |
| `run_seedA_2` | 202601 | `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64` | `1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889` | 500 | `2026-12-14T14:34:51Z` |
| **Dataset B resmi** (`01-ENVIRONMENT/generated/GRP-03/`) | 202601 | `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64` | `1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889` | 500 | `2026-12-11T14:54:54Z` |
| `run_seedB` | **202701** | **`3759af04a867f0f2cd520227e455d287eee7cfbff833e0519d9f2df229b0b205`** | `9dd66e7b4199d754f2f2d80e710ce4dba079de654a71889bd5fe8db1050a38a4` | 500 | `2026-12-14T14:34:55Z` |

| Butir | Expected | Actual | Verdict |
|---|---|---|---|
| seed A run 1 vs run 2 | identik | identik (`00ef1799…`) | sesuai |
| seed A vs Dataset B resmi | identik | identik (`00ef1799…`) | sesuai |
| seed B | beda | `3759af04…` (beda total) | sesuai |
| jumlah record seed B | 500, 0 error | 500 record, `[PASS] Verified 500 records (0 errors)` | sesuai |
| `reproducibility_status` | `DETERMINISTIC_SEEDED` | `DETERMINISTIC_SEEDED` (4 manifest) | sesuai |

## 3. Penjelasan Singkat & Diagnosis / Trade-off

**Determinisme.** Generator v2 memakai PRNG yang di-seed eksplisit dari `generation_seed`
plus `group_date`, lalu menulis record dalam urutan tetap. Karena tidak ada sumber acak lain
(`datetime.now()`, `uuid4()`, urutan dict dari I/O), seed 202601 selalu menghasilkan 500 baris
yang sama persis. Buktinya bukan cuma hash yang sama di dua folder, tapi juga **sama dengan
manifest Dataset B yang dibuat 3 hari sebelumnya** (`2026-12-11T14:54:54Z` vs
`2026-12-14T14:34:47Z`) — artinya `generation_timestamp` berubah, isi data tidak.

**Sensitivitas seed.** Seed 202701 mengubah seluruh deret PRNG, jadi bukan hanya satu field
yang bergeser: nama siswa, NIM, stall, item, harga, dan timestamp transaksi semuanya
dibangkitkan ulang. `canonical_records_sha256` berubah total (`3759af04…` vs `00ef1799…`),
dan `raw_file_sha256` juga berubah karena isi baris ikut berubah.

**Dua jenis hash, dua kegunaan.**

| Hash | Dihitung dari | Berubah kalau |
|---|---|---|
| `raw_file_sha256` | byte file CSV apa adanya | isi record, urutan kolom, line-ending (CRLF vs LF), spasi |
| `canonical_records_sha256` | isi record setelah dinormalisasi (field diurutkan, tipe disamakan, line-ending diabaikan) | hanya kalau nilai/urutan record berubah |

Di mesin ini keduanya sepakat karena generator menulis CRLF yang sama. Kalau file dipindah
lewat Git dengan `core.autocrlf=true`, `raw_file_sha256` bisa berubah sementara
`canonical_records_sha256` tetap — karena itu pembuktian determinisme memakai canonical.

**`generation_seed` vs `fault_injection_seed`.** `generation_seed` menentukan **isi dataset**
dan harus sama untuk semua anggota (kalau beda, kelompok memakai data berbeda dan statistik
tidak bisa digabung). `fault_injection_seed` menentukan **kerusakan yang disuntik per run**
E0–E4 dan harus berbeda tiap run: kalau disamakan, 5 repetisi akan menyuntik record yang
identik, variasi antar-run hilang, dan statistik repetisi jadi palsu (deviasi 0 yang tidak
bermakna). Keduanya dipisah supaya dataset tetap stabil sementara eksperimen tetap bervariasi.

**Proteksi config.** `group_config.json` tetap `generation_seed: 202601` (hash file tidak
disentuh; `LastWriteTime` masih `2026-12-11`). Seed 202701 hanya ada di salinan
`seedB_config.json`, sehingga Dataset B kelompok tidak berisiko tertimpa.

## 4. Referensi Bukti & Checksum (jika relevan)

- **Log / Artifact Path:**
  - `C04-REPRODUCIBILITY/run_seedA_1/{GRP-03_DS-GRP-03.csv, GRP-03_dataset_manifest.json}`
  - `C04-REPRODUCIBILITY/run_seedA_2/{GRP-03_DS-GRP-03.csv, GRP-03_dataset_manifest.json}`
  - `C04-REPRODUCIBILITY/run_seedB/{GRP-03_DS-GRP-03.csv, GRP-03_dataset_manifest.json}`
  - `C04-REPRODUCIBILITY/seedB_config.json`
  - `01-ENVIRONMENT/generated/GRP-03/GRP-03_dataset_manifest.json` (acuan resmi)
  - `INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/evidence/1..4` (PNG + TXT)
- **Checksum / Hash:**
  - Seed A (3 sumber: run 1, run 2, resmi): `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64`
  - Seed B: `3759af04a867f0f2cd520227e455d287eee7cfbff833e0519d9f2df229b0b205`
  - Raw seed A: `1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889`; raw seed B: `9dd66e7b4199d754f2f2d80e710ce4dba079de654a71889bd5fe8db1050a38a4`

## 5. Jawaban Demonstration Questions (spec C04 butir 11)

**1. Mengapa 4 anggota di 4 komputer wajib menghasilkan `canonical_records_sha256` sama?**
Karena mereka harus bereksperimen pada dataset yang identik. Kalau hash berbeda, berarti isi
baris berbeda (versi generator, seed, atau konfigurasi beda), sehingga perbedaan hasil E1–E4
tidak bisa dipisahkan: itu efek perbedaan mesin atau efek data. Hash identik = bukti
kriptografis bahwa keempat lingkungan memakai data yang sama, bukan hasil acak lokal.

**2. Beda `raw_file_sha256` dan `canonical_records_sha256`?**
`raw_file_sha256` = hash byte file: sensitif terhadap urutan kolom, spasi, dan line-ending.
`canonical_records_sha256` = hash isi record setelah dinormalisasi: mengabaikan perbedaan
penulisan file, hanya berubah kalau nilai/urutan data berubah. Determinisme diuji dengan
canonical karena itu yang mewakili isi data, bukan format penyimpanan.

**3. Mengapa `generation_seed` harus dipisah dari `fault_injection_seed`?**
`generation_seed` menjaga dataset tetap identik lintas anggota dan lintas waktu (terbukti:
hash sama walau manifest dibuat 3 hari berbeda). `fault_injection_seed` harus bervariasi per
run supaya 5 repetisi E0–E4 benar-benar berbeda; kalau ikut dikunci, semua repetisi menyuntik
fault yang sama persis dan statistik repetisinya kehilangan makna. Pemisahan ini membuat
"satu dataset, banyak skenario" tetap konsisten.

**4. Bagaimana membuktikan 1 angka seed mengubah seluruh dataset?**
Ubah `generation_seed` dari 202601 → 202701 di salinan config, lalu bandingkan manifest:
`canonical_records_sha256` berubah total (`00ef1799…` → `3759af04…`), begitu juga
`raw_file_sha256` (`1e06a836…` → `9dd66e7b…`), padahal `group_id`, `dataset_id`,
`group_date`, dan `record_count` sama. Perubahan satu angka seed mengubah seluruh deret PRNG
sehingga semua field per record ikut berubah — bukan hanya satu baris.
