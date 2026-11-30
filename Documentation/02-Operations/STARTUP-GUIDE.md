# CampusFlow — Startup & Initialization Guide

**Project:** CampusFlow — End-to-End Distributed Data Processing Platform  
**Document ID:** OPS-001  
**Version:** 1.0.0 (Production Verified)  
**Last Updated:** 2026-11-24  

---

## 1. Prerequisites & Host Readiness

Sebelum menjalankan stack CampusFlow, pastikan lingkungan host memenuhi spesifikasi berikut:
- **Operating System:** Windows 10/11 Pro/Enterprise/Education (64-bit) dengan WSL2 (Ubuntu 22.04 LTS).
- **Docker Engine:** Docker Desktop 4.30+ dengan integrasi WSL2 aktif.
- **Resource Minimum:**
  - RAM: 16 GB (direkomendasikan 8 GB dialokasikan untuk WSL2 via `.wslconfig`).
  - Disk Space: Minimal **20 GB free space** pada Drive C: / WSL2 virtual disk.
  - CPU: Minimal 4 cores (8 logical processors).

### Periksa Kapasitas Disk Host (PowerShell)
```powershell
Get-PSDrive C | Select-Object Used, Free, @{Name="FreeGB";Expression={[math]::round($_.Free/1GB,2)}}
```
> [!WARNING]
> Jika kapasitas Drive C: di bawah 10 GB, Docker daemon dapat menghentikan kontainer secara mendadak dengan sinyal SIGKILL (ExitCode 137 / 255). Bersihkan build cache menggunakan `docker builder prune -f` sebelum memulai.

---

## 2. Layer-by-Layer Startup Procedure

Eksekusi startup stack diatur secara bertahap (*ordered progressive startup*) untuk memastikan seluruh relasi dependensi jaringan dan database siap sebelum klien dijalankan:

### Step 1: Nyalakan Layer 2 (Storage & Processing Core)
Layer 2 menyediakan MinIO, Spark, dan PostgreSQL:
```powershell
cd "D:\Development\DPW\Pertemuan 14"
docker compose -f "2. Processing & Storage/docker-compose.layer2.yml" up -d
```
*Tunggu ~10 detik hingga PostgreSQL dan MinIO siap.*

### Step 2: Nyalakan Warehouse Proxy (Host Port Forwarder)
Jembatan TCP forwarder menghubungkan port host 5432 ke container `postgres` (sesuai ADR-004):
```powershell
docker run -d --name warehouse-proxy --network compute-network -p 5432:5432 --restart always alpine/socat TCP-LISTEN:5432,fork,reuseaddr TCP:postgres:5432
```
*(Lewati langkah ini jika kontainer `warehouse-proxy` sudah ada).*

### Step 3: Nyalakan Layer 1 (Ingestion & Streaming)
Menjalankan Mock REST API dan Kafka KRaft broker:
```powershell
docker compose -f "1. Data Source & Ingestion/docker-compose.layer1.yml" up -d
```
*Tunggu ~15 detik hingga Kafka menyelesaikan KRaft quorum initialization.*

### Step 4: Nyalakan Layer 3 (Airflow Orchestration & Alerting)
Menjalankan Airflow API server, scheduler, dag-processor, triggerer, dan webhook receiver:
```powershell
docker compose -f "3. Orchestration & Monitoring/docker-compose.layer3.yml" up -d
```

### Step 5: Nyalakan Layer 4 (CI/CD Platform)
Menjalankan Gitea dan act_runner:
```powershell
docker compose -f "4. CI-CD & Deployment/docker-compose.layer4.yml" up -d
```

### Step 6: Nyalakan Spark Runner Daemon (di dalam Spark Master)
Aktifkan daemon HTTP submit di dalam container `spark-master`:
```powershell
docker exec -d spark-master python3 /opt/spark/jobs/spark_runner.py
```

---

## 3. Post-Startup Health Verification

Jalankan script verifikasi berikut di PowerShell untuk memastikan seluruh 14 kontainer beroperasi sehat:

```powershell
# 1. Periksa status 14 kontainer
docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"

# 2. Verifikasi endpoint HTTP core
$endpoints = @(
    @{Name="Mock REST API"; Url="http://localhost:8000/health"},
    @{Name="MinIO Live"; Url="http://localhost:9000/minio/health/live"},
    @{Name="Spark Master WebUI"; Url="http://localhost:8081"},
    @{Name="Airflow Health API"; Url="http://localhost:8080/api/v2/monitor/health"},
    @{Name="Gitea Server"; Url="http://localhost:3000"},
    @{Name="Webhook Receiver"; Url="http://localhost:5001/health"}
)
foreach ($e in $endpoints) {
    try {
        $resp = Invoke-WebRequest -Uri $e.Url -TimeoutSec 5 -UseBasicParsing
        Write-Host "[OK] $($e.Name): HTTP $($resp.StatusCode)" -ForegroundColor Green
    } catch {
        Write-Host "[FAIL] $($e.Name): $($_.Exception.Message)" -ForegroundColor Red
    }
}

# 3. Verifikasi DAG availability dan 0 import errors
docker exec airflow-scheduler airflow dags list-import-errors
```

Output yang diharapkan dari `list-import-errors`:
```text
No data found
```
Platform sekarang berada dalam status **READY FOR WORKLOAD EXECUTION**.
