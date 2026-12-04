<#
.SYNOPSIS
    CampusFlow UAS Deterministic Group Dataset B Generator & Verifier (Task 8.4.2).
.DESCRIPTION
    Reads group_config.json, enforces valid group_id and generation_seed, generates
    an isolated deterministic 500-record Dataset B CSV via generate_csv.py --seed,
    verifies canonical 15-field schema, unique IDs, date alignment, and writes
    the immutable SHA-256 dataset manifest.
#>
[CmdletBinding()]
param (
    [string]$GroupConfigPath = "",
    [string]$OutputDir = "",
    [string]$StudentUasRoot = "",
    [switch]$AllowUnseeded,
    [switch]$Overwrite
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$UasRoot = Split-Path -Parent $ScriptDir
$RepoRoot = Split-Path -Parent $UasRoot
$EffUasRoot = if ([string]::IsNullOrWhiteSpace($StudentUasRoot)) { $UasRoot } else { $StudentUasRoot }

if ([string]::IsNullOrWhiteSpace($GroupConfigPath)) {
    $GroupConfigPath = Join-Path $UasRoot "config\group_config.json"
}

if (-not (Test-Path $GroupConfigPath)) {
    Write-Host "[FAIL] Konfigurasi kelompok tidak ditemukan: $GroupConfigPath" -ForegroundColor Red
    exit 1
}

$groupCfg = Get-Content -Path $GroupConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
$groupId = [string]$groupCfg.group_id
$datasetId = [string]$groupCfg.dataset_id
$groupDate = [string]$groupCfg.group_date
$targetRecords = [int]$groupCfg.target_records
$rawSeed = $groupCfg.generation_seed

if ($groupId -notmatch "^GRP-0[1-7]$") {
    Write-Host "[FAIL] group_id '$groupId' tidak valid. Wajib GRP-01 s.d. GRP-07." -ForegroundColor Red
    exit 1
}
if ($groupDate -notmatch "^\d{4}-\d{2}-\d{2}$") {
    Write-Host "[FAIL] Format group_date '$groupDate' tidak valid (wajib YYYY-MM-DD)." -ForegroundColor Red
    exit 1
}
if ($targetRecords -ne 500) {
    Write-Host "[FAIL] target_records terkunci pada 500, ditemukan: $targetRecords" -ForegroundColor Red
    exit 1
}

$useSeed = $false
$seedInt = 0
if ($null -ne $rawSeed -and [string]$rawSeed -ne "") {
    if (-not [int]::TryParse([string]$rawSeed, [ref]$seedInt)) {
        Write-Host "[FAIL] generation_seed '$rawSeed' bukan integer valid." -ForegroundColor Red
        exit 1
    }
    $useSeed = $true
} elseif (-not $AllowUnseeded) {
    Write-Host "[FAIL] generation_seed wajib diisi integer valid pada group_config.json (deterministic mode)." -ForegroundColor Red
    Write-Host "       Gunakan -AllowUnseeded hanya jika mode non-seed diizinkan." -ForegroundColor Yellow
    exit 1
}

if ([string]::IsNullOrWhiteSpace($OutputDir)) {
    $OutputDir = Join-Path $EffUasRoot "01-ENVIRONMENT\generated\$groupId"
}
if (-not (Test-Path $OutputDir)) {
    New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
}

$csvOutPath = Join-Path $OutputDir "${groupId}_${datasetId}.csv"
$manifestOutPath = Join-Path $OutputDir "${groupId}_dataset_manifest.json"
$generatorScript = Join-Path $RepoRoot "1. Data Source & Ingestion\scripts\generate_csv.py"

if (((Test-Path $csvOutPath) -or (Test-Path $manifestOutPath)) -and (-not $Overwrite)) {
    Write-Host "[BLOCKED] Dataset B untuk $groupId sudah dikunci di: $csvOutPath" -ForegroundColor Yellow
    Write-Host "          Jangan menimpa Dataset B di tengah eksperimen. Gunakan -Overwrite hanya jika diizinkan." -ForegroundColor DarkGray
    exit 2
}

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  CAMPUSFLOW UAS — GROUP DATASET B GENERATION" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "Group ID   : $groupId"
Write-Host "Dataset ID : $datasetId"
Write-Host "Group Date : $groupDate"
Write-Host "Records    : $targetRecords"
Write-Host "Seed       : $(if ($useSeed) { $seedInt } else { 'UNSEEDED' })"

if ($useSeed) {
    & python $generatorScript --records $targetRecords --date $groupDate --output $csvOutPath --seed $seedInt
} else {
    & python $generatorScript --records $targetRecords --date $groupDate --output $csvOutPath
}
if ($LASTEXITCODE -ne 0) {
    Write-Host "[FAIL] Eksekusi generate_csv.py gagal." -ForegroundColor Red
    exit 1
}

$verifyScript = @'
import hashlib, json, sys
from datetime import datetime, timezone
from pathlib import Path

repo_root = Path(sys.argv[1])
csv_path = Path(sys.argv[2])
manifest_path = Path(sys.argv[3])
group_id = sys.argv[4]
dataset_id = sys.argv[5]
group_date = sys.argv[6]
expected_records = int(sys.argv[7])
seed_val = None if sys.argv[8] == "NONE" else int(sys.argv[8])

sys.path.insert(0, str(repo_root))
sys.path.insert(0, str(repo_root / "3. Orchestration & Monitoring"))
from experiments import compute_canonical_sha256
from experiments.ground_truth import CANONICAL_FIELDS, generate_baseline_ground_truth
from plugins.validation.validator import BatchValidator

validator = BatchValidator(batch_id=f"VERIFY-{group_id}-{dataset_id}")
records = validator.load_records(csv_path)
valid, quar, audit = validator.validate_records(records)

ref_time = datetime.fromisoformat(f"{group_date}T20:00:00+00:00")
gt = generate_baseline_ground_truth(records, dataset_id=dataset_id, reference_time=ref_time)

assert len(records) == expected_records, f"Record count mismatch: {len(records)} != {expected_records}"
assert list(records[0].keys()) == CANONICAL_FIELDS, "Canonical 15-field schema violated"
assert len(quar) == 0, f"Quarantined records found in clean generation: {len(quar)}"
assert gt["expected_valid_count"] == expected_records, "Independent ground truth validation failed"
assert len({r["transaction_id"] for r in records}) == expected_records, "Duplicate transaction_id generated"
assert all(str(r["timestamp"]).startswith(group_date) for r in records), "Timestamp date mismatch with group_date"

raw_sha256 = hashlib.sha256(csv_path.read_bytes()).hexdigest()
canon_sha256 = compute_canonical_sha256(records)

manifest = {
    "group_id": group_id,
    "dataset_id": dataset_id,
    "generation_timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "generator_name": "1. Data Source & Ingestion/scripts/generate_csv.py",
    "generator_version": "canonical-v2-seeded",
    "generation_seed": seed_val,
    "record_count": len(records),
    "unique_transaction_ids": len({r["transaction_id"] for r in records}),
    "source_channels": sorted({r["source_channel"] for r in records}),
    "generation_parameters": {
        "date": group_date,
        "records": expected_records,
        "seed": seed_val,
    },
    "raw_file_sha256": raw_sha256,
    "canonical_records_sha256": canon_sha256,
    "reproducibility_status": "DETERMINISTIC_SEEDED" if seed_val is not None else "UNSEEDED_FILE_HASH_LOCKED",
    "file_path": str(csv_path),
}

with open(manifest_path, "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2, ensure_ascii=False)

print(f"[PASS] Verified {len(records)} records (0 errors). Canonical SHA-256: {canon_sha256}")
'@

$tmpPy = Join-Path ([System.IO.Path]::GetTempPath()) "uas_verify_gen.py"
Set-Content -Path $tmpPy -Value $verifyScript -Encoding UTF8
$seedArg = if ($useSeed) { [string]$seedInt } else { "NONE" }
try {
    & python $tmpPy $RepoRoot $csvOutPath $manifestOutPath $groupId $datasetId $groupDate $targetRecords $seedArg
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[FAIL] Verifikasi Dataset B gagal." -ForegroundColor Red
        exit 1
    }
} finally {
    Remove-Item -Path $tmpPy -ErrorAction SilentlyContinue
}

Write-Host "[OK] Dataset B : $csvOutPath" -ForegroundColor Green
Write-Host "[OK] Manifest  : $manifestOutPath" -ForegroundColor Green
exit 0
