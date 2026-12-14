@echo off
cd /d "%%~dp0.."
start "" cmd /c "timeout /t 4 /nobreak ^>nul ^&^& start "" http://127.0.0.1:8080"
bin\vulkan\llama-server.exe -m models\qwen2.5-coder-7b-instruct-q6_k.gguf -ngl 16 -c 4096 -ctk q8_0 -ctv q8_0 -fa on --port 8080
pause
