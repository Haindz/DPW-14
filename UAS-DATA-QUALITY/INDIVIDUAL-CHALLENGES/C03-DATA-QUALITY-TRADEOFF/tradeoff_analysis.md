# CHALLENGE OBSERVATION & EXECUTION LOG (INDIVIDUAL) — C03 Data Quality Trade-off

- **Student ID (NIM):** `332600010`
- **Group ID:** `GRP-03` | **Member Slot:** `M1` (Faiz Raditya Hadi)
- **Challenge ID:** `C03`
- **Tanggal & Waktu Eksekusi (UTC):** `2026-12-13T14:22:18Z` (E4 dalam `group_execution_summary.json`; E2 run_01–05 selesai sebelum pemanggilan dengan `--resume`)
- **Infrastruktur Lokal:** `CampusFlow local copy (Docker / Python 3.12)` — mode `validation`
- **Branch:** `uas/faizrh-individual`
- **Threshold produksi:** `max_error_rate_percent = 10%` (tidak diubah)

## 1. Kondisi Awal & Perintah yang Dijalankan

Kondisi awal: Dataset B 500 record tersedia (`input_checksum 00ef1799...`), `BatchValidator` dan threshold produksi tidak boleh diubah.

```bash
python -m experiments.run_experiment --group-id GRP-03 --dataset-path "UAS-DATA-QUALITY/01-ENVIRONMENT/generated/GRP-03/GRP-03_DS-GRP-03.csv" --scenario E2 --repetitions 5 --mode validation --output-root "UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C03-DATA-QUALITY-TRADEOFF/work" --member-id M1
python -m experiments.run_experiment --group-id GRP-03 --dataset-path "UAS-DATA-QUALITY/01-ENVIRONMENT/generated/GRP-03/GRP-03_DS-GRP-03.csv" --scenario E4 --repetitions 5 --mode validation --output-root "UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C03-DATA-QUALITY-TRADEOFF/work" --member-id M1 --resume
python3 -c "import csv; [print(r['scenario_id'], 'r'+r['run_number'], 'valid='+r['valid_records'], 'quar='+r['invalid_records'], 'qrate='+r['quarantine_rate_percent']+'%', 'gate10=' + ('INVALID_REJECT' if float(r['quarantine_rate_percent'])>10.0 else 'VALID_PASS'), 'comp='+r['completeness_rate']) for r in csv.DictReader(open('UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C03-DATA-QUALITY-TRADEOFF/work/GRP-03/experiment_summary.csv'))]"
```

Catatan output: `experiment_summary.csv` final yang ditulis `group_execution_summary.json` hanya memuat 5 run E4 karena pemanggilan `--resume` menulis ulang summary untuk skenario yang baru dijalankan. Data E2 run_01–05 tetap lengkap di folder per-skenario dan diverifikasi ulang dari `experiment_result.json` untuk tabel berikut.

## 2. Expected vs Actual Result

### Tabel perbandingan 10 run

| Run | Batch | Input | Valid | Quarantine | Quarantine rate | Gate 10% | Completeness | Precision / Recall |
|---|---|---:|---:|---:|---:|---|---:|---|
| E2 run_01 (seed `2153339099`) | `BATCH-GRP-03-SCN-E2-COMP-R01` | 485 | 425 | 60 | `12.3711%` | `INVALID_REJECT` | `0.97` (omission 15) | `1.0 / 1.0` |
| E2 run_02 (seed `2427094166`) | `BATCH-GRP-03-SCN-E2-COMP-R02` | 472 | 425 | 47 | `9.9576%` | `VALID_PASS` | `0.944` (omission 28) | `1.0 / 1.0` |
| E2 run_03 (seed `2731946686`) | `BATCH-GRP-03-SCN-E2-COMP-R03` | 476 | 425 | 51 | `10.7143%` | `INVALID_REJECT` | `0.952` (omission 24) | `1.0 / 1.0` |
| E2 run_04 (seed `1730726364`) | `BATCH-GRP-03-SCN-E2-COMP-R04` | 472 | 425 | 47 | `9.9576%` | `VALID_PASS` | `0.944` (omission 28) | `1.0 / 1.0` |
| E2 run_05 (seed `364531244`) | `BATCH-GRP-03-SCN-E2-COMP-R05` | 465 | 425 | 40 | `8.6022%` | `VALID_PASS` | `0.93` (omission 35) | `1.0 / 1.0` |
| E4 run_01 (seed `1916820495`) | `BATCH-GRP-03-SCN-E4-TIME-R01` | 500 | 500 | 0 | `0.0%` | `VALID_PASS` | `1.0` (omission 0; SLA breach 75) | `N/A / 0.0` |
| E4 run_02–05 | `R02..R05` | 500 | 500 | 0 | `0.0%` | `VALID_PASS` | `1.0` | `N/A / 0.0` |

Details E4 dari run_01 (identik pola untuk run_02–05): injeksi `E4_DELAYED_ARRIVAL 28`, `E4_TXN_DATE_MISMATCH 21`, `E4_FUTURE_EVENT_TIMESTAMP 26`. Klasifikasi timeliness: `on_time 425`, `future_event_violation 26`, `simulated_delayed_arrival_violation 49`, `sla_breach_count 75`. `post_quarantine_purity` tetap tidak terukur karena tidak ada yang masuk quarantine.

### Expected vs Actual (analisis)

- **Expected (C03):** tabel 5 run E2 dan 5 run E4 yang memperlihatkan efek langsung variasi komposisi fault (omission vs missing value) terhadap gerbang threshold `10%`, dan E4 0% karantina tetapi membawa SLA breach.
- **Actual:** E2: 2 dari 5 run ditolak (`12.3711%`, `10.7143%`), 3 lolos (`9.9576%`, `9.9576%`, `8.6022%`), dengan `valid` selalu `425`. E4: seluruh 5 run `VALID_PASS` dengan `valid 500`, `quarantine 0`. Setiap E2 berhasil mengkarantina seluruh record rusak yang masih masuk input (`recall 1.0`), tetapi total yang diterima menyusut karena omission.

## 3. Penjelasan Singkat & Diagnosis / Trade-off

### Mengapa target fault 15% yang sama menghasilkan quarantine rate berbeda di E2

Target fault rate dihitung dari Dataset B awal (500 record), tetapi quarantine rate dihitung dari record yang **benar-benar diterima di input**:

```text
quarantine_rate = quarantined / observed_input
```

Omission menghapus record sebelum validator bekerja, jadi ia tidak bisa masuk quarantine. Pelacakan injeksi E2 run_01–05:

| Run | Missing field + missing value (masuk input) | Omission (tidak masuk input) | Quarantined | Observed input | Quarantine rate |
|---|---:|---:|---:|---:|---:|
| run_01 | 60 (`29+31`) | 15 | 60 | 485 | `12.3711%` |
| run_03 | 51 (`27+24`) | 24 | 51 | 476 | `10.7143%` |
| run_02 | 47 (`27+20`) | 28 | 47 | 472 | `9.9576%` |
| run_04 | 47 (`24+23`) | 28 | 47 | 472 | `9.9576%` |
| run_05 | 40 (`20+20`) | 35 | 40 | 465 | `8.6022%` |

Semakin banyak omission, semakin kecil pembilang quarantine dan semakin kecil rate, sehingga batch yang sama jumlah `valid`-nya (`425`) bisa jatuh di sisi berbeda gerbang 10%. Komposisi fault hasil injeksi acak seed adalah penjelasan lengkapnya, sesuai expected pada C03.

### False pass vs false rejection

- **False pass (run_02, run_04, run_05 di E2):** gate `VALID_PASS`, tetapi 28–35 transaksi hilang dari input. Pipeline menganggap batch sehat karena validator berhasil memisahkan 40–47 record rusak yang tersisa; batch yang diterima hanya berisi 425 record sehat, dan 75 record lainnya hilang tanpa peringatan.
- **False rejection (run_01, run_03 di E2):** gate `INVALID_REJECT` menolak seluruh batch, padahal validator membuktikan presisi `1.0` dan recall `1.0` (tidak ada FP, tidak ada FN). Penolakan melindungi pipeline, tetapi menghapus 425 record sehat dari jalur valid dari perspective throughput.
- Pada E4, false pass lebih tersembunyi: `quarantine_rate = 0%` dan `post_quarantine_purity` tidak memberi sinyal apa pun, padahal 75 record melanggar SLA (future timestamp dan observed delay sampai `max 345600s / mean 49437.876s`). Data tetap masuk valid output, jadi laporan SLA real-time bisa tercemar.

### Konsekuensi bisnis dan analitik: threshold 2% vs 25%

- **Terlalu ketat (misalnya `2%`):** batch dengan fault di bawah 15% tetapi komposisi sehat (misalnya E1 `9.4%`) akan ditolak. Operator menanggung kerja karantina berulang, latency naik, banyak record sehat tertunda, dan pipeline tampak tidak bisa memenuhi SLA operasional. Risikonya adalah alert fatigue dan keputusan untuk melonggarkan aturan secara diam-diam.
- **Terlalu longgar (misalnya `25%`):** batch berat (E2 dengan `12%` atau E4 dengan 75 SLA breach) lolos. Risiko analitiknya lebih besar: laporan pendapatan dan beban stan dihitung dari 425 dari 500 record tanpa dicatat, atau dari data terlambat yang tidak masuk sejak awal.
- Keseimbangan 10% saat ini mengizinkan batch E2 dengan omission besar tetapi menolak batch dengan missing value/field berat. Itu trade-off yang memang dialami di tabel C03.

### Pembuktian keputusan gate dari CSV/JSON

Keputusan gate dihitung langsung dari field yang sama dengan Airflow: `quarantine_rate_percent > 10.0 → INVALID_REJECT`, sebaliknya `VALID_PASS`. Audit validator di `experiment_result.json` (`validator_audit.status = PASSED` pada mode validation) dicocokkan dengan CSV. Karena mode C03 adalah validation, status `branch_decision` disimpan sebagai hasil evaluasi, bukan sebagai DAG live.

## 4. Referensi Bukti & Checksum (jika relevan)

- **Log / Artifact Path:**
  - `INDIVIDUAL-CHALLENGES/C03-DATA-QUALITY-TRADEOFF/work/GRP-03/experiment_summary.csv` (E4 run_01–05)
  - `INDIVIDUAL-CHALLENGES/C03-DATA-QUALITY-TRADEOFF/work/GRP-03/SCN-E2-COMP/run_01/quarantine_output.json` (rincian missing field/value)
  - `INDIVIDUAL-CHALLENGES/C03-DATA-QUALITY-TRADEOFF/work/GRP-03/SCN-E2-COMP/run_01/experiment_result.json` (audit dan confusion matrix)
  - `INDIVIDUAL-CHALLENGES/C03-DATA-QUALITY-TRADEOFF/work/GRP-03/SCN-E4-TIME/run_01/experiment_result.json` (timeliness summary)
  - `INDIVIDUAL-CHALLENGES/C03-DATA-QUALITY-TRADEOFF/work/GRP-03/SCN-E4-TIME/run_01/valid_output.json` (potongan valid E4)
- **Contoh potongan evidence:**
  - E2 run_01 quarantine pertama: `TXN-20261124-NW2IX`, `item_name ""` → field kosong.
  - E2 run_02 quarantine pertama: `TXN-20261124-DTF1W`, `student_id null` → key hilang.
  - E4 valid mengandung `timestamp` 2026-11-22 sampai 2026-11-25 (`min 2026-11-22T08:57:27Z, max 2026-11-25T20:00:00Z`), sedangkan `batch_reference_time` adalah `2026-11-24T20:00:00Z`; 75 di antaranya melanggar SLA.
- **Checksum:** input Dataset B `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64`; `experiment_summary.csv` E4 vs `experiment_results.json` E2 tetap sama, hanya skenario terpisah karena cara penul520 tidak digabung terhadap injeksi.

## Catatan Kepatuhan

- Threshold produksi `10%` tidak diubah; `BatchValidator` tidak dimodifikasi; hasil C03 disimpan di folder terisolasi dan tidak dicampur ke `04-COMPLETENESS/` kelompok.
