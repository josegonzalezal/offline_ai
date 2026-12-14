@echo off
cd /d "%%~dp0.."
start "" cmd /c "timeout /t 4 /nobreak ^>nul ^&^& start "" http://127.0.0.1:8080"
bin\cuda\llama-server.exe -m models\dolphin-mistral-24b-venice-edition-q4_k_m.gguf -ngl 28 -c 8192 -ctk q8_0 -ctv q8_0 -fa on --port 8080
pause
