@echo off
rem ==============================================================================
rem Airfare Price Index - Automated Daily Scheduled Update Script
rem Project Root: E:\miniprj\airfare-price-index
rem
rem Designed for unattended execution via Windows Task Scheduler or manual run.
rem Activates Python virtual environment, executes update_project.py, and logs output.
rem ==============================================================================

setlocal enabledelayedexpansion

rem Change to the directory of this batch file
cd /d "%~dp0"

rem Ensure logs directory exists
if not exist "logs" (
    mkdir logs
)

set LOG_FILE=%~dp0logs\scheduled.log

echo ============================================================ >> "%LOG_FILE%"
echo [DAILY TASK STARTED] %DATE% %TIME% >> "%LOG_FILE%"
echo Working Directory: %CD% >> "%LOG_FILE%"

rem Check if virtual environment exists
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found at .venv\Scripts\python.exe >> "%LOG_FILE%"
    echo Please create the virtual environment first: python -m venv .venv >> "%LOG_FILE%"
    exit /b 1
)

rem Check if .env exists
if not exist ".env" (
    echo [WARNING] .env file not found. Falling back to environment variables. >> "%LOG_FILE%"
)

rem Run pipeline (passes all arguments through, e.g. --skip-collection or --dry-run)
echo Executing: .venv\Scripts\python.exe update_project.py %* >> "%LOG_FILE%"
"%~dp0.venv\Scripts\python.exe" update_project.py %* >> "%LOG_FILE%" 2>&1
set EXIT_CODE=%ERRORLEVEL%

if %EXIT_CODE% equ 0 (
    echo [SUCCESS] Pipeline completed successfully with exit code 0. >> "%LOG_FILE%"
) else (
    echo [FAILURE] Pipeline exited with error code %EXIT_CODE%. >> "%LOG_FILE%"
)

echo [DAILY TASK FINISHED] %DATE% %TIME% >> "%LOG_FILE%"
echo ============================================================ >> "%LOG_FILE%"
echo. >> "%LOG_FILE%"

exit /b %EXIT_CODE%
