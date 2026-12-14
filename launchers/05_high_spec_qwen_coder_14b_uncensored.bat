@echo off
cd /d "%%~dp0.."
start "" cmd /c "timeout /t 4 /nobreak ^>nul ^&^& start "" http://127.0.0.1:8080"
bin\cuda\llama-server.exe -m models\Qwen2.5-Coder-14B-Instruct-abliterated-Q4_K_M.gguf -ngl 36 -c 8192 -ctk q8_0 -ctv q8_0 -fa on --port 8080
pause
