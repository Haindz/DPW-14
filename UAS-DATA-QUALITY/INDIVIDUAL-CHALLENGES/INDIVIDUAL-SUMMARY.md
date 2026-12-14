# INDIVIDUAL CHALLENGE SUMMARY â€” `3324600003 (Christine Aulina A.)`

- **Group ID:** `GRP-03` | **Member Role:** `M4`
- **Tanggal Penyelesaian:** `2026-12-14`
- **Status Kesiapan Random Demonstration:** `SIAP UNTUK SEMUA C01â€“C04`

---

## Ringkasan Pelaksanaan C01â€“C04 (Infrastruktur Lokal Sendiri)

| Challenge | Judul | Status Eksekusi | Path Bukti Utama | Temuan Kunci & Checksum / Angka Aktual |
| :---: | :--- | :---: | :--- | :--- |
| **C01** | Fault Diagnosis | DONE | `C01-FAULT-DIAGNOSIS/diagnosis_report.md` | E1 recall 0.6267 dengan 28 FN. E3 recall 0 dengan 75 FN. |
| **C02** | Pipeline Recovery | DONE | `C02-PIPELINE-RECOVERY/recovery_log.md` | Preflight READY, E0 selesai 5/5, run_04 berhasil dilanjutkan melalui resume. Audit warehouse_db: staging 91, fact 91, aggregate 5; warehouse_exp_db: seluruhnya 0. |
| **C03** | Data Quality Trade-off | DONE | `C03-DATA-QUALITY-TRADEOFF/tradeoff_analysis.md` | E2 rata-rata quarantine 10.32%; 2 dari 5 run melewati gate 10%. E4 mencatat 75 SLA breach per run tanpa quarantine. |
| **C04** | Reproducibility | DONE | `C04-REPRODUCIBILITY/reproducibility_report.md` | Seed A1 dan A2 identik serta cocok dengan dataset resmi. Seed B menghasilkan checksum berbeda. |

---

## Refleksi Teknis Singkat per Challenge

1. **C01 (Fault Diagnosis):** Pada E1, validator mendeteksi sebagian fault dengan recall 0.6267 dan menghasilkan 28 false negative. Pada E3, seluruh 75 fault tidak terdeteksi. Hasil ini menunjukkan bahwa kemampuan deteksi validator berbeda berdasarkan jenis kesalahan data.

2. **C02 (Pipeline Recovery):** Preflight menunjukkan lingkungan siap dan seluruh lima run E0 berhasil diselesaikan. Run_04 yang sebelumnya dihapus manifest-nya berhasil dipulihkan menggunakan mekanisme resume. Mode validation tidak menjalankan Full-Stack dan tidak mengubah database. Audit akhir menunjukkan warehouse_db memiliki 91 staging rows, 91 fact rows, dan 5 aggregate rows, bukan 238 seperti angka acuan pada template. Tidak dilakukan perubahan database untuk memaksakan angka tersebut.

3. **C03 (Data Quality Trade-off):** Pada E2, rata-rata quarantine mencapai 10.32%, dengan dua run melewati batas 10% sehingga pipeline ditolak. Pada E4, setiap run mencatat 75 SLA breach, tetapi seluruh 500 record tetap valid dan tidak masuk quarantine. Ini menunjukkan bahwa keterlambatan pemrosesan tidak otomatis ditangani sebagai kesalahan validasi data.

4. **C04 (Reproducibility):** Dua kali pembangkitan menggunakan Seed A menghasilkan canonical SHA-256 yang sama, yaitu `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64`. Seed B menghasilkan SHA-256 berbeda, yaitu `3759af04a867f0f2cd520227e455d287eee7cfbff833e0519d9f2df229b0b205`. Hasil ini membuktikan bahwa seed yang sama menghasilkan dataset konsisten, sedangkan seed berbeda menghasilkan dataset berbeda.

