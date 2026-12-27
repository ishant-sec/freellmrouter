# Contributing to FreeLLMRouter

Thank you for helping improve **FreeLLMRouter**! We welcome bug reports, new provider definitions, coding agent presets, and UI/router enhancements.

## Development Setup

FreeLLMRouter uses **zero external runtime dependencies** (Python 3.10+ standard library only).

```bash
git clone https://github.com/parjapatuishant-lgtm/freellmrouter.git
cd freellmrouter
python3 -m unittest discover -s tests -v
```

To launch the local Desktop App UI while developing:

```bash
python3 -m freellmrouter desktop --port 8080 --no-auto-update
```

## Project Structure

- `freellmrouter/providers.py` — Provider registry (`PROVIDERS`) and `NO_QUOTA_MODELS` catalog.
- `freellmrouter/router.py` — `SmartRouter` failover chain, scoring, cooldowns, and custom endpoints.
- `freellmrouter/server.py` — HTTP `/v1` OpenAI & Anthropic gateway + 5-tab dashboard UI.
- `freellmrouter/vault.py` — Local PBKDF2 + SHA256-CTR + HMAC encrypted key vault.
- `freellmrouter/updater.py` — Background self-update & hot-reload helper.
- `freellmrouter/cli.py` — CLI entrypoints (`serve`, `desktop`, `update`, `add-key`).

## Adding a Provider or Model

1. Add a `ProviderConfig` entry in `freellmrouter/providers.py`.
2. Keep `requires_key=True` unless the endpoint runs locally without credentials.
3. Run `python3 -m unittest discover -s tests -v` to verify `list_models` and `health_snapshot`.

## Adding a Coding Agent

1. Add an entry to the `AGENTS` array in `freellmrouter/server.py` with an inline SVG icon, category tag, description, and `unix` / `win` setup commands.
2. Verify it renders cleanly and passes **`▶ Test`** in the **Agents** tab.

## Reporting Bugs

Please open a GitHub issue with:
- Your OS (Linux, macOS, or Windows) and Python version (`python3 --version`).
- Steps to reproduce and any terminal/browser console error.
- Never paste real API keys or `~/.freellmrouter/vault.json` contents.

## Pull Request Guidelines

- Keep changes focused, readable, and dependency-free.
- Ensure all unit tests pass on both Linux/macOS and Windows (avoid Unix-only `os.getuid()` calls).
- Never include real API keys or tokens in commits, tests, or screenshots.
