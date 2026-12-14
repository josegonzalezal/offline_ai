@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ========================================================
echo          STOPPING PORTABLE OFFLINE AI SUITE
echo ========================================================
echo.

set "TARGETS=llama-server.exe llama.exe llama-cli.exe llama-mtmd-cli.exe llama-gemma3-cli.exe llama-llava-cli.exe llama-minicpmv-cli.exe llama-qwen2vl-cli.exe llama-completion.exe llama-bench.exe llama-batched-bench.exe llama-perplexity.exe llama-quantize.exe llama-imatrix.exe llama-fit-params.exe llama-tokenize.exe llama-tts.exe llama-connect.exe ggml-rpc-server.exe"

for %%P in (%TARGETS%) do (
    tasklist /FI "IMAGENAME eq %%P" 2>nul | find /I "%%P" >nul
    if !errorlevel! EQU 0 (
        echo [+] Stopping process: %%P ...
        taskkill /F /IM "%%P" /T >nul 2>&1
    )
)

echo [+] Checking ports 8080-8089 for leftover llama processes...
for /l %%N in (8080,1,8089) do (
    for /f "tokens=5" %%A in ('netstat -ano -p TCP 2^>nul ^| findstr /R /C:":%%N .*LISTENING"') do (
        call :kill_if_llama %%A %%N
    )
)

echo [+] Stopping any lingering web_chat.py / smart_launch.py processes...
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and ($_.CommandLine -like '*web_chat.py*' -or $_.CommandLine -like '*smart_launch.py*') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"

timeout /t 1 /nobreak >nul
tasklist /FI "IMAGENAME eq llama-server.exe" 2>nul | find /I "llama-server.exe" >nul
if !errorlevel! EQU 0 (
    echo [!] Warning: a llama-server.exe process is still running.
) else (
    echo [OK] No llama-server processes are running.
)

echo.
echo [DONE] Model servers and helper scripts have been stopped.
pause
exit /b 0

:kill_if_llama
set "PID=%~1"
set "PNAME="
for /f "tokens=1 delims=," %%I in ('tasklist /FI "PID eq %~1" /FO CSV /NH 2^>nul') do set "PNAME=%%~I"
echo(!PNAME!| findstr /B /I "llama ggml" >nul
if !errorlevel! EQU 0 (
    echo     - Killing !PNAME! with PID %~1 on port %~2 ...
    taskkill /F /PID %~1 /T >nul 2>&1
) else (
    echo     - Port %~2 is used by another program, leaving it alone.
)
exit /b 0
