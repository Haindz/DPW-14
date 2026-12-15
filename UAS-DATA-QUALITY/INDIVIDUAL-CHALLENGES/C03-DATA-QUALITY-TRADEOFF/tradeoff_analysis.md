# CHALLENGE OBSERVATION & EXECUTION LOG (INDIVIDUAL)

- **Student ID (NIM):** `332460013`
- **Group ID:** `GRP-03` | **Member Slot:** `M2`
- **Challenge ID:** `C03`
- **Tanggal & Waktu Eksekusi (UTC):** `2026-12-14T13:41:12Z` (E2 run_01) – `2026-12-14T13:41:13Z` (E2 run_05), `2026-12-14T13:41:24Z` (E4 run_01–05)
- **Infrastruktur Lokal:** `CampusFlow local copy (Python 3.14.4 + pydantic 2.13.3, mode validation, tanpa Docker)`

---

## 1. Kondisi Awal & Perintah yang Dijalankan

Kondisi awal: Dataset B `GRP-03_DS-GRP-03.csv` (500 record, `generation_seed 202601`),
`BatchValidator` dan `max_error_rate_percent = 10.0` tidak diubah, folder `work/` C03 kosong.

```powershell
cd "C:\Users\Lenovo\OneDrive - Politeknik Elektronika Negeri Surabaya\PENS ANJAY\SEMESTER 5\DATA PROCESSING WORKFLOW\DPW-14"

# 1. E2 (Completeness) 5 repetisi
python -m experiments.run_experiment --group-id GRP-03 `
  --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_DS-GRP-03.csv" `
  --scenario E2 --repetitions 5 --mode validation `
  --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C03-DATA-QUALITY-TRADEOFF\work" `
  --member-id M2

# 2. E4 (Timeliness) 5 repetisi, folder sama
python -m experiments.run_experiment --group-id GRP-03 `
  --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\GRP-03\GRP-03_DS-GRP-03.csv" `
  --scenario E4 --repetitions 5 --mode validation `
  --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C03-DATA-QUALITY-TRADEOFF\work" `
  --member-id M2 --resume
```

Kedua eksekusi `COMPLETED` (`5/5`, `Failed=0`, `DatasetImmutable=True`).

> **Catatan teknis (penting, jujur):** `experiment_summary.csv` dan
> `group_execution_summary.json` ditulis ulang tiap invokasi dan hanya memuat run yang
> dieksekusi pada invokasi itu. Karena E4 dijalankan sebagai invokasi kedua dengan
> `--resume`, kedua file itu akhirnya hanya berisi 5 run E4. Run E2 tidak hilang — folder
> `SCN-E2-COMP/run_01..run_05/experiment_result.json` tetap utuh — sehingga tabel 10 run
> dibaca langsung dari `experiment_result.json` per run (sumber kebenaran), bukan dari CSV.

## 2. Expected vs Actual Result

- **Expected (spec C03):** profil fault 15% yang sama pada E2 menghasilkan campuran
  `quarantine_rate` di sekitar gate 10% (sebagian `INVALID_REJECT`, sebagian `VALID_PASS`);
  E4 `quarantine_rate = 0%` tetapi membawa SLA breach sampai hilir.
- **Actual:** sesuai, tanpa penyimpangan.

| Skenario | Run | input | valid | invalid | `quarantine_rate` | gate 10% | `completeness` | SLA breach |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| `SCN-E2-COMP` | 1 | 485 | 425 | 60 | 12,3711% | `INVALID_REJECT` | 0,97 | 0 |
| `SCN-E2-COMP` | 2 | 472 | 425 | 47 | 9,9576% | `VALID_PASS` | 0,944 | 0 |
| `SCN-E2-COMP` | 3 | 476 | 425 | 51 | 10,7143% | `INVALID_REJECT` | 0,952 | 0 |
| `SCN-E2-COMP` | 4 | 472 | 425 | 47 | 9,9576% | `VALID_PASS` | 0,944 | 0 |
| `SCN-E2-COMP` | 5 | 465 | 425 | 40 | 8,6022% | `VALID_PASS` | 0,93 | 0 |
| `SCN-E4-TIME` | 1–5 | 500 | 500 | 0 | 0,0% | `VALID_PASS` | 1,0 | **75** |

Ringkasan: E2 → 2 reject / 3 pass; E4 → 5 pass semua, tapi tiap run punya **75 SLA breach**
(26 `future_event_violation` + 49 `simulated_delayed_arrival_violation`), `recall 0,0`,
`accuracy 0,85`, sedangkan seluruh 500 record masuk `valid_output.json`.

Rincian penolakan E2 (per tipe error Pydantic):

| Run | missing | string_type | string_pattern_mismatch | string_too_short | Total |
|---|---:|---:|---:|---:|---:|
| `run_01` (REJECT) | 29 | 14 | 12 | 5 | 60 |
| `run_05` (PASS) | 20 | 9 | 5 | 6 | 40 |

## 3. Penjelasan Singkat & Diagnosis / Trade-off

**Mengapa profil 15% yang sama bisa lolos gerbang.** Injeksi E2 menyuntik 75 fault
(15% × 500) dengan campuran `missing_field`, `missing_value`, dan **record omission**.
Baris yang di-*omit* dibuang seluruhnya, jadi fault-nya ikut hilang dari input dan tidak
pernah dihitung sebagai invalid: `invalid = 75 − omitted`. Karena penyebutnya juga menyusut
(`input = 500 − omitted`), rasio bergerak dua arah:

| Run | omitted | invalid masuk | input | qrate |
|---|---:|---:|---:|---:|
| 1 | 15 | 60 | 485 | 60/485 = 12,37% → reject |
| 2 | 28 | 47 | 472 | 47/472 = 9,96% → pass |
| 4 | 28 | 47 | 472 | 47/472 = 9,96% → pass |
| 3 | 24 | 51 | 476 | 51/476 = 10,71% → reject |
| 5 | 35 | 40 | 465 | 40/465 = 8,60% → pass |

Jadi gerbang 10% sebenarnya mengukur **rasio fault yang tersisa**, bukan tingkat kerusakan
dataset. Semakin banyak data yang hilang, semakin "sehat" batch terlihat — padahal
`completeness` justru turun (0,97 → 0,93).

**Konsekuensi false pass (E2 run_02/04/05).** 40–47 record cacat masuk Bronze/Silver.
Field kosong/bertipe salah itu akan dipakai di Gold: agregasi revenue per stall melewatkan
transaksi, rata-rata porsi bias, dan dashboard menampilkan angka lebih rendah tanpa error.

**Konsekuensi false rejection (E2 run_01/03).** Batch ditolak padahal 425 record sah.
Kalau ini terjadi di produksi, ~85% data harian tidak masuk warehouse dan perlu reproses
manual; SLA pelaporan harian berisiko.

**Mengapa E4 lolos total.** Fault E4 tidak merusak struktur record — field tetap lengkap,
tipe benar, aritmetika benar. Yang salah hanya **waktu**: 26 record bertimestamp masa depan
dan 49 record datang jauh melewati SLA (`max_staleness_seconds = 86400`, delay max
345.600 detik = 4 hari). `BatchValidator` memeriksa isi baris, bukan kedatangan baris, jadi
`quarantine_rate = 0%` dan gerbang 10% otomatis `VALID_PASS`. `recall = 0,0` dengan `accuracy
0,85` menegaskan: 75 fault E4 tidak terdeteksi sama sekali.

**Konsekuensi bisnis E4.** Laporan "penjualan hari ini" ikut memuat transaksi 4 hari lalu
dan melewatkan transaksi yang belum tiba. Angka rekap harian jadi tidak bisa dipakai untuk
keputusan restock; SLA breach baru terlihat di `timeliness_summary`, bukan di gerbang.

**Trade-off ambang.** Gate ketat (2%) memindahkan risiko ke **false rejection**: batch sah
ditolak, pipeline berhenti, biaya reproses naik, dan pada E2 bahkan batch `completeness 0,97`
bisa ikut gugur. Gate longgar (25%) memindahkan risiko ke **false pass**: 60 record cacat
(run_01) akan lolos batas 25% (60/485 = 12,4%) sehingga data rusak masuk Gold dengan status
`SUCCESS`. Ambang yang dipilih harus mengikuti biaya mana yang lebih mahal di domainnya,
dan sebaiknya dilengkapi gate kedua berbasis dimensi (completeness minimum, SLA breach
maksimum), karena satu rasio tidak bisa mewakili 4 dimensi kualitas sekaligus.

**`post_quarantine_purity`.** Metrik ini tidak dipancarkan oleh tooling hasil run (tidak ada
field `post_quarantine_purity` di `experiment_result.json` maupun CSV). Definisi yang bisa
dihitung: porsi record yang masuk pipeline tanpa ditolak = `valid / input` → E2 run_01
`425/485 = 0,876`, E4 `500/500 = 1,0`. E4 bernilai 1,0 bukan berarti datanya bersih; artinya
validasi tidak menolak apa pun, termasuk 75 record yang melanggar SLA.

**Kepatuhan batasan.** `max_error_rate_percent` tetap `10.0` (`experiments/run_fullstack.py:610`)
dan `uas_locked_matrix.json` tetap `264449bb0310f559be200697b089064177bdb7f5c36a0a91382a6635b345bd8b`
(sama dengan preflight). Tidak ada perubahan kode validator maupun threshold.

## 4. Referensi Bukti & Checksum (jika relevan)

- **Log / Artifact Path:**
  - `C03-DATA-QUALITY-TRADEOFF/work/GRP-03/SCN-E2-COMP/run_01..run_05/experiment_result.json`
  - `C03-DATA-QUALITY-TRADEOFF/work/GRP-03/SCN-E2-COMP/run_01/quarantine_output.json` (60 entri)
  - `C03-DATA-QUALITY-TRADEOFF/work/GRP-03/SCN-E2-COMP/run_05/valid_output.json` (425 entri, 40 di antaranya cacat)
  - `C03-DATA-QUALITY-TRADEOFF/work/GRP-03/SCN-E4-TIME/run_01/experiment_result.json`
  - `INDIVIDUAL-CHALLENGES/C03-DATA-QUALITY-TRADEOFF/evidence/1..4` (PNG + TXT)
- **Checksum / Hash:**
  - Dataset B `canonical_records_sha256`: `00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64`
  - `uas_locked_matrix.json` SHA-256: `264449bb0310f559be200697b089064177bdb7f5c36a0a91382a6635b345bd8b`
  - Threshold: `max_error_rate_percent = 10.0` (tidak diubah)

## 5. Jawaban Demonstration Questions (spec C03 butir 11)

**1. Mengapa run E2 dengan profil 15% bisa `< 10%` di satu run dan `> 10%` di run lain?**
Karena `quarantine_rate` = `invalid / input`, dan injeksi E2 memuat *record omission* yang
membuang baris beserta fault-nya. Jumlah omitted berubah tiap run (15–35 dari 500), sehingga
pembilang (`invalid = 75 − omitted`) dan penyebut (`input = 500 − omitted`) keduanya bergerak
dan rasionya jatuh di dua sisi ambang: 8,60%–12,37%.

**2. Konsekuensi threshold terlalu ketat (2%) vs terlalu longgar (25%)?**
2% → hampir semua batch E2 ditolak (5/5), termasuk yang `completeness 0,93–0,97`; data sah
hilang, butuh reproses, laporan harian kosong. 25% → semua batch E2 lolos (max 12,37%),
record cacat masuk Gold, KPI membengkak/bergeser, dan tidak ada sinyal bahwa kualitas turun.
Keduanya memindahkan biaya, bukan menghilangkannya: biaya operasional vs biaya keputusan salah.

**3. Mengapa `quarantine_rate = 0%` pada E4 bukan berarti data aman untuk SLA real-time?**
Karena nol itu berarti "tidak ada record yang ditolak validator", bukan "tidak ada masalah".
75 record melanggar SLA (26 timestamp masa depan, 49 delay > 24 jam hingga 4 hari).
Validator hanya memeriksa isi baris; keterlambatan tidak mengubah isi. Akibatnya pelaporan
real-time memakai data basi tanpa peringatan — `recall 0,0`, `accuracy 0,85`.

**4. Bagaimana membuktikan dari CSV/JSON bahwa batch lolos atau ditolak gerbang 10%?**
Baca `quarantine_rate_percent` per run lalu bandingkan dengan 10: E2 `run_01 = 12,3711` →
`INVALID_REJECT`, `run_05 = 8,6022` → `VALID_PASS`; E4 `0,0` → `VALID_PASS`. Angka ini
konsisten dengan `invalid_records/input_records` (60/485 dan 40/465) dan dengan isi
`quarantine_output.json` (60 dan 40 entri). Perintah pembacanya ada di bukti
`INDIVIDUAL-CHALLENGES/C03-DATA-QUALITY-TRADEOFF/evidence/1. Tabel gate 10 persen.png`.
