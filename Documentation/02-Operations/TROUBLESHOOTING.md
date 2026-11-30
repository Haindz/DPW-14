# CampusFlow — Comprehensive Troubleshooting Guide

**Project:** CampusFlow — End-to-End Distributed Data Processing Platform  
**Document ID:** OPS-003  
**Version:** 1.0.0 (Production Verified)  
**Last Updated:** 2026-11-24  

---

## 1. Quick Diagnostic Runbook

Jika platform mengalami kendala operasional, jalankan urutan triase cepat berikut di PowerShell:

```powershell
# 1. Periksa status 14 kontainer
docker ps -a --format "table {{.Names}}\t{{.Status}}\t{{.State}}"

# 2. Periksa disk space Drive C:
Get-PSDrive C | Select-Object Used, Free, @{Name="FreeGB";Expression={[math]::round($_.Free/1GB,2)}}

# 3. Periksa Airflow DAG import errors
docker exec airflow-scheduler airflow dags list-import-errors

# 4. Periksa Airflow Health API
Invoke-RestMethod -Uri "http://localhost:8080/api/v2/monitor/health" -TimeoutSec 5
```

---

## 2. Troubleshooting Matrix

| Gejala (Symptom) | Kemungkinan Penyebab (Possible Cause) | Perintah Diagnostik (Diagnostic Command) | Langkah Pemulihan (Recovery Action) |
|---|---|---|---|
| **Kontainer mati tiba-tiba dengan `ExitCode: 137` atau `255`** | Kehabisan kapasitas disk host Drive C: atau OOM Killer pada WSL2. | `docker inspect <container> --format '{{.State.ExitCode}} {{.State.FinishedAt}}'` | 1. Bersihkan build cache: `docker builder prune -f`<br>2. Hapus container tidak terpakai: `docker container prune -f`<br>3. Nyalakan kembali kontainer: `docker start <container>` |
| **Airflow scheduler/dag-processor dilaporkan `unhealthy` di `docker ps`** | Probe CLI `airflow jobs check` mengalami timeout karena latensi disk I/O WSL2 (ISS-03). | `docker inspect airflow-scheduler --format '{{json .State.Health}}'` | Perbarui timeout probe healthcheck di `docker-compose.layer3.yml` menjadi `timeout: 30s` dengan `interval: 30s`. Container akan kembali `healthy`. |
| **DAG `campusflow_canteen_e2e_dag` tidak muncul atau memicu import error** | Syntax error pada DAG file atau file belum tersinkronisasi dari Git bundle. | `docker exec airflow-scheduler airflow dags list-import-errors` | Periksa log parser: `docker logs airflow-dag-processor --tail 50`. Pastikan Git revision pada tracking bundle sesuai dengan branch `main` di Gitea. |
| **Airflow task `consume_streaming_events` gagal dengan `ModuleNotFoundError: confluent_kafka`** | Runtime image standar `apache/airflow:3.4.0` tidak memuat dependensi Kafka (ISS-08). | `docker exec airflow-scheduler python3 -c "import confluent_kafka"` | Dependensi telah dibundel ke `Dockerfile.airflow` kustom. Jalankan perbaikan darurat via `docker exec airflow-scheduler uv pip install confluent-kafka==2.16.2`. |
| **Airflow task `execute_dbt_models` gagal dengan `dbt: command not found`** | Binary dbt belum terpasang di path environment Airflow (ISS-09). | `docker exec airflow-scheduler command -v dbt` | Instal via uv toolchain terisolasi: `docker exec airflow-scheduler uv tool install --with dbt-postgres dbt-core --python 3.12`. Binary tersedia di `/home/airflow/.local/bin/dbt`. |
| **Airflow task `run_spark_transformations` gagal dengan `ReadTimeout` (>300s)** | Eksekusi 3 job PySpark (Bronze+Silver+Staging) melebihi batas 300 detik pada disk I/O WSL2 (ISS-10). | `docker exec spark-master ps aux \| Select-String "spark-submit"` | Parameter timeout telah dinaikkan menjadi configurable `SPARK_SUBMIT_TIMEOUT = 600` pada DAG file. Spark master tetap menyelesaikan job di background. |
| **`spark_runner.py` mengembalikan `Connection refused` pada port 5050** | Daemon HTTP runner di dalam kontainer `spark-master` belum dijalankan atau mati paska container restart. | `docker exec spark-master python3 -c "import urllib.request; urllib.request.urlopen('http://localhost:5050/health', timeout=3)"` | Jalankan kembali daemon di background: `docker exec -d spark-master python3 /opt/spark/jobs/spark_runner.py`. |
| **dbt gagal koneksi ke PostgreSQL saat dipanggil dari host Windows** | Variabel lingkungan ambient host `POSTGRES_HOST=postgres` terbaca alih-alih `localhost` (ISS-06). | `echo $env:POSTGRES_HOST` | Tetapkan host eksplisit di sesi PowerShell: `$env:POSTGRES_HOST='localhost'`. Pastikan `warehouse-proxy` aktif di port 5432. |
| **Klien gagal terhubung ke PostgreSQL port 5432 di host** | Jembatan `warehouse-proxy` belum menyala atau mati paska Docker restart (ISS-04). | `Test-NetConnection -ComputerName localhost -Port 5432` | Nyalakan kembali container forwarder: `docker start warehouse-proxy` atau jalankan `docker run -d --name warehouse-proxy --network compute-network -p 5432:5432 --restart always alpine/socat TCP-LISTEN:5432,fork,reuseaddr TCP:postgres:5432`. |
| **Gitea Actions `act_runner` tertahan pada status *waiting* pada job berantai (`needs: [...]`)** | Daemon `act_runner:0.2.11` mengalami latensi polling task pada runner berkapasitas 1 (ISS-12). | `docker logs act_runner --tail 30` | Refresh daemon runner: `docker restart act_runner`. Runner akan segera melakukan re-declare dan mengambil task antrian berikutnya. |
| **Pengujian `test_contract.py` atau `test_minio.py` gagal dengan `NotADirectoryError`** | Test runner dijalankan dari root direktori tanpa menetapkan working directory ke Layer 2 (ISS-01). | `pytest "2. Processing & Storage/tests"` | Telah diperbaiki via `2. Processing & Storage/tests/conftest.py` dengan session fixture `set_layer2_working_directory`. Tes kini dapat dipanggil dari mana saja. |
| **Historical test `verify_phase_2_4_1.py` gagal pada baris assertion record count** | Assertion kaku mengasumsikan canonical Bronze selalu tepat 8 baris, sementara data terus bertambah (ISS-07). | `python "2. Processing & Storage/spark/jobs/verify_phase_2_4_1.py"` | Assertion telah diperbarui menjadi validasi monotonik dinamis (`canonical_bronze_count >= 8`). |
| **FastAPI Webhook Receiver tidak menerima alert** | Layanan di port 5001 berhenti atau timeout koneksi. | `Invoke-WebRequest -Uri "http://localhost:5001/health" -TimeoutSec 3` | Periksa status: `docker logs webhook-receiver --tail 20`. Jika mati, jalankan `docker start webhook-receiver`. |
