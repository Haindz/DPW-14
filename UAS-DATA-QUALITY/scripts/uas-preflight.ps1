<#
.SYNOPSIS
    CampusFlow UAS Pre-Flight & Integrity Verification Script (Task 8.4.1).
.DESCRIPTION
    Validates group configuration, verifies locked matrix & Dataset A checksums,
    checks Python/experiments dependencies, and optionally checks Docker services.
    Never modifies Dataset A or pilot results.
#>
[CmdletBinding()]
param (
    [string]$GroupConfigPath = "",
    [string]$StudentUasRoot = "",
    [switch]$CheckDocker,
    [switch]$RequireFullStackReady
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$UasRoot = Split-Path -Parent $ScriptDir
$RepoRoot = Split-Path -Parent $UasRoot
$EffUasRoot = if ([string]::IsNullOrWhiteSpace($StudentUasRoot)) { $UasRoot } else { $StudentUasRoot }

if ([string]::IsNullOrWhiteSpace($GroupConfigPath)) {
    $GroupConfigPath = Join-Path $UasRoot "config\group_config.json"
}

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  CAMPUSFLOW UAS — PREFLIGHT & INTEGRITY CHECK" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# 1. Check Group Config
if (-not (Test-Path $GroupConfigPath)) {
    Write-Host "[FAIL] Konfigurasi kelompok tidak ditemukan: $GroupConfigPath" -ForegroundColor Red
    Write-Host "       Salin config\group_template.json ke config\group_config.json terlebih dahulu." -ForegroundColor Yellow
    exit 1
}

$groupCfg = Get-Content -Path $GroupConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
$groupId = [string]$groupCfg.group_id
if ($groupId -notmatch "^GRP-0[1-7]$") {
    Write-Host "[FAIL] group_id '$groupId' tidak valid. Wajib GRP-01 s.d. GRP-07." -ForegroundColor Red
    exit 1
}
if ($groupCfg.target_records -ne 500) {
    Write-Host "[FAIL] target_records terkunci pada 500, ditemukan: $($groupCfg.target_records)" -ForegroundColor Red
    exit 1
}
if ($groupCfg.group_date -notmatch "^\d{4}-\d{2}-\d{2}$") {
    Write-Host "[FAIL] Format group_date '$($groupCfg.group_date)' tidak valid (YYYY-MM-DD)." -ForegroundColor Red
    exit 1
}
Write-Host "[PASS] Konfigurasi kelompok valid: $groupId ($($groupCfg.dataset_id), date=$($groupCfg.group_date))" -ForegroundColor Green

# 2. Verify Locked Configuration & Dataset A Checksums
$checksumFile = Join-Path $UasRoot "config\uas_locked_checksums.sha256"
if (-not (Test-Path $checksumFile)) {
    Write-Host "[FAIL] File checksum terkunci tidak ditemukan: $checksumFile" -ForegroundColor Red
    exit 1
}

$checksumFailures = @()
$verifiedChecksums = @{}
foreach ($line in (Get-Content -Path $checksumFile -Encoding UTF8)) {
    $trimmed = $line.Trim()
    if ([string]::IsNullOrWhiteSpace($trimmed)) { continue }
    $parts = $trimmed -split "\s+", 2
    if ($parts.Count -ne 2) { continue }
    $expectedHash = $parts[0].ToLower()
    $relPath = $parts[1].Trim()
    $fullPath = Join-Path $RepoRoot ($relPath -replace "/", "\")
    if (-not (Test-Path $fullPath)) {
        $checksumFailures += "Missing locked file: $relPath"
        continue
    }
    $actualHash = (Get-FileHash -Path $fullPath -Algorithm SHA256).Hash.ToLower()
    $verifiedChecksums[$relPath] = $actualHash
    if ($actualHash -ne $expectedHash) {
        $checksumFailures += "Hash mismatch for $relPath (expected=$expectedHash, actual=$actualHash)"
    }
}

if ($checksumFailures.Count -gt 0) {
    Write-Host "[FAIL] Deteksi perubahan tidak sah pada file terkunci / Dataset A:" -ForegroundColor Red
    foreach ($err in $checksumFailures) {
        Write-Host "       - $err" -ForegroundColor Red
    }
    exit 1
}
Write-Host "[PASS] Integritas konfigurasi terkunci & Dataset A terverifikasi (SHA-256 cocok)." -ForegroundColor Green

# 3. Verify Python, packages, Dataset A canonical records, & experiments package
$pyScript = @'
import json, sys
from pathlib import Path
repo_root = Path(sys.argv[1])
sys.path.insert(0, str(repo_root))
import pydantic, pytest
from experiments import EXISTING_DATASETS, compute_canonical_sha256, load_dataset_records
from experiments.config import build_run_configs_for_group

ds_a = load_dataset_records("seed_csv_l1")
canon_hash = compute_canonical_sha256(ds_a)
expected_canon = "43b9293f72c668c5e6b51eccd3e35520ab3b06c961517be7e4acaa650ecc3d54"
assert len(ds_a) == 500, f"Expected 500 records, got {len(ds_a)}"
assert len({r["transaction_id"] for r in ds_a}) == 500, "Duplicate transaction IDs in Dataset A"
assert canon_hash == expected_canon, f"Canonical hash mismatch: {canon_hash}"

core_runs = build_run_configs_for_group(sys.argv[2])
assert len(core_runs) == 25, f"Expected 25 core runs, got {len(core_runs)}"

print(json.dumps({
    "python_version": sys.version.split()[0],
    "pydantic_version": pydantic.__version__,
    "pytest_version": pytest.__version__,
    "dataset_a_records": len(ds_a),
    "dataset_a_canonical_sha256": canon_hash,
    "core_runs_configured": len(core_runs)
}))
'@

$tmpPy = Join-Path ([System.IO.Path]::GetTempPath()) "uas_preflight_probe.py"
Set-Content -Path $tmpPy -Value $pyScript -Encoding UTF8
try {
    $pyOut = & python $tmpPy $RepoRoot $groupId
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[FAIL] Verifikasi Python / experiments module gagal!" -ForegroundColor Red
        exit 1
    }
    $pyInfo = $pyOut | ConvertFrom-Json
    Write-Host "[PASS] Python $($pyInfo.python_version) | pydantic $($pyInfo.pydantic_version) | Dataset A: $($pyInfo.dataset_a_records) records | Core matrix: $($pyInfo.core_runs_configured) runs." -ForegroundColor Green
} finally {
    Remove-Item -Path $tmpPy -ErrorAction SilentlyContinue
}

# 4. Optional Docker & Full-Stack Runtime Check (do NOT assume containers are active)
$dockerStatus = "NOT_CHECKED (gunakan flag -CheckDocker bila memeriksa layanan Docker/Full-Stack)"
$dbtStatus = "NOT_CHECKED"
$airflowApiStatus = "NOT_CHECKED"
$expDbStatus = "NOT_CHECKED"

if ($CheckDocker -or $RequireFullStackReady) {
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $running = & docker ps --filter "label=com.docker.compose.project=dpw-p14-campusflow" --format "{{.Names}}" 2>$null
        $dockerExit = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $prevEap
    }
    if ($dockerExit -ne 0) {
        $dockerStatus = "DOCKER_UNREACHABLE"
        Write-Host "[WARN] Docker Engine tidak terjangkau saat ini." -ForegroundColor Yellow
        if ($RequireFullStackReady) { exit 1 }
    } else {
        $count = ($running | Where-Object { $_ -ne "" }).Count
        $dockerStatus = "ACTIVE_CONTAINERS=$count"
        Write-Host "[INFO] Docker CampusFlow containers aktif: $count" -ForegroundColor Cyan

        # Check Airflow API v2 health
        try {
            $healthResp = Invoke-RestMethod -Uri "http://localhost:8080/api/v2/monitor/health" -TimeoutSec 5 -ErrorAction Stop
            $airflowApiStatus = "HEALTHY"
            Write-Host "[PASS] Airflow API healthcheck OK." -ForegroundColor Green
        } catch {
            $airflowApiStatus = "UNREACHABLE"
            Write-Host "[WARN] Airflow API http://localhost:8080/api/v2/monitor/health tidak merespons." -ForegroundColor Yellow
            if ($RequireFullStackReady) { exit 1 }
        }

        # Check dbt runtime inside airflow-scheduler (Task 8.4.4/8.4.5 runtime readiness)
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try {
            $dbtOut = & docker compose -f (Join-Path $RepoRoot "docker-compose.yml") exec -T airflow-scheduler bash -c "if [ -x /home/airflow/.local/bin/dbt ]; then /home/airflow/.local/bin/dbt --version 2>/dev/null | head -n 3; elif command -v dbt >/dev/null 2>&1; then dbt --version 2>/dev/null | head -n 3; else exit 127; fi" 2>$null
            $dbtExit = $LASTEXITCODE
        } finally {
            $ErrorActionPreference = $prevEap
        }
        if ($dbtExit -eq 0) {
            $dbtStatus = "READY"
            Write-Host "[PASS] Toolchain dbt tersedia di airflow-scheduler." -ForegroundColor Green
        } else {
            $dbtStatus = "MISSING_DBT_RUNTIME"
            Write-Host "[WARN] Toolchain dbt TIDAK ditemukan di container airflow-scheduler!" -ForegroundColor Yellow
            Write-Host "       Recovery aman (tanpa rebuild image): docker compose exec -T airflow-scheduler uv tool install --with dbt-postgres dbt-core --python 3.12" -ForegroundColor DarkYellow
            if ($RequireFullStackReady) {
                Write-Host "[FAIL] Full-Stack Mode membutuhkan dbt di airflow-scheduler." -ForegroundColor Red
                exit 1
            }
        }

        # Check isolated experiment database warehouse_exp_db
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try {
            $dbCheck = & docker compose -f (Join-Path $RepoRoot "docker-compose.yml") exec -T postgres psql -U warehouse_user -d warehouse_exp_db -t -A -c "SELECT 1;" 2>$null
            $dbExit = $LASTEXITCODE
        } finally {
            $ErrorActionPreference = $prevEap
        }
        if ($dbExit -eq 0 -and ($dbCheck -match "1")) {
            $expDbStatus = "READY (warehouse_exp_db)"
            Write-Host "[PASS] Isolated Postgres DB 'warehouse_exp_db' siap." -ForegroundColor Green
        } else {
            $expDbStatus = "MISSING_WAREHOUSE_EXP_DB"
            Write-Host "[WARN] Database terisolasi 'warehouse_exp_db' belum siap di campusflow-postgres." -ForegroundColor Yellow
            if ($RequireFullStackReady) { exit 1 }
        }
    }
} else {
    Write-Host "[INFO] Pemeriksaan Docker dilewati (mode Validation-Boundary; tambahkan -CheckDocker untuk cek Full-Stack)." -ForegroundColor DarkGray
}

# 4.5 Disk Space & Onboarding Classification (Work Package C)
$driveRoot = ([System.IO.Path]::GetPathRoot($RepoRoot)).TrimEnd("\").TrimEnd(":")
$diskFreeGb = $null
try {
    $psDrive = Get-PSDrive -Name $driveRoot -ErrorAction SilentlyContinue
    if ($null -ne $psDrive -and $null -ne $psDrive.Free) {
        $diskFreeGb = [math]::Round($psDrive.Free / 1GB, 2)
        if ($diskFreeGb -lt 10) {
            Write-Host "[WARN] Ruang disk tersisa pada drive ${driveRoot}: hanya $diskFreeGb GB (< 10 GB rekomendasi Docker/MinIO)." -ForegroundColor Yellow
        } else {
            Write-Host "[PASS] Ruang disk drive ${driveRoot}: tersisa $diskFreeGb GB." -ForegroundColor Green
        }
    }
} catch { }

$fsCap = if ($dbtStatus -eq "READY" -and $airflowApiStatus -eq "HEALTHY" -and $expDbStatus -like "READY*") { "READY" } elseif ($CheckDocker -or $RequireFullStackReady) { "NOT_READY" } else { "NOT_CHECKED" }
$onboardingClass = if ($fsCap -eq "READY" -and ($null -eq $diskFreeGb -or $diskFreeGb -ge 10)) { "READY" } else { "READY_WITH_LIMITATION" }

# 5. Write preflight evidence into 01-ENVIRONMENT
$envOutDir = Join-Path $EffUasRoot "01-ENVIRONMENT"
if (-not (Test-Path $envOutDir)) { New-Item -ItemType Directory -Path $envOutDir -Force | Out-Null }
$preflightReportPath = Join-Path $envOutDir "preflight_$groupId.json"

$reportObj = [ordered]@{
    status = "PASS"
    onboarding_classification = $onboardingClass
    timestamp_utc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    group_id = $groupId
    dataset_id = $groupCfg.dataset_id
    group_date = $groupCfg.group_date
    disk_free_gb = $diskFreeGb
    locked_checksums = $verifiedChecksums
    python_environment = $pyInfo
    docker_status = $dockerStatus
    airflow_api_status = $airflowApiStatus
    dbt_runtime_status = $dbtStatus
    experiment_db_status = $expDbStatus
    pipeline_capabilities = [ordered]@{
        validation_mode = "READY"
        quality_analysis = "READY"
        fullstack_mode = $fsCap
    }
}
$reportObj | ConvertTo-Json -Depth 5 | Set-Content -Path $preflightReportPath -Encoding UTF8

Write-Host "[OK] Klasifikasi mesin: $onboardingClass | Bukti preflight: $preflightReportPath" -ForegroundColor Green
exit 0
