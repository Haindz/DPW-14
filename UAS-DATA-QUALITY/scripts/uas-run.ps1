<#
.SYNOPSIS
    CampusFlow UAS Experiment Runner Wrapper (Task 8.4.2 & Task 8.4.4).
.DESCRIPTION
    Enforces preflight integrity, locates and verifies the group's Dataset B,
    and executes experiments/run_experiment.py sequentially across E0-E4 x 5
    repetitions (25 runs) in Validation-Boundary or Full-Stack Container mode.
#>
[CmdletBinding()]
param (
    [ValidatePattern("^GRP-0[1-7]$")]
    [string]$GroupId = "GRP-01",
    [ValidateSet("ALL", "E0", "E1", "E2", "E3", "E4")]
    [string]$Scenario = "ALL",
    [ValidateRange(1, 5)]
    [int]$Repetitions = 5,
    [ValidateSet("validation", "fullstack")]
    [string]$Mode = "validation",
    [string]$GroupConfigPath = "",
    [string]$DatasetPath = "",
    [string]$OutputRoot = "",
    [string]$StudentUasRoot = "",
    [string]$MemberId = "",
    [string]$MachineId = "",
    [string]$RunNumbers = "",
    [string]$AllocationFile = "",
    [switch]$UseAllocation,
    [switch]$Resume,
    [switch]$Force,
    [switch]$DryRun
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
if ([string]$groupCfg.group_id -ne $GroupId) {
    Write-Host "[FAIL] -GroupId ($GroupId) tidak cocok dengan group_id di config ($($groupCfg.group_id))." -ForegroundColor Red
    exit 1
}

# Run preflight integrity check first (enforce Docker/dbt check for fullstack execution)
$preflightScript = Join-Path $ScriptDir "uas-preflight.ps1"
$preflightArgs = @{
    GroupConfigPath = $GroupConfigPath
    StudentUasRoot = $EffUasRoot
}
if ($Mode -eq "fullstack" -and -not $DryRun) {
    Write-Host "[INFO] Full-Stack Mode aktif: memvalidasi Docker lokal, Airflow API, dbt runtime, dan warehouse_exp_db..." -ForegroundColor Cyan
    $preflightArgs["RequireFullStackReady"] = $true
}
& $preflightScript @preflightArgs
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ABORT] Preflight gagal. Eksekusi dibatalkan." -ForegroundColor Red
    exit 1
}

$datasetId = [string]$groupCfg.dataset_id
if ([string]::IsNullOrWhiteSpace($DatasetPath)) {
    $DatasetPath = Join-Path $EffUasRoot "01-ENVIRONMENT\generated\$GroupId\${GroupId}_${datasetId}.csv"
}
if (-not (Test-Path $DatasetPath)) {
    Write-Host "[FAIL] Dataset B kelompok belum ditemukan: $DatasetPath" -ForegroundColor Red
    Write-Host "       Jalankan uas-generate-data.ps1 terlebih dahulu." -ForegroundColor Yellow
    exit 1
}

if ([string]::IsNullOrWhiteSpace($OutputRoot)) {
    if ($Mode -eq "fullstack") {
        $OutputRoot = Join-Path $RepoRoot "experiments\results_fullstack"
    } else {
        $OutputRoot = Join-Path $RepoRoot "experiments\results"
    }
}

$runnerArgs = @(
    "-m", "experiments.run_experiment",
    "--group-id", $GroupId,
    "--dataset-path", $DatasetPath,
    "--scenario", $Scenario,
    "--repetitions", "$Repetitions",
    "--mode", $Mode,
    "--output-root", $OutputRoot,
    "--student-uas-root", $EffUasRoot
)

if (-not [string]::IsNullOrWhiteSpace($MemberId)) { $runnerArgs += @("--member-id", $MemberId) }
if (-not [string]::IsNullOrWhiteSpace($MachineId)) { $runnerArgs += @("--machine-id", $MachineId) }
if (-not [string]::IsNullOrWhiteSpace($RunNumbers)) { $runnerArgs += @("--run-numbers", $RunNumbers) }
if (-not [string]::IsNullOrWhiteSpace($AllocationFile)) { $runnerArgs += @("--allocation-file", $AllocationFile) }
if ($UseAllocation) { $runnerArgs += "--use-allocation" }
if ($Resume) { $runnerArgs += "--resume" }
if ($Force) { $runnerArgs += "--force" }
if ($DryRun) { $runnerArgs += "--dry-run" }

Push-Location $RepoRoot
try {
    & python @runnerArgs
    $exitCode = $LASTEXITCODE
} finally {
    Pop-Location
}

exit $exitCode
