# Operational Contract — Layer 4: CI/CD & Deployment

> **Petunjuk untuk Agent `agy` yang berjalan di folder ini**  
> **Phase Execution Guide**: [IMPLEMENTATION_PHASES.md](file:///D:/Development/DPW/Pertemuan%2014/4.%20CI-CD%20%26%20Deployment/IMPLEMENTATION_PHASES.md)  
> **Master Architecture Contract**: [05-LAYER-4-CI-CD-AND-DEPLOYMENT.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/05-LAYER-4-CI-CD-AND-DEPLOYMENT.md)  
> **Global Tracking & Debugging**: [GLOBAL-IMPLEMENTATION-ROADMAP.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/GLOBAL-IMPLEMENTATION-ROADMAP.md) | [DEBUGGING-AND-TRACKING-PLAYBOOK.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/DEBUGGING-AND-TRACKING-PLAYBOOK.md)

---

## 1. Misi Anda di Folder Ini

Anda adalah agent spesialis **CI/CD & GitOps Deployment** untuk platform CampusFlow. Tugas Anda:
1. Mengonfigurasi **Gitea Server** (Port `3000`/`2222`, database `gitea_db` di shared Postgres) sebagai *Source of Truth* repository DAG.
2. Mengonfigurasi **act_runner** (Gitea Actions daemon) dengan akses ke Docker socket untuk menjalankan job workflow CI.
3. Mengimplementasikan workflow CI/CD di `.gitea/workflows/ci-cd.yaml` yang menjalankan **Ruff** (linting), **Pytest** (unit tests), dan **DAG Validation**.
4. Mengonfigurasi integrasi deployment DAG menggunakan **Airflow 3.4.0 GitDagBundle**.
5. Mengimplementasikan skrip **Deployment Verification** (`scripts/verify_deployment.py`) yang memverifikasi sinkronisasi commit Git ke Airflow API Server paska Git Push.

---

## 2. Alur Pelaksanaan Bertahap (Phased Execution)

Jangan membuat semua komponen sekaligus! Ikuti panduan rinci di [IMPLEMENTATION_PHASES.md](file:///D:/Development/DPW/Pertemuan%2014/4.%20CI-CD%20%26%20Deployment/IMPLEMENTATION_PHASES.md):

1. **Phase 4.1**: Gitea Server & Repository Provisioning (`docker-compose.layer4.yml`, `gitea/init_gitea.sh`)
2. **Phase 4.2**: act_runner Registration & Socket Verification (`runner/register_runner.sh`)
3. **Phase 4.3**: CI Pipeline Workflow (`.gitea/workflows/ci-cd.yaml`, `linters/ruff.toml`)
4. **Phase 4.4**: Airflow GitDagBundle Auto-Sync Integration
5. **Phase 4.5**: CD Deployment Verification Script (`scripts/verify_deployment.py`)
6. **Phase 4.6**: Test Suite & Standalone Integration (`tests/`, `pytest`)

---

## 3. Batasan (Boundaries)

- **Dilarang**: Mengganti alur pipeline yang telah ditetapkan pada Pertemuan 13 (Gitea -> Actions -> act_runner -> Ruff -> Pytest -> DAG Validation -> CD Verification -> Airflow GitDagBundle).
- **Keamanan**: Akses Docker socket pada act_runner harus dibatasi hanya untuk repo terpercaya (`campusflow/campusflow-pipeline`).
- **Target Airflow**: API Server pada `http://airflow-api-server:8080`.

---

## 4. Perintah Validasi Mandiri

```bash
# 1. Jalankan unit test layer 4
pytest tests/ -v

# 2. Uji linter Ruff terhadap seluruh repository
ruff check ../ --config linters/ruff.toml

# 3. Uji validator DAG mandiri
python scripts/validate_dags.py --dag-dir "../3. Orchestration & Monitoring/dags"

# 4. Uji skrip verifikasi deployment (mode uji)
python scripts/verify_deployment.py --mock-success
```
