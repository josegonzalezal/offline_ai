@echo off
cd /d "%%~dp0.."
start "" cmd /c "timeout /t 4 /nobreak ^>nul ^&^& start "" http://127.0.0.1:8080"
bin\vulkan\llama-server.exe -m models\dolphin3.0-llama3.1-8b-q4_k_m.gguf -ngl 16 -c 4096 -ctk q8_0 -ctv q8_0 -fa on --port 8080
pause
