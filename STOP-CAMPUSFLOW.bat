@echo off
setlocal enabledelayedexpansion

:: ==============================================================================
:: CampusFlow -- Graceful Shutdown Script (STOP-CAMPUSFLOW.bat)
:: Project: DPW Pertemuan 14 -- dpw-p14-campusflow
:: Target: Windows 11 / PowerShell / Docker Desktop
:: ==============================================================================

title CampusFlow Platform Shutdown
cd /d "%~dp0"

echo ============================================================
echo   CAMPUSFLOW PLATFORM -- GRACEFUL SHUTDOWN
echo ============================================================
echo Root directory: %~dp0
echo.

:: Step 1: Check Docker Engine availability
echo [1/3] Checking Docker Engine readiness...
docker info >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Docker Engine is not reachable!
    echo Please make sure Docker Desktop is running.
    exit /b 1
)
echo [OK] Docker Engine is reachable.
echo.

:: Step 2: Shutdown confirmation (non-interactive bypass with -y or /y)
set CONFIRM=y
if /i "%1"=="-y" goto DO_SHUTDOWN
if /i "%1"=="/y" goto DO_SHUTDOWN
if /i "%1"=="--yes" goto DO_SHUTDOWN

echo This will gracefully stop all CampusFlow containers.
echo Persistent volumes (PostgreSQL, MinIO, Kafka, Gitea) will be PRESERVED.
echo.
set /p CONFIRM="Are you sure you want to stop CampusFlow? (Y/N) [default: Y]: "
if /i "%CONFIRM%"=="n" (
    echo [CANCELLED] Shutdown cancelled by user.
    exit /b 0
)

:DO_SHUTDOWN
echo.
echo [2/3] Stopping CampusFlow containers (project: dpw-p14-campusflow)...
:: STRICT SAFETY RULE: NEVER use -v flag. Volumes must be preserved.
docker compose -p dpw-p14-campusflow down
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Docker Compose shutdown encountered an error! Exit code: %ERRORLEVEL%
    exit /b %ERRORLEVEL%
)
echo [OK] Docker Compose shutdown completed.
echo.

:: Step 3: Verify container shutdown
echo [3/3] Verifying container shutdown status...
set RUNNING_COUNT=0
for /f "tokens=*" %%i in ('docker ps --filter "label=com.docker.compose.project=dpw-p14-campusflow" -q') do (
    set /a RUNNING_COUNT+=1
)

if %RUNNING_COUNT% gtr 0 (
    echo [WARNING] There are still %RUNNING_COUNT% containers running in dpw-p14-campusflow!
    docker ps --filter "label=com.docker.compose.project=dpw-p14-campusflow"
    exit /b 1
)

echo [OK] All CampusFlow containers have stopped safely.
echo.
echo ============================================================
echo   CAMPUSFLOW HAS STOPPED SUCCESSFULLY
echo   All database and storage volumes remain safely preserved.
echo ============================================================
exit /b 0
