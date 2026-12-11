@echo off
setlocal
cd /d "%~dp0"
echo === Squirrel Labs Model Workbench — Dependency Setup ===
where py >nul 2>nul
if not errorlevel 1 (
    echo Using Python Launcher ^(py -3^)...
    py -3 --version
    py -3 -m pip install -r requirements.txt
    if errorlevel 1 (
        echo ERROR: Failed to install optional dependencies from requirements.txt.
        pause
        exit /b 1
    )
    echo Done. Optional system telemetry ^(psutil^) is installed.
    pause
    exit /b 0
)

where python >nul 2>nul
if not errorlevel 1 (
    echo Using python on PATH...
    python --version
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo ERROR: Failed to install optional dependencies from requirements.txt.
        pause
        exit /b 1
    )
    echo Done. Optional system telemetry ^(psutil^) is installed.
    pause
    exit /b 0
)

echo ERROR: Python 3.9+ was not found on PATH.
echo Install Python from https://www.python.org/downloads/ and check "Add python.exe to PATH".
pause
exit /b 1
