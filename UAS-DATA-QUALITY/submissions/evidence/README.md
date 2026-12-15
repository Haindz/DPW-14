# Bukti Kelompok — struktur folder

```
submissions/evidence/
  group/                        <- bukti kelompok (kosong sampai merge GRP-03)
```

Bukti individu C01–C04 **tidak** di sini. Letaknya di folder challenge masing-masing
(ikut ter-zip `uas-collect-individual.ps1`):

```
INDIVIDUAL-CHALLENGES/
  C01-FAULT-DIAGNOSIS/evidence/
  C02-PIPELINE-RECOVERY/evidence/
  C03-DATA-QUALITY-TRADEOFF/evidence/
  C04-REPRODUCIBILITY/evidence/
```

Isi dan cara regenerate PNG per challenge ada di `INDIVIDUAL-CHALLENGES/INDIVIDUAL-SUMMARY.md`.

## Aturan nama file

`<nomor urut>. <deskripsi singkat>.png` — nomor menentukan urutan baca.
Setiap `.png` punya pasangan `.txt` dengan nama sama, isinya teks mentah yang dirender,
supaya angkanya bisa diverifikasi tanpa membaca gambar.

## Cara file PNG dibuat

PNG = render dari sesi nyata: tab bar Windows Terminal (judul tab `DPW_CAP_M332460013`,
tombol `+`/`v`, kontrol `− □ ✕`), lalu baris prompt + perintah yang diketik + output aslinya.
Teks hard-wrap per kolom seperti terminal asli; tidak ada footer tambahan — teks mentahnya
ada di file `.txt` pasangannya.

Perintah yang tampil di gambar adalah perintah yang benar-benar dijalankan; kalau dosen
mengetik ulang perintah itu, output-nya identik dengan isi gambar.

Regenerate satu file:

```powershell
cd "...\DPW-14"
$dir = "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C01-FAULT-DIAGNOSIS\evidence"
$cmd = 'python -c "import json; q=json.load(open(''UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C01-FAULT-DIAGNOSIS/work/GRP-03/SCN-E1-ACC/run_01/quarantine_output.json'')); print(''ditolak:'', len(q), ''dari 500 record dikirim''); print(json.dumps(q[0], indent=1))"'
Set-Content "C:\Users\Lenovo\AppData\Local\Temp\cmd.txt" $cmd -Encoding utf8
Invoke-Expression $cmd | Out-File "$dir\2. Quarantine E1 record ditolak.txt" -Encoding utf8
python "UAS-DATA-QUALITY\scripts\evidence_snapshot.py" `
  --tab "DPW_CAP_M332460013" `
  --prompt 'PS C:\Users\Lenovo\OneDrive - Politeknik Elektronika Negeri Surabaya\PENS ANJAY\SEMESTER 5\DATA PROCESSING WORKFLOW\DPW-14>' `
  --command-file "C:\Users\Lenovo\AppData\Local\Temp\cmd.txt" `
  --body-file "$dir\2. Quarantine E1 record ditolak.txt" `
  --out "$dir\2. Quarantine E1 record ditolak.png"
```

## Isi C01

| File | Bukti |
|---|---|
| `1. Metrik E1 vs E3` | tabel metrik `experiment_result.json` dua skenario + kesimpulan |
| `2. Quarantine E1 record ditolak` | 47 record ditolak, sebaran field, contoh record + `error_reasons` |
| `3. False negative E1` | 28 record lolos padahal harus ditolak + 2 contoh record |

## Isi C02

| File | Bukti |
|---|---|
| `1. Docker 13 container healthy` | `docker ps` stack `dpw-p14-campusflow`, 13 container `Up`/`healthy` |
| `2. Preflight READY` | ringkasan `preflight_GRP-03.json`: `PASS`/`READY`, Airflow `HEALTHY`, dbt `READY`, `warehouse_exp_db` siap |
| `3. Resume summary` | `overall COMPLETED`, `5/5`, `failed 0`, 4 `SKIPPED_ALREADY_COMPLETED` + `run_04 COMPLETED` |
| `4. Warehouse 238 baris` | `SELECT COUNT(*) FROM gold.fct_canteen_transactions` → `238` |

## Isi C03

| File | Bukti |
|---|---|
| `1. Tabel gate 10 persen` | 10 run E2/E4: `qrate`, keputusan gate, `completeness`, `sla_breach` |
| `2. E2 ditolak vs lolos` | `run_01` 12,37% → `INVALID_REJECT` vs `run_05` 8,60% → `VALID_PASS` + sebaran tipe error |
| `3. E4 SLA breach tanpa karantina` | 500 valid, 0 karantina, 75 SLA breach (26 future + 49 delayed), `recall 0,0` |
| `4. Threshold 10 persen tidak diubah` | `max_error_rate_percent: 10.0` + hash `uas_locked_matrix.json` |

## Isi C04

| File | Bukti |
|---|---|
| `1. Seed A dua kali identik` | generate 2× seed `202601` → keduanya `00ef1799…` |
| `2. Seed B beda hash` | config seed `202701` → `3759af04…`, 500 record, 0 error |
| `3. Bandingkan hash dengan Dataset B` | 4 manifest: 3× `00ef1799…` + seed B `3759af04…` + `raw_file_sha256` |
| `4. Config utama tidak berubah` | `group_config.json` seed `202601` vs `seedB_config.json` seed `202701` |
