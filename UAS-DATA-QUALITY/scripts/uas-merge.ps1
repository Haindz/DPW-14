<#
.SYNOPSIS
    CampusFlow UAS Multi-Member Group Consolidation Wrapper (Task 9.0).
.DESCRIPTION
    Merges 4 group members' separated Validation-Boundary (25 runs) and
    Full-Stack (5 runs) outputs into one consolidated group result folder,
    rejecting missing/duplicate runs, checksum drift, or mode contamination.
    Optionally runs uas-analyze.ps1 strictly on Validation-Boundary runs.
#>
[CmdletBinding()]
param (
    [ValidatePattern("^GRP-0[1-7]$")]
    [string]$GroupId = "GRP-01",
    [Parameter(Mandatory = $true)]
    [string[]]$MemberDirs,
    [string]$OutputBase = "",
    [string]$ExpectedDatasetChecksum = "",
    [string]$StudentUasRoot = "",
    [string]$GroupConfigPath = "",
    [switch]$AllowFewerMembers,
    [switch]$SkipAnalyze
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$UasRoot = Split-Path -Parent $ScriptDir
$RepoRoot = Split-Path -Parent $UasRoot
$EffUasRoot = if ([string]::IsNullOrWhiteSpace($StudentUasRoot)) { $UasRoot } else { $StudentUasRoot }

if ([string]::IsNullOrWhiteSpace($OutputBase)) {
    $OutputBase = Join-Path $RepoRoot "experiments"
}

$expandedMemberDirs = @(
    $MemberDirs |
        ForEach-Object { $_ -split "," } |
        ForEach-Object { $_.Trim().Trim('"').Trim("'") } |
        Where-Object { -not [string]::IsNullOrWhiteSpace($_) }
)

$mergeArgs = @(
    "-m", "experiments.collector",
    "merge-group",
    "--group-id", $GroupId,
    "--output-base", $OutputBase,
    "--student-uas-root", $EffUasRoot,
    "--member-dirs"
) + $expandedMemberDirs

if (-not [string]::IsNullOrWhiteSpace($ExpectedDatasetChecksum)) {
    $mergeArgs += @("--expected-dataset-checksum", $ExpectedDatasetChecksum)
}
if ($AllowFewerMembers) {
    $mergeArgs += "--allow-fewer-members"
}

Push-Location $RepoRoot
try {
    & python @mergeArgs
    $mergeExit = $LASTEXITCODE
} finally {
    Pop-Location
}

if ($mergeExit -ne 0) {
    Write-Host "[FAIL] Konsolidasi multi-member gagal (exit=$mergeExit)." -ForegroundColor Red
    exit $mergeExit
}

if (-not $SkipAnalyze) {
    $analyzeScript = Join-Path $ScriptDir "uas-analyze.ps1"
    $valDir = Join-Path $OutputBase "results\$GroupId"
    $anArgs = @{
        GroupId = $GroupId
        ResultsDir = $valDir
        StudentUasRoot = $EffUasRoot
    }
    if (-not [string]::IsNullOrWhiteSpace($GroupConfigPath)) {
        $anArgs["GroupConfigPath"] = $GroupConfigPath
    }
    & $analyzeScript @anArgs
    exit $LASTEXITCODE
}

exit 0
