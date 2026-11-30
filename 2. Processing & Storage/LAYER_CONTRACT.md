# Operational Contract — Layer 2: Processing & Storage

> **Petunjuk untuk Agent `agy` yang berjalan di folder ini**  
> **Phase Execution Guide**: [IMPLEMENTATION_PHASES.md](file:///D:/Development/DPW/Pertemuan%2014/2.%20Processing%20%26%20Storage/IMPLEMENTATION_PHASES.md)  
> **Master Architecture Contract**: [03-LAYER-2-PROCESSING-AND-STORAGE.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/03-LAYER-2-PROCESSING-AND-STORAGE.md)  
> **Data Schemas**: [01-DATA-DICTIONARY-AND-SCHEMAS.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/01-DATA-DICTIONARY-AND-SCHEMAS.md)  
> **Global Tracking & Debugging**: [GLOBAL-IMPLEMENTATION-ROADMAP.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/GLOBAL-IMPLEMENTATION-ROADMAP.md) | [DEBUGGING-AND-TRACKING-PLAYBOOK.md](file:///D:/Development/DPW/Pertemuan%2014/architecture/DEBUGGING-AND-TRACKING-PLAYBOOK.md)

---

## 1. Misi Anda di Folder Ini

Anda adalah agent spesialis **Data Processing & Storage** untuk platform CampusFlow. Tugas Anda:
1. Mengimplementasikan modul **Data Contract & Validation** (Pydantic) dengan mekanisme isolasi *dead-letter / quarantine*.
2. Mengonfigurasi **MinIO S3 Object Storage** (bucket `campusflow`, direktori `raw/`, `delta/`, `quarantine/`).
3. Mengonfigurasi dan menguji **Apache Spark Standalone** (Master RPC `7077`, UI `8081`, Worker UI `8082`).
4. Mengimplementasikan job PySpark untuk tabel **Bronze** dan **Silver Delta Lake** (ACID upsert & deduplikasi).
5. Mengimplementasikan project **dbt-postgres** untuk memodelkan Star-Schema **Gold** (`dim_`, `fct_`, `agg_`) pada database PostgreSQL `warehouse_db`.
6. Menyediakan DDL inisialisasi tabel warehouse di `warehouse/init_warehouse_ddl.sql`.

---

## 2. Alur Pelaksanaan Bertahap (Phased Execution)

Jangan membuat semua komponen sekaligus! Ikuti panduan rinci di [IMPLEMENTATION_PHASES.md](file:///D:/Development/DPW/Pertemuan%2014/2.%20Processing%20%26%20Storage/IMPLEMENTATION_PHASES.md):

1. **Phase 2.1**: Data Contract & Quarantine (`validation/contract.py`, `validator.py`)
2. **Phase 2.2**: MinIO S3 Object Storage (`docker-compose.layer2.yml`, `scripts/init_minio.py`)
3. **Phase 2.3**: Spark Standalone Cluster (`spark-master`, `spark-worker`, `spark-defaults.conf`)
4. **Phase 2.4**: PySpark Delta Bronze & Silver Jobs (`spark/jobs/ingest_to_bronze.py`, `transform_to_silver.py`)
5. **Phase 2.5**: PostgreSQL Warehouse DDL & dbt-postgres Models (`warehouse/schema.sql`, `dbt_campusflow/`)
6. **Phase 2.6**: Test Suite & Standalone Integration (`tests/`, `pytest`)

---

## 3. Batasan (Boundaries)

- **Dilarang**: Mengubah kredensial database yang telah dikunci (`warehouse_db`, user `warehouse_user`, pass `warehouse_secret123`), mengubah nama bucket MinIO (`campusflow`), atau mengubah struktur star-schema tanpa izin.
- **Input Data**: Membaca file CSV atau dump JSON dari Layer 1.
- **Output Storage**:
  - Delta Lake: `s3a://campusflow/delta/`
  - Warehouse: PostgreSQL `warehouse_db` (schema: `gold`)

---

## 4. Perintah Validasi Mandiri

```bash
# 1. Jalankan unit test validasi
pytest tests/ -v

# 2. Uji validator batch secara lokal
python validation/validator.py --help

# 3. Uji koneksi dbt ke warehouse_db
cd dbt_campusflow && dbt debug --profiles-dir .

# 4. Uji eksekusi model dbt
cd dbt_campusflow && dbt run --profiles-dir . && dbt test --profiles-dir .
```
