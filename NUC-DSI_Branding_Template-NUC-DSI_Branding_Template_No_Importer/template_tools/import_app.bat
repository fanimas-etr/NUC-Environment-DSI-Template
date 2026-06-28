@echo off
setlocal
cd /d "%~dp0\.."

echo.
echo ==========================================
echo   DSI App Importer
echo ==========================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo ERROR: Virtual environment not found.
    echo        Run server_start.bat first to initialize the project.
    echo.
    pause
    exit /b 1
)

if "%1"=="" (
    .venv\Scripts\python template_tools\import_app.py
) else (
    .venv\Scripts\python template_tools\import_app.py %1
)

echo.
pause
