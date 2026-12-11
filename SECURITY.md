# Security Policy

## Threat Model & Local-Only Design

Squirrel Labs Model Workbench is designed strictly as a **single-user, localhost-only** laboratory tool:

* **Localhost binding:** Both the Workbench interface (`127.0.0.1:8795` by default) and the managed `llama-server.exe` (`127.0.0.1:8797` by default) bind to `127.0.0.1`. Do **not** expose either port to a LAN or public network without an authenticating reverse proxy.
* **Origin enforcement:** All `POST` endpoints validate the HTTP `Origin` header against local origins only.
* **No remote telemetry or auto-downloads:** The application makes no outbound network requests and never automatically downloads models or binaries. External catalog links open only when explicitly clicked by the user.
* **Local plaintext files:** `results.jsonl`, `profiles.json`, and `config.json` are stored in plaintext in the application directory and may contain prompts, model outputs, and local file paths. They are excluded from git via `.gitignore`.
* **Executable restriction:** `/start` only accepts executables named `llama-server.exe` (or `llama-server`) and validates that selected files exist before launching.

## Reporting a Vulnerability

If you discover a security issue (such as origin bypass, command injection, or unintended network exposure), please report it privately to the repository maintainer via GitHub Security Advisories once published, rather than opening a public issue with exploit details.
