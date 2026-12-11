# Squirrel Labs — Model Workbench (`v0.3.0` — Experimental Preview)

A standalone, localhost-only Windows local AI model testing and instrumentation workbench built around independent `llama.cpp` (`llama-server.exe`) runtimes.

Model Workbench is designed as a lightweight, zero-framework laboratory instrument for evaluating local GGUF models, comparing runtimes, recording repeatable benchmarks, and observing real-time hardware telemetry without modifying other AI tools or services on your machine.

![Squirrel Labs Model Workbench Interface](docs/screenshots/workbench-ui.png)

## Features

* **Independent Multi-Runtime Management:** Point to any local Windows `llama-server.exe` build (or place multiple builds inside `./runtimes/`). Automatic version, build number, commit, and CUDA DLL detection.
* **Local GGUF Discovery & Native File Picker:** Recursively scan any folder for `.gguf` models and optional `mmproj` vision projectors, or pick files directly with Windows file dialogs.
* **Reproducible Launch Profiles:** Save, load, delete, and export launch configurations (`profiles.json`) including context length, GPU layers, CPU MoE offloading (`--n-cpu-moe`), KV cache quantization (`-ctk`/`-ctv`), batch/ubatch sizes, flash attention (`-fa on`), lazy mmap loading, and arbitrary extra CLI flags.
* **Three-Way Configuration Transparency:** Clearly distinguishes **Currently Running Configuration**, **Proposed Configuration (Next Launch)**, and **Actual Parameters Submitted** on each request.
* **Conversation, Reasoning & Benchmarking:**
  * Streaming responses with offline Markdown & code rendering.
  * Inline reasoning display (`Inline`, `Collapsed`, or `Hidden`), independent of model Thinking controls (`Auto`, `Low Effort`, `On`, `Off`).
  * **Stop Generation** cancels an active request cleanly without unloading the model, preserving partial output and marking it as owner-cancelled.
  * One-click **Copy Complete Response** and **Copy Conversation**.
  * Persistent local benchmark notebook (`results.jsonl`), side-by-side run comparison, and export to JSON, CSV, or Markdown.
* **Live Hardware Telemetry (Real Measurements Only):**
  * NVIDIA GPU utilization, VRAM, temperature, and power draw via `nvidia-smi`.
  * CPU utilization, System RAM, Pagefile/Swap, and SSD Read/Write activity via optional `psutil`.
  * Dual live Canvas history graphs + live `llama-server` console logs.
  * Metrics not reported by the active server (such as occupied context or speculative decoding stats) are explicitly marked `Unavailable`, never fabricated.
* **Port Conflict Guard:** Checks whether the target inference port is already occupied before launching `llama-server.exe`.

## Verified Hardware & Runtime Compatibility

Only configurations directly demonstrated during testing are listed below:

| Component | Verified Configuration |
|---|---|
| **Operating System** | Windows 11 Home x64 (Build `10.0.26200`) |
| **CPU / RAM** | AMD Ryzen 5 2400G (4C/8T), 32 GB System RAM |
| **GPU / Driver** | NVIDIA RTX A2000 12GB (Ampere), Driver `616.92` |
| **Python** | Python `3.13.15` (stdlib + optional `psutil 7.2.2`) |
| **Inference Runtimes** | `llama.cpp` Windows x64 CUDA builds `b12224` (CUDA 13) and `b12994` (CUDA 13.5) |
| **Tested GGUF Models** | `Qwen3-4B-Instruct-2507-Q4_K_M.gguf`, `Qwen3-VL-8B-Instruct-Q4_K_M.gguf` (+ `mmproj-F16`), `Qwen3.5-9B-UD-Q4_K_XL.gguf`, `Qwen4-9B-Preview.gguf` |

Other Windows 10/11 x64 systems, Python 3.9+ installations, and `llama.cpp` builds may work but have not been independently verified in this release.

## Supported Model Formats

* **GGUF** (`.gguf`, single-file and multi-shard `-00001-of-XXXXX.gguf` models supported by your chosen `llama-server.exe` build).
* Optional **multimodal vision projectors** (`mmproj*.gguf`) can be passed to `llama-server.exe` via `--mmproj` (image upload in the chat UI is not yet implemented).

## Quick Start (Windows)

See [INSTALL.md](INSTALL.md) for detailed instructions.

1. **Install Python 3.9+** (with `py` launcher or `python` on `PATH`).
2. **Download a Windows `llama.cpp` release** (`llama-server.exe` + matching CUDA DLLs) from [ggml-org/llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases) and extract it into `./runtimes/<build-name>/` (or any folder you prefer).
3. *(Optional)* Double-click **`Install_Dependencies.bat`** to install `psutil` for CPU, RAM, Pagefile, and SSD telemetry.
4. *(Optional)* Copy `config.example.json` to `config.json` to customize default ports (`8795` / `8797`), `models_dir`, or `runtimes_dir`.
5. Double-click **`Start_Workbench.bat`** — your browser opens at `http://127.0.0.1:8795`.
6. When finished, click **Shutdown** in the UI header or double-click **`Stop_Workbench.bat`**.

## Known Limitations & Outstanding Validation

* **Experimental Preview (`v0.3.0`):** Validated on the reference Windows 11 development workstation; **clean-machine installation testing on a fresh Windows 10/11 system without pre-installed `psutil` has not yet been completed.**
* **No bundled binaries or weights:** You must supply your own `llama-server.exe` and `.gguf` model files.
* **Single active model at a time:** Launches one managed `llama-server.exe` (`-np 1`) to protect VRAM budgets.
* **No image upload UI:** Vision projector paths (`--mmproj`) can be passed at launch, but image attachment in chat is not implemented.
* **Plaintext local storage:** Benchmark results (`results.jsonl`) and launch profiles (`profiles.json`) are stored in unencrypted local files.
* **NVIDIA GPU telemetry only:** GPU metrics rely on `nvidia-smi`; AMD/Intel GPU telemetry is not implemented and will display as unavailable.
* **Windows-focused scripts:** Batch launchers (`.bat`) and `tkinter` file dialogs are tested on Windows 11; Linux/macOS are untested.

## Troubleshooting

* **Port already in use:** If `8795` or `8797` is occupied by another service, edit `ui_port` / `default_llama_port` in `config.json` (or set `SQUIRREL_UI_PORT` / `SQUIRREL_LLAMA_PORT`), or use the **Inference Port Override** field under *Advanced Launch & Sampling Parameters*.
* **CPU/RAM/Disk tiles show `Unavailable`:** Run `Install_Dependencies.bat` (or `py -3 -m pip install psutil`) and restart the workbench.
* **`llama-server.exe` exits immediately on start:** Check the **Server Logs** panel in Section `03`. Common causes include missing CUDA runtime DLLs (`cudart64_*.dll` / `cublas64_*.dll` not extracted alongside `llama-server.exe`), insufficient VRAM for the requested context/layers, or an older `llama.cpp` build that does not support the model's architecture.
* **Model loops inside `<think>` without delivering an answer:** Switch the **Thinking** selector next to **Send Prompt** to **Thinking: Off** or **Thinking: Low Effort**, or increase **Max Tokens**.

## License

Licensed under the [MIT License](LICENSE) (Copyright © 2026 Dennis Blankshine — Squirrel Labs). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for third-party component notices.
