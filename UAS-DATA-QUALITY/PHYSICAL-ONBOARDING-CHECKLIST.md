# PHYSICAL ENVIRONMENT ONBOARDING CHECKLIST (`28` Komputer Mahasiswa)

> Prosedur pemeriksaan kesiapan masing-masing komputer mahasiswa **sebelum** menjalankan slice `30` runs (`-Mode validation` & `-Mode fullstack`) dan Challenge `C01–C04`. **Jangan menyarankan rebuild Docker stack sebagai langkah pertama bila terjadi masalah.**

---

## 1. Delapan Langkah Onboarding per Komputer Mahasiswa

1. **Docker & Perangkat Lunak:** Verifikasi `docker --version`, `docker compose version`, `python --version` (`>= 3.12`), serta modul `pydantic`, `pytest`, dan `matplotlib`.
2. **Kapasitas Disk & Resource:** Pastikan ruang disk tersisa minimal **`>= 10 GB`** (`disk_free_gb >= 10`) dan RAM bebas cukup untuk container CampusFlow lokal saat slice Full-Stack dijalankan.
3. **Konektivitas Layanan Lokal:** Nyalakan stack existing tanpa rebuild (`docker compose up -d --no-build`), lalu pastikan port lokal `5432` (Postgres), `8080` (Airflow API), `9000` (MinIO), `5050/8082` (Spark), `9092` (Kafka), dan `5001` (Webhook) merespons normal.
4. **Preflight CampusFlow Lengkap:** Jalankan:
   ```powershell
   powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-preflight.ps1" -CheckDocker
   ```
   Pastikan `uas_locked_checksums.sha256` & Dataset A (`43b9293f...`) cocok `PASS`.
5. **Pemeriksaan `dbt` Runtime:** Pastikan `dbt_runtime_status = READY` pada output preflight (bila `MISSING_DBT_RUNTIME`, jalankan recovery 1-baris `uv tool install --with dbt-postgres dbt-core --python 3.12` tanpa rebuild image).
6. **Pemeriksaan `warehouse_db` (`238` baris) & `warehouse_exp_db`:** Pastikan `experiment_db_status = READY (warehouse_exp_db)` dan `warehouse_db` berisi baseline resmi (`238` baris):
   ```powershell
   docker compose exec -T postgres psql -U warehouse_user -d warehouse_db -t -A -c "SELECT COUNT(*) FROM gold.fct_canteen_transactions;"
   ```
   *(Pada volume Postgres baru dari `git clone` terbaru, `init-databases.sql` + `init-warehouse-baseline.sql` berjalan otomatis. Jika volume lama Anda terlanjur kosong sehingga muncul `relation "gold.fct_canteen_transactions" does not exist` atau `MISSING_WAREHOUSE_EXP_DB`, inisialisasi ulang non-destruktif satu perintah — jalankan hanya jika tabel belum ada):*
   ```powershell
   Get-Content -Raw "init-warehouse-baseline.sql" | docker compose exec -T postgres psql -U postgres -v ON_ERROR_STOP=1
   ```
7. **Identifikasi Operator & Komputer (`M1..M4`):** Tetapkan slot `MemberId` (`M1..M4`) dan alias mesin non-sensitif (`-MachineId SIM-PC-01` atau otomatis `HOST-<hash>`). Verifikasi Dataset B identik terhadap SHA-256 ketua kelompok (`M1`).
8. **Penanganan Kegagalan Preflight (Tanpa Rebuild Destruktif):**
   - Jika Python module kurang: verifikasi virtual environment aktif (`python -c "import pydantic, pytest, matplotlib"`).
   - Jika Docker mati: jalankan `docker compose up -d --no-build` (JANGAN `down -v`).
   - Jika `dbt` hilang: jalankan `docker compose exec -T airflow-scheduler uv tool install --with dbt-postgres dbt-core --python 3.12`.
   - Jika `warehouse_db` (`gold.fct_canteen_transactions`) belum ada atau `warehouse_exp_db` belum tersedia di volume existing: jalankan restore non-destruktif `Get-Content -Raw "init-warehouse-baseline.sql" | docker compose exec -T postgres psql -U postgres -v ON_ERROR_STOP=1` (JANGAN `down -v`).
   - Jika checksum Dataset A / matrix gagal: kembalikan file terkunci dari salinan asli rilis dosen.
   - Jika spesifikasi komputer tidak mampu menjalankan Docker Full-Stack lokal setelah diagnosis di atas: catat `READY_WITH_LIMITATION`, selesaikan **seluruh slice Validation-Boundary + C01/C03/C04** di komputer tersebut, dan eskalasikan slice Full-Stack / demo ke komputer rekan sekelompok `M1..M4` atau sesi asistensi atas izin dosen.

---

## 2. Klasifikasi Kesiapan Komputer Mahasiswa

| Klasifikasi | Kriteria Teknis (`uas-preflight.ps1 -CheckDocker`) | Aksi Lanjutan Mahasiswa |
| :--- | :--- | :--- |
| **`READY`** | Python/deps OK + SHA-256 terkunci PASS + Disk `>= 10 GB` + `ACTIVE_CONTAINERS=13` + Airflow `HEALTHY` + `dbt READY` + `warehouse_exp_db READY` | Siap menjalankan `Validation-Boundary`, `Full-Stack`, dan `C01–C04` penuh di komputer ini. |
| **`READY_WITH_LIMITATION`** | Python/deps OK + SHA-256 PASS (`validation_mode = READY`), namun Docker/Airflow/`dbt`/`warehouse_exp_db` belum siap atau disk `< 10 GB` | Lakukan pemulihan non-destruktif (`up -d --no-build` / `uv tool install dbt`); bila tetap terbatas secara hardware, eskalasi ke dosen untuk penyesuaian giliran slice Full-Stack antar-anggota kelompok. |
| **`NOT_READY`** | Python `< 3.12` / dependensi hilang / hash `uas_locked_checksums.sha256` gagal / Dataset A rusak / config tidak valid | **STOP eksekusi.** Pulihkan lingkungan Python atau file terkunci terlebih dahulu sebelum memulai eksperimen apa pun. |
