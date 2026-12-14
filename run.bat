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
for %%F in ("launchers\*.bat") do (
    set /a count+=1
    set "file_!count!=%%~fF"
    set "name_!count!=%%~nF"
    echo   [!count!] %%~nF
)

if !count!==0 (
    echo   [!] No .bat launchers found inside the 'launchers' folder.
    echo.
    pause
    exit /b
)

echo.
echo   [0] Exit
echo ========================================================
set /p "choice=Select a model number and press Enter: "

if "!choice!"=="0" exit /b
if defined file_!choice! (
    call set "selected_file=%%file_!choice!%%"
    call set "selected_name=%%name_!choice!%%"
    cls
    echo Starting !selected_name! ...
    call "!selected_file!"
    goto MENU
) else (
    echo Invalid selection.
    timeout /t 2 >nul
    goto MENU
)