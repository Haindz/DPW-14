# CampusFlow — Graceful Shutdown & Persistence Guide

**Project:** CampusFlow — End-to-End Distributed Data Processing Platform  
**Document ID:** OPS-002  
**Version:** 1.0.0 (Production Verified)  
**Last Updated:** 2026-11-24  

---

## 1. Safety Rules & Volume Preservation

> [!CAUTION]
> **DILARANG MENGGUNAKAN FLAG `-v` ATAU `--volumes`!**  
> Perintah seperti `docker compose down -v` akan menghapus seluruh data PostgreSQL Data Warehouse, object storage MinIO Delta Lake, dan commit Git di Gitea secara permanen.

Selalu gunakan `docker compose stop` atau `docker compose down` tanpa flag `-v` untuk memelihara named volume:
- `postgres_data`
- `minio_data`
- `kafka_data`
- `gitea_data`

---

## 2. Pre-Shutdown Inspection

Sebelum mematikan stack, pastikan tidak ada pipeline DAG atau streaming consumer yang sedang memproses data:

### Step 1: Periksa Status DAG Run Aktif di Airflow
```powershell
docker exec airflow-scheduler airflow dags state campusflow_canteen_e2e_dag
```
Pastikan tidak ada task instance dengan status `running` atau `queued`.

### Step 2: Periksa Spark Master Active Applications
Buka Web UI di `http://localhost:8081` atau periksa via CLI:
```powershell
docker exec spark-master ps aux | Select-String "spark-submit"
```
Pastikan tidak ada job PySpark aktif yang sedang melakukan write/commit ke Delta Lake.

---

## 3. Ordered Graceful Shutdown Procedure

Matikan layanan dengan urutan terbalik (*reverse order*) dari startup:

### Step 1: Hentikan Layer 4 (CI/CD)
```powershell
docker compose -f "4. CI-CD & Deployment/docker-compose.layer4.yml" stop
```

### Step 2: Hentikan Layer 3 (Airflow & Alerting)
Hentikan scheduler dan triggerer terlebih dahulu agar tidak ada task baru yang di-enqueue:
```powershell
docker compose -f "3. Orchestration & Monitoring/docker-compose.layer3.yml" stop
```

### Step 3: Hentikan Layer 1 (Ingestion & Streaming)
Hentikan Kafka dan Mock REST API:
```powershell
docker compose -f "1. Data Source & Ingestion/docker-compose.layer1.yml" stop
```

### Step 4: Hentikan Layer 2 (Processing, Storage & Warehouse)
Hentikan Spark cluster, MinIO, dan PostgreSQL database:
```powershell
docker compose -f "2. Processing & Storage/docker-compose.layer2.yml" stop
```

### Step 5: Hentikan Warehouse Proxy (Opsional)
```powershell
docker stop warehouse-proxy
```

---

## 4. Post-Shutdown Verification

Verifikasi bahwa seluruh kontainer telah berhenti dan volume tetap ada:

```powershell
# 1. Pastikan tidak ada kontainer aktif
docker ps --format "table {{.Names}}\t{{.Status}}"

# 2. Verifikasi keutuhan Docker Volumes
docker volume ls | Select-String -Pattern "minio|postgres|gitea|kafka"
```

Output yang diharapkan pada list volume:
```text
local     campusflow_act_runner_data
local     campusflow_airflow_logs
local     campusflow_gitea_data
local     campusflow_kafka_data
local     campusflow_minio_data
```
*Catatan:* Data persistensi PostgreSQL tersimpan aman pada host directory bind-mount (`dpw-p13-cicd-local\volumes\postgres-data`) sesuai ADR-004.
Seluruh data lakehouse Delta Lake dan warehouse PostgreSQL aman dan siap digunakan kembali saat startup berikutnya.
