# CHALLENGE OBSERVATION & EXECUTION LOG (INDIVIDUAL) — C02 Pipeline Recovery

- **Student ID (NIM):** `332600010`
- **Group ID:** `GRP-03` | **Member Slot:** `M1` (Faiz Raditya Hadi)
- **Challenge ID:** `C02`
- **Tanggal & Waktu Eksekusi (UTC):** `2026-12-13T14:16:55Z` (preflight), `2026-12-13T14:17:01Z` (run awal), `2026-12-13T14:17:29Z` (resume run_04)
- **Infrastruktur Lokal:** `CampusFlow local copy (Docker / Python 3.12)`
- **Branch:** `uas/faizrh-individual`

## 1. Kondisi Awal & Perintah yang Dijalankan

Kondisi awal: stack CampusFlow lokal aktif (`docker compose up -d --no-build`), `warehouse_db` baseline utuh (`238` baris), dan folder C02 kosong sebelum eksekusi.

```bash
docker compose up -d --no-build
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY/scripts/uas-preflight.ps1" -CheckDocker -StudentUasRoot "UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C02-PIPELINE-RECOVERY/preflight_before"
python -m experiments.run_experiment --group-id GRP-03 --dataset-path "UAS-DATA-QUALITY/01-ENVIRONMENT/generated/GRP-03/GRP-03_DS-GRP-03.csv" --scenario E0 --repetitions 5 --mode validation --output-root "UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C02-PIPELINE-RECOVERY/work" --member-id M1
rm "UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C02-PIPELINE-RECOVERY/work/GRP-03/SCN-E0-BASE/run_04/run_manifest.json"
python -m experiments.run_experiment --group-id GRP-03 --dataset-path "UAS-DATA-QUALITY/01-ENVIRONMENT/generated/GRP-03/GRP-03_DS-GRP-03.csv" --scenario E0 --repetitions 5 --mode validation --output-root "UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C02-PIPELINE-RECOVERY/work" --member-id M1 --resume
docker compose exec -T postgres psql -U warehouse_user -d warehouse_db -t -A -c "SELECT COUNT(*) FROM gold.fct_canteen_transactions;"
```

## 2. Expected vs Actual Result

- **Expected:** Preflight pasca-inspeksi melapor `ACTIVE_CONTAINERS=13`, Airflow API sehat, `--resume` melewati 4 run sukses (`SKIPPED_ALREADY_COMPLETED`) dan memulihkan tepat `run_04`, serta `warehouse_db` tetap `238` baris. Run E0 masing-masing `500 valid, 0 quarantine`.
- **Actual:**
  - Preflight: `status PASS`, klasifikasi `READY`, `docker_status ACTIVE_CONTAINERS=13`, `airflow_api_status HEALTHY`, `dbt_runtime_status READY`, `experiment_db_status READY (warehouse_exp_db)`.
  - `group_execution_summary.json`: `planned_runs 5`, `completed_runs 5`, `failed_runs_count 0`, `overall_status COMPLETED`, `dataset_immutability_verified true`.
  - Per run pada resume: run_01, run_02, run_03, run_05 berstatus `SKIPPED_ALREADY_COMPLETED`; run_04 berstatus `COMPLETED`. Timestamp run_04 (`2026-12-13T14:17:29Z`) membuktikan ia dijalankan ulang, sedangkan run lain berstatus `14:17:01Z` dari run awal.
  - Setiap run E0: `valid 500, quarantine 0`. Seed fault: run_01 `4030618070`, run_02 `954712278`, run_03 `716904335`, run_04 `1549516483`, run_05 `83472518`.
  - Database produksi: `SELECT COUNT(*) FROM gold.fct_canteen_transactions` = `238`, tidak berubah.

## 3. Penjelasan Singkat & Diagnosis / Trade-off

### Mengapa `-Force` tidak dianjurkan

`-Force` menjalankan ulang semua run dan menimpa hasil sukses. Itu merusak bukti historis dan bisa mengubah timestamp, checksum artefak, serta seed yang sudah terverifikasi. `--resume` justru membaca `run_manifest.json`: run dengan status `COMPLETED` dilewati, run yang manifest-nya hilang dihitung belum selesai dan dijalankan ulang. Jadi pemulihan tepat sasaran dan idempotent terhadap hasil sebelumnya.

### Perbedaan preflight biasa vs `-CheckDocker`

Preflight biasa memeriksa file terkunci, identitas kelompok, Dataset A, dan Python. `-CheckDocker` menambah pemeriksaan live: status container Docker, kesehatan Airflow API, runtime `dbt`, dan kesiapan `warehouse_exp_db`. Pada preflight C02, status container `ACTIVE_CONTAINERS=13` dan API `HEALTHY` membuktikan semua service siap sebelum run awal dimulai.

### Verifikasi tidak mencemari `warehouse_db`

Mode `validation` hanya memakai `BatchValidator` dan menulis artefak ke `C02-PIPELINE-RECOVERY/work`; tidak memanggil Spark, dbt, atau loader warehouse. Buktinya ada di `group_execution_summary.json` (`execution_mode: validation`, dataset hash sebelum dan sesudah identik) dan hitungan `warehouse_db` tetap `238`. Jika mode full-stack yang dipakai, scoping harus lewat `output_namespace` ke `warehouse_exp_db`, bukan `warehouse_db`.

### Jika `dbt` hilang setelah recreate scheduler

Pulihkan runtime tanpa rebuild image: `docker compose exec -T airflow-scheduler uv tool install --with dbt-postgres dbt-core --python 3.12`. Itu menginstal ulang dbt di container yang sudah ada, tanpa `docker volume rm` atau rebuild.

## 4. Referensi Bukti & Checksum (jika relevan)

- **Log / Artifact Path:**
  - `INDIVIDUAL-CHALLENGES/C02-PIPELINE-RECOVERY/preflight_before/01-ENVIRONMENT/preflight_GRP-03.json`
  - `INDIVIDUAL-CHALLENGES/C02-PIPELINE-RECOVERY/work/GRP-03/group_execution_summary.json`
  - `INDIVIDUAL-CHALLENGES/C02-PIPELINE-RECOVERY/work/GRP-03/SCN-E0-BASE/run_04/run_manifest.json`
  - `INDIVIDUAL-CHALLENGES/C02-PIPELINE-RECOVERY/work/GRP-03/SCN-E0-BASE/run_04/experiment_result.json`
  - `INDIVIDUAL-CHALLENGES/C02-PIPELINE-RECOVERY/work/GRP-03/experiment_summary.csv`
- **Checksum / Hash:** Dataset B canonical `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64`; raw `1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889`; `warehouse_db = 238`.

## Catatan Kepatuhan

- Tidak pernah `docker compose down -v`, tidak pernah `-Force`, tidak pernah menimpa `experiments/results/` kelompok. Folder recover hanya `C02-PIPELINE-RECOVERY/work/`.
