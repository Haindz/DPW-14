<#
.SYNOPSIS
    CampusFlow UAS Evidence Collection & Submission Bundler Wrapper (Task 8.4.1 / 8.4.3).
.DESCRIPTION
    Inspects completeness across folders 01-ENVIRONMENT through 08-REPORTING,
    verifies Task 8.4.3 analysis outputs & score_manifest provenance inside
    07-QUALITY-SCORE/<GroupId>/, rejects incomplete bundles unless -PackageIfIncomplete
    is explicitly provided, and creates an isolated ZIP bundle with SHA-256 checksum.
#>
[CmdletBinding()]
param (
    [ValidatePattern("^GRP-0[1-7]$")]
    [string]$GroupId = "GRP-01",
    [string]$GroupConfigPath = "",
    [string]$StudentUasRoot = "",
    [string]$ResultsDir = "",
    [switch]$PackageIfIncomplete
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$UasRoot = Split-Path -Parent $ScriptDir
$RepoRoot = Split-Path -Parent $UasRoot

$EffUasRoot = if ([string]::IsNullOrWhiteSpace($StudentUasRoot)) { $UasRoot } else { $StudentUasRoot }

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  CAMPUSFLOW UAS — EVIDENCE AUDIT & SUBMISSION PACKAGER" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "Group ID : $GroupId"
Write-Host "UAS Root : $EffUasRoot"

$stageFolders = @(
    "01-ENVIRONMENT",
    "02-BASELINE",
    "03-ACCURACY",
    "04-COMPLETENESS",
    "05-CONSISTENCY",
    "06-TIMELINESS",
    "07-QUALITY-SCORE",
    "08-REPORTING"
)

$missingEvidence = @()
foreach ($folder in $stageFolders) {
    $fullFolder = Join-Path $EffUasRoot $folder
    $files = Get-ChildItem -Path $fullFolder -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne ".gitkeep" }
    $count = ($files | Measure-Object).Count
    if ($count -eq 0) {
        Write-Host "[MISSING] $folder (0 file bukti)" -ForegroundColor Yellow
        $missingEvidence += $folder
    } else {
        Write-Host "[FOUND]   $folder ($count file)" -ForegroundColor Green
    }
}

# Verify Task 8.4.3 analysis artifacts & provenance
$qsScoreManifest = Join-Path $EffUasRoot "07-QUALITY-SCORE\$GroupId\score_manifest.json"
$verifyArgs = @(
    "-m", "experiments.collector",
    "verify-bundle",
    "--group-id", $GroupId,
    "--uas-root", $EffUasRoot
)
if (-not [string]::IsNullOrWhiteSpace($ResultsDir)) {
    $verifyArgs += @("--results-dir", $ResultsDir)
}

Push-Location $RepoRoot
$ErrorActionPreference = "Continue"
try {
    $bundleJsonRaw = & python @verifyArgs 2>&1
    $bundleExit = $LASTEXITCODE
} finally {
    $ErrorActionPreference = "Stop"
    Pop-Location
}

$bundleReport = $null
try {
    $bundleReport = ($bundleJsonRaw -join "`n") | ConvertFrom-Json
} catch {
    $bundleReport = $null
}

if (Test-Path $qsScoreManifest) {
    $scoreMan = Get-Content -Path $qsScoreManifest -Raw -Encoding UTF8 | ConvertFrom-Json
    Write-Host "[FOUND]   score_manifest.json (WQS=$($scoreMan.wqs_status), LWQS=$($scoreMan.lwqs_status), QSD=$($scoreMan.qsd_status))" -ForegroundColor Cyan
} else {
    Write-Host "[MISSING] 07-QUALITY-SCORE\$GroupId\score_manifest.json — jalankan uas-analyze.ps1 terlebih dahulu." -ForegroundColor Yellow
}

$isIncomplete = ($missingEvidence.Count -gt 0) -or ($bundleExit -ne 0)
if ($isIncomplete -and -not $PackageIfIncomplete) {
    Write-Host ""
    Write-Host "[INCOMPLETE] Paket submission ditolak karena evidence belum lengkap:" -ForegroundColor Yellow
    if ($null -ne $bundleReport -and $null -ne $bundleReport.missing_items) {
        foreach ($m in $bundleReport.missing_items) {
            Write-Host "             - $m" -ForegroundColor Yellow
        }
    }
    Write-Host "             Jalankan uas-run.ps1, uas-analyze.ps1, dan lengkapi 08-REPORTING terlebih dahulu (atau -PackageIfIncomplete untuk uji)." -ForegroundColor DarkGray
    exit 2
}

$submissionsDir = Join-Path $EffUasRoot "submissions"
if (-not (Test-Path $submissionsDir)) { New-Item -ItemType Directory -Path $submissionsDir -Force | Out-Null }

$zipPath = Join-Path $submissionsDir "${GroupId}_UAS_BUNDLE.zip"
$stagingDir = Join-Path ([System.IO.Path]::GetTempPath()) "uas_bundle_${GroupId}_$(Get-Date -Format 'yyyyMMddHHmmss')"
New-Item -ItemType Directory -Path $stagingDir -Force | Out-Null

try {
    foreach ($folder in $stageFolders) {
        $srcStage = Join-Path $EffUasRoot $folder
        if (Test-Path $srcStage) {
            Copy-Item -Path $srcStage -Destination (Join-Path $stagingDir $folder) -Recurse -Force
        }
    }
    $groupCfg = if (-not [string]::IsNullOrWhiteSpace($GroupConfigPath) -and (Test-Path $GroupConfigPath)) {
        $GroupConfigPath
    } elseif (Test-Path (Join-Path $EffUasRoot "config\group_config.json")) {
        Join-Path $EffUasRoot "config\group_config.json"
    } else {
        Join-Path $UasRoot "config\group_config.json"
    }
    if (Test-Path $groupCfg) {
        Copy-Item -Path $groupCfg -Destination (Join-Path $stagingDir "group_config.json") -Force
    }
    $bundleManifestObj = [ordered]@{
        group_id = $GroupId
        packaged_at_utc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
        bundle_complete = (-not $isIncomplete)
        missing_items = if ($null -ne $bundleReport) { $bundleReport.missing_items } else { $missingEvidence }
    }
    $bundleManifestObj | ConvertTo-Json -Depth 5 | Set-Content -Path (Join-Path $stagingDir "evidence_bundle_manifest.json") -Encoding UTF8

    if (Test-Path $zipPath) { Remove-Item -Path $zipPath -Force }
    Compress-Archive -Path "$stagingDir\*" -DestinationPath $zipPath -CompressionLevel Optimal
    $zipHash = (Get-FileHash -Path $zipPath -Algorithm SHA256).Hash.ToLower()
    $hashOut = Join-Path $submissionsDir "${GroupId}_UAS_BUNDLE.sha256"
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($hashOut, "$zipHash  ${GroupId}_UAS_BUNDLE.zip`n", $utf8NoBom)
    Write-Host "[OK] Submission bundle dibuat: $zipPath (SHA-256: $zipHash)" -ForegroundColor Green
} finally {
    Remove-Item -Path $stagingDir -Recurse -Force -ErrorAction SilentlyContinue
}

exit 0
