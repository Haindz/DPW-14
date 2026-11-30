# ==============================================================================
# CampusFlow — Comprehensive Health Verification Script (VERIFY-HEALTH.ps1)
# Project: DPW Pertemuan 14 — dpw-p14-campusflow
# Usage: .\VERIFY-HEALTH.ps1 [-TimeoutSeconds 60] [-RetryInterval 5]
# ==============================================================================

[CmdletBinding()]
param (
    [int]$TimeoutSeconds = 60,
    [int]$RetryInterval = 5
)

$ErrorActionPreference = "Continue"

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "CAMPUSFLOW — STARTUP VERIFICATION" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "Polling service health (Max timeout: ${TimeoutSeconds}s)...`n" -ForegroundColor DarkGray

$startTime = [System.Diagnostics.Stopwatch]::StartNew()

function Test-HttpEndpoint {
    param (
        [string]$Url,
        [int]$ExpectedStatus = 200,
        [int]$Timeout = 3
    )
    try {
        $req = [System.Net.HttpWebRequest]::Create($Url)
        $req.Timeout = $Timeout * 1000
        $req.Method = "GET"
        $req.UseDefaultCredentials = $false
        $resp = $req.GetResponse()
        $status = [int]$resp.StatusCode
        $resp.Close()
        return ($status -eq $ExpectedStatus)
    } catch [System.Net.WebException] {
        if ($_.Response) {
            $status = [int]$_.Response.StatusCode
            $_.Response.Close()
            return ($status -eq $ExpectedStatus)
        }
        return $false
    } catch {
        return $false
    }
}

function Test-TcpPort {
    param (
        [string]$HostName = "127.0.0.1",
        [int]$Port = 5432,
        [int]$TimeoutMs = 2000
    )
    try {
        $client = New-Object System.Net.Sockets.TcpClient
        $iar = $client.BeginConnect($HostName, $Port, $null, $null)
        $success = $iar.AsyncWaitHandle.WaitOne($TimeoutMs, $false)
        if (-not $success) {
            $client.Close()
            return $false
        }
        $client.EndConnect($iar)
        $client.Close()
        return $true
    } catch {
        return $false
    }
}

function Get-ContainerHealth {
    param ([string]$Name)
    try {
        $res = docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' $Name 2>$null
        return $res.Trim()
    } catch {
        return "not-found"
    }
}

# Target verification list
$serviceChecks = @(
    @{ Key = "postgres";      Name = "PostgreSQL";           Type = "custom" },
    @{ Key = "minio";         Name = "MinIO";                Type = "http"; Url = "http://localhost:9000/minio/health/live" },
    @{ Key = "kafka";         Name = "Kafka";                Type = "container"; Container = "kafka" },
    @{ Key = "mock-api";      Name = "Mock REST API";        Type = "http"; Url = "http://localhost:8000/health" },
    @{ Key = "spark-master";  Name = "Spark Master";         Type = "http"; Url = "http://localhost:8081" },
    @{ Key = "spark-worker";  Name = "Spark Worker";         Type = "http"; Url = "http://localhost:8082" },
    @{ Key = "spark-runner";  Name = "Spark Runner";         Type = "spark_runner" },
    @{ Key = "airflow-api";   Name = "Airflow API";          Type = "http"; Url = "http://localhost:8080/api/v2/monitor/health" },
    @{ Key = "airflow-sched"; Name = "Airflow Scheduler";     Type = "container"; Container = "airflow-scheduler" },
    @{ Key = "airflow-dag";   Name = "Airflow DAG Processor"; Type = "container"; Container = "airflow-dag-processor" },
    @{ Key = "airflow-trig";  Name = "Airflow Triggerer";     Type = "container"; Container = "airflow-triggerer" },
    @{ Key = "webhook";       Name = "Webhook Receiver";      Type = "http"; Url = "http://localhost:5001/health" },
    @{ Key = "gitea";         Name = "Gitea";                 Type = "http"; Url = "http://localhost:3000/api/healthz" },
    @{ Key = "gitea-runner";  Name = "Gitea Runner";          Type = "container"; Container = "act_runner" }
)

$results = [ordered]@{}
$allPass = $false

while ($startTime.Elapsed.TotalSeconds -lt $TimeoutSeconds) {
    $currentAllPass = $true
    
    foreach ($svc in $serviceChecks) {
        $status = $false
        
        if ($svc.Type -eq "http") {
            $status = Test-HttpEndpoint -Url $svc.Url
        }
        elseif ($svc.Type -eq "container") {
            $cHealth = Get-ContainerHealth -Name $svc.Container
            if ($svc.Container -eq "act_runner") {
                $status = ($cHealth -eq "running")
            } else {
                $status = ($cHealth -eq "healthy")
            }
        }
        elseif ($svc.Type -eq "custom" -and $svc.Key -eq "postgres") {
            # Check host port 5432 and container health
            $portOk = Test-TcpPort -HostName "127.0.0.1" -Port 5432 -TimeoutMs 1500
            $cHealth = Get-ContainerHealth -Name "campusflow-postgres"
            $status = ($portOk -and $cHealth -eq "healthy")
        }
        elseif ($svc.Type -eq "spark_runner") {
            # Check host port 5050 or fallback to container-exec check
            $runnerOk = Test-HttpEndpoint -Url "http://localhost:5050/health"
            if (-not $runnerOk) {
                # Fallback probe via container exec
                $chk = docker exec spark-master curl -s http://localhost:5050/health 2>$null
                $runnerOk = ($chk -like "*spark-job-runner*")
            }
            $status = $runnerOk
        }

        $results[$svc.Name] = $status
        if (-not $status) {
            $currentAllPass = $false
        }
    }

    if ($currentAllPass) {
        $allPass = $true
        break
    }

    Start-Sleep -Seconds $RetryInterval
}

$startTime.Stop()

# Print formatted verification table
foreach ($name in $results.Keys) {
    if ($results[$name]) {
        Write-Host ("[PASS] " + $name) -ForegroundColor Green
    } else {
        Write-Host ("[FAIL] " + $name) -ForegroundColor Red
    }
}

Write-Host ""
if ($allPass) {
    Write-Host "STATUS: READY" -ForegroundColor Green
    Write-Host ""
    Write-Host "Dashboard:" -ForegroundColor Yellow
    Write-Host "Airflow : http://localhost:8080"
    Write-Host "Gitea   : http://localhost:3000"
    Write-Host "Spark   : http://localhost:8081"
    Write-Host "MinIO   : http://localhost:9001"
    Write-Host "Mock API: http://localhost:8000"
    Write-Host "Webhook : http://localhost:5001"
    exit 0
} else {
    Write-Host "STATUS: FAILED" -ForegroundColor Red
    Write-Host "Some services did not become healthy within $($TimeoutSeconds)s." -ForegroundColor Yellow
    Write-Host "Run 'docker compose -p dpw-p14-campusflow ps' or inspect logs for diagnosis." -ForegroundColor DarkGray
    exit 1
}
