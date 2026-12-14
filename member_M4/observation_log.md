# Observation Log - GRP-03 - Member M4

## Identitas
- Group: GRP-03
- Member: M4
- Dataset: DS-GRP-03

## Validation-Boundary
- Status: COMPLETED
- Planned runs: 6
- Completed runs: 6
- Failed runs: 0
- SCN-E3-CONS: R05 (1 run, COMPLETED)
- SCN-E4-TIME: R01-R05 (5 runs, COMPLETED)
- Dataset immutability: VERIFIED
- Raw SHA-256 before/after: 1e06a8362a503ef96b6f66b9c6e86571bafc7a0e0b6a3b3ed54645fec7c0d889
- Canonical SHA-256: 00ef1799a3d77d336a8ec65eeabdc67d754b323c5eb14cb4f031b8d4d1f33e64

## Full-Stack
- Status: COMPLETED (successful retry)
- Scenario: SCN-E4-TIME
- Run: R01
- Initial attempt: FAILED (Airflow API timeout); retained in archive_fullstack_failed.
- Retry DAG run: fs_GRP-03_SCN-E4-TIME_r01_retry_20261214T2218
- Airflow state: success
- Airflow duration metadata: 48.510576 seconds. This is not asserted as total wall-clock pipeline duration.
- Pipeline status: SUCCESS
- Branch decision: VALID
- Input records: 500
- Valid records: 500
- Quarantine records: 0
- Ground Truth expected valid: 425
- Ground Truth expected invalid: 75
- TP: 0; FP: 0; TN: 425; FN: 75
- Recall: 0.0; precision and F1: N/A; accuracy: 0.85
- Evaluation valid: true
- Conservation valid: true
- dbt tests: 57 passed, 0 failed
- PostgreSQL staging batch rows: 462
- PostgreSQL gold fact rows: 462
- Production warehouse_db rows observed: 91. Before/after retry snapshot was not captured.
- Bronze and Silver Delta commit log evidence: available
- Webhook rejection alert: not delivered; VALID branch did not require rejection alert.
- Silver output: 462 rows; expected reference count 390. The Silver transformation does not apply the E4 timestamp validation rule, so this difference remains a documented limitation.
- Retry timestamps and machine ID: not captured.
- Evidence artifacts: reconstructed from successful Airflow run and source MinIO outputs.
- Dataset immutability and production database untouched status for the retry: not asserted because the required before/after snapshots were unavailable.

## Artefact Integrity
- Canonical Full-Stack result: member_M4/results_fullstack/GRP-03/SCN-E4-TIME/run_01
- Duplicate retry directory: removed after SHA-256 comparison confirmed all 19 files identical.
- Initial failed run: retained outside the active results directory.
- Full-Stack summary JSON/CSV: regenerated with the official export functions.
- Full-Stack execution manifest: COMPLETED, 1 completed run, 0 failed runs.
- SHA-256 manifest: regenerated after artifact reconstruction.

## Catatan
Full-Stack R01 berhasil pada retry, tetapi hasil klasifikasi E4 menunjukkan 75 false negatives karena seluruh 500 record masuk ke valid output. Keberhasilan orkestrasi pipeline tidak berarti seluruh aturan kualitas data E4 berhasil mendeteksi record bermasalah.
