# C01 — Fault Diagnosis

## Identitas

- Group ID: GRP-03
- Member: M4
- NIM: 3324600003
- Nama: Christine Aulina Anugrah
- Tanggal pengerjaan: 14 Desember 2026

**Status C01:** PASS dengan catatan perbedaan slice E3 R01 dan E3 R05.

## 1. Tujuan

Mengidentifikasi kemampuan BatchValidator dalam mendeteksi kesalahan data pada skenario E1 Accuracy dan E3 Consistency. Pengujian dilakukan untuk mengetahui jenis kesalahan yang berhasil dikarantina serta kesalahan yang masih lolos ke valid output.

## 2. Metode Pengujian

Pengujian menggunakan Dataset B GRP-03 sebanyak 500 record dengan dua skenario:

1. E1 Accuracy: menguji deteksi kesalahan pada nilai dan atribut transaksi.
2. E3 Consistency: menguji deteksi ketidaksesuaian relasi antaratribut dan antarrecord.

Dataset asli menggunakan format baris CRLF sehingga hash file mentah berbeda dari manifest. Untuk menjaga integritas dataset, digunakan salinan sementara dengan normalisasi LF. Hash salinan tersebut sesuai dengan hash pada manifest. File CSV asli dan manifest tidak diubah.

Kedua eksperimen dijalankan dalam mode validation dengan satu repetisi. E3 dijalankan menggunakan opsi --resume agar hasil E1 sebelumnya tetap tersedia.

Hasil E3 yang digunakan dalam laporan ini berasal dari `SCN-E3-CONS/run_01`. Slice resmi M4 untuk E3 adalah `SCN-E3-CONS/run_05`. Alasan penggunaan E3 R01 sebagai sumber hasil belum terdokumentasi. Oleh karena itu, E3 R01 tidak disebut sebagai slice resmi M4.

## 3. Hasil Pengujian

### 3.1 Perbandingan Expected dan Actual

| Indikator | Expected E1 | Actual E1 | Expected E3 | Actual E3 R01 |
|---|---:|---:|---:|---:|
| Total record | 500 | 500 | 500 | 500 |
| Total fault | 75 | 75 | 75 | 75 |
| True Positive | - | 47 | - | 0 |
| False Positive | - | 0 | - | 0 |
| True Negative | - | 425 | - | 425 |
| False Negative | - | 28 | - | 75 |
| Recall | 55–68% | 62.67% | 0% | 0% |
| Precision | - | 100% | - | Tidak terdefinisi |
| Quarantine | Sebagian fault | 47 | 0 | 0 |
| Conservation | True | True | True | True |

Hasil E1 sesuai dengan rentang recall yang diharapkan. BatchValidator berhasil mendeteksi 47 dari 75 fault, sedangkan 28 fault masih lolos.

Hasil E3 R01 juga sesuai dengan expected result. Seluruh 75 fault tidak terdeteksi dan tidak ada record yang masuk quarantine.

### 3.2 Hasil E1 — Accuracy

Dari 500 record, sebanyak 47 record masuk quarantine dan 453 record masuk valid output.

Nilai evaluasi:
- TP: 47
- FP: 0
- TN: 425
- FN: 28
- Precision: 1.0000
- Recall: 0.6267
- F1-score: 0.7705
- Accuracy: 0.9440
- Quarantine rate: 9.4%

Jenis kesalahan yang berhasil dideteksi antara lain:
- Quantity di luar batas.
- Payment status dengan nilai tidak valid.
- Kesalahan aritmetika total transaksi.
- Kesalahan atribut lain yang melanggar kontrak validasi.

Contoh record yang berhasil dikarantina:

1. `TXN-20261124-NW2IX`: quantity bernilai 999, melebihi batas maksimum 50.
2. `TXN-20261124-VBYAI`: payment_status berisi `INVALID_VALUE`, bukan salah satu nilai yang diizinkan.

Contoh false negative:

1. `TXN-20261124-39XSM`: item bernama `Menu Khusus Tidak Terdaftar` lolos validasi meskipun tidak terdaftar dalam katalog.
2. `TXN-20261124-F3KTQ`: item bernama `Menu Khusus Tidak Terdaftar` juga lolos validasi meskipun tidak terdaftar dalam katalog.

Kedua record tersebut termasuk fault `E1_SEMANTIC_UNKNOWN_ITEM` dengan alasan `passed_existing_contract`.

Hal ini menunjukkan bahwa BatchValidator dapat memeriksa kontrak dan format data, tetapi belum memastikan bahwa nama item benar-benar terdaftar dalam katalog. Kesalahan semantik seperti ketidaksesuaian harga juga termasuk jenis fault yang masih dapat lolos.

### 3.3 Hasil E3 R01 — Consistency

Dari 500 record, seluruhnya masuk valid output dan tidak ada record yang dikarantina.

Nilai evaluasi:
- TP: 0
- FP: 0
- TN: 425
- FN: 75
- Recall: 0%
- Accuracy: 85%
- Quarantine rate: 0%

Jenis fault yang tidak terdeteksi:
- 18 STALL_NAME_MISMATCH.
- 25 MENU_STALL_MISMATCH.
- 21 DUPLICATE_CONFLICT.
- 11 STUDENT_MAJOR_MISMATCH.

Contoh false negative:

1. `TXN-20261124-D338Y`: stall ID `STALL-05` memiliki nama `Ayam Geprek Kampus`, yang tidak sesuai dengan relasi identitas stall yang diharapkan.
2. `TXN-20261124-TK4XN`: transaksi menggunakan stall `STALL-02` dengan nama `Warung Soto Lamongan`, tetapi item `Ayam Geprek Sambal Korek` tidak sesuai dengan relasi menu dan stall.

Kedua record tersebut tetap masuk valid output karena tidak melanggar kontrak validasi yang saat ini diterapkan.

Accuracy sebesar 85% tidak berarti deteksi fault berjalan baik. Nilai tersebut berasal dari 425 record normal yang berhasil diklasifikasikan sebagai tidak bermasalah, sementara seluruh 75 fault justru tidak terdeteksi.

## 4. Diagnosis Komponen

### BatchValidator

BatchValidator mampu mendeteksi kesalahan yang melanggar aturan pada tingkat record, seperti nilai quantity di luar batas dan enum yang tidak valid.

Namun, validasi belum mencakup:
- Keanggotaan item dalam katalog.
- Kesesuaian harga dengan katalog.
- Kesesuaian identitas stall dengan nama stall.
- Kesesuaian menu dengan stall.
- Konsistensi data mahasiswa dengan atribut terkait.
- Konflik duplikasi antarrecord.

### Quarantine Writer

Quarantine Writer berfungsi pada E1 dengan menghasilkan 47 record yang ditolak. Pada E3, tidak ada record yang masuk quarantine karena seluruh fault lolos dari BatchValidator.

### Ground Truth Evaluator

Ground Truth Evaluator berhasil mengidentifikasi fault yang terlewat oleh validator. Hal ini terlihat dari 28 false negative pada E1 dan 75 false negative pada E3.

## 5. Dampak terhadap Pipeline

Kesalahan yang lolos dari validasi berpotensi diteruskan ke proses berikutnya, sehingga dapat memengaruhi kualitas data pada penyimpanan dan analisis.

Contohnya:
- Item yang tidak terdaftar dapat menghasilkan informasi transaksi yang tidak akurat.
- Ketidaksesuaian menu dan stall dapat menyebabkan analisis penjualan per kantin menjadi keliru.
- Konflik duplikasi dapat menyebabkan penghitungan jumlah transaksi atau pendapatan menjadi berlebihan.
- Ketidaksesuaian data mahasiswa dapat menghasilkan segmentasi atau analisis mahasiswa yang tidak tepat.

## 6. Kesimpulan

Pengujian menunjukkan bahwa BatchValidator cukup baik dalam mendeteksi kesalahan berbasis kontrak pada E1, dengan recall 62.67% dan precision 100%. Namun, masih terdapat 28 false negative yang terutama berasal dari kesalahan semantik.

Pada E3 R01, BatchValidator tidak berhasil mendeteksi seluruh 75 fault sehingga recall sebesar 0%. Hal ini menunjukkan bahwa validasi saat ini belum mampu memeriksa konsistensi relasional dan konflik antarrecord. Laporan ini memakai hasil E3 R01, sedangkan slice resmi M4 adalah E3 R05; alasan penggunaan E3 R01 belum terdokumentasi.

Dengan demikian, validasi berbasis kontrak perlu dilengkapi pemeriksaan semantik dan relasional agar data yang diteruskan ke tahap berikutnya memiliki kualitas yang lebih baik.

## 7. Lokasi Bukti

Seluruh bukti eksperimen tersimpan di:

- `work/GRP-03/SCN-E1-ACC/run_01/`
- `work/GRP-03/SCN-E3-CONS/run_01/` (sumber hasil E3 yang digunakan dalam laporan ini)

Slice resmi M4 untuk E3 adalah `member_M4/results/GRP-03/SCN-E3-CONS/run_05/`. Laporan ini tidak menyatakan E3 R01 sebagai slice resmi M4.

Artefak utama:
- `execution_log.txt`
- `experiment_result.json`
- `ground_truth_manifest.json`
- `injected_dataset.json`
- `quarantine_output.json`
- `valid_output.json`
- `run_manifest.json`
