# C04 — REPRODUCIBILITY (Individual Challenge Specification)

1. **Challenge ID:** `C04`
2. **Title:** Deterministic Dataset Generation & Cryptographic SHA-256 Reproducibility Verification
3. **Learning Objective:** Mahasiswa mampu membuktikan determinisme pembangkitan Dataset B dengan seed identik, memverifikasi integritasnya terhadap manifest SHA-256, serta mengamati perubahan deterministik saat seed divariasikan.
4. **Initial Condition:** Config kelompok (`group_config.json`) berisi `group_date` dan `generation_seed` kelompok sudah tersedia; generator `generate_csv.py` dan wrapper `uas-generate-data.ps1` utuh.
5. **Tools and Prerequisites:**
   - PowerShell, Python 3.12, `UAS-DATA-QUALITY/scripts/uas-generate-data.ps1`, folder terisolasi `INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/`.
6. **Step-by-Step Instructions:**
   ```powershell
   # 1. Buat salinan sementara config dengan seed yang sama (seed A) dan output terisolasi di C04
   powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-generate-data.ps1" -GroupConfigPath "UAS-DATA-QUALITY\config\group_config.json" -OutputDir "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C04-REPRODUCIBILITY\run_seedA_1"

   # 2. Ulangi dengan seed A yang sama di folder berbeda untuk membuktikan determinisme lintas-run / lintas-mesin
   powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-generate-data.ps1" -GroupConfigPath "UAS-DATA-QUALITY\config\group_config.json" -OutputDir "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C04-REPRODUCIBILITY\run_seedA_2"

   # 3. Buat salinan config khusus uji di C04 dengan seed berbeda (mis. generation_seed + 100), lalu jalankan ke run_seedB
   python -c "import json; from pathlib import Path; cfg=json.loads(Path('UAS-DATA-QUALITY/config/group_config.json').read_text()); cfg['generation_seed']=int(cfg['generation_seed'])+100; Path('UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/seedB_config.json').write_text(json.dumps(cfg, indent=2))"
   powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-generate-data.ps1" -GroupConfigPath "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C04-REPRODUCIBILITY\seedB_config.json" -OutputDir "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C04-REPRODUCIBILITY\run_seedB"

   # 4. Bandingkan SHA-256 ketiga manifest terhadap Dataset B resmi kelompok di 01-ENVIRONMENT/generated/
   python -c "import json; from pathlib import Path; dirs=['run_seedA_1','run_seedA_2','run_seedB']; [print(d, json.loads(Path(f'UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C04-REPRODUCIBILITY/{d}/<GRP-0X>_dataset_manifest.json').read_text())['canonical_records_sha256']) for d in dirs]"
   ```
7. **Expected Result:**
   - `run_seedA_1` dan `run_seedA_2` memiliki `canonical_records_sha256` yang **100% identik** dengan Dataset B resmi kelompok.
   - `run_seedB` memiliki `canonical_records_sha256` yang **berbeda** namun tetap 500 record valid dengan 0 quarantine.
8. **Evidence Checklist:**
   - Manifest & CSV pada `run_seedA_1/`, `run_seedA_2/`, `run_seedB/`, serta `seedB_config.json`
   - `reproducibility_report.md` berisi tabel perbandingan 3 SHA-256 + penjelasan peran `generation_seed` vs `fault_injection_seed`.
9. **Common Failure Conditions:** Mengedit `group_config.json` utama milik kelompok alih-alih membuat salinan uji `seedB_config.json`, atau lupa mengganti `-OutputDir` sehingga menimpa Dataset B kelompok.
10. **Recovery Instruction:** Jika `group_config.json` utama tidak sengaja terubah, kembalikan `generation_seed` kelompok sesuai catatan awal lalu jalankan `uas-preflight.ps1` untuk memverifikasi kesesuaian kelompok.
11. **Demonstration Questions:**
    - Mengapa keempat anggota kelompok pada empat komputer berbeda wajib menghasilkan `canonical_records_sha256` yang sama persis?
    - Apa perbedaan antara `raw_file_sha256` dan `canonical_records_sha256`?
    - Mengapa `generation_seed` tetap harus dipisahkan dari `fault_injection_seed` pada E0–E4?
    - Bagaimana Anda membuktikan secara kriptografis bahwa perubahan sekecil 1 angka seed menghasilkan dataset berbeda?
12. **Assessment Criteria:** Ketepatan eksekusi 3 run uji terisolasi, pencocokan exact SHA-256, proteksi config utama kelompok, dan kejelasan penjelasan determinisme vs randomisasi eksperimen.
