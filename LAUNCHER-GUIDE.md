# CampusFlow — Student Launcher & Quick Start Guide

**Project:** CampusFlow — End-to-End Distributed Data Processing Platform  
**Target Environment:** Windows 11 / WSL2 / Docker Desktop  
**Target Project:** `dpw-p14-campusflow`  
**Version:** 1.0.0 (Consolidated)  

---

## 1. Overview

CampusFlow adalah platform pemrosesan data terdistribusi end-to-end yang mengintegrasikan ingestion streaming (Kafka), object storage (MinIO Delta Lake), batch compute (Apache Spark 3.5), orkestrasi workflow (Apache Airflow 3.4), alerting webhook (FastAPI), dan version control GitOps (Gitea).

Seluruh platform kini telah terkonsolidasi ke dalam **satu project Docker Compose** yang dapat dijalankan dan dimatikan secara instan melalui script launcher satu klik tanpa perlu menghafal perintah terminal yang rumit.

---

## 2. Prerequisites

Sebelum menjalankan CampusFlow, pastikan host Anda memenuhi spesifikasi berikut:
- **Operating System:** Windows 10/11 Pro, Enterprise, atau Education (64-bit) dengan WSL2 aktif.
- **Docker Engine:** Docker Desktop 4.30+ dalam kondisi **running**.
- **Hardware Minimum:**
  - RAM: Minimal 16 GB (direkomendasikan 8 GB dialokasikan untuk WSL2 via file `%USERPROFILE%\.wslconfig`).
  - CPU: Minimal 4 Cores (8 logical processors).
  - Disk Space: Minimal 20 GB free space pada Drive `C:`.

---

## 3. Quick Start (Cara Menjalankan)

### Langkah 1: Pastikan Docker Desktop Sudah Berjalan
Buka aplikasi **Docker Desktop** dari Start Menu Windows. Tunggu hingga ikon paus di pojok kanan bawah taskbar berstatus stabil (*Docker Desktop is running*).

### Langkah 2: Jalankan Script Startup
Cukup **klik dua kali (*double-click*)** file:

$$\mathbf{START-CAMPUSFLOW.bat}$$

Atau melalui PowerShell / Terminal:
```powershell
.\START-CAMPUSFLOW.bat
```

Script akan secara otomatis:
1. Memeriksa ketersediaan Docker Engine.
2. Memvalidasi file konfigurasi `docker-compose.yml` dan `.env`.
3. Menyalakan seluruh 14 kontainer secara teratur di latar belakang.
4. Menjalankan verifikasi kesehatan menyeluruh via `VERIFY-HEALTH.ps1`.
5. Menampilkan daftar link dashboard yang siap dibuka di browser Anda.

---

## 4. Akses Dashboard & Kredensial

Setelah startup berhasil (*STATUS: READY*), Anda dapat membuka dashboard web berikut melalui browser:

| Layanan Platform | URL Dashboard Host | Kredensial Default | Catatan / Fungsi |
|:---|:---|:---|:---|
| **Apache Airflow** | [http://localhost:8080](http://localhost:8080) | Username: `admin`<br>Password: `admin` | Monitoring DAG, scheduler, task instances, dan eksekusi pipeline ETL. |
| **Gitea GitOps Server** | [http://localhost:3000](http://localhost:3000) | Username: `campusflow_admin`<br>Password: `CfAdmin#2026!Secured_k9X` | Repository kode pipeline dan DAG (`campusflow-pipeline`). |
| **Apache Spark Master** | [http://localhost:8081](http://localhost:8081) | *(Tanpa autentikasi)* | Monitoring cluster Spark, worker nodes, dan active/completed applications. |
| **Apache Spark Worker** | [http://localhost:8082](http://localhost:8082) | *(Tanpa autentikasi)* | Monitoring pemakaian core dan memori executor worker. |
| **MinIO Web Console** | [http://localhost:9001](http://localhost:9001) | Username: `minioadmin`<br>Password: `minioadmin123` | Browser data lake S3, memeriksa folder `delta/`, `raw/`, dan `quarantine/`. |
| **PostgreSQL Database** | Host: `localhost`<br>Port: `5432` | User: `warehouse_user`<br>Password: `warehouse_secret123`<br>Database: `warehouse_db` | Akses data warehouse gold schema via DBeaver, pgAdmin, atau script Python. |
| **Mock REST Canteen API** | [http://localhost:8000/docs](http://localhost:8000/docs) | *(Tanpa autentikasi)* | Dokumentasi Swagger API sumber transaksi kantin mahasiswa. |
| **Webhook Alert Receiver** | [http://localhost:5001/health](http://localhost:5001/health) | *(Tanpa autentikasi)* | Receiver alert failure Airflow (FastAPI). |

---

## 5. Pemeriksaan Kesehatan Mandiri (Health Verification)

Anda dapat memeriksa status kesehatan seluruh komponen platform kapan saja tanpa merestart kontainer:

**Klik dua kali:**
$$\mathbf{VERIFY-HEALTH.bat}$$

Atau jalankan di PowerShell:
```powershell
.\VERIFY-HEALTH.ps1
```

Contoh keluaran normal jika seluruh sistem beroperasi sehat:
```text
============================================================
CAMPUSFLOW — STARTUP VERIFICATION
============================================================
Polling service health (Max timeout: 60s)...

[PASS] PostgreSQL
[PASS] MinIO
[PASS] Kafka
[PASS] Mock REST API
[PASS] Spark Master
[PASS] Spark Worker
[PASS] Spark Runner
[PASS] Airflow API
[PASS] Airflow Scheduler
[PASS] Airflow DAG Processor
[PASS] Airflow Triggerer
[PASS] Webhook Receiver
[PASS] Gitea
[PASS] Gitea Runner

STATUS: READY
```

---

## 6. Cara Menghentikan Platform (Graceful Shutdown)

Untuk mematikan seluruh platform secara aman setelah selesai belajar:

**Klik dua kali:**
$$\mathbf{STOP-CAMPUSFLOW.bat}$$

Atau jalankan di PowerShell:
```powershell
.\STOP-CAMPUSFLOW.bat
```

> [!IMPORTANT]
> **Data Anda Aman:** Script `STOP-CAMPUSFLOW.bat` menghentikan kontainer secara tertib dan **TIDAK MENGHAPUS DATA**. Seluruh database PostgreSQL, file Delta Lake di MinIO, commit di Gitea, dan topik Kafka tetap tersimpan secara aman di dalam *named Docker volumes* dan akan langsung tersedia kembali saat Anda menjalankan `START-CAMPUSFLOW.bat` berikutnya.

---

## 7. Troubleshooting & FAQ

### Q1: `START-CAMPUSFLOW.bat` menampilkan error "Docker Engine is not reachable"?
- **Penyebab:** Docker Desktop belum menyala atau service Docker Engine di Windows sedang crash.
- **Solusi:** Buka Docker Desktop dari Start Menu. Tunggu 15-30 detik hingga statusnya "Running", kemudian jalankan kembali script `START-CAMPUSFLOW.bat`.

### Q2: Port 5432 atau 8080 sudah digunakan aplikasi lain?
- **Penyebab:** Anda mungkin memiliki instalasi lokal PostgreSQL atau aplikasi web server lain yang sedang berjalan di host.
- **Solusi:** Hentikan service PostgreSQL lokal di Windows (`services.msc` $\rightarrow$ Stop service "postgresql-x64") sebelum menjalankan CampusFlow.

### Q3: Salah satu service berstatus `[FAIL]` saat diverifikasi?
- **Solusi:** Jalankan perintah diagnostik berikut di PowerShell untuk melihat log error:
  ```powershell
  docker compose -p dpw-p14-campusflow ps
  docker logs <nama-container-yang-gagal>
  ```
