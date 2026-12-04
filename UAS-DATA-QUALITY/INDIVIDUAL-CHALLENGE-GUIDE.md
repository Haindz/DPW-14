# INDIVIDUAL CHALLENGE GUIDE — Panduan Pengerjaan Mandiri (`C01–C04`)

> **Audiens:** Seluruh `28` Mahasiswa (wajib dikerjakan **secara individual** pada komputer masing-masing)  
> **Pemisahan Wajib:** Evidence individual **wajib terpisah** di folder `UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/` dan **tidak boleh** dicampur ke folder bukti eksperimen kelompok (`02-BASELINE/` .. `07-QUALITY-SCORE/`).

---

## 1. Tujuan & Aturan Dasar
Setiap mahasiswa wajib mengerjakan **keempat challenge** di infrastruktur CampusFlow miliknya sendiri sebagai bukti kompetensi operator & analis Data Quality Pipeline:
- **C01 — Fault Diagnosis:** [`challenges/C01-FAULT-DIAGNOSIS.md`](file:///D:/Development/DPW/Pertemuan%2014/UAS-DATA-QUALITY/challenges/C01-FAULT-DIAGNOSIS.md)
- **C02 — Pipeline Recovery:** [`challenges/C02-PIPELINE-RECOVERY.md`](file:///D:/Development/DPW/Pertemuan%2014/UAS-DATA-QUALITY/challenges/C02-PIPELINE-RECOVERY.md)
- **C03 — Data Quality Trade-off:** [`challenges/C03-DATA-QUALITY-TRADEOFF.md`](file:///D:/Development/DPW/Pertemuan%2014/UAS-DATA-QUALITY/challenges/C03-DATA-QUALITY-TRADEOFF.md)
- **C04 — Reproducibility:** [`challenges/C04-REPRODUCIBILITY.md`](file:///D:/Development/DPW/Pertemuan%2014/UAS-DATA-QUALITY/challenges/C04-REPRODUCIBILITY.md)

**Larangan Keras Mahasiswa:** Tidak memodifikasi `BatchValidator`, Dataset A, `uas_locked_matrix.json`, atau menghapus Docker volumes (`docker compose down -v`).

---

## 2. Struktur Folder Evidence Individu (`INDIVIDUAL-CHALLENGES/`)

```text
UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/
├── INDIVIDUAL-SUMMARY.md                 <-- disalin & diisi dari templates/individual_summary_template.md
├── C01-FAULT-DIAGNOSIS/
│   ├── work/                             <-- output terisolasi E1 & E3
│   └── diagnosis_report.md               <-- memakai templates/challenge_observation_template.md
├── C02-PIPELINE-RECOVERY/
│   ├── preflight_before/
│   ├── work/
│   └── recovery_log.md
├── C03-DATA-QUALITY-TRADEOFF/
│   ├── work/                             <-- output terisolasi E2 & E4
│   └── tradeoff_analysis.md
└── C04-REPRODUCIBILITY/
    ├── run_seedA_1/
    ├── run_seedA_2/
    ├── run_seedB/
    └── reproducibility_report.md
```

---

## 3. Verifikasi & Pengemasan Bundle Individual
Setelah seluruh `C01–C04` dan `INDIVIDUAL-SUMMARY.md` lengkap:
```powershell
powershell -ExecutionPolicy Bypass -File "UAS-DATA-QUALITY\scripts\uas-collect-individual.ps1" -GroupId <GRP-0X> -StudentId <NIM_ANDA>
```
Menghasilkan arsip terpisah:
- `UAS-DATA-QUALITY/submissions/<GRP-0X>_<NIM>_INDIVIDUAL_CHALLENGE.zip`
- `UAS-DATA-QUALITY/submissions/<GRP-0X>_<NIM>_INDIVIDUAL_CHALLENGE.sha256`
