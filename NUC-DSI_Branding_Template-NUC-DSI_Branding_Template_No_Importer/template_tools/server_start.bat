@echo off
setlocal
cd /d "%~dp0.."

echo.
echo ==========================================
echo   DSI Entergy Hub
echo ==========================================
echo.

:: Verify Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found.
    echo        Install Python 3.10+ from https://www.python.org/ and try again.
    echo        Make sure to check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

:: First-run: create venv if it does not exist
if not exist ".venv\Scripts\python.exe" (
    echo First-time setup detected. Setting up the project now...
    echo.

    echo [1/3] Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment.
        pause
        exit /b 1
    )

    echo [2/3] Installing dependencies from requirements.txt...
    .venv\Scripts\pip install --quiet -r requirements.txt
    if errorlevel 1 (
        echo ERROR: Failed to install one or more packages.
        echo        Check requirements.txt and your internet connection.
        pause
        exit /b 1
    )

    echo [3/3] Running initial database setup...
    .venv\Scripts\python manage.py migrate --run-syncdb >nul 2>&1

    REM Write initial hash so next launch skips the install check
    .venv\Scripts\python -c "import hashlib,pathlib; pathlib.Path('.venv/.deps_hash').write_text(hashlib.md5(pathlib.Path('requirements.txt').read_bytes()).hexdigest())"

    echo.
    echo   Setup complete.
    echo.

) else (

    REM Check if requirements have changed since last install
    echo Checking dependencies...

    .venv\Scripts\python -c "import hashlib,pathlib,sys; cur=hashlib.md5(pathlib.Path('requirements.txt').read_bytes()).hexdigest(); s=pathlib.Path('.venv/.deps_hash'); sys.exit(0 if s.exists() and s.read_text().strip()==cur else 1)" 2>nul

    if errorlevel 1 (
        echo   Requirements changed -- installing updates...
        .venv\Scripts\pip install --quiet -r requirements.txt
        .venv\Scripts\python -c "import hashlib,pathlib; pathlib.Path('.venv/.deps_hash').write_text(hashlib.md5(pathlib.Path('requirements.txt').read_bytes()).hexdigest())"
        echo   Dependencies updated.
    ) else (
        echo   Dependencies OK.
    )
    echo.

)

:: Start the server
echo Starting DSI Hub...
echo.
echo   URL  : http://localhost:8000
echo   Stop : Press Ctrl+C in this window
echo.
timeout /t 2 /nobreak >nul
start http://localhost:8000
.venv\Scripts\python.exe manage.py runserver
if errorlevel 1 (
    echo.
    echo ERROR: Server exited unexpectedly. See output above.
    echo.
    pause
)
