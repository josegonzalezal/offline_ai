# Portable Offline AI Suite (llama.cpp)

A zero-install local LLM environment that runs straight from an **exFAT** USB drive on both **low-spec PCs** (integrated graphics, ~16 GB RAM) and **high-spec PCs** (NVIDIA GPU with 8+ GB VRAM, 32 GB RAM).

It is **offline by default**: nothing leaves the machine unless you explicitly use the optional `/web` command in `web_chat.py`.

---

## Directory layout

```text
offline_ai/
├── run.bat              # Manual menu (lists every .bat in launchers\bat\)
├── smart_run.bat        # Smart launcher: detects hardware, plans GPU offload, starts a model
├── stop.bat             # Stops llama servers and helper scripts
├── README.md
├── requirements.txt     # No pip packages needed (standard library only)
├── launchers/
│   ├── bat/             # Generated manual launchers, one per model
│   └── py/
│       ├── smart_launch.py   # Model catalog (single source of truth) + smart launcher
│       └── web_chat.py       # Terminal chat with optional on-demand web search
├── bin/
│   ├── vulkan/          # llama.cpp Vulkan build (iGPU / AMD / Intel)
│   └── cuda/            # llama.cpp CUDA build + runtime DLLs (NVIDIA)
├── models/              # .gguf weights and mmproj-F16.gguf
└── python/              # OPTIONAL portable (embeddable) Python for PCs without Python
```

---

## Model specifications

| Model file | Params | Quant | Disk size | Default context | Tier | Primary use |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `NVIDIA-Nemotron3-Nano-4B-Q4_K_M.gguf` | 4B | `Q4_K_M` | ~2.84 GB | 4096 | Low-spec | Fast general reasoning, summaries, agent workflows |
| `dolphin3.0-llama3.1-8b-q4_k_m.gguf` | 8B | `Q4_K_M` | ~4.92 GB | 4096 | Low-spec | General assistant with fewer restrictions, creative writing |
| `qwen2.5-coder-7b-instruct-q6_k.gguf` | 7B | `Q6_K` | ~6.25 GB | 8192 | Low-spec | Precise code generation and debugging (close other apps on 16 GB PCs) |
| `qwen2.5-coder-14b-instruct-q4_k_m.gguf` | 14B | `Q4_K_M` | ~8.99 GB | 8192 | High-spec | Architecture, multi-file refactoring, complex SQL/Java/Python |
| `Qwen2.5-Coder-14B-Instruct-abliterated-Q4_K_M.gguf` | 14B | `Q4_K_M` | ~8.99 GB | 8192 | High-spec | Coding and security auditing without refusal filters |
| `dspark-Inkling-2-Mini-Q8_0.gguf` + `mmproj-F16.gguf` | Compact | `Q8_0` + `F16` | ~1.43 GB total | 4096 | High-spec | Vision + text (image uploads in the Web UI) |
| `dolphin-mistral-24b-venice-edition-q4_k_m.gguf` | 24B | `Q4_K_M` | ~14 GB (approx.) | 4096 | High-spec | Heavy reasoning, writing, open chat (needs 32 GB RAM) |

---

## Usage

### 1. Start a model

**Smart launcher (recommended):** double-click `smart_run.bat`.
It detects RAM and the NVIDIA GPU, picks CUDA or Vulkan, lists the models that fit, and starts your choice. For CUDA it computes how many layers fit in VRAM (`-ngl`) instead of rejecting big models, so a 14B or 24B model still runs on an 8 GB card with partial offload. The Web UI opens by itself once the model has finished loading.

**Manual menu:** double-click `run.bat`, choose a number, press Enter. The Web UI opens at `http://127.0.0.1:8080` when the server is ready. Press `Ctrl+C` in the terminal to stop the model.

Smart launcher options:

```text
python launchers\py\smart_launch.py [options]

  --list              show detected hardware and which models fit, then exit
  --model NAME        start a model without the menu (matches file name or label)
  --backend cuda|vulkan   force a backend
  --ngl N             override the number of GPU layers
  --ctx N             override the context size
  --port N            preferred port (a free one is chosen if it is busy)
  --no-browser        do not open the Web UI
  --generate-bats     regenerate launchers\bat\*.bat from the catalog
```

### 2. How the smart launcher decides

* A model is offered when `weights + KV cache + ~1 GB` fits in the usable memory: on Vulkan, 72 % of system RAM; on CUDA, free VRAM plus 72 % of system RAM. Models that do not fit are listed with the reason instead of being hidden.
* On CUDA, if everything fits in VRAM it uses `-ngl 99`; otherwise it offloads as many layers as fit and keeps the rest in RAM.
* On Vulkan the free VRAM cannot be queried (iGPUs share system RAM), so each model has a tuned default `-ngl`. Override it with `--ngl`.
* Layer counts and KV sizes in the catalog are approximations, used only to size partial offload. If you get an out-of-memory error, lower `--ngl` or `--ctx`.

### 3. Add a new model

1. Copy the `.gguf` into `models\`.
2. Add one `Model(...)` entry to `CATALOG` in `launchers\py\smart_launch.py`.
3. Run `python launchers\py\smart_launch.py --generate-bats` to create its manual launcher.

The `.bat` files are generated, so edit the catalog rather than the `.bat` files.

### 4. Tuning flags (llama-server)

* `-ngl <N>`: layers offloaded to the GPU. Lower it on out-of-memory errors; `99` means all layers.
* `-c <N>`: context window in tokens.
* `-ctk q8_0 -ctv q8_0`: 8-bit KV cache, saves 1-2 GB with negligible quality loss (needs `-fa on`).
* `--host 127.0.0.1`: keep it. Binding to `0.0.0.0` would expose the model to your whole network, and the server has no authentication.

### 5. Chat from the terminal, with optional web search

With a model running, open a second terminal:

```text
python launchers\py\web_chat.py
```

Commands: `/web <query>` (search the web and answer from the results), `/now`, `/clear`, `/help`, `/exit`.

Notes:

* `/web` is the only command that uses the internet. It scrapes DuckDuckGo's HTML page, which can break or rate-limit. Set `SEARXNG_URL` to use your own SearXNG instance instead.
* Search results are wrapped in a `<web_results>` block and the model is told to treat them as untrusted data, which reduces (but does not eliminate) prompt-injection risk from hostile pages.
* The conversation is trimmed automatically to fit the model's context window, and search results are not kept in the history.
* Set `WEB_LANG` to change the `Accept-Language` header (default `en-US,en;q=0.9`).

### 6. Stop everything

Run `stop.bat` (or press `K` in `run.bat`). It stops only llama processes and the helper scripts; other programs using ports 8080-8089 are left alone.

---

## Portable Python (optional)

The smart launcher needs Python 3.10+. To avoid depending on the host PC, download the Windows "embeddable package" from python.org and unzip it into `python\` next to `run.bat`. `smart_run.bat` uses it automatically. Without any Python, `smart_run.bat` falls back to the manual menu.

---

## Licensing note

The models keep their own licences (Llama 3.1 community licence, Qwen licence, Mistral-based licences, and so on). Check the redistribution terms before sharing a copy of the USB drive, especially for fine-tuned and "uncensored" variants.
