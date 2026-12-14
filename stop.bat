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

echo [+] Checking processes listening on port 8080...
for /f "tokens=5" %%A in ('netstat -ano -p TCP 2^>nul ^| findstr /R ":8080 " ^| findstr /I "LISTENING"') do (
    set "PID_8080=%%A"
    if not "!PID_8080!"=="" if not "!PID_8080!"=="0" (
        echo     - Killing PID !PID_8080! on port 8080...
        taskkill /F /PID !PID_8080! /T >nul 2>&1
    )
)

for /f "tokens=5" %%A in ('netstat -ano -p TCP 2^>nul ^| findstr /R ":8080$" ^| findstr /I "LISTENING"') do (
    set "PID_8080=%%A"
    if not "!PID_8080!"=="" if not "!PID_8080!"=="0" (
        echo     - Killing PID !PID_8080! on port 8080...
        taskkill /F /PID !PID_8080! /T >nul 2>&1
    )
)

echo [+] Stopping any lingering web_chat.py bridge processes...
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe' OR Name='pythonw.exe'\" -ErrorAction SilentlyContinue | Where-Object { $_.CommandLine -like '*web_chat.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"

timeout /t 1 /nobreak >nul
netstat -ano -p TCP 2>nul | findstr ":8080" >nul
if !errorlevel! EQU 0 (
    echo [!] Warning: Port 8080 still shows activity (possibly TIME_WAIT or another app).
) else (
    echo [OK] Port 8080 is completely free.
)

echo.
echo [DONE] All llama processes and model servers have been stopped.
pause