#!/usr/bin/env python3
"""Portable Offline AI - hardware-aware launcher.

This file is the SINGLE SOURCE OF TRUTH for the model catalog. It is used to:

  * auto-detect the hardware and start a model with a computed -ngl value
        python launchers\\py\\smart_launch.py
  * regenerate the manual launchers in launchers\\bat\\ (used by run.bat)
        python launchers\\py\\smart_launch.py --generate-bats

Standard library only. Layout expected (this file lives in launchers/py/):

    <root>/bin/cuda/llama-server.exe
    <root>/bin/vulkan/llama-server.exe
    <root>/models/*.gguf
"""
from __future__ import annotations

import argparse
import ctypes
import os
import socket
import subprocess
import sys
import threading
import urllib.request
import webbrowser
from dataclasses import dataclass
from pathlib import Path

# launchers/py/smart_launch.py -> the project root is two levels up.
BASE_DIR = Path(__file__).resolve().parents[2]
MODELS_DIR = BASE_DIR / "models"
BAT_DIR = BASE_DIR / "launchers" / "bat"
SERVER_NAME = "llama-server.exe" if os.name == "nt" else "llama-server"
BIN_DIRS = {
    "cuda": BASE_DIR / "bin" / "cuda",
    "vulkan": BASE_DIR / "bin" / "vulkan",
}
MMPROJ_FILE = "mmproj-F16.gguf"

HOST = "127.0.0.1"  # never expose the server to the network by default
DEFAULT_PORT = 8080

# Memory planning constants (GB).
VRAM_RESERVE_GB = 0.6         # left free for the desktop / driver
COMPUTE_BUFFER_GB = 0.5       # llama.cpp compute buffers
HEADROOM_GB = 0.5             # safety margin
RAM_USABLE_FRACTION = 0.72    # share of system RAM we allow the model to use
MIN_CUDA_VRAM_GB = 3.8        # below this, prefer Vulkan
FULL_OFFLOAD = 99


@dataclass(frozen=True)
class Model:
    file: str             # file name inside models/
    label: str            # human-readable name (ASCII only: it is written into .bat files)
    purpose: str
    tier: str             # "low" (~16 GB RAM, iGPU) or "high" (NVIDIA GPU, 32 GB RAM)
    n_layers: int         # approximate layer count, only used to size partial GPU offload
    kv_gb_per_4k: float   # approximate KV cache size per 4096 tokens with q8_0 cache
    ctx: int              # default context window
    bat_name: str         # file name (without .bat) of the generated manual launcher
    bat_backend: str      # backend used by the manual launcher: "cuda" or "vulkan"
    bat_ngl: int          # fixed -ngl used by the manual launcher
    vulkan_ngl: int       # -ngl used by the smart launcher on Vulkan (free VRAM is unknown there)
    mmproj: bool = False  # needs the multimodal projector file


# bat_ngl values for CUDA models are sized for an 8 GB card. Layer counts and KV sizes are
# approximations: they only matter when a model does NOT fully fit in VRAM.
CATALOG: tuple[Model, ...] = (
    Model("NVIDIA-Nemotron3-Nano-4B-Q4_K_M.gguf",
          "Nemotron-3 Nano 4B (Q4_K_M)",
          "Fast general assistant, low memory footprint",
          "low", 42, 0.10, 4096, "01_low_spec_nemotron_4b", "vulkan", 32, 32),
    Model("dolphin3.0-llama3.1-8b-q4_k_m.gguf",
          "Dolphin 3.0 Llama 3.1 8B (Q4_K_M)",
          "General chat and less restrictive instruction following",
          "low", 32, 0.27, 4096, "02_low_spec_dolphin_8b_uncensored", "vulkan", 16, 16),
    Model("qwen2.5-coder-7b-instruct-q6_k.gguf",
          "Qwen 2.5 Coder 7B (Q6_K)",
          "Compact coding, scripting, and debugging",
          "low", 28, 0.12, 8192, "03_low_spec_qwen_coder_7b", "vulkan", 16, 16),
    Model("qwen2.5-coder-14b-instruct-q4_k_m.gguf",
          "Qwen 2.5 Coder 14B Instruct (Q4_K_M)",
          "Strong coding, architecture, and refactoring",
          "high", 48, 0.40, 8192, "04_high_spec_qwen_coder_14b", "cuda", 32, 16),
    Model("Qwen2.5-Coder-14B-Instruct-abliterated-Q4_K_M.gguf",
          "Qwen 2.5 Coder 14B Abliterated (Q4_K_M)",
          "Coding and technical tasks with fewer refusal filters",
          "high", 48, 0.40, 8192, "05_high_spec_qwen_coder_14b_uncensored", "cuda", 32, 16),
    Model("dspark-Inkling-2-Mini-Q8_0.gguf",
          "Inkling-2 Mini Vision (Q8_0)",
          "Lightweight vision + text model (multimodal)",
          "high", 32, 0.10, 4096, "06_high_spec_inkling_2_mini_vision", "cuda", 99, 99,
          mmproj=True),
    Model("dolphin-mistral-24b-venice-edition-q4_k_m.gguf",
          "Dolphin Mistral 24B Venice (Q4_K_M)",
          "Heavy reasoning, writing, and open chat (high memory)",
          "high", 40, 0.34, 4096, "07_high_spec_dolphin_24b_uncensored", "cuda", 18, 12),
)


# --------------------------------------------------------------------------------------
# Hardware detection
# --------------------------------------------------------------------------------------
class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def get_system_ram_gb() -> float:
    if os.name == "nt":
        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(stat)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):  # type: ignore[attr-defined]
            return stat.ullTotalPhys / (1024 ** 3)
    else:
        try:
            with open("/proc/meminfo", encoding="ascii") as fh:
                for line in fh:
                    if line.startswith("MemTotal:"):
                        return int(line.split()[1]) / (1024 ** 2)
        except (OSError, ValueError):
            pass
    return 16.0


def detect_nvidia_gpu() -> tuple[str | None, float]:
    """Return (name, vram_gb) of the NVIDIA GPU with the most VRAM, or (None, 0.0)."""
    exes = ["nvidia-smi"]
    if os.name == "nt":
        exes += [
            r"C:\Windows\System32\nvidia-smi.exe",
            r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe",
        ]
    for exe in exes:
        try:
            proc = subprocess.run(
                [exe, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=5,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        if proc.returncode != 0:
            continue
        best_name, best_vram = None, 0.0
        for line in proc.stdout.strip().splitlines():
            parts = [p.strip() for p in line.rsplit(",", 1)]
            if len(parts) != 2:
                continue
            try:
                vram = float(parts[1]) / 1024.0
            except ValueError:
                continue
            if vram > best_vram:
                best_name, best_vram = parts[0], vram
        if best_name:
            return best_name, best_vram
    return None, 0.0


def detect_gpu_names() -> list[str]:
    """All video adapters reported by Windows (display only; no VRAM info)."""
    if os.name != "nt":
        return []
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "(Get-CimInstance Win32_VideoController).Name"],
            capture_output=True, text=True, timeout=8,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0:
        return []
    return [line.strip() for line in proc.stdout.splitlines() if line.strip()]


def pick_backend(forced: str, vram_gb: float) -> tuple[str, Path]:
    cuda_exe = BIN_DIRS["cuda"] / SERVER_NAME
    vulkan_exe = BIN_DIRS["vulkan"] / SERVER_NAME

    if forced in BIN_DIRS:
        exe = BIN_DIRS[forced] / SERVER_NAME
        if not exe.is_file():
            raise FileNotFoundError(f"Requested backend '{forced}' not found: {exe}")
        return forced, exe

    if vram_gb >= MIN_CUDA_VRAM_GB and cuda_exe.is_file():
        return "cuda", cuda_exe
    if vulkan_exe.is_file():
        return "vulkan", vulkan_exe
    if cuda_exe.is_file():
        return "cuda", cuda_exe
    raise FileNotFoundError(f"No {SERVER_NAME} found in bin\\cuda or bin\\vulkan.")


# --------------------------------------------------------------------------------------
# Planning: which models fit, and how many layers go to the GPU
# --------------------------------------------------------------------------------------
@dataclass
class Plan:
    model: Model
    path: Path
    mmproj_path: Path | None
    size_gb: float
    ctx: int
    ngl: int
    status: str   # "gpu", "partial", "cpu" or "unavailable"
    note: str


def gb(path: Path) -> float:
    return path.stat().st_size / (1024 ** 3)


def choose_ngl(m: Model, backend: str, size_gb: float, mmproj_gb: float, kv_gb: float,
               vram_gb: float, override: int | None) -> int:
    """How many layers to offload to the GPU."""
    if override is not None:
        return override
    if backend == "vulkan":
        # Vulkan cannot report free VRAM (iGPUs share system RAM), so use the tuned default.
        return m.vulkan_ngl

    budget = vram_gb - VRAM_RESERVE_GB
    if size_gb + mmproj_gb + kv_gb + COMPUTE_BUFFER_GB <= budget:
        return FULL_OFFLOAD
    available = budget - kv_gb - COMPUTE_BUFFER_GB - mmproj_gb
    if available <= 0:
        return 0
    per_layer = size_gb / m.n_layers
    return max(0, min(m.n_layers, int(available / per_layer)))


def describe_offload(m: Model, backend: str, ngl: int) -> tuple[str, str]:
    if ngl <= 0:
        return "cpu", "CPU only (slow)"
    if ngl >= m.n_layers:
        return "gpu", f"all layers on the GPU ({backend})"
    return "partial", f"~{ngl}/{m.n_layers} layers on the GPU ({backend}), rest in RAM"


def build_plans(backend: str, vram_gb: float, ram_gb: float,
                ctx_override: int | None, ngl_override: int | None) -> list[Plan]:
    plans: list[Plan] = []
    if not MODELS_DIR.is_dir():
        return plans

    vram_budget = max(0.0, vram_gb - VRAM_RESERVE_GB) if backend == "cuda" else 0.0
    capacity = vram_budget + ram_gb * RAM_USABLE_FRACTION

    for m in CATALOG:
        path = MODELS_DIR / m.file
        if not path.is_file():
            continue
        size = gb(path)
        ctx = ctx_override or m.ctx

        mm_path: Path | None = None
        mm_size = 0.0
        if m.mmproj:
            mm_path = MODELS_DIR / MMPROJ_FILE
            if not mm_path.is_file():
                plans.append(Plan(m, path, None, size, ctx, 0, "unavailable",
                                  f"missing models\\{MMPROJ_FILE}"))
                continue
            mm_size = gb(mm_path)

        kv = m.kv_gb_per_4k * ctx / 4096
        need = size + mm_size + kv + COMPUTE_BUFFER_GB + HEADROOM_GB
        if need > capacity:
            plans.append(Plan(m, path, mm_path, size, ctx, 0, "unavailable",
                              f"needs ~{need:.1f} GB, only ~{capacity:.1f} GB usable"))
            continue

        ngl = choose_ngl(m, backend, size, mm_size, kv, vram_gb, ngl_override)
        status, note = describe_offload(m, backend, ngl)
        plans.append(Plan(m, path, mm_path, size, ctx, ngl, status, note))
    return plans


# --------------------------------------------------------------------------------------
# Running the server
# --------------------------------------------------------------------------------------
def find_free_port(start: int) -> int:
    for port in range(start, start + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((HOST, port))
            except OSError:
                continue
            return port
    raise OSError(f"No free port found in {start}-{start + 49}")


def build_command(exe: Path, plan: Plan, port: int) -> list[str]:
    cmd = [str(exe), "-m", str(plan.path)]
    if plan.mmproj_path is not None:
        cmd += ["--mmproj", str(plan.mmproj_path)]
    cmd += [
        "-ngl", str(plan.ngl),
        "-c", str(plan.ctx),
        "-ctk", "q8_0", "-ctv", "q8_0",
        "-fa", "on",
        "--host", HOST,
        "--port", str(port),
    ]
    return cmd


def open_browser_when_ready(port: int, stop: threading.Event, timeout_s: int = 240) -> None:
    """Poll /health (it answers 503 while the model loads) and open the Web UI once ready."""
    url = f"http://{HOST}:{port}"
    for _ in range(timeout_s):
        if stop.is_set():
            return
        try:
            with urllib.request.urlopen(f"{url}/health", timeout=2) as resp:
                if resp.status == 200:
                    webbrowser.open(url)
                    return
        except Exception:
            pass
        stop.wait(1.0)


def run_server(exe: Path, plan: Plan, port: int, open_browser: bool) -> int:
    cmd = build_command(exe, plan, port)
    print(f"\nStarting {plan.model.label}")
    print(f"  {plan.note}, context {plan.ctx}")
    print(f"  Web UI: http://{HOST}:{port}  (opens automatically when the model has loaded)")
    print(f"  Command: {subprocess.list2cmdline(cmd)}")
    print("  Press Ctrl+C to stop the server.\n")

    stop = threading.Event()
    if open_browser:
        threading.Thread(target=open_browser_when_ready, args=(port, stop), daemon=True).start()

    try:
        proc = subprocess.Popen(cmd, cwd=str(exe.parent))
    except OSError as exc:
        print(f"[ERROR] Could not start the server: {exc}")
        return 1
    try:
        return proc.wait()
    except KeyboardInterrupt:
        print("\nStopping server...")
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
        return 0
    finally:
        stop.set()


# --------------------------------------------------------------------------------------
# Manual launchers (.bat) generated from the catalog
# --------------------------------------------------------------------------------------
BAT_TEMPLATE = r"""@echo off
REM ------------------------------------------------------------------
REM AUTO-GENERATED by launchers\py\smart_launch.py --generate-bats
REM Do not edit by hand: change the catalog in smart_launch.py instead.
REM Model: @@LABEL@@
REM ------------------------------------------------------------------
cd /d "%~dp0..\.."

if not exist "bin\@@BACKEND@@\llama-server.exe" (
    echo [!] Missing bin\@@BACKEND@@\llama-server.exe
    pause
    exit /b 1
)
if not exist "models\@@FILE@@" (
    echo [!] Missing models\@@FILE@@
    pause
    exit /b 1
)
@@MMPROJ_CHECK@@
REM Open the browser only once the server answers /health (large models load slowly from USB).
start "" /min powershell -NoProfile -WindowStyle Hidden -Command "for ($i=0; $i -lt 180; $i++) { try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 http://127.0.0.1:8080/health | Out-Null; Start-Process http://127.0.0.1:8080; break } catch { Start-Sleep -Seconds 1 } }"

echo Starting @@LABEL@@ on http://127.0.0.1:8080
echo Press Ctrl+C to stop the server.
echo.
bin\@@BACKEND@@\llama-server.exe -m models\@@FILE@@ @@MMPROJ_ARG@@-ngl @@NGL@@ -c @@CTX@@ -ctk q8_0 -ctv q8_0 -fa on --host 127.0.0.1 --port 8080
pause
"""

MMPROJ_CHECK = r"""if not exist "models\@@MMPROJ@@" (
    echo [!] Missing models\@@MMPROJ@@
    pause
    exit /b 1
)
"""


def render_bat(m: Model) -> str:
    text = BAT_TEMPLATE
    check = MMPROJ_CHECK.replace("@@MMPROJ@@", MMPROJ_FILE) if m.mmproj else ""
    mm_arg = f"--mmproj models\\{MMPROJ_FILE} " if m.mmproj else ""
    for key, value in {
        "@@MMPROJ_CHECK@@": check,
        "@@MMPROJ_ARG@@": mm_arg,
        "@@LABEL@@": m.label,
        "@@BACKEND@@": m.bat_backend,
        "@@FILE@@": m.file,
        "@@NGL@@": str(m.bat_ngl),
        "@@CTX@@": str(m.ctx),
    }.items():
        text = text.replace(key, value)
    return text


def generate_bats() -> int:
    BAT_DIR.mkdir(parents=True, exist_ok=True)
    for m in CATALOG:
        target = BAT_DIR / f"{m.bat_name}.bat"
        content = render_bat(m).replace("\r\n", "\n").replace("\n", "\r\n")
        with open(target, "w", encoding="ascii", newline="") as fh:  # batch files need CRLF
            fh.write(content)
        print(f"[OK] {target.relative_to(BASE_DIR)}")
    return 0


# --------------------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------------------
def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Portable Offline AI - hardware-aware launcher")
    p.add_argument("--backend", choices=["auto", "cuda", "vulkan"], default="auto",
                   help="force a backend instead of auto-detecting it")
    p.add_argument("--model", help="start a model without the menu (match on file or label)")
    p.add_argument("--ngl", type=int, help="override the number of GPU layers")
    p.add_argument("--ctx", type=int, help="override the context size")
    p.add_argument("--port", type=int, default=DEFAULT_PORT, help="preferred port (default 8080)")
    p.add_argument("--no-browser", action="store_true", help="do not open the Web UI")
    p.add_argument("--list", action="store_true", help="show detected hardware and models, then exit")
    p.add_argument("--generate-bats", action="store_true",
                   help="regenerate launchers\\bat\\*.bat from the catalog, then exit")
    return p.parse_args(argv)


def print_report(ram_gb: float, gpu_name: str | None, vram_gb: float,
                 backend: str, exe: Path, plans: list[Plan]) -> list[Plan]:
    print("=================================================================")
    print("        PORTABLE OFFLINE AI - HARDWARE & MODEL DETECTOR")
    print("=================================================================")
    print(f"System RAM : {ram_gb:.1f} GB")
    adapters = detect_gpu_names()
    if adapters:
        print(f"Adapters   : {', '.join(adapters)}")
    if gpu_name:
        print(f"NVIDIA GPU : {gpu_name} ({vram_gb:.1f} GB VRAM)")
    else:
        print("NVIDIA GPU : not detected (Vulkan / shared memory)")
    print(f"Backend    : {backend.upper()} -> {exe.relative_to(BASE_DIR)}")
    if backend == "cuda" and not gpu_name:
        print("[!] CUDA backend selected but no NVIDIA GPU was detected; "
              "try --backend vulkan if it fails to start.")
    print("-----------------------------------------------------------------")

    selectable = [p for p in plans if p.status != "unavailable"]
    for idx, plan in enumerate(selectable, start=1):
        print(f"  [{idx}] {plan.model.label} ({plan.size_gb:.2f} GB, ctx {plan.ctx})")
        print(f"      Use : {plan.model.purpose}")
        print(f"      Plan: {plan.note}")
    skipped = [p for p in plans if p.status == "unavailable"]
    if skipped:
        print("\n  Not available on this machine:")
        for plan in skipped:
            print(f"   [--] {plan.model.label}: {plan.note}")
    return selectable


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.generate_bats:
        return generate_bats()

    ram_gb = get_system_ram_gb()
    gpu_name, vram_gb = detect_nvidia_gpu()
    try:
        backend, exe = pick_backend(args.backend, vram_gb)
    except FileNotFoundError as exc:
        print(f"[ERROR] {exc}")
        return 1

    plans = build_plans(backend, vram_gb, ram_gb, args.ctx, args.ngl)
    if sys.stdout.isatty() and not args.list and not args.model:
        os.system("cls" if os.name == "nt" else "clear")
    selectable = print_report(ram_gb, gpu_name, vram_gb, backend, exe, plans)
    if args.list:
        return 0

    if not selectable:
        print("\n[!] No usable models found. Put .gguf files from the catalog into 'models\\'.")
        print("    Tip: a small model such as Nemotron-3 Nano 4B runs almost anywhere.")
        return 1

    if args.model:
        wanted = args.model.lower()
        matches = [p for p in selectable
                   if wanted in p.model.file.lower() or wanted in p.model.label.lower()]
        if not matches:
            print(f"\n[!] No available model matches '{args.model}'.")
            return 1
        selected = matches[0]
    else:
        print("  [0] Exit")
        print("=================================================================")
        try:
            choice = input("Select a model number and press Enter: ").strip()
        except (EOFError, KeyboardInterrupt):
            return 0
        if choice == "0":
            return 0
        if not choice.isdigit() or not 1 <= int(choice) <= len(selectable):
            print("[!] Invalid selection.")
            return 1
        selected = selectable[int(choice) - 1]

    try:
        port = find_free_port(args.port)
    except OSError as exc:
        print(f"[ERROR] {exc}")
        return 1
    if port != args.port:
        print(f"[i] Port {args.port} is busy, using {port}. "
              f"For web_chat.py: set LLAMA_URL=http://{HOST}:{port}")

    return run_server(exe, selected, port, open_browser=not args.no_browser)


if __name__ == "__main__":
    sys.exit(main())
