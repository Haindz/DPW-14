# CampusFlow Architecture & Layer Contracts Hub

> **Source of Truth for Modular & Autonomous Multi-Agent Development (`agy`)**  
> **DPW Pertemuan 14 — CampusFlow End-to-End Data Processing Platform**

---

## 1. Executive Summary

CampusFlow adalah platform pemrosesan data end-to-end berbasis skenario **Campus Canteen Transaction Platform**. Sistem ini dirancang untuk dijalankan dan diuji secara lokal menggunakan Docker Compose, yang mengintegrasikan ingestion (batch & streaming), transactional storage (MinIO & Delta Lake), processing (Apache Spark), data modeling (dbt), analytics warehouse (PostgreSQL), orchestration (Apache Airflow 3.4.0), monitoring (Webhook Alerting), dan automated GitOps (Gitea + act_runner).

Untuk memungkinkan pengembangan modular di mana setiap layer dapat dikerjakan secara independen oleh agent `agy` tanpa menimbulkan konflik ketergantungan (loose coupling, high cohesion), folder `architecture/` ini berfungsi sebagai **Master Contract, Interface Specification, dan Implementation Tracking**.

---

## 2. Peta Dokumen Kontrak Arsitektur

Setiap dokumen di bawah mendefinisikan interface, skema data, port, environment variables, protokol komunikasi, serta batasan (boundaries) untuk masing-masing layer:

| Dokumen Kontrak | Layer Terkait | Deskripsi & Cakupan |
|---|---|---|
| [GLOBAL-IMPLEMENTATION-ROADMAP.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/GLOBAL-IMPLEMENTATION-ROADMAP.md) | **Global Master Tracking** | Roadmap eksekusi bertahap (M0 s/d M7), state tracker matriks progress, dan kriteria kelulusan tiap milestone. |
| [DEBUGGING-AND-TRACKING-PLAYBOOK.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/DEBUGGING-AND-TRACKING-PLAYBOOK.md) | **Global Debugging & Tracing** | Panduan tracing alur data antar-layer, kesehatan 13 kontainer, cheatsheet troubleshooting, dan standar Evidence Chain. |
| [00-GLOBAL-CROSS-CUTTING-CONTRACT.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/00-GLOBAL-CROSS-CUTTING-CONTRACT.md) | **Cross-Cutting / All Layers** | Shared PostgreSQL, Docker networks, port allocation matrix, MinIO global bucket, root `.env` taxonomy, volume persistence. |
| [01-DATA-DICTIONARY-AND-SCHEMAS.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/01-DATA-DICTIONARY-AND-SCHEMAS.md) | **Cross-Cutting / Data Model** | Domain Model: Campus Canteen Transaction. Skema Ingestion (JSON REST, CSV, Kafka), Raw/Bronze schema, Delta Lake Silver schema, dan PostgreSQL Gold Star Schema. |
| [02-LAYER-1-SOURCE-AND-INGESTION.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/02-LAYER-1-SOURCE-AND-INGESTION.md) | `1. Data Source & Ingestion` | Kontrak Mock REST API, Generator Batch CSV, Kafka KRaft Broker, Producer stream simulator, dan Bounded Micro-batch Consumer. |
| [03-LAYER-2-PROCESSING-AND-STORAGE.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/03-LAYER-2-PROCESSING-AND-STORAGE.md) | `2. Processing & Storage` | Kontrak Data Contract/Validation (Pydantic), MinIO S3 Object Storage, Apache Spark Standalone, Delta Lake storage, dbt-postgres models & Warehouse DDL. |
| [04-LAYER-3-ORCHESTRATION-AND-MONITORING.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/04-LAYER-3-ORCHESTRATION-AND-MONITORING.md) | `3. Orchestration & Monitoring` | Kontrak Apache Airflow 3.4.0 (API, Scheduler, DAG Processor, Triggerer), DAG DAG definition, Webhook Receiver, Failure Callbacks, Failure Injection playbooks. |
| [05-LAYER-4-CI-CD-AND-DEPLOYMENT.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/05-LAYER-4-CI-CD-AND-DEPLOYMENT.md) | `4. CI-CD & Deployment` | Kontrak Gitea, act_runner, CI workflows (Ruff, Pytest, DAG validation), Airflow GitDagBundle integration, dan deployment verification scripts. |

---

## 3. Implementation Phases & Tracking per Layer

Untuk memastikan pengerjaan bertahap (*incremental build*) dan mempermudah audit/checking-up oleh koordinator maupun sesi `agy` yang berjalan di masing-masing layer:

- **Layer 1 Tracker**: [1. Data Source & Ingestion/IMPLEMENTATION_PHASES.md](file:///D:/Development/DPW/Pertemuan%2014/1.%20Data%20Source%20%26%20Ingestion/IMPLEMENTATION_PHASES.md) (Phase 1.1 s/d 1.6)
- **Layer 2 Tracker**: [2. Processing & Storage/IMPLEMENTATION_PHASES.md](file:///D:/Development/DPW/Pertemuan%2014/2.%20Processing%20%26%20Storage/IMPLEMENTATION_PHASES.md) (Phase 2.1 s/d 2.6)
- **Layer 3 Tracker**: [3. Orchestration & Monitoring/IMPLEMENTATION_PHASES.md](file:///D:/Development/DPW/Pertemuan%2014/3.%20Orchestration%20%26%20Monitoring/IMPLEMENTATION_PHASES.md) (Phase 3.1 s/d 3.6)
- **Layer 4 Tracker**: [4. CI-CD & Deployment/IMPLEMENTATION_PHASES.md](file:///D:/Development/DPW/Pertemuan%2014/4.%20CI-CD%20%26%20Deployment/IMPLEMENTATION_PHASES.md) (Phase 4.1 s/d 4.6)

---

## 4. Prinsip Kerja Mandiri Antar-Agent (`agy`)

Saat Anda menjalankan sesi `agy` di dalam salah satu sub-folder layer (misalnya `cd "1. Data Source & Ingestion" && agy`), ikuti protokol berikut:

1. **Strict Interface Adherence**: Anda bebas merancang kode internal, script, atau Dockerfile di dalam folder layer Anda, **tetapi Anda TIDAK BOLEH mengubah format input/output, nama topic, nama tabel, database user, port, atau environment variable** yang telah dikunci di dalam dokumen kontrak arsitektur tanpa persetujuan.
2. **Phase-by-Phase Execution**: Kerjakan sub-fase secara berurutan sesuai `IMPLEMENTATION_PHASES.md` lokal, jalankan perintah verifikasi mandiri, dan update progress tracker.
3. **Local Mocking / Isolation Testing**:
   - Jika layer upstream belum selesai dibangun, gunakan mock generator atau unit test yang mematuhi skema di `01-DATA-DICTIONARY-AND-SCHEMAS.md`.
   - Jangan membuat hard-dependency langsung ke file internal layer lain di luar interface publik yang telah disepakati.
4. **No Cross-Folder Vandalism**:
   - Agent yang berjalan di folder `1. Data Source & Ingestion/` dilarang memodifikasi file di `2. Processing & Storage/`, `3. Orchestration & Monitoring/`, atau `4. CI-CD & Deployment/`.
   - File konfigurasi bersama (seperti root `docker-compose.yml`) disatukan melalui include/compose modular atau dikonsolidasikan pada tahap integrasi.
5. **Local Layer Contract**:
   - Setiap folder layer memiliki `LAYER_CONTRACT.md` lokal yang merangkum instruksi operasional, target deliverables, serta perintah validasi mandiri.

---

## 5. Diagram Arsitektur Acuan (Source of Truth)

1. **Komponen Sistem**: [Component-Architecture.puml](file:///D:/Development/DPW/Pertemuan%2014/Component-Architecture.puml)
2. **Topologi Jaringan & Kontainer**: [Local-Docker-Deployment-Architecture.puml](file:///D:/Development/DPW/Pertemuan%2014/Local-Docker-Deployment-Architecture.puml)
3. **Alur Eksekusi Pipeline DAG**: [end-to-end-DAG-flow.puml](file:///D:/Development/DPW/Pertemuan%2014/end-to-end-DAG-flow.puml)
