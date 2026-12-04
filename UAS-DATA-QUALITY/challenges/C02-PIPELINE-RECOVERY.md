# C02 — PIPELINE RECOVERY (Individual Challenge Specification)

1. **Challenge ID:** `C02`
2. **Title:** Controlled Pipeline Inspection, Failure Recovery & Resume Verification
3. **Learning Objective:** Mahasiswa mampu melakukan inspeksi pra-recovery, memulihkan eksekusi pipeline yang terhenti/kehilangan runtime prasyarat secara aman, dan memverifikasi layanan serta konsistensi pasca-recovery tanpa merusak volume atau data baseline.
4. **Initial Condition:** Stack CampusFlow lokal milik mahasiswa dapat dinyalakan dengan `--no-build` (`docker-compose.yml`), dan database produksi baseline `warehouse_db` berada pada state utuh (`238` baris).
5. **Tools and Prerequisites:**
   - Docker Desktop aktif, `docker compose` CLI, PowerShell, `UAS-DATA-QUALITY/scripts/uas-preflight.ps1` dan `uas-run.ps1`.
6. **Step-by-Step Instructions:**
   ```powershell
   # 1. Pre-Recovery Inspection: cek status container, Airflow API, dbt runtime & baseline warehouse_db
   docker compose up -d --no-build
   powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-preflight.ps1" -CheckDocker -StudentUasRoot "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\preflight_before"

   # 2. Simulasikan gangguan terkontrol non-destruktif: jalankan hanya E0 (5 reps) di folder terisolasi C02 lalu hentikan/hapus run_04
   python -m experiments.run_experiment --group-id <GRP-0X> --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\<GRP-0X>\<GRP-0X>_<DS-GRP-0X>.csv" --scenario E0 --repetitions 5 --mode validation --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\work" --member-id <M1..M4>
   Remove-Item "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\work\<GRP-0X>\SCN-E0-BASE\run_04\run_manifest.json" -Force

   # 3. Verifikasi & Recovery Resume: jalankan --resume untuk memulihkan tepat run_04 tanpa menimpa run_01..03 & 05
   python -m experiments.run_experiment --group-id <GRP-0X> --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\<GRP-0X>\<GRP-0X>_<DS-GRP-0X>.csv" --scenario E0 --repetitions 5 --mode validation --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C02-PIPELINE-RECOVERY\work" --member-id <M1..M4> --resume

   # 4. (Jika preflight melaporkan MISSING_DBT_RUNTIME pada airflow-scheduler) Pulihkan dbt aman tanpa rebuild:
   # docker compose exec -T airflow-scheduler uv tool install --with dbt-postgres dbt-core --python 3.12

   # 5. Post-Recovery Verification: pastikan warehouse_db tetap utuh (238 baris) & E0 5/5 COMPLETED
   docker compose exec -T postgres psql -U warehouse_user -d warehouse_db -t -A -c "SELECT COUNT(*) FROM gold.fct_canteen_transactions;"
   ```
7. **Expected Result:** Preflight pasca-inspeksi melapor `ACTIVE_CONTAINERS=13`, Airflow API sehat, `--resume` melewati 4 run sukses (`SKIPPED_ALREADY_COMPLETED`) dan memulihkan tepat `run_04`, serta `warehouse_db` tetap `238` baris.
8. **Evidence Checklist:**
   - Output `preflight_before/01-ENVIRONMENT/preflight_<GRP-0X>.json`
   - Bukti `group_execution_summary.json` pasca `--resume` (`run_04` `COMPLETED`, lainnya `SKIPPED_ALREADY_COMPLETED`)
   - Log verifikasi `warehouse_db = 238` baris & `recovery_log.md`
9. **Common Failure Conditions:** Menjalankan `docker compose down -v` (TERLARANG), menjalankan `-Force` alih-alih `--resume`, atau tidak menyalakan Docker sebelum `-CheckDocker`.
10. **Recovery Instruction:** Jika `--resume` gagal karena JSON korup di `run_04`, hapus seluruh folder `run_04/` saja di direktori terisolasi `work/` lalu jalankan kembali `--resume`. Jika container berhenti, jalankan `docker compose up -d --no-build`. Jika pada mesin yang baru di-setup muncul `ERROR: relation "gold.fct_canteen_transactions" does not exist` saat mengecek `warehouse_db`, inisialisasi baseline resmi (`238` baris) & `warehouse_exp_db` tanpa menghapus volume:
    ```powershell
    Get-Content -Raw "init-warehouse-baseline.sql" | docker compose exec -T postgres psql -U postgres -v ON_ERROR_STOP=1
    docker compose exec -T postgres psql -U warehouse_user -d warehouse_db -t -A -c "SELECT COUNT(*) FROM gold.fct_canteen_transactions;"
    ```
11. **Demonstration Questions:**
    - Mengapa `-Force` tidak dianjurkan saat melakukan recovery run yang terputus di tengah batch?
    - Apa perbedaan pemeriksaan pada `uas-preflight.ps1` biasa vs `-CheckDocker`?
    - Bagaimana Anda memverifikasi bahwa recovery di lingkungan uji Anda tidak mencemari database produksi `warehouse_db`?
    - Jika `dbt` hilang setelah recreate container `airflow-scheduler`, bagaimana Anda memulihkannya tanpa rebuild image?
12. **Assessment Criteria:** Kepatuhan prosedur non-destruktif, keberhasilan pre/post-recovery verification, bukti `SKIPPED_ALREADY_COMPLETED` + pemulihan run target, dan akurasi penjelasan teknis.
