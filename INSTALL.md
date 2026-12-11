# Installation Guide (Windows)

## Prerequisites

1. **Windows 11 x64** (Windows 10 x64 may work but is untested).
2. **Python 3.9 or newer** (tested on Python `3.13.15`). Download from [python.org](https://www.python.org/downloads/) and ensure **"Add python.exe to PATH"** is checked.
3. **A Windows `llama.cpp` runtime (`llama-server.exe`)**:
   * Download a Windows x64 build from [ggml-org/llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases) (e.g., `llama-bXXXX-bin-win-cuda-13.5-x64.zip` plus the matching `cudart-llama-bin-win-cuda-13.5-x64.zip` for NVIDIA GPUs).
   * Extract **both** archives into the same folder, for example:
     `.\runtimes\llama.cpp-cuda\`
4. **Local GGUF model files** (`.gguf`) stored in any folder on your computer.
5. *(Optional)* **NVIDIA GPU driver** with `nvidia-smi` on `PATH` for live GPU/VRAM/temperature/power telemetry.

## Step-by-Step Setup

1. **Clone or extract** this repository to a normal folder (do **not** run `.bat` files from inside a Windows Explorer ZIP preview).
2. **Install optional system telemetry (`psutil`):**
   * Double-click `Install_Dependencies.bat`, or run:
     ```powershell
     py -3 -m pip install -r requirements.txt
     ```
3. **Configure defaults (optional):**
   * Copy `config.example.json` to `config.json`.
   * Edit `ui_port`, `default_llama_port`, `models_dir`, and `runtimes_dir` as needed:
     ```json
     {
       "ui_host": "127.0.0.1",
       "ui_port": 8795,
       "default_llama_port": 8797,
       "models_dir": "C:\\AI\\Models",
       "runtimes_dir": "./runtimes",
       "auto_open_browser": true
     }
     ```
   * Environment variable overrides are also supported: `SQUIRREL_UI_PORT`, `SQUIRREL_LLAMA_PORT`, `SQUIRREL_MODELS_DIR`, and `SQUIRREL_RUNTIMES_DIR`.
4. **Launch the Workbench:**
   * Double-click `Start_Workbench.bat` (or run `py -3 workbench.py` in PowerShell).
   * Pass `--no-browser` if you do not want the browser to open automatically.
5. **Stop the Workbench:**
   * Click **Shutdown** in the top-right header, or double-click `Stop_Workbench.bat`.
