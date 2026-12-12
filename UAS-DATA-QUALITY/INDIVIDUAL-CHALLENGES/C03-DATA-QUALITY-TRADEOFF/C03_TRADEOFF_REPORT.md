# C03 ? Data Quality Trade-off Analysis Report (`GRP-03` / `M3`)

## 1. Tujuan Analisis
Mengevaluasi *trade-off* operasional antara **Strict Completeness Gatekeeping (`SCN-E2-COMP`)** dan **Permissive Timeliness Ingestion (`SCN-E4-TIME`)** masing-masing sebanyak 5 repetisi pada dataset `DS-GRP-03` (`500` expected records, `batch_reference_time = 2026-11-24T20:00:00Z`, SLA staleness `86400s`, max future skew `300s`).

## 2. Perbandingan Kuantitatif `SCN-E2-COMP` vs `SCN-E4-TIME`

### A. Skenario `SCN-E2-COMP` (Completeness Faults: Missing Field, Missing Value, Record Omission)
| Run | Expected | Observed Input | Omitted (`E2_RECORD_OMISSION`) | Completeness Rate | Valid | Quarantine | Q-Rate (%) | TP | FN | Precision / Recall / F1 | Durasi (s) | Branch / Status |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| run_01 | 500 | 485 | 15 | 0.970 | 425 | 60 | 12.3711 | 60 | 0 | 1.0 / 1.0 / 1.0 | 0.295364 | **INVALID / REJECTED** |
| run_02 | 500 | 472 | 28 | 0.944 | 425 | 47 | 9.9576 | 47 | 0 | 1.0 / 1.0 / 1.0 | 0.036919 | **VALID / SUCCESS** |
| run_03 | 500 | 476 | 24 | 0.952 | 425 | 51 | 10.7143 | 51 | 0 | 1.0 / 1.0 / 1.0 | 0.024423 | **INVALID / REJECTED** |
| run_04 | 500 | 472 | 28 | 0.944 | 425 | 47 | 9.9576 | 47 | 0 | 1.0 / 1.0 / 1.0 | 0.027316 | **VALID / SUCCESS** |
| run_05 | 500 | 465 | 35 | 0.930 | 425 | 40 | 8.6022 | 40 | 0 | 1.0 / 1.0 / 1.0 | 0.020786 | **VALID / SUCCESS** |

### B. Skenario `SCN-E4-TIME` (Timeliness Faults: Delayed Arrival, Future Timestamp, TXN Date Mismatch)
| Run | Input | Valid | Quarantine | Q-Rate (%) | TP | TN | FN (`SLA Breaches`) | Future Event Violations | Delayed Arrival Violations | Recall | Durasi (s) | Branch / Status |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| run_01 | 500 | 500 | 0 | 0.0000 | 0 | 425 | 75 | 26 | 49 | 0.0000 | 0.095850 | **VALID / SUCCESS** |
| run_02 | 500 | 500 | 0 | 0.0000 | 0 | 425 | 75 | 22 | 53 | 0.0000 | 0.119515 | **VALID / SUCCESS** |
| run_03 | 500 | 500 | 0 | 0.0000 | 0 | 425 | 75 | 30 | 45 | 0.0000 | 0.023066 | **VALID / SUCCESS** |
| run_04 | 500 | 500 | 0 | 0.0000 | 0 | 425 | 75 | 24 | 51 | 0.0000 | 0.028517 | **VALID / SUCCESS** |
| run_05 | 500 | 500 | 0 | 0.0000 | 0 | 425 | 75 | 26 | 49 | 0.0000 | 0.031240 | **VALID / SUCCESS** |

## 3. Sintesis Trade-off & Temuan Kritis
1. **Paradoks Ambang Karantina 10% pada `SCN-E2-COMP`:**
   - Pada tingkat baris yang diamati (*observed input*), deteksi E2 mencapai `Precision = 1.0, Recall = 1.0, F1 = 1.0`. Namun, total 75 fault E2 terbagi antara `E2_RECORD_OMISSION` (hilang sebelum masuk validator) dan `E2_MISSING_FIELD/VALUE` (tertangkap di validator).
   - Ketika `E2_RECORD_OMISSION` lebih rendah (`15` baris pada `run_01` dan `24` baris pada `run_03`), proporsi record rusak yang masuk ke validator lebih tinggi (`60/485 = 12.3711%` dan `51/476 = 10.7143%`), sehingga memicu *circuit breaker* (`> 10%`) dan menolak seluruh batch (`INVALID / REJECTED`) meskipun tingkat kelengkapan datasetnya justru tertinggi (`97.0%` dan `95.2%`).
   - Sebaliknya, pada `run_02`, `run_04`, dan `run_05`, tingginya `E2_RECORD_OMISSION` (`28`?`35` baris hilang) menurunkan rasio karantina di bawah `10%` (`9.9576%` dan `8.6022%`), sehingga batch tetap diloloskan (`VALID / SUCCESS`) meski kehilangan hingga `7.0%` populasi transaksi (`completeness_rate = 0.930`).
2. **Availability vs Freshness pada `SCN-E4-TIME`:**
   - Pipeline mengutamakan ketersediaan (*high availability*) dengan meloloskan `100%` batch (`500/500 valid`, `0%` karantina), tetapi mengorbankan akurasi temporal karena `75` transaksi per run (`15%`) yang melanggar SLA keterlambatan (`> 86400s`), timestamp masa depan (`future_event_timestamp`), atau ketidaksesuaian tanggal ID transaksi (`E4_TXN_DATE_MISMATCH`) ikut teragregasi ke laporan harian.
3. **Mitigasi:** Menghitung rasio kegagalan terhadap `expected_count` (bukan hanya `observed_count` agar *silent omission* tidak menyamarkan kerusakan data) serta memisahkan *late-arriving data* ke partisi *backfill* alih-alih mencampurnya dengan metrik real-time.
