# ALUR.md — Panduan Individual Challenge C01–C04

**Nama:** Randi Nandika Danendra (M2)
**NIM:** 332460013
**Kelompok:** GRP-03 / `DS-GRP-03`
**Foldering akhir:** `UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/`
**Perintah diketik dari folder:** `DPW-14` (root repo)

---

## 0. Status prasyarat (sudah dicek 13 Des 2026)

| Syarat | Status | Bukti |
|---|---|---|
| `config/group_config.json` | OK | `GRP-03`, `DS-GRP-03`, date `2026-11-24`, seed `202601`, 500 record |
| Dataset B + manifest | OK | `01-ENVIRONMENT/generated/GRP-03/` (CSV 93.199 byte, 500 record) |
| Folder `INDIVIDUAL-CHALLENGES/C01..C04` | OK | sudah ada, masih kosong (hanya `.gitkeep`) |
| Template laporan | OK | `templates/individual_summary_template.md`, `challenge_observation_template.md` |
| Script pengemasan | OK | `scripts/uas-collect-individual.ps1` |
| Python + pydantic | OK | Python 3.14.4, pydantic 2.13.3 |
| Docker stack | OK | 13 container aktif, `preflight -CheckDocker` = `READY` |
| `warehouse_db` baseline | OK | `gold.fct_canteen_transactions` = **238** baris |
| MinIO bucket `campusflow` | OK | ada |
| dbt di `airflow-scheduler` | OK | `/home/airflow/.local/bin/dbt` |

Kesimpulan: **boleh mulai**. C01, C03, C04 tidak butuh Docker. C02 butuh Docker.

### 0.1 Kalau laptop habis restart (cek ulang)

Docker Desktop auto-start container, tapi service Windows ikut nyala dan berebut port. Urutan:

```powershell
cd "C:\Users\Lenovo\OneDrive - Politeknik Elektronika Negeri Surabaya\PENS ANJAY\SEMESTER 5\DATA PROCESSING WORKFLOW\DPW-14"

# 1. PowerShell AS ADMINISTRATOR — matikan service yang berebut port 8080/3000/5432
Stop-Service PEMHTTPD-x64,postgresql-x64-17,Grafana

# 2. PowerShell biasa
docker info | Select-String "Server Version"        # harus keluar versi
docker compose up -d --no-build                      # idempotent, aman diulang
docker ps --filter "label=com.docker.compose.project=dpw-p14-campusflow" --format "{{.Names}}`t{{.Status}}"
# target: 13 baris, semua healthy

# 3. bukti data masih utuh
docker compose exec -T postgres psql -U postgres -d warehouse_db -t -A -c "SELECT COUNT(*) FROM gold.fct_canteen_transactions;"   # 238
docker exec minio ls /data/campusflow                                                                    # delta experiments quarantine raw
docker compose exec -T airflow-scheduler bash -lc "dbt --version" | Select-String "installed"             # 1.12.8
```

Kalau `airflow-scheduler` di-recreate (bukan sekadar restart), dbt hilang → jalankan lagi `uv tool install` (lihat bagian 7).

Kalau Docker Desktop lambat siap: tunggu sampai `docker info` keluar versi, jangan langsung `compose up`.

---

## 1. Menyalakan environment

Hanya perlu untuk C02. Docker harus hidup sebelum `-CheckDocker`.

```powershell
cd "C:\Users\Lenovo\OneDrive - Politeknik Elektronika Negeri Surabaya\PENS ANJAY\SEMESTER 5\DATA PROCESSING WORKFLOW\DPW-14"

# 1. buka Docker Desktop (kalau belum), tunggu whale hijau / "Engine running"
Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
docker info            # harus keluar "Server Version: ..." bukan error

# 2. jalankan stack tanpa build
docker compose up -d --no-build
docker ps --format "{{.Names}}`t{{.Status}}"      # harus 13 container CampusFlow healthy

# 3. cek kesiapan
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-preflight.ps1" -CheckDocker
# target: [OK] Klasifikasi mesin: READY
```

Kalau `[FAIL]` di toolchain dbt / `warehouse_exp_db` / Airflow, lihat bagian **7. Masalah & solusi**.

Jangan pernah: `docker compose down -v`.

---

## 2. Alur umum

```
C01  diagnosa fault (E1 + E3)          -> diagnosis_report.md
C02  recovery pipeline (E0 5 rep)      -> recovery_log.md
C03  trade-off threshold 10% (E2 + E4) -> tradeoff_analysis.md
C04  reproducibility (3 generate)      -> reproducibility_report.md
        |
        v
INDIVIDUAL-SUMMARY.md  (isi dari template)
        |
        v
uas-collect-individual.ps1  -> ZIP + .sha256 di submissions/
```

Semua output masuk ke `UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\...`. Jangan mencampur ke `02-BASELINE`..`08-REPORTING` (itu bukti kelompok).

**Semua perintah di bagian 3–6 dijalankan dari folder `DPW-14`** (hasil `cd` di bagian 1). Kalau terminal baru dibuka, ulangi `cd` itu dulu.

---

## 3. C01 — Fault Diagnosis

**Pertanyaan yang dijawab:** kenapa sebagian fault E1 tertangkap validator, dan kenapa E3 lolos 100%.

### Langkah

```powershell
# 3.1 E1 (Accuracy), 1 kali
python -m experiments.run_experiment --group-id GRP-03 `
  --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_DS-GRP-03.csv" `
  --scenario E1 --repetitions 1 --mode validation `
  --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C01-FAULT-DIAGNOSIS\work" `
  --member-id M2

# 3.2 E3 (Consistency), 1 kali, lanjutkan folder yang sama
python -m experiments.run_experiment --group-id GRP-03 `
  --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_DS-GRP-03.csv" `
  --scenario E3 --repetitions 1 --mode validation `
  --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C01-FAULT-DIAGNOSIS\work" `
  --member-id M2 --resume

# 3.3 lihat metrik ketelitian
python -c "import json; from pathlib import Path; [print(s, json.loads(Path(f'UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/work/GRP-03/{s}/run_01/experiment_result.json').read_text())['ground_truth_comparison']['record_level_evaluation']['metrics']) for s in ('SCN-E1-ACC','SCN-E3-CONS')]"
```

### Yang harus muncul

| Skenario | quarantined | recall | false negative |
|---|---|---|---|
| E1 | ±47–52 dari 500 | ±0,55–0,68 | ±20–30 |
| E3 | **0** | **0,0** | **75** |

### Isi `diagnosis_report.md`
1. Tabel Expected vs Actual (angka di atas).
2. Komponen yang bekerja: `BatchValidator` + quarantine writer (terbukti dari `quarantine_output.json`).
3. Kenapa E1 hanya separuh tertangkap: fault semantik (nama item tak dikenal, harga katalog) tetap lolos kontrak tipe/rentang.
4. Kenapa E3 lolos: validator memeriksa **per baris**, tidak melihat relasi antar baris (duplikasi/konflik), jadi `quarantine = 0`.
5. Dampak hilir bila E3 diteruskan: data ganda masuk Bronze/Silver/Gold, KPI dobel.
6. Lampirkan 1 contoh record dari `quarantine_output.json` (ada `error_reasons`) dan 1 contoh false negative dari `valid_output.json`.

**Bukti:** `work/GRP-03/SCN-E1-ACC/run_01/{execution_log.txt,quarantine_output.json}`, `work/GRP-03/SCN-E3-CONS/run_01/experiment_result.json`.

---

## 4. C02 — Pipeline Recovery

**Pertanyaan:** bisa memulihkan run yang terputus tanpa `-Force` dan tanpa merusak `warehouse_db`?

### Langkah

```powershell
# 4.1 docker harus hidup
docker compose up -d --no-build

# 4.2 inspeksi pra-recovery (bukti kondisi sebelum)
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-preflight.ps1" -CheckDocker `
  -StudentUasRoot "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\preflight_before"

# 4.3 jalankan E0 5 repetisi di folder terisolasi
python -m experiments.run_experiment --group-id GRP-03 `
  --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_DS-GRP-03.csv" `
  --scenario E0 --repetitions 5 --mode validation `
  --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\work" `
  --member-id M2

# 4.4 simulasikan gangguan: hapus manifest run_04 saja
Remove-Item "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\work\GRP-03\SCN-E0-BASE\run_04\run_manifest.json" -Force

# 4.5 pulihkan dengan --resume (JANGAN -Force)
python -m experiments.run_experiment --group-id GRP-03 `
  --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_DS-GRP-03.csv" `
  --scenario E0 --repetitions 5 --mode validation `
  --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\work" `
  --member-id M2 --resume

# 4.6 verifikasi pasca-recovery
docker compose exec -T postgres psql -U warehouse_user -d warehouse_db -t -A -c "SELECT COUNT(*) FROM gold.fct_canteen_transactions;"
# harus 238
Get-Content "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\work\GRP-03\group_execution_summary.json"
```

### Yang harus muncul
- `--resume` melaporkan 4 run `SKIPPED_ALREADY_COMPLETED`, `run_04` `COMPLETED`.
- E0 = 5/5 COMPLETED, `quarantine = 0` semua run.
- `warehouse_db` tetap **238** baris (tidak tersentuh).

### Isi `recovery_log.md`
- Output preflight sebelum (`preflight_before/01-ENVIRONMENT/preflight_GRP-03.json`).
- Kronologi: run normal → manifest dihapus → `--resume`.
- Bukti 4 skip + 1 dipulihkan (kutip `group_execution_summary.json`).
- Bukti `warehouse_db = 238` sebelum dan sesudah.
- Kenapa `-Force` salah: menjalankan ulang 5 run sekaligus, membuang bukti run yang masih sah, dan mengacak seed/waktu.

---

## 5. C03 — Data Quality Trade-off

**Pertanyaan:** kenapa E2 bisa `VALID` di satu run dan `REJECTED` di run lain, padahal fault rate sama 15%?

### Langkah

```powershell
# 5.1 E2 5 repetisi
python -m experiments.run_experiment --group-id GRP-03 `
  --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_DS-GRP-03.csv" `
  --scenario E2 --repetitions 5 --mode validation `
  --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C03-DATA-QUALITY-TRADEOFF\work" `
  --member-id M2

# 5.2 E4 5 repetisi, folder yang sama
python -m experiments.run_experiment --group-id GRP-03 `
  --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_DS-GRP-03.csv" `
  --scenario E4 --repetitions 5 --mode validation `
  --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C03-DATA-QUALITY-TRADEOFF\work" `
  --member-id M2 --resume

# 5.3 tabel pembanding
python -c "import csv; [print(r['scenario_id'], 'r'+r['run_number'], 'valid='+r['valid_records'], 'quar='+r['invalid_records'], 'qrate='+r['quarantine_rate_percent']+'%', 'gate10=' + ('INVALID_REJECT' if float(r['quarantine_rate_percent'])>10.0 else 'VALID_PASS'), 'comp='+r['completeness_rate']) for r in csv.DictReader(open('UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C03-DATA-QUALITY-TRADEOFF/work/GRP-03/experiment_summary.csv'))]"
```

### Yang harus muncul
- E2: `observed` berkurang (baris dihapus = omission), `quarantine_rate` bervariasi ±8–13% → sebagian `VALID_PASS`, sebagian `INVALID_REJECT`.
- E4: `quarantine = 0` (validator hanya cek format ISO) → `VALID_PASS`, tapi SLA tetap bocor.

### Isi `tradeoff_analysis.md`
- Tabel 10 run (kolom: valid, quar, qrate, gate10, completeness).
- Kenapa E2 bervariasi: proporsi *omission* (baris hilang) vs *missing value* (field kosong) berbeda tiap seed; omission mengurangi denominator sehingga rate bergeser.
- Threshold ketat (2%) = banyak false rejection, operasional macet.
- Threshold longgar (25%) = data buruk lolos, laporan SLA salah.
- E4: `0%` bukan berarti aman — fault timeliness tidak terdeteksi kontrak.
- Lampirkan potongan `valid_output.json` + `quarantine_output.json` satu run E2.

---

## 6. C04 — Reproducibility

**Pertanyaan:** buktikan Dataset B deterministik: seed sama → hash sama; seed beda → hash beda.

### Langkah

```powershell
# 6.1 seed A, run pertama
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-generate-data.ps1" `
  -GroupConfigPath "UAS-DATA-QUALITY\config\group_config.json" `
  -OutputDir "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C04-REPRODUCIBILITY\run_seedA_1"

# 6.2 seed A, run kedua (folder beda)
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-generate-data.ps1" `
  -GroupConfigPath "UAS-DATA-QUALITY\config\group_config.json" `
  -OutputDir "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C04-REPRODUCIBILITY\run_seedA_2"

# 6.3 config uji seed B (202601 + 100 = 202701), JANGAN ubah config utama
python -c "import json; from pathlib import Path; cfg=json.loads(Path('UAS-DATA-QUALITY/config/group_config.json').read_text()); cfg['generation_seed']=int(cfg['generation_seed'])+100; Path('UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/seedB_config.json').write_text(json.dumps(cfg, indent=2))"
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-generate-data.ps1" `
  -GroupConfigPath "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C04-REPRODUCIBILITY\seedB_config.json" `
  -OutputDir "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C04-REPRODUCIBILITY\run_seedB"

# 6.4 bandingkan tiga hash
python -c "import json; from pathlib import Path; dirs=['run_seedA_1','run_seedA_2','run_seedB']; [print(d, json.loads(Path(f'UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/{d}/GRP-03_dataset_manifest.json').read_text())['canonical_records_sha256']) for d in dirs]"
```

### Yang harus muncul
| Folder | canonical_records_sha256 | record |
|---|---|---|
| `run_seedA_1` | `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64` | 500 |
| `run_seedA_2` | sama persis dengan seedA_1 dan Dataset B resmi | 500 |
| `run_seedB` | **berbeda** | 500, 0 quarantine |

### Isi `reproducibility_report.md`
- Tabel 3 hash + hash Dataset B resmi.
- Peran `generation_seed` (menentukan isi dataset) vs `fault_injection_seed` (menentukan kerusakan per run, tidak mengubah dataset).
- Kenapa 4 anggota harus menghasilkan hash sama: bukti dataset identik, bukan hasil acak lokal.
- Beda `raw_file_sha256` (byte file, sensitif CRLF) vs `canonical_records_sha256` (isi record setelah dinormalisasi).
- Bukti 1 angka seed mengubah seluruh dataset.

---

## 7. Masalah yang sering muncul & solusinya

| Gejala | Penyebab | Solusi |
|---|---|---|
| `(NoSuchBucket) ... PutObject` | bucket MinIO belum ada | `python "2. Processing & Storage\scripts\init_minio.py" --endpoint http://localhost:9000 --bucket campusflow` |
| `[WARN] Toolchain dbt` / `dbt: not found` | container `airflow-scheduler` pernah di-recreate | `docker compose exec -T airflow-scheduler uv tool install --with dbt-postgres dbt-core --python 3.12` |
| Port 8080/5432/3000 sudah dipakai → container gagal start | service Windows native (PEMHTTPD, postgresql-x64-17, Grafana) jalan | PowerShell **as Administrator**: `Stop-Service PEMHTTPD-x64,postgresql-x64-17,Grafana`. Nyalakan lagi setelah selesai: `Start-Service ...` |
| `[FAIL] Hash mismatch ...` di preflight | git mengubah LF→CRLF di Windows | `git config core.autocrlf false`, lalu `git checkout -- <file yang disebut>`; pastikan `.gitattributes` berisi `* -text` |
| `Run already completed at ...` | menjalankan ulang folder yang sudah terisi | tambahkan `--resume` (atau `-Resume` di `uas-run.ps1`). Jangan `--force` |
| `ModuleNotFoundError: experiments` | perintah dijalankan dari folder salah | jalankan dari root `DPW-14` |
| `relation "gold.fct_canteen_transactions" does not exist` | baseline `warehouse_db` belum dimuat | `Get-Content -Raw "init-warehouse-baseline.sql" \| docker compose exec -T postgres psql -U postgres -v ON_ERROR_STOP=1` lalu cek 238 |
| `localhost:3000` connection refused padahal container `gitea` healthy | service Windows (Grafana/PEMHTTPD) sempat memegang port 3000, lalu dimatikan; docker-proxy tidak rebind otomatis | `docker compose restart gitea`, lalu cek `netstat -ano \| findstr :3000` (harus muncul `LISTENING`) |
| `Stop-Service ... Cannot open ... service` | PowerShell tidak elevated | buka `Win+X` → **Terminal (Admin)**, ulangi `Stop-Service` |
| `error during connect ... dockerDesktopLinuxEngine` | Docker Desktop mati | start Docker Desktop, tunggu `docker info` sukses |
| File jadi 0 byte / placeholder | OneDrive belum sinkron | tunggu sync, jangan edit file yang sama dengan `Get-Content \| Set-Content` |
| `uas-collect-individual` → `[INCOMPLETE]` | `INDIVIDUAL-SUMMARY.md` belum ada atau salah satu C01–C04 kosong | lengkapi: tiap folder C wajib punya minimal 1 file + summary |

Catatan penting:
- `preflight_GRP-03.json` berubah setiap preflight (berisi path mesin). Itu normal, jangan di-commit.
- Jangan pernah `docker compose down -v` — volume Postgres/MinIO hilang.
- Jangan mengubah `BatchValidator`, Dataset A, `uas_locked_matrix.json`, atau `max_error_rate_percent`.

---

## 8. Tempat memantau & screenshot untuk dokumentasi/demo

### 8.1 Peta akses semua sistem

| Sistem | Alamat | Login | Untuk apa |
|---|---|---|---|
| Airflow UI | http://localhost:8080 | `admin` / `admin` | graph DAG, status run, log task |
| Airflow API | http://localhost:8080/api/v2/monitor/health | JWT (otomatis oleh script) | cek scheduler/triggerer sehat |
| MinIO Console | http://localhost:9001 | `minioadmin` / `minioadmin123` | isi bucket `campusflow`, file valid/quarantine |
| MinIO API | http://localhost:9000 | key `minioadmin` / `minioadmin123` | dipakai Spark/dbt/script |
| Gitea | http://localhost:3000 | `campusflow_admin` / `CfAdmin#2026!Secured_k9X` | repo `campusflow/campusflow-pipeline`: source DAG, history commit, runner |
| Spark Master UI | http://localhost:8081 | - | job Spark saat fullstack |
| Spark Worker UI | http://localhost:8082 | - | worker & executor |
| Spark Jobs | http://localhost:5050 | - | daftar job |
| Mock REST API | http://localhost:8000/events | - | sumber data kanal REST |
| Webhook Receiver | http://localhost:5001 | - | alert pipeline masuk di sini |
| Postgres | `localhost:5432` | superuser `postgres` / `warehouse_secret123`; db user `warehouse_user` / `warehouse_secret123` | `warehouse_db` (238 baris di `gold.fct_canteen_transactions`), `warehouse_exp_db` |
| Kafka | `localhost:9092` | - | topik stream |
| Docker | `docker ps` | - | 13 container CampusFlow |

### 8.2 Yang dipantau per challenge

**C01 (Fault Diagnosis)** — tidak perlu UI, semua bukti di file kerja:
- `work/GRP-03/SCN-E1-ACC/run_01/quarantine_output.json` → record ditolak + `error_reasons`
- `work/GRP-03/SCN-E1-ACC/run_01/valid_output.json` → contoh fault yang lolos (false negative)
- `work/GRP-03/SCN-E3-CONS/run_01/experiment_result.json` → `quarantine=0`, `FN=75`
- `execution_log.txt` tiap run

**C02 (Pipeline Recovery)** — di sini UI benar-benar dipakai:
- `docker ps --format "{{.Names}}\t{{.Status}}"` → 13 container `healthy`
- http://localhost:8080/api/v2/monitor/health → `scheduler`, `triggerer`, `dag_processor` = healthy
- `preflight_before/01-ENVIRONMENT/preflight_GRP-03.json` → `status: PASS`
- `work/GRP-03/group_execution_summary.json` → 4 `SKIPPED_ALREADY_COMPLETED` + `run_04` `COMPLETED`
- Postgres: `SELECT COUNT(*) FROM gold.fct_canteen_transactions;` → `238`

**C03 (Trade-off)**:
- `work/GRP-03/experiment_summary.csv` → 10 baris E2+E4, kolom `quarantine_rate_percent`
- potongan `valid_output.json` + `quarantine_output.json` satu run E2

**C04 (Reproducibility)**:
- tiga `GRP-03_dataset_manifest.json` (`run_seedA_1`, `run_seedA_2`, `run_seedB`) → bandingkan `canonical_records_sha256`
- `seedB_config.json` → bukti seed diubah di salinan, bukan config utama

**Demo fullstack (kalau ditanya "mana buktinya pipeline jalan")**:
- Airflow → tab **Graph** `campusflow_canteen_e2e_dag`, pilih run `fs_GRP-03_...`, lihat 13 task + status
- Airflow → klik task `validate_data_contract` → tab **Logs**
- MinIO → `campusflow/experiments/fullstack/GRP-03/SCN-E2-COMP/run_01/` → folder `raw/validated`, `quarantine/invalid_transactions`, `metrics`
- Gitea → http://localhost:3000/campusflow/campusflow-pipeline → `3. Orchestration & Monitoring/dags/campusflow_canteen_e2e_dag.py` → tombol **History**
- Webhook → `docker logs webhook-receiver --tail 30` → payload `severity: CRITICAL`
- Spark → http://localhost:8081 saat run fullstack berjalan (kalau sudah selesai, job hilang; screenshot harus saat run)
- Postgres → `docker compose exec -T postgres psql -U postgres -c "\l"` (cek `warehouse_exp_db` ada) lalu `psql -U postgres -d warehouse_db -c "SELECT COUNT(*) FROM gold.fct_canteen_transactions;"`

### 8.3 Daftar screenshot yang harus diambil

Bukti visual individu menempel di folder challenge masing-masing, bernomor urut:
```
UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\
  C01-FAULT-DIAGNOSIS\evidence\
    1. Metrik E1 vs E3.png / .txt
    2. Quarantine E1 record ditolak.png / .txt
    3. False negative E1.png / .txt
  C02-PIPELINE-RECOVERY\evidence\    C03-DATA-QUALITY-TRADEOFF\evidence\
  C04-REPRODUCIBILITY\evidence\
```
Bukti kelompok tetap terpisah di `UAS-DATA-QUALITY\submissions\evidence\group\` (kosong sampai merge).

Buat folder evidence tiap challenge:
```powershell
New-Item -ItemType Directory -Force "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\evidence" | Out-Null
```

Cara membuat PNG bukti bergaya jendela terminal (perintah + output asli, footer memuat sumber + waktu):
```powershell
$dir = "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C01-FAULT-DIAGNOSIS\evidence"
# 1. jalankan perintah yang mau dibuktikan, simpan output aslinya
$cmd = 'python -c "import json; q=json.load(open(''UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/work/GRP-03/SCN-E1-ACC/run_01/quarantine_output.json'')); print(''ditolak:'', len(q)); print(json.dumps(q[0], indent=1))"'
Set-Content "C:\Users\Lenovo\AppData\Local\Temp\cmd.txt" $cmd -Encoding utf8
Invoke-Expression $cmd | Out-File "$dir\2. Quarantine E1 record ditolak.txt" -Encoding utf8
# 2. render jadi PNG
python "UAS-DATA-QUALITY\scripts\evidence_snapshot.py" `
  --caption "DPW_UAS_C01_S2_quarantine" --prompt 'PS C:\...\DPW-14>' `
  --command-file "C:\Users\Lenovo\AppData\Local\Temp\cmd.txt" `
  --source "$dir\2. Quarantine E1 record ditolak.txt" --body-file "$dir\2. Quarantine E1 record ditolak.txt" `
  --out "$dir\2. Quarantine E1 record ditolak.png"
```

**C01 — 3 bukti (sudah dibuat)**

| Nama file | Isi |
|---|---|
| `1. Metrik E1 vs E3` | tabel metrik E1 vs E3: recall 0,6267 vs 0,0; FN 28 vs 75 |
| `2. Quarantine E1 record ditolak` | 47 record ditolak, sebaran field, satu record + `error_reasons` |
| `3. False negative E1` | 28 record lolos, rincian tipe fault, 2 contoh record |

**C02 — 4 bukti**

| Nama file | Isi |
|---|---|
| `1. Docker 13 container healthy` | `docker ps` container stack DPW-14 |
| `2. Preflight READY` | output preflight `-CheckDocker` + path `preflight_before` |
| `3. Resume summary` | `group_execution_summary.json`: 4 `SKIPPED_ALREADY_COMPLETED` + `run_04 COMPLETED` |
| `4. Warehouse 238 baris` | hasil `SELECT COUNT(*)` = `238` |

**C03 — 2 bukti**

| Nama file | Isi |
|---|---|
| `1. Tabel 10 run E2 dan E4` | output perintah 5.3: `qrate`, `gate10`, `completeness` |
| `2. JSON E2 valid dan quarantine` | potongan `valid_output.json` + `quarantine_output.json` satu run E2 |

**C04 — 2 bukti**

| Nama file | Isi |
|---|---|
| `1. Tiga hash seed` | hash `run_seedA_1`, `run_seedA_2`, `run_seedB` |
| `2. Manifest seedA_1` | isi `GRP-03_dataset_manifest.json` (seed 202601, 500 record) |

**Demo / viva — folder terpisah**
```
UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\screenshots_demo\
```

Buat dulu foldernya (folder ini ikut ter-zip karena berada di dalam `INDIVIDUAL-CHALLENGES`):
```powershell
New-Item -ItemType Directory -Force "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\screenshots_demo" | Out-Null
```

| Nama file | Isi |
|---|---|
| `D01_airflow_graph.png` | graph DAG + run id + status task |
| `D02_airflow_task_log.png` | log `validate_data_contract` atau `execute_dbt_models` |
| `D03_minio_valid_quarantine.png` | isi `run_01/raw/validated` + `quarantine/invalid_transactions` dengan ukuran file |
| `D04_gitea_dag_history.png` | halaman History file DAG di Gitea |
| `D05_webhook_alert.png` | `docker logs webhook-receiver` berisi alert CRITICAL |
| `D06_preflight_ready.png` | preflight `-CheckDocker` semua `[PASS]` |

### 8.4 Cara mengambil screenshot yang rapi

1. `Win + Shift + S` → pilih area → simpan langsung ke folder tujuan (jangan lewat clipboard saja).
2. **Wajib ikut terlihat:** address bar/URL (untuk web), nama file di title bar editor, dan jam/tanggal kalau memungkinkan.
3. Jangan crop bagian yang memuat nama file atau angka penting.
4. Jangan pernah memotret isi `.env` atau password yang terlihat. Kalau muncul token di terminal, tutupi/ulangi perintah tanpa token.
5. Ukuran wajar < 2 MB per file, format `.png`.
6. Untuk angka yang penting, **tambahkan bukti teks** juga — lebih tahan daripada gambar:
   ```powershell
   docker ps --filter "label=com.docker.compose.project=dpw-p14-campusflow" --format "{{.Names}}`t{{.Status}}" | Out-File "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\evidence\1. Docker 13 container healthy.txt"
   docker compose exec -T postgres psql -U postgres -d warehouse_db -t -A -c "SELECT COUNT(*) FROM gold.fct_canteen_transactions;" | Out-File "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\evidence\4. Warehouse 238 baris.txt"
   ```
7. Cara praktis: simpan output ke `.txt` bernomor, lalu render jadi `.png` dengan `scripts\evidence_snapshot.py` (lihat 8.3). Header gambar otomatis memuat path sumber + waktu.

### 8.5 Jangan lupa pertanyaan demo
Setiap challenge punya 3–4 pertanyaan di bagian **11. Demonstration Questions** pada `UAS-DATA-QUALITY/challenges/C01..C04-*.md`. Siapkan jawaban singkat berbasis angka yang kamu dapat. Contoh yang paling sering ditanya:
- kenapa `-Force` tidak dianjurkan saat recovery (C02)
- kenapa E2 bisa `< 10%` di satu run dan `> 10%` di run lain (C03)
- beda `generation_seed` vs `fault_injection_seed` (C04)
- kenapa `BatchValidator` bisa `FN = 75` di E3 (C01)

---

## 9. INDIVIDUAL-SUMMARY.md

```powershell
Copy-Item "UAS-DATA-QUALITY\templates\individual_summary_template.md" "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\INDIVIDUAL-SUMMARY.md"
```
Isi: identitas (Randi, 332460013, M2, GRP-03), ringkasan tiap challenge (angka nyata), status kelengkapan, dan kesimpulan kompetensi.

---

## 10. Pengemasan akhir

```powershell
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-collect-individual.ps1" -GroupId GRP-03 -StudentId 332460013
```
Hasil:
```
UAS-DATA-QUALITY\submissions\GRP-03_332460013_INDIVIDUAL_CHALLENGE.zip
UAS-DATA-QUALITY\submissions\GRP-03_332460013_INDIVIDUAL_CHALLENGE.sha256
```
Kalau `[INCOMPLETE]`, baca daftar `missing_items` yang dicetak, lengkapi, ulangi.

---

## 11. Checklist akhir

- [ ] `C01/work` ada E1 + E3, `diagnosis_report.md` lengkap (tabel + 2 contoh record)
- [ ] `C02/preflight_before` ada, `work` 5/5 COMPLETED, `warehouse_db` 238, `recovery_log.md`
- [ ] `C03/work` ada E2 5 + E4 5, `tradeoff_analysis.md` dengan tabel 10 baris
- [ ] `C04` tiga folder + `seedB_config.json`, hash A=A=B? tidak: A=A dan B beda, `reproducibility_report.md`
- [ ] `INDIVIDUAL-SUMMARY.md` terisi
- [ ] ZIP + `.sha256` di `submissions/`
- [ ] `02-BASELINE`..`08-REPORTING` tidak ikut diubah
