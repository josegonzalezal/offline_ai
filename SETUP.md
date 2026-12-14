# Setup Guide — Portable Offline AI Suite

This guide walks through setting up, updating, and running the **Portable Offline AI Suite** from a local Windows folder or a portable **exFAT USB drive** (64 GB recommended to hold the full model catalog comfortably).

---

## 1. Directory Layout

```text
offline_ai/
├── bin/
│   ├── cuda/          # CUDA llama-server / llama binaries & DLLs
│   └── vulkan/        # Vulkan llama-server / llama binaries & DLLs
├── launchers/
│   ├── bat/           # Auto-generated manual launchers (*.bat)
│   └── py/
│       └── smart_launch.py
├── models/            # GGUF model weights and mmproj-F16.gguf
├── web_bridge/
│   └── web_chat.py    # Terminal chat with optional on-demand /web search
├── run.bat            # Manual launcher menu + smart/stop shortcuts
├── smart_run.bat      # Hardware-aware launcher entry point
├── stop.bat           # Stops llama/ggml processes and frees ports 8080-8089
├── requirements.txt   # Optional Python dependencies if extending the bridge
├── README.md
├── SETUP.md
└── LICENSE
```

---

## 2. First-Time Local Setup (Windows)

1. **Place binaries in `bin/`:**
   - Put the CUDA build of `llama.cpp` inside `bin\cuda\` (`llama-server.exe`, `ggml-cuda.dll`, `cublas*`, etc.).
   - Put the Vulkan build of `llama.cpp` inside `bin\vulkan\` (`llama-server.exe`, `ggml-vulkan.dll`, etc.).
2. **Place GGUF models in `models/`:**
   - Copy your `.gguf` files (and `mmproj-F16.gguf` if using `dspark-Inkling-2-Mini-Q8_0.gguf`) into `models\`.
   - Note that large `.gguf` files and binaries are excluded from Git via `.gitignore`.
3. **Generate or refresh manual `.bat` launchers (if needed):**
   - `launchers\py\smart_launch.py` is the single source of truth for the model catalog.
   - If you update model entries or want to regenerate `launchers\bat\*.bat`, run from the project root:
     ```cmd
     python launchers\py\smart_launch.py --generate-bats
     ```

---

## 3. Running the Suite

### Option A: Smart Launcher (`smart_run.bat`) — Recommended
Double-click **`smart_run.bat`** or run it from a terminal in the project root:
- Detects system RAM and checks for an NVIDIA GPU / VRAM (`nvidia-smi`).
- Selects `bin\cuda\llama-server.exe` when CUDA is available and VRAM meets the threshold, or falls back to `bin\vulkan\llama-server.exe`.
- Lists only models present in `models\` that fit within the estimated memory budget, calculates GPU layer offload (`-ngl`), starts the server on `127.0.0.1`, and opens the browser once `/health` responds.
- If no working Python interpreter is found, it automatically falls back to `run.bat`.
- *(Optional)* To run without needing Python installed on a target PC, you can place a Windows embeddable Python distribution inside a `python\` folder next to `smart_run.bat`.

### Option B: Manual Launcher (`run.bat`)
Run **`run.bat`** to open the menu:
- Pick a numbered `.bat` launcher from `launchers\bat\`.
- Or press **`S`** to invoke `smart_run.bat`, **`K`** to run `stop.bat`, or **`0`** to exit.

### Option C: Terminal Chat with On-Demand Web Search (`web_bridge\web_chat.py`)
With a model server already running on `http://127.0.0.1:8080`, open a second terminal window and run:
```cmd
python web_bridge\web_chat.py
```
- Runs offline by default; type `/web <query>` only when you want a web search included in the prompt.
- Type `/help` inside the chat for available commands (`/web`, `/now`, `/clear`, `/exit`).

---

## 4. Stopping Servers & Cleaning Up (`stop.bat`)

Always run **`stop.bat`** when finished (especially before unplugging a USB drive):
- Force-terminates known `llama` / `ggml` executables.
- Inspects TCP ports `8080`–`8089` and terminates lingering `llama` or `ggml` processes bound to those ports without touching unrelated applications.
- Stops any lingering `web_chat.py` or `smart_launch.py` Python processes.

---

## 5. Deploying to a Portable USB Drive (exFAT)

1. **Format as `exFAT`:** Ensure the USB drive uses **exFAT** (not FAT32, which cannot store files larger than 4 GB such as 7B–24B `.gguf` weights).
2. **Use a fast USB port:** Prefer USB 3.0+ ports so multi-gigabyte model loads into RAM/VRAM do not bottleneck.
3. **Copy (do not move) from your master folder:** Keep your local repository intact on disk and copy the suite to the USB drive (for example, `E:\offline_ai`):
   ```cmd
   robocopy "C:\Users\Alumno\Downloads\offline_ai" "E:\offline_ai" /E /XD ".git" "__pycache__"
   ```
4. **Test from the USB drive:** Run `smart_run.bat` (or `run.bat`) directly from `E:\offline_ai`, verify inference, and finish with `stop.bat` before safely ejecting.