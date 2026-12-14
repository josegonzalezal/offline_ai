# Portable Offline AI Suite (llama.cpp)

A zero-install, 100%% offline local LLM environment designed to run directly from an **exFAT** USB flash drive across both **Low-Spec / Standard PCs** (integrated graphics, ~16 GB system RAM) and **High-Spec PCs** (dedicated NVIDIA GPU with 8+ GB VRAM, 32 GB system RAM).

---

## Directory Layout

```dir
offline_ai/
├── run.bat          # Main interactive menu (auto-detects all .bat files in launchers/)
├── README.md        # Documentation and model specifications
├── launchers/       # Individual model startup scripts
├── bin/
│   ├── vulkan/      # llama.cpp Vulkan binaries (for Low-Spec / iGPU / AMD / Intel)
│   └── cuda/        # llama.cpp CUDA binaries + runtime DLLs (for High-Spec NVIDIA GPUs)
└── models/          # Quantized GGUF model weights and multimodal projectors
```

---

## Model Specifications

| Model File | Params | Quant | Disk Size | Target Tier | Backend | Primary Use Case |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `NVIDIA-Nemotron3-Nano-4B-Q4_K_M.gguf` | 4B | `Q4_K_M` | ~2.84 GB | **Low-Spec** | Vulkan | Fast general reasoning, summaries, tool/agent workflows, low RAM footprint |
| `dolphin3.0-llama3.1-8b-q4_k_m.gguf` | 8B | `Q4_K_M` | ~4.92 GB | **Low-Spec** | Vulkan | Uncensored general assistant, creative writing, unrestricted Q&A |
| `qwen2.5-coder-7b-instruct-q6_k.gguf` | 7B | `Q6_K` | ~6.25 GB | **Low-Spec / High-Spec** | Vulkan / CUDA | High-precision code generation and debugging (close apps first on 16 GB PCs) |
| `qwen2.5-coder-14b-instruct-q4_k_m.gguf` | 14B | `Q4_K_M` | ~8.99 GB | **High-Spec** | CUDA | Heavy software architecture, multi-file refactoring, complex SQL/Java/Python |
| `Qwen2.5-Coder-14B-Instruct-abliterated-Q4_K_M.gguf` | 14B | `Q4_K_M` | ~8.99 GB | **High-Spec** | CUDA | Uncensored coding, security auditing, red-teaming scripts without refusal filters |
| `dspark-Inkling-2-Mini-Q8_0.gguf` + `mmproj-F16.gguf` | Compact | `Q8_0` + `F16` | ~1.43 GB total | **High-Spec** | CUDA | Multimodal vision + text reasoning (supports image uploads in Web UI) |

---

## Usage Guide

### 1. Starting a Model

1. Double-click **`run.bat`** in the root folder.
2. Enter the number corresponding to the desired profile (`low_spec` or `high_spec`) and press **Enter**.
3. The server will start in the terminal and automatically open the local Web UI at **`http://127.0.0.1:8080`** after a few seconds.
4. Keep the terminal window open while chatting. Press `Ctrl + C` in the terminal to stop the model and return to the menu.

### 2. Choosing the Right Profile

* **`low_spec` launchers (`bin\vulkan\`)**: Designed for standard laptops/desktops with integrated graphics and ~6-8 GB of free RAM. Close heavy browser tabs before loading 7B-8B models.
* **`high_spec` launchers (`bin\cuda\`)**: Designed for workstations/gaming PCs with an NVIDIA GPU (8 GB VRAM) and 32 GB RAM. Uses hybrid VRAM + RAM offloading (`-ngl 36`) and Flash Attention (`-fa on`).

### 3. Adding New Models & Launchers

`run.bat` dynamically scans `launchers\*.bat` every time it runs -- **you never need to edit `run.bat`**.

1. Drop your new `.gguf` file into `models\`.
2. Create a new `.bat` file inside `launchers\` (e.g., `07_high_spec_my_model.bat`) using this template:

   ```bat
   @echo off
   cd /d "%%~dp0.."
   start "" cmd /c "timeout /t 4 /nobreak ^>nul ^&^& start "" [http://127.0.0.1:8080](http://127.0.0.1:8080)"
   bin\cuda\llama-server.exe -m models\YOUR_MODEL.gguf -ngl 36 -c 8192 -ctk q8_0 -ctv q8_0 -fa on --port 8080
   pause
   ```

   (Replace `bin\cuda\` with `bin\vulkan\` and lower `-ngl` to `16`-`32` for `low_spec` profiles).

### 4. Tuning Flags (`llama-server.exe`)

* **`-ngl <N>`**: Number of model layers offloaded to GPU. Lower it if you hit an Out-Of-Memory (OOM) error; raise it (up to `99`) if you have spare VRAM.
* **`-c <N>`**: Context window size in tokens (`4096` for low RAM, `8192`+ for high RAM).
* **`-ctk q8_0 -ctv q8_0`**: Quantizes the KV cache to 8-bit, saving ~1-2 GB of memory with negligible quality loss.
