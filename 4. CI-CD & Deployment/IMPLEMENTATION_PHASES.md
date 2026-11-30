# Implementation Phases & Tracking — Layer 4: CI/CD & Deployment

> **Petunjuk Pelaksanaan Bertahap untuk Agent `agy`**  
> **Target Folder**: `4. CI-CD & Deployment/`  
> **Master Architecture Contract**: [05-LAYER-4-CI-CD-AND-DEPLOYMENT.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/05-LAYER-4-CI-CD-AND-DEPLOYMENT.md)  
> **Global Roadmap**: [GLOBAL-IMPLEMENTATION-ROADMAP.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/GLOBAL-IMPLEMENTATION-ROADMAP.md)

---

## 1. Progress State Tracker

| Phase | Modul / Komponen | Status | Target Deliverables | Gate Checkpoint / Acceptance |
|---|---|---|---|---|
| **Phase 4.1** | Gitea Server & Repository | `COMPLETED` | `docker-compose.layer4.yml`, `gitea/init_gitea.sh` | Gitea UI 3000 aktif, repo `campusflow-pipeline` ready. |
| **Phase 4.2** | act_runner Daemon Setup | `COMPLETED` | `runner/config.yaml`, `register_runner.sh` | Runner registered, docker socket aktif. |
| **Phase 4.3** | CI Pipeline (Ruff + Pytest) | `COMPLETED` | `.gitea/workflows/ci-cd.yaml`, `linters/ruff.toml` | CI workflow lolos (lint, unit tests, DAG validation). |
| **Phase 4.4** | Airflow GitDagBundle Sync | `COMPLETED` | Konfigurasi bundle Airflow ke Gitea | Airflow DAG Processor menarik update branch `main`. |
| **Phase 4.5** | CD Deployment Verification | `COMPLETED` | `scripts/verify_deployment.py` | Skrip memvalidasi commit SHA & DAG di Airflow API. |
| **Phase 4.6** | Test Suite & Standalone Integration | `COMPLETED` | `tests/`, `docker-compose.layer4.yml` | `pytest tests/` pass, push trigger sukses end-to-end. |

---

## 2. Rincian Eksekusi Setiap Phase

### Phase 4.1 — Gitea Server & Repository Auto-Provisioning
* **Tujuan**: Menjalankan Gitea self-hosted dan menginisialisasi repository kode otomatis.
* **Langkah-Langkah**:
  1. Definisikan service `gitea` di `docker-compose.layer4.yml` (port Web `3000`, SSH `2222`, volume `campusflow_gitea_data`).
  2. Sambungkan ke database `gitea_db` di PostgreSQL.
  3. Buat skrip `gitea/init_gitea.sh`:
     - Membuat user admin `campusflow_admin`.
     - Membuat organisasi `campusflow`.
     - Membuat repository `campusflow-pipeline`.
     - Mengaktifkan fitur Gitea Actions pada repository.
* **Perintah Pengujian Mandiri**:
  ```bash
  docker compose -f docker-compose.layer4.yml up -d gitea
  bash gitea/init_gitea.sh
  curl -s http://localhost:3000/api/v1/version | grep '"version"'
  ```
* **Kriteria Selesai (DoD)**: Gitea online, repo `campusflow-pipeline` dapat di-clone via HTTP.

---

### Phase 4.2 — act_runner Registration & Socket Verification
* **Tujuan**: Mendaftarkan act_runner agar dapat mengeksekusi workflow Gitea Actions.
* **Langkah-Langkah**:
  1. Buat skrip `runner/register_runner.sh` untuk mengambil runner token dari Gitea API dan mendaftarkan runner.
  2. Definisikan container `act_runner` dengan mount `/var/run/docker.sock`.
* **Perintah Pengujian Mandiri**:
  ```bash
  docker compose -f docker-compose.layer4.yml up -d act_runner
  docker logs act_runner --tail 20 | grep "Runner is active"
  ```
* **Kriteria Selesai (DoD)**: Runner muncul dengan status hijau (*idle/active*) di tab Actions settings Gitea.

---

### Phase 4.3 — CI Pipeline Workflow Implementation
* **Tujuan**: Mengimplementasikan workflow otomatis saat terjadi Git Push / PR.
* **Langkah-Langkah**:
  1. Siapkan `linters/ruff.toml` dengan aturan linting ketat (PEP8, unused imports, format).
  2. Buat skrip `scripts/validate_dags.py` untuk menguji:
     - Apakah ada import error.
     - Apakah ada cycle dependency (siklus).
     - Apakah semua task memiliki timeout.
  3. Buat `.gitea/workflows/ci-cd.yaml` yang mengeksekusi:
     - Stage 1: Ruff Linting & Formatting.
     - Stage 2: Pytest Unit & Contract Tests.
     - Stage 3: DAG Integrity Validation.
* **Perintah Pengujian Mandiri**:
  ```bash
  ruff check ../ --config linters/ruff.toml
  python scripts/validate_dags.py --dag-dir "../3. Orchestration & Monitoring/dags"
  ```
* **Kriteria Selesai (DoD)**: Workflow CI berjalan sukses di act_runner saat kode di-push.

---

### Phase 4.4 — Airflow GitDagBundle Auto-Sync Integration
* **Tujuan**: Menghubungkan Airflow DAG Processor langsung ke repo Gitea menggunakan fitur `GitDagBundle`.
* **Langkah-Langkah**:
  1. Daftarkan Git connection di Airflow (`conn_gitea_repo`) mengarah ke `http://gitea:3000/campusflow/campusflow-pipeline.git`.
  2. Konfigurasi `GitDagBundle` di Airflow dengan interval refresh 10 detik.
* **Perintah Pengujian Mandiri**:
  ```bash
  docker logs airflow-dag-processor --tail 30 | grep "campusflow_repo"
  ```
* **Kriteria Selesai (DoD)**: Commit baru yang di-push ke Gitea otomatis ditarik oleh Airflow DAG Processor dalam waktu < 30 detik.

---

### Phase 4.5 — CD Deployment Verification Script
* **Tujuan**: Membuktikan bahwa versi commit yang dideploy telah aktif di Airflow.
* **Langkah-Langkah**:
  1. Buat skrip `scripts/verify_deployment.py`:
     - Parameter: `--commit-sha <sha>` dan `--airflow-url <url>`.
     - Mengecek Airflow REST API:
       * `GET /api/v1/dags/campusflow_canteen_e2e_dag`
       * Memastikan `is_paused` bernilai false dan `has_import_errors` bernilai false.
     - Mengembalikan exit code 0 jika lolos, exit code 1 jika gagal.
  2. Integrasikan skrip ini sebagai step terakhir pada job `verify-deployment` di workflow Gitea Actions.
* **Perintah Pengujian Mandiri**:
  ```bash
  python scripts/verify_deployment.py --mock-success
  ```
* **Kriteria Selesai (DoD)**: Skrip sukses memverifikasi commit dan menandai deployment berhasil.

---

### Phase 4.6 — Test Suite & Standalone Integration
* **Tujuan**: Menjalankan regression test suite untuk komponen CI/CD.
* **Langkah-Langkah**:
  1. Jalankan `pytest tests/ -v`.
  2. Update status tabel progress di atas menjadi `COMPLETED`.
