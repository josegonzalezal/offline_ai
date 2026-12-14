@echo off
cd /d "%%~dp0.."
start "" cmd /c "timeout /t 3 /nobreak ^>nul ^&^& start "" http://127.0.0.1:8080"
bin\cuda\llama-server.exe -m models\dspark-Inkling-2-Mini-Q8_0.gguf --mmproj models\mmproj-F16.gguf -ngl 99 -c 4096 -ctk q8_0 -ctv q8_0 -fa on --port 8080
pause
