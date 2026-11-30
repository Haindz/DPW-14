# 05 — Layer 4: CI/CD & Deployment Contract

> **Target Folder**: `4. CI-CD & Deployment/`  
> **DPW Pertemuan 14 — CampusFlow End-to-End Data Processing Platform**

---

## 1. Lingkup & Batasan Layer (Scope & Boundary)

Layer 4 mengimplementasikan arsitektur GitOps, Continuous Integration, dan Continuous Deployment otomatis:
1. **Gitea Service**: Server Git self-hosted lokal sebagai *Source of Truth* kode pipeline dan DAG.
2. **act_runner Service**: Runner resmi Gitea Actions untuk mengeksekusi workflow CI/CD di dalam kontainer Docker.
3. **Automated CI Pipeline**: Memvalidasi kode secara ketat menggunakan **Ruff** (linting), **Pytest** (unit tests), dan **DAG Integrity Validator**.
4. **Git-based DAG Bundle Deployment**: Mekanisme sinkronisasi otomatis kode DAG dari Gitea ke Airflow 3.4.0 DAG Processor melalui fitur `GitDagBundle`.
5. **Deployment Verification**: Skrip verifikasi paska-deploy yang memvalidasi bahwa Airflow API Server telah menyerap commit Git terbaru dan DAG siap dieksekusi tanpa error.

---

## 2. Dependensi Antar-Layer

- **Upstream**:
  - `PostgreSQL Shared DB`: Menggunakan database `gitea_db` (Port `5432`, user `gitea_user`).
  - Mengambil source code dan DAG dari seluruh layer untuk divalidasi di CI.
- **Downstream**:
  - `3. Orchestration & Monitoring`: Menyediakan repository Git lokal yang dibaca oleh `airflow-dag-processor` dan melakukan verifikasi ke `airflow-api-server` (Port `8080`).

---

## 3. Spesifikasi Komponen Layer 4

### 3.1 Komponen 1: Gitea Server
- **Container Name**: `gitea`
- **Image**: `gitea/gitea:1.22-rootless` (atau `gitea/gitea:1.22`)
- **Host Ports**: Web UI `3000` | SSH `2222` (Internal `22`)
- **Network**: `gitops-network`, `database-network`
- **Database Connection**: `postgresql://gitea_user:gitea_secret123@postgres:5432/gitea_db`
- **Konfigurasi Awal Repository**:
  - Org/Owner: `campusflow`
  - Repo Name: `campusflow-pipeline`
  - Default Branch: `main`
  - Enable Actions: `true` (di `app.ini`)

### 3.2 Komponen 2: act_runner Service
- **Container Name**: `act_runner`
- **Image**: `gitea/act_runner:latest` (atau tag stabil `0.2.11`)
- **Network**: `gitops-network`, `airflow-network`
- **Volume Mount**: `/var/run/docker.sock:/var/run/docker.sock` (untuk mengeksekusi job kontainer)
- **Runner Labels**: `ubuntu-latest:docker://catthehacker/ubuntu:act-latest,python-3.11:docker://python:3.11-slim`
- **Environment**:
  - `GITEA_INSTANCE_URL=http://gitea:3000`
  - `GITEA_RUNNER_REGISTRATION_TOKEN=<generated-token>`

### 3.3 Komponen 3: Workflow CI/CD (`.gitea/workflows/ci-cd.yaml`)
Pipeline dijalankan setiap kali terjadi `push` atau `pull_request` ke branch `main`:

```yaml
name: CampusFlow CI/CD Pipeline

on:
  push:
    branches: [ main ]
  pull_request:
    branches: [ main ]

jobs:
  lint-and-format:
    name: Lint & Code Style Check (Ruff)
    runs-on: ubuntu-latest
    steps:
      - name: Checkout Code
        uses: actions/checkout@v4

      - name: Set up Python 3.11
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install Ruff
        run: pip install ruff

      - name: Run Ruff Linter
        run: ruff check .

      - name: Run Ruff Format Check
        run: ruff format --check .

  unit-tests:
    name: Unit & Contract Tests (Pytest)
    runs-on: ubuntu-latest
    needs: lint-and-format
    steps:
      - name: Checkout Code
        uses: actions/checkout@v4

      - name: Set up Python 3.11
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Install Dependencies
        run: pip install -r requirements-test.txt

      - name: Run Pytest Test Suite
        run: pytest tests/ -v --junitxml=test-results.xml

  dag-validation:
    name: Airflow DAG Integrity & Security Check
    runs-on: ubuntu-latest
    needs: unit-tests
    steps:
      - name: Checkout Code
        uses: actions/checkout@v4

      - name: Validate DAG Syntax & Cycle Detection
        run: python scripts/validate_dags.py --dag-dir "3. Orchestration & Monitoring/dags"

  verify-deployment:
    name: CD Verification & Airflow Sync Check
    runs-on: ubuntu-latest
    needs: dag-validation
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    steps:
      - name: Checkout Code
        uses: actions/checkout@v4

      - name: Verify DAG in Airflow API
        env:
          AIRFLOW_API_URL: http://airflow-api-server:8080
          AIRFLOW_USER: admin
          AIRFLOW_PASSWORD: admin_password
        run: python scripts/verify_deployment.py --commit-sha ${{ github.sha }}
```

### 3.4 Komponen 4: Airflow 3.4.0 GitDagBundle Contract
Untuk menerapkan Continuous Deployment tanpa restart container, Airflow 3.4.0 dikonfigurasi menggunakan `GitDagBundle`:

- **Bundle Name**: `campusflow_repo`
- **Git Repo URL**: `http://gitea:3000/campusflow/campusflow-pipeline.git`
- **Branch Tracked**: `main`
- **Refresh Interval**: `10` detik (atau via webhook API refresh)
- **Airflow Configuration** (`airflow.cfg` / env):
  ```ini
  AIRFLOW__DAG_PROCESSOR__DAG_BUNDLE_CONFIG_LIST=[{"name": "campusflow_repo", "classpath": "airflow.dag_processing.bundles.git.GitDagBundle", "kwargs": {"git_conn_id": "conn_gitea_repo", "tracking_ref": "main", "refresh_interval": 10, "subdir": "3. Orchestration & Monitoring/dags"}}]
  ```

### 3.5 Komponen 5: Skrip Deployment Verification (`scripts/verify_deployment.py`)
Skrip ini dipanggil pada tahap akhir workflow CD untuk membuktikan ketersediaan DAG:
1. Membaca commit SHA dari trigger Git Push.
2. Melakukan polling ke Airflow REST API: `GET /api/v1/dags/campusflow_canteen_e2e_dag`.
3. Memeriksa `is_paused == false` dan `has_import_errors == false`.
4. Memvalidasi metadata bundle commit sesuai dengan SHA terkini.
5. Menghasilkan exit code 0 jika lolos, exit code 1 jika gagal/timeout (3 menit).

---

## 4. Struktur Folder Internal yang Disetujui

```text
4. CI-CD & Deployment/
├── .gitea/
│   └── workflows/
│       └── ci-cd.yaml          # Actions CI/CD pipeline definition
├── gitea/
│   ├── conf/
│   │   └── app.ini.template    # Gitea server configuration template
│   └── init_gitea.sh           # Auto-init script (admin user, repo, tokens)
├── runner/
│   ├── config.yaml             # act_runner daemon configuration
│   └── register_runner.sh      # Script to register runner with token
├── linters/
│   └── ruff.toml               # Strict linting rules
├── scripts/
│   ├── validate_dags.py        # CI DAG integrity check
│   └── verify_deployment.py    # CD deployment verification test
├── tests/
│   ├── test_linter_rules.py    # Ensures ruff configuration is valid
│   └── test_verify_script.py   # Unit test for deployment verification logic
├── docker-compose.layer4.yml   # Standalone compose for Gitea + act_runner
├── requirements.txt            # Dev dependencies (ruff, pytest, requests)
└── LAYER_CONTRACT.md           # Operational instructions for agy
```

---

## 5. Prosedur Verifikasi Mandiri (Self-Verification for `agy`)

```bash
# 1. Jalankan Unit Tests Layer 4
pytest tests/ -v

# 2. Uji Skrip Validasi DAG
python scripts/validate_dags.py --dag-dir "../3. Orchestration & Monitoring/dags"

# 3. Uji Ruff Linter secara Mandiri
ruff check ../ --config linters/ruff.toml

# 4. Uji Registrasi Runner & Gitea API Healthcheck
curl -s http://localhost:3000/api/v1/version | grep '"version"'

# 5. Uji Skrip Deployment Verification (Dry Run)
python scripts/verify_deployment.py --mock-success
```
