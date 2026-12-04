<#
.SYNOPSIS
    CampusFlow UAS Individual Challenge Evidence Packager (Task 9.0).
.DESCRIPTION
    Verifies an individual student's isolated INDIVIDUAL-CHALLENGES/ folder
    (C01-C04 + INDIVIDUAL-SUMMARY.md) and packages it into an isolated ZIP +
    UTF-8 no-BOM SHA-256 checksum without mixing Group Experiment artifacts.
#>
[CmdletBinding()]
param (
    [ValidatePattern("^GRP-0[1-7]$")]
    [string]$GroupId = "GRP-01",
    [Parameter(Mandatory = $true)]
    [string]$StudentId,
    [string]$StudentUasRoot = "",
    [switch]$PackageIfIncomplete
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$UasRoot = Split-Path -Parent $ScriptDir
$RepoRoot = Split-Path -Parent $UasRoot
$EffUasRoot = if ([string]::IsNullOrWhiteSpace($StudentUasRoot)) { $UasRoot } else { $StudentUasRoot }

$verifyArgs = @(
    "-m", "experiments.collector",
    "verify-individual",
    "--student-id", $StudentId,
    "--group-id", $GroupId,
    "--uas-root", $EffUasRoot
)

Push-Location $RepoRoot
$prevEap = $ErrorActionPreference
$ErrorActionPreference = "Continue"
try {
    $indRaw = & python @verifyArgs 2>&1
    $indExit = $LASTEXITCODE
} finally {
    $ErrorActionPreference = $prevEap
    Pop-Location
}

Write-Host ($indRaw -join "`n")
if ($indExit -ne 0 -and -not $PackageIfIncomplete) {
    Write-Host "[INCOMPLETE] Evidence Individual Challenge belum lengkap (exit=2)." -ForegroundColor Yellow
    exit 2
}

$indivRoot = Join-Path $EffUasRoot "INDIVIDUAL-CHALLENGES"
$subDir = Join-Path $EffUasRoot "submissions"
if (-not (Test-Path $subDir)) { New-Item -ItemType Directory -Path $subDir -Force | Out-Null }

$safeStudent = ($StudentId -replace "[^a-zA-Z0-9_-]", "_")
$zipName = "${GroupId}_${safeStudent}_INDIVIDUAL_CHALLENGE.zip"
$zipPath = Join-Path $subDir $zipName
if (Test-Path $zipPath) { Remove-Item -Path $zipPath -Force }

Compress-Archive -Path $indivRoot -DestinationPath $zipPath -CompressionLevel Optimal
$zipHash = (Get-FileHash -Path $zipPath -Algorithm SHA256).Hash.ToLower()
$hashPath = Join-Path $subDir "${GroupId}_${safeStudent}_INDIVIDUAL_CHALLENGE.sha256"
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($hashPath, "$zipHash  $zipName`n", $utf8NoBom)

Write-Host "[OK] Bundle Individual Challenge dibuat: $zipPath (SHA-256: $zipHash)" -ForegroundColor Green
exit 0
