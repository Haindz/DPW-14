# LOG OBSERVASI EKSPERIMEN UAS CAMPUSFLOW

> **Instruksi:** Salin template ini untuk setiap skenario (`02-BASELINE/`, `03-ACCURACY/`, `04-COMPLETENESS/`, `05-CONSISTENCY/`, `06-TIMELINESS/`) dan isi dengan data **aktual** hasil eksekusi kelompok Anda (bukan angka contoh).

---

## 1. Identitas Run
- **Group ID:** `<ISI: GRP-01 .. GRP-07>`
- **Dataset ID:** `<ISI: DS-GRP-0X / DS-CTRL-500>`
- **Scenario ID:** `<ISI: SCN-E0-BASE | SCN-E1-ACC | SCN-E2-COMP | SCN-E3-CONS | SCN-E4-TIME>`
- **Run Number:** `<ISI: 1 | 2 | 3 | 4 | 5>`
- **Waktu Eksekusi (UTC):** `<ISI: YYYY-MM-DDTHH:MM:SSZ>`

---

## 2. Kondisi Awal (Pre-Run State)
- **Status Service / Environment:** `<ISI: hasil uas-preflight / VERIFY-HEALTH>`
- **Checksum Dataset Dasar (`SHA-256`):** `<ISI: dari dataset_manifest.json>`
- **Mode Eksekusi:** `<ISI: validation | fullstack>`

---

## 3. Hasil yang Diamati (Observed Results)
- **Jumlah Record Masuk:** `<ISI_ANGKA_AKTUAL>`
- **Jumlah Record Valid:** `<ISI_ANGKA_AKTUAL>`
- **Jumlah Record Quarantined:** `<ISI_ANGKA_AKTUAL>`
- **Quarantine Rate (%):** `<ISI_ANGKA_AKTUAL>`
- **Pipeline / Branch Status:** `<ISI: VALID / INVALID / SUCCESS / REJECTED>`
- **Metrik Deteksi (`TP`, `FP`, `TN`, `FN`, `Precision`, `Recall`, `F1`, `TNR`, `FPR`):** `<ISI_AKTUAL>`
- **Completeness / Arrival Lag (khusus E2 / E4):** `<ISI_AKTUAL>`
- **Durasi Eksekusi:** `<ISI_ANGKA_AKTUAL detik>`

---

## 4. Anomali atau Error yang Ditemukan
*(Catat pesan error, record yang lolos deteksi/false negative, record omisi, atau alert yang muncul.)*
1. `<ISI_ANOMALI_1>`
2. `<ISI_ANOMALI_2>`

---

## 5. Diagnosis Kelompok
*(Jelaskan penyebab teknis mengapa perilaku atau celah deteksi di atas terjadi berdasarkan arsitektur CampusFlow.)*
- `<ISI_DIAGNOSIS_KELOMPOK>`

---

## 6. Bukti Pendukung (Evidence Paths)
- **Preflight / Manifest:** `<PATH_RELATIF>`
- **Valid / Quarantine Output:** `<PATH_RELATIF>`
- **Result JSON / Summary CSV:** `<PATH_RELATIF>`
- **Log / Screenshot (jika ada):** `<PATH_RELATIF>`
