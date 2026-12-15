# CHALLENGE OBSERVATION & EXECUTION LOG (INDIVIDUAL)

- **Student ID (NIM):** `332460013`
- **Group ID:** `GRP-03` | **Member Slot:** `M2`
- **Challenge ID:** `C02`
- **Tanggal & Waktu Eksekusi (UTC):** `2026-12-14T11:21:07Z` (preflight) – `2026-12-14T11:21:41Z` (run_04 hasil resume)
- **Infrastruktur Lokal:** `CampusFlow local copy (Docker Desktop, 13 container aktif, Python 3.14.4)`

---

## 1. Kondisi Awal & Perintah yang Dijalankan

Kondisi awal: stack CampusFlow sudah hidup tanpa build ulang (`docker compose up -d --no-build`
tidak perlu diulang karena 13 container sudah `Up`), `warehouse_db` baseline utuh
(`238` baris), dan folder `work/` C02 masih kosong.

```powershell
cd "C:\Users\Lenovo\OneDrive - Politeknik Elektronika Negeri Surabaya\PENS ANJAY\SEMESTER 5\DATA PROCESSING WORKFLOW\DPW-14"

# 1. inspeksi pra-recovery, hasil ditulis ke preflight_before\
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-preflight.ps1" -CheckDocker `
  -StudentUasRoot "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\preflight_before"

# 2. jalankan E0 5 repetisi di folder terisolasi C02
python -m experiments.run_experiment --group-id GRP-03 `
  --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_DS-GRP-03.csv" `
  --scenario E0 --repetitions 5 --mode validation `
  --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\work" `
  --member-id M2

# 3. simulasi gangguan non-destruktif: hapus manifest run_04 saja
Remove-Item "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\work\GRP-03\SCN-E0-BASE\run_04\run_manifest.json" -Force

# 4. pulihkan dengan --resume (bukan -Force)
python -m experiments.run_experiment --group-id GRP-03 `
  --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_DS-GRP-03.csv" `
  --scenario E0 --repetitions 5 --mode validation `
  --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\work" `
  --member-id M2 --resume

# 5. verifikasi pasca-recovery
docker compose exec -T postgres psql -U postgres -d warehouse_db -t -A -c "SELECT COUNT(*) FROM gold.fct_canteen_transactions;"
Get-Content "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\work\GRP-03\group_execution_summary.json"
```

## 2. Expected vs Actual Result

- **Expected:** preflight `READY` dengan 13 container, Airflow API sehat, dbt tersedia,
  `warehouse_exp_db` siap; `--resume` melewati 4 run sukses dan hanya menjalankan `run_04`;
  `warehouse_db` tetap `238` baris.
- **Actual:** seluruhnya sesuai, tanpa kegagalan.

| Butir | Expected | Actual |
|---|---|---|
| Preflight | `READY` | `status PASS`, `onboarding_classification READY` |
| Container aktif | 13 | `ACTIVE_CONTAINERS=13` |
| Airflow API | `HEALTHY` | `HEALTHY` |
| dbt runtime | `READY` | `READY` |
| DB eksperimen | `READY (warehouse_exp_db)` | `READY (warehouse_exp_db)` |
| Run E0 | 5/5 `COMPLETED` | `5/5`, `failed 0`, `dataset_immutability_verified true` |
| Resume | 4 skip + 1 dikerjakan | `run_01`, `run_02`, `run_03`, `run_05` = `SKIPPED_ALREADY_COMPLETED`; `run_04` = `COMPLETED` |
| `warehouse_db` | tetap 238 | `238` |
| Dataset | tidak berubah | `canonical_records_sha256` sama sebelum/sesudah `00ef1799…` |

## 3. Penjelasan Singkat & Diagnosis / Trade-off

**Kronologi.** Run E0 pertama menyelesaikan 5 run dan menulis `run_manifest.json` di tiap
folder run. Manifest ini adalah penanda "run sudah selesai". Dengan menghapus hanya manifest
`run_04`, folder `run_04` kembali terlihat "belum selesai" bagi runner, sementara `run_01`,
`run_02`, `run_03`, `run_05` tetap membawa manifest sah.

**Cara kerja `--resume`.** Runner memeriksa manifest per run: yang manifestnya valid langsung
dilewati (`SKIPPED_ALREADY_COMPLETED`), yang tidak valid dijalankan ulang. Hasilnya tepat satu
run dijalankan (`run_04 COMPLETED`) dan 4 run lain tidak disentuh sama sekali.

**Mengapa `-Force` salah.** `-Force` mengabaikan status selesai dan menjalankan ulang semua
run: bukti run yang masih sah tertimpa, `fault_injection_seed` dan timestamp berubah, sehingga
jejak audit "apa yang sudah pernah jalan" hilang. Untuk ujian recovery, itu justru menghapus
bukti yang sedang diuji.

**Mengapa aman untuk data produksi.** Uji C02 berjalan di `mode validation` dengan
`--output-root` terisolasi di dalam folder challenge. Tidak ada perintah yang menulis ke
`warehouse_db` maupun menyentuh volume Docker (`docker compose down -v` tidak pernah
dijalankan). Karena itu `warehouse_db` tetap `238` baris sepanjang eksperimen.

**Catatan eksekusi.** Satu perintah verifikasi sempat salah ketik nama tabel
(`gold.fct_canteeen_transactions`) sehingga Postgres membalas `relation ... does not exist`.
Perintah diulang dengan nama benar `gold.fct_canteen_transactions` dan mengembalikan `238`.
Kesalahan ketik tidak mengubah data apa pun.

## 4. Referensi Bukti & Checksum (jika relevan)

- **Log / Artifact Path:**
  - `C02-PIPELINE-RECOVERY/preflight_before/01-ENVIRONMENT/preflight_GRP-03.json`
  - `C02-PIPELINE-RECOVERY/work/GRP-03/group_execution_summary.json`
  - `C02-PIPELINE-RECOVERY/work/GRP-03/experiment_summary.csv`
  - `C02-PIPELINE-RECOVERY/work/GRP-03/SCN-E0-BASE/run_01..run_05/`
  - `INDIVIDUAL-CHALLENGES/C02-PIPELINE-RECOVERY/evidence/1..4` (PNG + TXT: docker, preflight, resume, warehouse)
- **Checksum / Hash:**
  - Dataset B `canonical_records_sha256`: `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64`
  - `dataset_raw_sha256_before` = `dataset_raw_sha256_after` = `1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889`
  - `warehouse_db` `gold.fct_canteen_transactions` = `238` baris (sebelum dan sesudah)

### Lampiran — status akhir 5 run

```text
run_01  SKIPPED_ALREADY_COMPLETED
run_02  SKIPPED_ALREADY_COMPLETED
run_03  SKIPPED_ALREADY_COMPLETED
run_04  COMPLETED
run_05  SKIPPED_ALREADY_COMPLETED
```

## 5. Jawaban Demonstration Questions (spec C02 butir 11)

**1. Mengapa `-Force` tidak dianjurkan saat recovery run yang terputus di tengah batch?**
`-Force` menjalankan ulang semua run tanpa melihat manifest, sehingga run_01/02/03/05 yang
sudah sah ikut ditimpa. Akibatnya `fault_injection_seed`, timestamp, dan hasil yang lama
hilang — jejak audit "apa yang sudah pernah dieksekusi" lenyap. `--resume` hanya mengerjakan
run yang manifestnya tidak valid, jadi run lain tetap utuh dan bisa dibuktikan.

**2. Apa perbedaan `uas-preflight.ps1` biasa vs `-CheckDocker`?**
Tanpa flag, skrip hanya memeriksa konfigurasi kelompok, integritas checksum terkunci,
Dataset A, dan environment Python — semuanya statis. Dengan `-CheckDocker`, pemeriksaan
ditambah ke sisi runtime: jumlah container aktif (`13`), health Airflow API, ketersediaan
dbt di `airflow-scheduler`, kesiapan `warehouse_exp_db`, dan sisa disk. Hasil
`onboarding_classification` (`READY` / `MISSING_DBT_RUNTIME` / `DOCKER_DOWN`) hanya muncul
pada mode ini.

**3. Bagaimana verifikasi recovery tidak mencemari `warehouse_db`?**
Tiga lapis: (a) eksperimen memakai `--output-root` terisolasi di folder challenge dan
`execution_mode = validation`, tidak menulis ke warehouse; (b) `warehouse_db.gold.fct_canteen_transactions`
dihitung sebelum dan sesudah — tetap `238`; (c) `docker compose down -v` tidak pernah
dijalankan sehingga volume tidak disentuh. Ditambah `dataset_immutability_verified = true`
(hash dataset sama sebelum/sesudah).

**4. Jika `dbt` hilang setelah recreate `airflow-scheduler`, cara pulihkan tanpa rebuild?**
Pasang ulang tool di dalam container yang sudah jalan:
`docker compose exec -T airflow-scheduler uv tool install --with dbt-postgres dbt-core --python 3.12`.
Tidak perlu `build`/`down -v`; image dan volume tetap, hanya binary dbt yang dipasang ulang
di layer container aktif.

