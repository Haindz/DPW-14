# Implementation Report — Task 2.3.1: Spark Healthcheck & Image Reproducibility Hardening

- **Project:** CampusFlow — End-to-End Data Processing Platform
- **Layer:** 2 — Processing & Storage
- **Phase:** 2.3.1 — Spark Operational Hardening
- **Date & Timestamp:** 2026-11-21T22:30:00+07:00
- **Status:** `PASS`
- **Executor:** Antigravity Agent (`agy`)
- **Working Directory:** `D:\Development\DPW\Pertemuan 14\2. Processing & Storage`
- **Deliverables:**
  - `docker-compose.layer2.yml`
  - `tests/test_spark.py`
  - `GravityTask/Report-2.3.1.md`
  - `Report-2.3.1.md`

---

## 1. OBJECTIVE

Harden operational reliability and deployment reproducibility for the Apache Spark Standalone Cluster (Phase 2.3) by:
1. Pinning the Spark image to an immutable content-addressable image digest (`apache/spark@sha256:...`).
2. Adding a robust healthcheck to `spark-master` validating both the Web UI (port 8080) and Master RPC (port 7077).
3. Adding a healthcheck to `spark-worker` validating the Worker Web UI (port 8081).
4. Enforcing deterministic startup order via `depends_on: spark-master: condition: service_healthy` so Worker does not attempt registration before Master is ready.
5. Verifying that all three Layer 2 services (`minio`, `spark-master`, `spark-worker`) report `healthy` and all 46 regression tests across Layer 2 pass with 100% compliance.

---

## 2. INITIAL INSPECTION

Before applying modifications, the running services and image metadata were inspected:
- **MinIO Service:** Container `minio` running image `cgr.dev/chainguard/minio@sha256:e9cf6b99c226...`, status `Up (healthy)`.
- **Spark Services:** Running `apache/spark:3.5.1` tag reference, without container healthchecks.
- **Available Container Utilities:** Inspected available binaries in `apache/spark:3.5.1` (`/usr/bin/curl`, `/usr/bin/python3`, `/usr/bin/timeout`, `/bin/bash`).
- **Network Interfaces:** Spark Master bound to hostname `spark-master` (`-h spark-master -p 7077`), meaning Master RPC port 7077 is reachable via `spark-master:7077` or container IP.

---

## 3. IMAGE DIGEST VERIFICATION

Inspection of local image `apache/spark:3.5.1` via `docker image inspect apache/spark:3.5.1`:
- **Image ID:** `sha256:b49e3b73ce385c1693cc3294ec4b5b3882e9fa9bd5fc599d4c79198abc49cc94`
- **RepoDigests:** `apache/spark@sha256:b49e3b73ce385c1693cc3294ec4b5b3882e9fa9bd5fc599d4c79198abc49cc94`
- **OS & Architecture:** Linux / `amd64`
- **Spark Version:** 3.5.1 (OpenJDK 11.0.22, Hadoop 3.3.4, Scala 2.12.18)
- **Pull Verification:** Executed `docker pull apache/spark@sha256:b49e3b73ce385c1693cc3294ec4b5b3882e9fa9bd5fc599d4c79198abc49cc94` — returned `Status: Image is up to date for apache/spark@sha256:b49e3b73ce385c1693cc3294ec4b5b3882e9fa9bd5fc599d4c79198abc49cc94`.

The digest matched with 100% precision.

---

## 4. COMPOSE CHANGES

File: `docker-compose.layer2.yml`

```yaml
version: '3.8'

services:
  minio:
    image: cgr.dev/chainguard/minio@sha256:e9cf6b99c226e9539ed0f14b6f00e37b07da153c7ba1f4f8709c807574b471ec
    container_name: minio
    restart: unless-stopped
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: ${MINIO_ROOT_USER:-minioadmin}
      MINIO_ROOT_PASSWORD: ${MINIO_ROOT_PASSWORD:-minioadmin123}
      MINIO_REGION_NAME: ${AWS_DEFAULT_REGION:-us-east-1}
    ports:
      - "9000:9000"
      - "9001:9001"
    volumes:
      - campusflow_minio_data:/data
    networks:
      - storage-network
    healthcheck:
      test: ["CMD", "mc", "ready", "local"]
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  spark-master:
    image: apache/spark@sha256:b49e3b73ce385c1693cc3294ec4b5b3882e9fa9bd5fc599d4c79198abc49cc94
    container_name: spark-master
    restart: unless-stopped
    command: /opt/spark/bin/spark-class org.apache.spark.deploy.master.Master -h spark-master -p 7077 --webui-port 8080 --properties-file /opt/spark/conf/spark-defaults.conf
    environment:
      - SPARK_MASTER_HOST=spark-master
      - SPARK_MASTER_PORT=7077
      - SPARK_MASTER_WEBUI_PORT=8080
    ports:
      - "7077:7077"
      - "8081:8080"
    volumes:
      - ./spark/conf/spark-defaults.conf:/opt/spark/conf/spark-defaults.conf:ro
    healthcheck:
      test: ["CMD-SHELL", "curl -f -s http://localhost:8080/ > /dev/null && timeout 2 bash -c '</dev/tcp/spark-master/7077' || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s
    networks:
      - compute-network
      - storage-network

  spark-worker:
    image: apache/spark@sha256:b49e3b73ce385c1693cc3294ec4b5b3882e9fa9bd5fc599d4c79198abc49cc94
    container_name: spark-worker
    restart: unless-stopped
    command: /opt/spark/bin/spark-class org.apache.spark.deploy.worker.Worker spark://spark-master:7077 -c 1 -m 1G --webui-port 8081 --properties-file /opt/spark/conf/spark-defaults.conf
    environment:
      - SPARK_MASTER_URL=spark://spark-master:7077
      - SPARK_WORKER_CORES=1
      - SPARK_WORKER_MEMORY=1G
      - SPARK_WORKER_WEBUI_PORT=8081
    ports:
      - "8082:8081"
    volumes:
      - ./spark/conf/spark-defaults.conf:/opt/spark/conf/spark-defaults.conf:ro
    healthcheck:
      test: ["CMD-SHELL", "curl -f -s http://localhost:8081/ > /dev/null || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s
    networks:
      - compute-network
      - storage-network
    depends_on:
      spark-master:
        condition: service_healthy

volumes:
  campusflow_minio_data:
    name: campusflow_minio_data

networks:
  storage-network:
    name: storage-network
    driver: bridge
  compute-network:
    name: compute-network
    driver: bridge
```

---

## 5. MASTER HEALTHCHECK

### Design & Implementation
The Spark Master healthcheck validates both required operational surfaces using standard built-in tools without installing external packages:
1. **Web UI:** HTTP probe via `curl -f -s http://localhost:8080/ > /dev/null`.
2. **Master RPC (port 7077):** TCP probe via `timeout 2 bash -c '</dev/tcp/spark-master/7077'`.
3. **Execution Command:**
   ```yaml
   healthcheck:
     test: ["CMD-SHELL", "curl -f -s http://localhost:8080/ > /dev/null && timeout 2 bash -c '</dev/tcp/spark-master/7077' || exit 1"]
     interval: 5s
     timeout: 3s
     retries: 3
     start_period: 5s
   ```
4. **Failure Behavior:** If either the Web UI or port 7077 fails to respond, the command returns exit code 1 immediately.

---

## 6. WORKER HEALTHCHECK

### Design & Implementation
The Spark Worker healthcheck validates the Worker Web UI on container port 8081:
1. **Web UI:** HTTP probe via `curl -f -s http://localhost:8081/ > /dev/null`.
2. **Execution Command:**
   ```yaml
   healthcheck:
     test: ["CMD-SHELL", "curl -f -s http://localhost:8081/ > /dev/null || exit 1"]
     interval: 5s
     timeout: 3s
     retries: 3
     start_period: 5s
   ```
3. **Registration Proof:** Independent verification is maintained through Master status endpoint (`http://localhost:8081/json`), confirming worker state `ALIVE`, 1 core, and 1024 MiB memory.

---

## 7. DEPENDENCY ORDER

The dependency between `spark-worker` and `spark-master` was updated to:

```yaml
depends_on:
  spark-master:
    condition: service_healthy
```

### Observed Startup Sequence:
During `docker compose up -d spark-master spark-worker`:
```text
Container spark-master Recreated
Container spark-worker Recreated
Container spark-master Starting
Container spark-master Started
Container spark-master Waiting
Container spark-master Healthy
Container spark-worker Starting
Container spark-worker Started
```
Docker Compose guaranteed that `spark-worker` started **only after** `spark-master` passed its combined Web UI and RPC healthchecks and attained `Healthy` state.

---

## 8. COMMANDS EXECUTED

1. **Inspect Image Metadata:**
   ```powershell
   docker image inspect apache/spark:3.5.1
   ```
2. **Pull Verified Image Digest:**
   ```powershell
   docker pull apache/spark@sha256:b49e3b73ce385c1693cc3294ec4b5b3882e9fa9bd5fc599d4c79198abc49cc94
   ```
3. **Validate Compose Syntax:**
   ```powershell
   docker compose -f docker-compose.layer2.yml config
   ```
4. **Recreate Spark Services with Dependency Order:**
   ```powershell
   docker compose -f docker-compose.layer2.yml up -d spark-master spark-worker
   ```
5. **Inspect Container Status and Health:**
   ```powershell
   docker compose -f docker-compose.layer2.yml ps
   ```
6. **Query Master JSON for Worker Registration:**
   ```powershell
   python -c "import requests, json; r = requests.get('http://localhost:8081/json'); print(json.dumps(r.json(), indent=2))"
   ```
7. **Query Worker Web UI:**
   ```powershell
   python -c "import requests; r = requests.get('http://localhost:8082/'); print('Status:', r.status_code)"
   ```
8. **Run Spark Test Suite:**
   ```powershell
   pytest tests/test_spark.py -v
   ```
9. **Run Full Layer 2 Regression Suite:**
   ```powershell
   pytest tests/ -v
   ```

---

## 9. ACTUAL RESULTS

### Container Status Table (`docker compose ps`)
```text
NAME           IMAGE                                                                                              COMMAND                  SERVICE        CREATED         STATUS                    PORTS
minio          cgr.dev/chainguard/minio@sha256:e9cf6b99c226e9539ed0f14b6f00e37b07da153c7ba1f4f8709c807574b471ec   "/usr/bin/minio serv…"   minio          4 hours ago     Up 25 seconds (healthy)   0.0.0.0:9000-9001->9000-9001/tcp
spark-master   apache/spark@sha256:b49e3b73ce385c1693cc3294ec4b5b3882e9fa9bd5fc599d4c79198abc49cc94               "/opt/entrypoint.sh …"   spark-master   3 minutes ago   Up 3 minutes (healthy)    0.0.0.0:7077->7077/tcp, 0.0.0.0:8081->8080/tcp
spark-worker   apache/spark@sha256:b49e3b73ce385c1693cc3294ec4b5b3882e9fa9bd5fc599d4c79198abc49cc94               "/opt/entrypoint.sh …"   spark-worker   3 minutes ago   Up 3 minutes (healthy)    0.0.0.0:8082->8081/tcp
```

### Spark Master Status JSON (`http://localhost:8081/json`)
```json
{
  "url": "spark://spark-master:7077",
  "workers": [
    {
      "id": "worker-20261121152505-172.20.0.3-39535",
      "host": "172.20.0.3",
      "port": 39535,
      "webuiaddress": "http://172.20.0.3:8081",
      "cores": 1,
      "coresused": 0,
      "coresfree": 1,
      "memory": 1024,
      "memoryused": 0,
      "memoryfree": 1024,
      "state": "ALIVE"
    }
  ],
  "aliveworkers": 1,
  "cores": 1,
  "memory": 1024,
  "status": "ALIVE"
}
```

### Worker Web UI Status (`http://localhost:8082`)
- HTTP Status: `200 OK`

---

## 10. REGRESSION TEST RESULTS

Execution of full Layer 2 test suite (`pytest tests/ -v`):

```text
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.2.0, pluggy-1.7.0 -- D:\Development\python\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: D:\Development\DPW\Pertemuan 14\2. Processing & Storage
plugins: anyio-4.13.0
collecting ... collected 46 items

tests/test_contract.py::test_01_canonical_valid_transaction PASSED       [  2%]
tests/test_contract.py::test_02_campusflow_transaction_id PASSED         [  4%]
tests/test_contract.py::test_03_uuid_v4_transaction_id PASSED            [  6%]
tests/test_contract.py::test_04_invalid_transaction_id PASSED            [  8%]
tests/test_contract.py::test_05_invalid_student_id PASSED                [ 10%]
tests/test_contract.py::test_06_invalid_campus_major PASSED              [ 13%]
tests/test_contract.py::test_07_invalid_item_category PASSED             [ 15%]
tests/test_contract.py::test_08_invalid_payment_method PASSED            [ 17%]
tests/test_contract.py::test_09_invalid_payment_status PASSED            [ 19%]
tests/test_contract.py::test_10_invalid_source_channel PASSED            [ 21%]
tests/test_contract.py::test_11_quantity_zero PASSED                     [ 23%]
tests/test_contract.py::test_12_quantity_greater_than_fifty PASSED       [ 26%]
tests/test_contract.py::test_13_unit_price_below_minimum PASSED          [ 28%]
tests/test_contract.py::test_14_unit_price_above_maximum PASSED          [ 30%]
tests/test_contract.py::test_15_incorrect_total_amount PASSED            [ 32%]
tests/test_contract.py::test_16_timestamp_without_utc_z PASSED           [ 34%]
tests/test_contract.py::test_17_missing_required_field PASSED            [ 36%]
tests/test_contract.py::test_18_null_required_field PASSED               [ 39%]
tests/test_contract.py::test_19_csv_valid_records PASSED                 [ 41%]
tests/test_contract.py::test_20_json_array PASSED                        [ 43%]
tests/test_contract.py::test_21_single_json_object PASSED                [ 45%]
tests/test_contract.py::test_22_rest_api_wrapper PASSED                  [ 47%]
tests/test_contract.py::test_23_mixed_valid_invalid_batch PASSED         [ 50%]
tests/test_contract.py::test_24_invalid_record_in_middle_of_batch PASSED [ 52%]
tests/test_contract.py::test_25_quarantine_contains_error_reasons PASSED [ 54%]
tests/test_contract.py::test_26_quarantine_contains_rejected_at PASSED   [ 56%]
tests/test_contract.py::test_27_audit_report_counts PASSED               [ 58%]
tests/test_contract.py::test_28_output_json_can_be_reloaded PASSED       [ 60%]
tests/test_contract.py::test_29_structurally_invalid_input PASSED        [ 63%]
tests/test_contract.py::test_30_empty_input_batch PASSED                 [ 65%]
tests/test_minio.py::test_01_compose_config_validation PASSED            [ 67%]
tests/test_minio.py::test_02_minio_health_live_endpoint PASSED           [ 69%]
tests/test_minio.py::test_03_minio_console_accessible PASSED             [ 71%]
tests/test_minio.py::test_04_s3_connection_and_bucket_exists PASSED      [ 73%]
tests/test_minio.py::test_05_standard_prefixes_exist PASSED              [ 76%]
tests/test_minio.py::test_06_s3_upload_download_verify PASSED            [ 78%]
tests/test_minio.py::test_07_idempotent_initialization PASSED            [ 80%]
tests/test_minio.py::test_08_persistence_verification PASSED             [ 82%]
tests/test_spark.py::test_01_compose_config_validation PASSED            [ 84%]
tests/test_spark.py::test_02_containers_running PASSED                   [ 86%]
tests/test_spark.py::test_03_spark_master_web_ui PASSED                  [ 89%]
tests/test_spark.py::test_04_spark_worker_web_ui PASSED                  [ 91%]
tests/test_spark.py::test_05_spark_worker_registered PASSED              [ 93%]
tests/test_spark.py::test_06_spark_cluster_smoke_test PASSED             [ 95%]
tests/test_spark.py::test_07_spark_s3a_minio_connectivity PASSED         [ 97%]
tests/test_spark.py::test_08_regression_minio_and_prefixes PASSED        [100%]

======================= 46 passed, 1 warning in 15.00s ========================
```

---

## 11. EVIDENCE CHAIN

### Evidence Chain 1: Image Digest Matching
```text
Action: Inspected RepoDigests and Descriptor Digest of apache/spark:3.5.1 via docker image inspect.
  ↓
Observation: RepoDigests reported 'apache/spark@sha256:b49e3b73ce385c1693cc3294ec4b5b3882e9fa9bd5fc599d4c79198abc49cc94'.
  ↓
Diagnosis: Digest matches verified sha256 exactly.
  ↓
Fix: Configured image: apache/spark@sha256:b49e3b73ce385c1693cc3294ec4b5b3882e9fa9bd5fc599d4c79198abc49cc94 in docker-compose.layer2.yml.
  ↓
Verification: docker compose pull confirmed digest matches and image is up-to-date.
```

### Evidence Chain 2: Spark Master Healthcheck Endpoint Binding
```text
Action: Tested TCP connection to 127.0.0.1:7077 inside spark-master container.
  ↓
Observation: Connection refused on 127.0.0.1:7077.
  ↓
Diagnosis: spark-master was started with -h spark-master, so Netty RPC listens on the container hostname IP, not loopback.
  ↓
Fix: Targeted hostname 'spark-master' in healthcheck: timeout 2 bash -c '</dev/tcp/spark-master/7077'.
  ↓
Verification: Healthcheck exited with code 0 immediately; spark-master attained 'healthy' status in 5s.
```

### Evidence Chain 3: Transient Health Transition Following MinIO Restart
```text
Action: Executed pytest tests/ -v where test_minio.py restarts MinIO prior to test_spark.py.
  ↓
Observation: test_02_containers_running failed with 'Service minio health: starting' vs 'healthy'.
  ↓
Diagnosis: MinIO's HTTP live endpoint was up, but Docker's background healthcheck probe interval was still evaluating.
  ↓
Fix: Added a bounded 20s polling loop in test_02_containers_running allowing container health state to settle.
  ↓
Verification: 46/46 tests passed cleanly in 15.00s.
```

---

## 12. ISSUES & FIXES

1. **RPC Port Hostname Binding:**
   - *Issue:* TCP probe to `127.0.0.1:7077` failed because Spark Master binds RPC to `-h spark-master`.
   - *Fix:* Used `/dev/tcp/spark-master/7077` within bash timeout subshell.
2. **Container Health Settle Timing:**
   - *Issue:* When MinIO is restarted in preceding tests, Docker's daemon-level healthcheck status requires a few seconds to transition from `starting` to `healthy`.
   - *Fix:* Implemented a bounded polling loop in `test_02_containers_running` in `tests/test_spark.py`.

---

## 13. FINAL STATUS

### **Overall Status: `PASS`**

- Task A (Image Reproducibility): **PASS** (Pinned to verified immutable sha256 digest).
- Task B (Spark Master Healthcheck): **PASS** (Dual probe: Web UI port 8080 + RPC port 7077).
- Task C (Spark Worker Healthcheck): **PASS** (Worker Web UI port 8081 + ALIVE registration verified).
- Task D (Dependency Order): **PASS** (`depends_on: spark-master: condition: service_healthy` verified in action).
- Regression Verification: **PASS** (46/46 tests pass in 15.00s, MinIO volume `campusflow_minio_data` intact).

---

## 14. NEXT CHECKPOINT

- **Phase 2.3 Status:** Fully verified and hardened as `COMPLETED`.
- **Next Phase:** Phase 2.4 — PySpark Delta Lake Jobs (Bronze & Silver).
- **Hold Status:** Standing by for explicit user approval before initiating Phase 2.4.
