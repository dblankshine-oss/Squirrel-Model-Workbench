# Third-Party Notices

Squirrel Labs Model Workbench uses only the Python standard library by default and optionally integrates with the following third-party software (none of which are bundled in this repository):

## 1. psutil (Optional Python Package)
* **Website:** https://github.com/giampaolo/psutil
* **License:** BSD-3-Clause
* **Usage:** Optional runtime dependency (`requirements.txt`) for CPU, system RAM, pagefile/swap, and disk I/O telemetry. Installed separately by the user.

## 2. llama.cpp (External Inference Runtime — Not Bundled)
* **Website:** https://github.com/ggml-org/llama.cpp
* **License:** MIT
* **Usage:** External `llama-server.exe` binary provided separately by the user and invoked as a local subprocess over `127.0.0.1`.

## 3. NVIDIA System Management Interface (`nvidia-smi` — External Driver Tool)
* **Provider:** NVIDIA Corporation
* **Usage:** Invoked as a read-only CLI subprocess when available on `PATH` to query GPU utilization, VRAM, temperature, and power draw.

## 4. Model Discovery Catalog (`catalog.json`)
* **Contents:** Pinned metadata snapshot of 360 publicly accessible Hugging Face repository URLs, commit SHAs, and compatibility notes for local inference evaluation.
* **Rights:** Individual model repositories remain subject to their respective upstream licenses on Hugging Face. No model weights are distributed in this repository.
