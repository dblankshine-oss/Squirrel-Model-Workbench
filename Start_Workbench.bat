@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
    py -3 workbench.py %*
    if errorlevel 1 (
        echo.
        echo Squirrel Model Workbench exited with an error.
        pause
    )
    exit /b %errorlevel%
)

where python >nul 2>nul
if not errorlevel 1 (
    python workbench.py %*
    if errorlevel 1 (
        echo.
        echo Squirrel Model Workbench exited with an error.
        pause
    )
    exit /b %errorlevel%
)

echo ERROR: Python 3.9+ was not found on PATH.
echo Install Python from https://www.python.org/downloads/ and try again.
pause
exit /b 1
