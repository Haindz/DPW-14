<#
.SYNOPSIS
    CampusFlow UAS Statistical Analysis, Quality Score & Visualization Wrapper (Task 8.4.3).
.DESCRIPTION
    Validates group config and experiment outputs, runs statistical aggregation
    (experiments/aggregate_results.py), evaluates quality score governance gates
    (experiments/quality_score.py), generates validated figures (experiments/quality_visualization.py),
    and exports artifacts + provenance manifest into 07-QUALITY-SCORE/<GroupId>/.
    Never invents missing lecturer weights or fabricates longitudinal LWQS/QSD scores.
#>
[CmdletBinding()]
param (
    [ValidatePattern("^GRP-0[1-7]$")]
    [string]$GroupId = "GRP-01",
    [string]$GroupConfigPath = "",
    [string]$ResultsDir = "",
    [string]$OutputDir = "",
    [string]$StudentUasRoot = "",
    [string]$ConfigPath = "",
    [switch]$RequireApprovedScores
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

if ([string]::IsNullOrWhiteSpace($ResultsDir)) {
    $ResultsDir = Join-Path $RepoRoot "experiments\results\$GroupId"
}
$resultsJson = Join-Path $ResultsDir "experiment_results.json"
if (-not (Test-Path $resultsJson)) {
    Write-Host "[FAIL] Hasil eksperimen kelompok belum ditemukan: $resultsJson" -ForegroundColor Red
    Write-Host "       Jalankan uas-run.ps1 terlebih dahulu." -ForegroundColor Yellow
    exit 1
}

if ([string]::IsNullOrWhiteSpace($OutputDir)) {
    $OutputDir = Join-Path $EffUasRoot "07-QUALITY-SCORE\$GroupId"
}

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  CAMPUSFLOW UAS — ANALYSIS & QUALITY SCORE (TASK 8.4.3)" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "Group ID   : $GroupId"
Write-Host "ResultsDir : $ResultsDir"
Write-Host "OutputDir  : $OutputDir"

$collectorArgs = @(
    "-m", "experiments.collector",
    "analyze",
    "--group-id", $GroupId,
    "--results-dir", $ResultsDir,
    "--output-dir", $OutputDir
)
if (-not [string]::IsNullOrWhiteSpace($ConfigPath)) {
    $collectorArgs += @("--config-path", $ConfigPath)
}

Push-Location $RepoRoot
try {
    & python @collectorArgs
    $pyExit = $LASTEXITCODE
} finally {
    Pop-Location
}

if ($pyExit -ne 0) {
    Write-Host "[FAIL] Analisis statistik/kualitas gagal (exit code $pyExit)." -ForegroundColor Red
    exit 1
}

$manifestPath = Join-Path $OutputDir "score_manifest.json"
$manifest = Get-Content -Path $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json

Write-Host "[OK] Agregasi statistik & grafik valid disimpan di: $OutputDir" -ForegroundColor Green
Write-Host "     Included runs : $($manifest.included_runs_count) | Excluded: $($manifest.excluded_runs_count) | Missing: $($manifest.missing_runs_count)"
Write-Host "     WQS status    : $($manifest.wqs_status)"
Write-Host "     LWQS status   : $($manifest.lwqs_status)"
Write-Host "     QSD status    : $($manifest.qsd_status)"

if ($manifest.wqs_status -ne "COMPUTED" -or $manifest.lwqs_status -ne "COMPUTED") {
    Write-Host "[NOTICE] Sebagian/seluruh Quality Score belum dihitung secara sah (pending approval / no longitudinal time blocks); tidak ada skor dummy dibuat." -ForegroundColor Yellow
    if ($RequireApprovedScores) {
        Write-Host "[BLOCKED] -RequireApprovedScores aktif namun skor belum APPROVED." -ForegroundColor Red
        exit 2
    }
}

exit 0
