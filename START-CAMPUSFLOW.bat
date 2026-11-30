@echo off
setlocal enabledelayedexpansion

:: ==============================================================================
:: CampusFlow -- One-Click Student Launcher (START-CAMPUSFLOW.bat)
:: Project: DPW Pertemuan 14 -- dpw-p14-campusflow
:: Target: Windows 11 / PowerShell / Docker Desktop
:: ==============================================================================

title CampusFlow Platform Launcher
cd /d "%~dp0"

echo ============================================================
echo   CAMPUSFLOW PLATFORM -- STARTUP LAUNCHER
echo ============================================================
echo Root directory: %~dp0
echo.

:: Step 1: Check Docker Engine availability
echo [1/4] Checking Docker Engine readiness...
docker info >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Docker Engine is not reachable!
    echo.
    echo Please make sure Docker Desktop is started and running:
    echo   1. Open Docker Desktop from the Start Menu.
    echo   2. Wait until the whale icon in the taskbar becomes steady.
    echo   3. Run this script again: START-CAMPUSFLOW.bat
    echo.
    exit /b 1
)
echo [OK] Docker Engine is active and reachable.
echo.

:: Step 2: Validate required configuration files
echo [2/4] Validating configuration files...
if not exist "docker-compose.yml" (
    echo [ERROR] File 'docker-compose.yml' was not found in %~dp0!
    echo Please ensure you are running this script inside the Pertemuan 14 directory.
    exit /b 1
)

if not exist ".env" (
    echo [ERROR] Environment configuration file '.env' was not found!
    if exist ".env.example" (
        echo A template file '.env.example' is available.
        echo Please copy '.env.example' to '.env' before starting:
        echo   copy .env.example .env
    )
    exit /b 1
)

:: Validate Compose syntax
echo Validating Compose configuration...
docker compose -p dpw-p14-campusflow config --quiet
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Compose configuration validation failed!
    echo Run 'docker compose -p dpw-p14-campusflow config' to inspect syntax errors.
    exit /b %ERRORLEVEL%
)
echo [OK] Configuration files validated successfully.
echo.

:: Step 3: Launch containers via Docker Compose
echo [3/4] Launching CampusFlow services (project: dpw-p14-campusflow)...
docker compose -p dpw-p14-campusflow up -d
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Failed to launch containers via Docker Compose! Exit code: %ERRORLEVEL%
    exit /b %ERRORLEVEL%
)
echo [OK] Docker Compose up completed.
echo.

:: Step 4: Run automated health verification
echo [4/4] Verifying platform health and endpoint availability...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0VERIFY-HEALTH.ps1" -TimeoutSeconds 60
set VERIFY_EXIT=%ERRORLEVEL%

if %VERIFY_EXIT% neq 0 (
    echo.
    echo [WARNING] Some services reported health check issues.
    echo Please review the diagnostic log above.
    exit /b %VERIFY_EXIT%
)

echo.
echo ============================================================
echo   CAMPUSFLOW IS READY FOR USE!
echo ============================================================
exit /b 0
