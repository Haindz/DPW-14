# C03 — DATA QUALITY TRADE-OFF (Individual Challenge Specification)

1. **Challenge ID:** `C03`
2. **Title:** Threshold Gate & Detection Trade-Off Analysis (`10%` Quarantine Gate vs Pipeline Pass-Through)
3. **Learning Objective:** Mahasiswa mampu mengamati keputusan cabang `VALID`/`INVALID` berdasarkan ambang `max_error_rate_percent = 10%`, mengevaluasi metrik `quarantine_rate`, `completeness`, `post_quarantine_purity`, serta menalar risiko data quality yang lolos.
4. **Initial Condition:** Dataset B kelompok tersedia (`500` record); kode `BatchValidator` dan threshold produksi **tidak boleh diubah**.
5. **Tools and Prerequisites:**
   - PowerShell, Python 3.12 (`experiments.run_experiment`), folder terisolasi `INDIVIDUAL-CHALLENGES/C03-DATA-QUALITY-TRADEOFF/`.
6. **Step-by-Step Instructions:**
   ```powershell
   # 1. Jalankan seluruh 5 repetisi skenario E2 (Completeness) & E4 (Timeliness) di folder terisolasi C03
   python -m experiments.run_experiment --group-id <GRP-0X> --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\<GRP-0X>\<GRP-0X>_<DS-GRP-0X>.csv" --scenario E2 --repetitions 5 --mode validation --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C03-DATA-QUALITY-TRADEOFF\work" --member-id <M1..M4>
   python -m experiments.run_experiment --group-id <GRP-0X> --dataset-path "UAS-DATA-QUALITY\01-ENVIRONMENT\generated\<GRP-0X>\<GRP-0X>_<DS-GRP-0X>.csv" --scenario E4 --repetitions 5 --mode validation --output-root "UAS-DATA-QUALITY\INDIVIDUAL-CHALLENGES\C03-DATA-QUALITY-TRADEOFF\work" --member-id <M1..M4> --resume

   # 2. Tampilkan quarantine_rate_percent, completeness_rate, branch (simulasi gate 10%), & post_quarantine_purity
   python -c "import csv; [print(r['scenario_id'], 'r'+r['run_number'], 'valid='+r['valid_records'], 'quar='+r['invalid_records'], 'qrate='+r['quarantine_rate_percent']+'%', 'gate10=' + ('INVALID_REJECT' if float(r['quarantine_rate_percent'])>10.0 else 'VALID_PASS'), 'comp='+r['completeness_rate']) for r in csv.DictReader(open('UAS-DATA-QUALITY/INDIVIDUAL-CHALLENGES/C03-DATA-QUALITY-TRADEOFF/work/<GRP-0X>/experiment_summary.csv'))]"
   ```
   3. Analisis mengapa sebagian repetisi `E2` ditolak (`> 10%`) dan sebagian lain (misalnya saat proporsi *omission* besar sehingga jumlah fault yang masuk ke input < `10%` dari total received) justru masuk `VALID`, serta bandingkan dengan `E4` (`0%` karantina tetapi membawa SLA breach hingga akhir).
7. **Expected Result:** Mahasiswa memperoleh tabel perbandingan `5` run `E2` dan `5` run `E4` yang memperlihatkan efek langsung variasi komposisi fault (*omission* vs *missing value*) terhadap gerbang threshold `10%`.
8. **Evidence Checklist:**
   - `INDIVIDUAL-CHALLENGES/C03-DATA-QUALITY-TRADEOFF/work/<GRP-0X>/experiment_summary.csv`
   - Potongan `valid_output.json` & `quarantine_output.json` untuk satu run `E2`
   - `tradeoff_analysis.md` (menjawab konsekuensi false pass vs false rejection).
9. **Common Failure Conditions:** Mengubah `max_error_rate_percent` di kode DAG atau memodifikasi aturan `BatchValidator`, mencampur hasil `C03` ke folder kelompok `04-COMPLETENESS/`, atau menyamakan `classifier_accuracy` dengan *Data Accuracy*.
10. **Recovery Instruction:** Jika folder `work/` bermasalah, hapus hanya sub-folder `C03-DATA-QUALITY-TRADEOFF/work/` dan ulangi langkah 6.
11. **Demonstration Questions:**
    - Mengapa dengan profil target fault `15%` yang sama pada `E2`, suatu run bisa memiliki `quarantine_rate < 10%` sementara run lain `> 10%`?
    - Apa konsekuensi bisnis & analitik jika threshold dibuat terlalu ketat (misalnya `2%`) vs terlalu longgar (`25%`)?
    - Pada `E4`, mengapa `post_quarantine_purity` atau `quarantine_rate = 0%` bukan berarti data aman dipakai untuk pelaporan SLA real-time?
    - Bagaimana Anda membuktikan dari CSV/JSON bahwa suatu batch lolos atau ditolak gerbang `10%`?
12. **Assessment Criteria:** Ketepatan perhitungan dan pembacaan `quarantine_rate` + `completeness_rate`, kualitas argumentasi trade-off ketat vs longgar, dan kepatuhan tidak memodifikasi threshold produksi.
