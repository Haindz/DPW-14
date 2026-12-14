# C03 - Data Quality Trade-off Analysis

## 1. Tujuan

Menganalisis trade-off kualitas data pada skenario E2 (Completeness) dan E4 (Timeliness), masing-masing dengan lima repetisi dalam validation mode.

## 2. Hasil E2 - Completeness

| Run | Input | Valid | Invalid | Quarantine Rate | Completeness Rate | Keputusan |
|---|---:|---:|---:|---:|---:|---|
| R01 | 485 | 425 | 60 | 12.3711% | 97.0% | INVALID_REJECT |
| R02 | 472 | 425 | 47 | 9.9576% | 94.4% | VALID_PASS |
| R03 | 476 | 425 | 51 | 10.7143% | 95.2% | INVALID_REJECT |
| R04 | 472 | 425 | 47 | 9.9576% | 94.4% | VALID_PASS |
| R05 | 465 | 425 | 40 | 8.6022% | 93.0% | VALID_PASS |

Rata-rata quarantine rate adalah 10.32%. Dua run ditolak karena quarantine rate melebihi threshold 10%, sedangkan tiga run lainnya lolos karena nilainya tidak melebihi threshold.

Jumlah input berbeda pada setiap repetisi karena skenario E2 mencakup record omission. Akibatnya, jumlah record yang teramati dan persentase quarantine dapat berubah. Completeness rate berada pada rentang 93.0%-97.0%.

Hasil evaluasi record-level menunjukkan precision, recall, F1-score, dan accuracy sebesar 1.0 pada kelima run. Artinya, record bermasalah yang teramati berhasil diklasifikasikan dengan tepat. Namun, record yang dihilangkan perlu diperiksa melalui rekonsiliasi dataset karena tidak tersedia sebagai record untuk divalidasi.

## 3. Hasil E4 - Timeliness

| Run | Input | Valid | Invalid | Quarantine Rate | SLA Breach | Keputusan |
|---|---:|---:|---:|---:|---:|---|
| R01 | 500 | 500 | 0 | 0% | 75 | VALID_PASS |
| R02 | 500 | 500 | 0 | 0% | 75 | VALID_PASS |
| R03 | 500 | 500 | 0 | 0% | 75 | VALID_PASS |
| R04 | 500 | 500 | 0 | 0% | 75 | VALID_PASS |
| R05 | 500 | 500 | 0 | 0% | 75 | VALID_PASS |

Seluruh run E4 menghasilkan 500 record valid dan quarantine rate 0%. Namun, setiap run tetap mencatat 75 pelanggaran SLA. Recall deteksi tercatat 0.0 dan pipeline tetap berstatus SUCCESS.

Hasil ini menunjukkan bahwa pelanggaran ketepatan waktu tidak menyebabkan record dikarantina pada konfigurasi eksperimen ini. Dengan demikian, status pipeline yang sukses belum tentu berarti seluruh dimensi kualitas data telah terpenuhi.

## 4. Perbandingan dan Trade-off

E2 menunjukkan bahwa pemeriksaan completeness dapat menolak batch ketika tingkat karantina melewati threshold 10%. Sebaliknya, E4 menunjukkan bahwa record dengan masalah timeliness dapat tetap diterima apabila pemeriksaan tersebut tidak menolaknya.

Jika hanya menggunakan quarantine rate, masalah timeliness seperti keterlambatan data dapat terlewat. Oleh karena itu, completeness dan timeliness perlu dievaluasi menggunakan indikator masing-masing, bukan hanya mengandalkan satu metrik kualitas data.

## 5. Kesimpulan

Eksperimen E2 menghasilkan keputusan yang bervariasi karena quarantine rate berubah pada setiap repetisi. Eksperimen E4 selalu lolos meskipun terdapat 75 pelanggaran SLA pada setiap run. Hasil ini membuktikan bahwa kualitas data perlu dinilai dari beberapa dimensi agar keputusan penerimaan batch tidak hanya didasarkan pada jumlah record yang dikarantina.

## 6. Bukti Eksperimen

- Ringkasan seluruh run: `work/GRP-03/experiment_summary.csv`
- Hasil E2: `work/GRP-03/SCN-E2-COMP/run_01/experiment_result.json` sampai `run_05/experiment_result.json`
- Hasil E4: `work/GRP-03/SCN-E4-TIME/run_01/experiment_result.json` sampai `run_05/experiment_result.json`
- Contoh output valid dan quarantine E2: `work/GRP-03/SCN-E2-COMP/run_01/valid_output.json` dan `quarantine_output.json`

Seluruh eksperimen dijalankan dalam validation mode dengan Dataset B yang sama. DatasetImmutable bernilai True.
