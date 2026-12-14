@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

:MENU
cls
echo ========================================================
echo               PORTABLE OFFLINE AI LAUNCHER
echo ========================================================
echo.
set "count=0"
for %%F in ("launchers\bat\*.bat") do (
    set /a count+=1
    set "file_!count!=%%~fF"
    set "name_!count!=%%~nF"
    echo   [!count!] %%~nF
)

if !count!==0 (
    echo   [!] No launchers found in launchers\bat\
    echo       Regenerate them with:
    echo       python launchers\py\smart_launch.py --generate-bats
    echo.
    pause
    exit /b 1
)

echo.
echo   [S] Smart launcher - auto-detect hardware and pick a model
echo   [K] Stop all running model servers
echo   [0] Exit
echo ========================================================
set "choice="
set /p "choice=Select an option and press Enter: "

if not defined choice goto MENU
if "!choice!"=="0" exit /b 0
if /i "!choice!"=="S" (
    call "%~dp0smart_run.bat"
    goto MENU
)
if /i "!choice!"=="K" (
    call "%~dp0stop.bat"
    goto MENU
)
if defined file_!choice! (
    call set "selected_file=%%file_!choice!%%"
    call set "selected_name=%%name_!choice!%%"
    cls
    echo Starting !selected_name! ...
    call "!selected_file!"
    goto MENU
)
echo Invalid selection.
timeout /t 2 >nul
goto MENU
