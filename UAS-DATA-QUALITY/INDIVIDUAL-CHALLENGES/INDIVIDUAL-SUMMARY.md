# INDIVIDUAL CHALLENGE SUMMARY â€” `3324600003 (Christine Aulina A.)`

- **Group ID:** `GRP-03` | **Member Role:** `M4`
- **Tanggal Penyelesaian:** `2026-12-14`
- **Status Kesiapan Random Demonstration:** `SIAP DENGAN CATATAN KETERBATASAN BUKTI`

---

## Ringkasan Pelaksanaan C01â€“C04 (Infrastruktur Lokal Sendiri)

| Challenge | Judul | Status Eksekusi | Path Bukti Utama | Temuan Kunci & Checksum / Angka Aktual |
| :---: | :--- | :---: | :--- | :--- |
| **C01** | Fault Diagnosis | PASS | `C01-FAULT-DIAGNOSIS/diagnosis_report.md` | E1 recall 0.6267 dengan 28 FN. E3 R01 recall 0 dengan 75 FN; laporan memakai E3 R01, sedangkan slice resmi M4 adalah E3 R05 dan alasan pemakaian E3 R01 belum terdokumentasi. |
| **C02** | Pipeline Recovery | DONE (LIMITED PASS) | `C02-PIPELINE-RECOVERY/recovery_log.md` | Preflight READY, E0 selesai 5/5. Run_04 COMPLETED; empat run lain SKIPPED_ALREADY_COMPLETED. Baseline 238 dan 91 warehouse_db NOT VERIFIED; selisih 147 UNEXPLAINED; isolation issue UNPROVEN. |
| **C03** | Data Quality Trade-off | PASS | `C03-DATA-QUALITY-TRADEOFF/tradeoff_analysis.md` | E2 rata-rata quarantine 10.32%; 2 dari 5 run melewati gate 10%. E4 mencatat 75 SLA breach per run tanpa quarantine. |
| **C04** | Reproducibility | PASS (CHECKSUM); NO-QUARANTINE NOT VERIFIED | `C04-REPRODUCIBILITY/reproducibility_report.md` | Checksum PASS: Seed A1/A2 `00ef1799...`; Seed B `3759af04...`. Klaim no-quarantine NOT VERIFIED karena checksum hanya membuktikan integritas file yang diperiksa. |

**Catatan keterbatasan bukti:** C02 menggunakan ringkasan pemeriksaan read-only tanpa artefak query atau snapshot mentah. Full-Stack E4-TIME R01 retry COMPLETED, tetapi provenance belum lengkap: path/hash `retry_provenance.json` tidak konsisten, log runner asli dan snapshot `task_instances` tidak tersedia, serta snapshot before/after database tidak tersedia sehingga kondisi database tidak dapat dinyatakan unchanged atau verified.

---

## Refleksi Teknis Singkat per Challenge

1. **C01 (Fault Diagnosis):** Pada E1, validator mendeteksi sebagian fault dengan recall 0.6267 dan menghasilkan 28 false negative. Hasil E3 yang digunakan adalah E3 R01, dengan seluruh 75 fault tidak terdeteksi. Slice resmi M4 untuk E3 adalah E3 R05; alasan penggunaan E3 R01 belum terdokumentasi. Hasil ini menunjukkan bahwa kemampuan deteksi validator berbeda berdasarkan jenis kesalahan data.

2. **C02 (Pipeline Recovery):** Preflight menunjukkan lingkungan siap dan seluruh lima run E0 berhasil diselesaikan. Prosedur yang dicatat mencakup penghapusan manifest run_04, tetapi tidak ada log atau artefak yang membuktikan langkah tersebut. Recovery berstatus LIMITED PASS: run_04 COMPLETED, sedangkan empat run lain SKIPPED_ALREADY_COMPLETED. Mode validation tidak menjalankan Full-Stack dan tidak mengubah database. Angka 238 dan 91 warehouse_db berstatus NOT VERIFIED, selisih 147 UNEXPLAINED, dan dugaan isolation issue UNPROVEN. Angka 91/5/0 berasal dari ringkasan pemeriksaan read-only tanpa artefak query atau snapshot mentah. Tidak dilakukan perubahan database untuk memaksakan angka tertentu.

3. **C03 (Data Quality Trade-off):** Pada E2, rata-rata quarantine mencapai 10.32%, dengan dua run melewati batas 10% sehingga pipeline ditolak. Pada E4, setiap run mencatat 75 SLA breach, tetapi seluruh 500 record tetap valid dan tidak masuk quarantine. Ini menunjukkan bahwa keterlambatan pemrosesan tidak otomatis ditangani sebagai kesalahan validasi data.

4. **C04 (Reproducibility):** Dua kali pembangkitan menggunakan Seed A menghasilkan canonical SHA-256 yang sama, yaitu `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64`. Seed B menghasilkan SHA-256 berbeda, yaitu `3759af04a867f0f2cd520227e455d287eee7cfbff833e0519d9f2df229b0b205`. Checksum PASS membuktikan integritas file yang diperiksa dan konsistensi checksum, tetapi klaim no-quarantine berstatus NOT VERIFIED.

