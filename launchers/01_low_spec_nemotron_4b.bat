@echo off
cd /d "%%~dp0.."
start "" cmd /c "timeout /t 3 /nobreak ^>nul ^&^& start "" http://127.0.0.1:8080"
bin\vulkan\llama-server.exe -m models\NVIDIA-Nemotron3-Nano-4B-Q4_K_M.gguf -ngl 32 -c 4096 -ctk q8_0 -ctv q8_0 -fa on --port 8080
pause
