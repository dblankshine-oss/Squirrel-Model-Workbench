# Changelog

All notable changes to Squirrel Labs Model Workbench are documented in this file.

## [0.3.0] — Experimental Preview (First Public Open-Source Release)
* Added portable `config.json` loading (`config.example.json`) and environment overrides (`SQUIRREL_UI_PORT`, `SQUIRREL_LLAMA_PORT`, `SQUIRREL_MODELS_DIR`, `SQUIRREL_RUNTIMES_DIR`).
* Added `GET /config` so the browser interface dynamically displays configured ports and default model folder.
* Removed all machine-specific paths and private laboratory identifiers; added `profiles.example.json` and `requirements.txt`.
* Added portable `Install_Dependencies.bat`, `Start_Workbench.bat`, and `Stop_Workbench.bat` with clear startup and port-in-use error messages.
* Added public repository documentation (`README.md`, `INSTALL.md`, `CHANGELOG.md`, `SECURITY.md`, `THIRD_PARTY_NOTICES.md`, `.gitignore`, proposed `LICENSE`).

## [0.2.4] — Stop Generation & Native Reasoning Effort
* Added **Stop Generation** button (`POST /cancel`) to cancel active inference without unloading the loaded model, preserving partial output and marking it as owner-cancelled.
* Ensured **Clear** cancels any active generation before clearing chat state.
* Added native `reasoning_effort` (`low`) pass-through via `chat_template_kwargs`.

## [0.2.3] — Configuration Synchronization & Dialog Fixes
* Distinguished **Currently Running Configuration**, **Proposed Configuration (Next Launch)**, and **Actual Parameters Submitted**.
* Added automatic form synchronization to active server state on page load plus manual **Sync Form**.
* Normalized Windows drive-root paths in `tkinter` file dialogs and switched to `pythonw.exe` when available.

## [0.2.2] — Inline Reasoning Display & Copy Controls
* Replaced the separate reasoning box with inline reasoning inside the main conversation stream (`Inline`, `Collapsed`, `Hidden` modes).
* Added **Copy Complete Response** and **Copy Conversation** buttons.

## [0.2.1] — Thinking Controls & Truncation Diagnostics
* Added `presence_penalty` and `chat_template_kwargs.enable_thinking` support.
* Captured and surfaced `finish_reason` and explicit truncation notices when `max_tokens` is reached during reasoning.

## [0.2.0] — Multi-Runtime & Instrument Panel Enhancement
* Added automatic `llama-server.exe` version/build/CUDA DLL detection, saved launch profiles, KV cache/batch/flash-attention/sampling controls, native Windows file dialogs, dual live Canvas telemetry graphs (including SSD Read/Write), offline Markdown rendering, side-by-side run comparison, JSON/CSV/Markdown export, and port conflict protection.

## [0.1.0] — Initial Prototype
* Basic Python HTTP server, `llama-server.exe` launcher, streaming chat, `nvidia-smi` / `psutil` telemetry, `results.jsonl` logging, and 360-repository discovery catalog.
