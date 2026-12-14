@echo off
setlocal
cd /d "%~dp0"

REM Find a working Python. Order: portable copy in python\ on the USB, then python, then the py launcher.
REM Each candidate is actually executed, because the Microsoft Store "python" stub passes a plain PATH check.
set "PY="
if exist "%~dp0python\python.exe" set "PY="%~dp0python\python.exe""
if not defined PY (
    python -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PY=python"
)
if not defined PY (
    py -3 -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PY=py -3"
)

if not defined PY (
    echo [!] No working Python found. Falling back to the manual launcher menu...
    echo     Tip: copy the Windows "embeddable" Python into a folder named python\ next to this file.
    timeout /t 3 >nul
    call "%~dp0run.bat"
    exit /b %errorlevel%
)

%PY% "%~dp0launchers\py\smart_launch.py" %*
if errorlevel 1 (
    echo.
    pause
)
