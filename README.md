# FreeLLMRouter

> Zero-dependency Python OpenAI & Anthropic-compatible `/v1` AI Gateway — 58 providers, 110+ free models, smart failover, encrypted local vault, 23 coding agents, and live analytics.

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)

## Highlights

- **Unified `/v1` Gateway**: Drop-in OpenAI (`/v1/chat/completions`, `/v1/models`) and Anthropic (`/v1/messages`) compatible local router.
- **58 Providers & Custom Endpoints**: Groq, Cerebras, Google Gemini, SambaNova, OpenRouter `:free`, NVIDIA NIM, HuggingFace, Mistral, Together, DeepSeek, GitHub Models, Ollama, plus **`+ Custom Endpoint`** for any OpenAI-compatible server (vLLM, LM Studio, LiteLLM).
- **110+ Live-Scored Models**: Automatic routing strategies (`Fastest`, `Most reliable`, `Balanced`, `Smartest`, `Manual`), monthly token budget tracking, and `+109 with no published quota` catalog.
- **Encrypted Key Vault**: Keys are encrypted locally using PBKDF2-HMAC-SHA256 + SHA256-CTR + HMAC (`~/.freellmrouter/vault.json`) with multi-key rotation.
- **23 Coding Agents**: One-click setup & live testing for Claude Code, Cline, OpenCode, Codex CLI, Continue, Aider, Goose, Qwen Code, Roo Code, Cursor, Windsurf, Zed AI, and more.
- **3-Pane Playground & Live Streaming**: Real token-by-token SSE streaming, System Prompt, sampling controls, and automatic browser `localStorage` chat history.
- **Unified Gateway Key (`sk-flr-...`)**: Optional master API key to safely expose your gateway over Wi-Fi / LAN (`--host 0.0.0.0`).
- **Analytics & 2026 Wrapped**: Requests, success rate, input/output tokens, P95 latency, Avg TTFT, error breakdowns, and estimated API savings.
- **Auto-Update & Desktop Mode**: Launches in an app window (`desktop` command) and automatically pulls & hot-reloads updates from GitHub.

## Quick Start

### Windows (CMD / PowerShell)

```powershell
git clone https://github.com/parjapatuishant-lgtm/freellmrouter.git
cd freellmrouter
python -m freellmrouter desktop --port 8080
```
*(Or double-click `FreeLLMRouter.bat` in the folder!)*

### Linux / macOS

```bash
git clone https://github.com/parjapatuishant-lgtm/freellmrouter.git
cd freellmrouter
python3 -m freellmrouter desktop --port 8080
```
*(Or run `./launch.sh`.)*

## All Verified Commands

> **Note:** On **Windows**, use `python -m freellmrouter ...`. On **Linux / macOS**, use `python3 -m freellmrouter ...`. (Do not put a space in `--port 8080`.)

### Windows (`python`)

```powershell
python -m freellmrouter desktop --port 8080      # Open Desktop App window
python -m freellmrouter serve --port 8080        # Start /v1 gateway server
python -m freellmrouter doctor                   # Live-test all saved API keys & balance
python -m freellmrouter agents                   # List all 23 supported coding agents
python -m freellmrouter connect claude           # Show exact setup steps for an agent
python -m freellmrouter gateway-key generate     # Create Unified Gateway Key (sk-flr-...)
python -m freellmrouter add-key groq gsk_...     # Save encrypted API key
python -m freellmrouter list-keys                # Show configured providers
python -m freellmrouter providers                # List provider endpoints
python -m freellmrouter update                   # Pull latest updates from GitHub
```

### Linux / macOS (`python3`)

```bash
python3 -m freellmrouter desktop --port 8080     # Open Desktop App window
python3 -m freellmrouter serve --port 8080       # Start /v1 gateway server
python3 -m freellmrouter doctor                  # Live-test all saved API keys & balance
python3 -m freellmrouter agents                  # List all 23 supported coding agents
python3 -m freellmrouter connect claude          # Show exact setup steps for an agent
python3 -m freellmrouter gateway-key generate    # Create Unified Gateway Key (sk-flr-...)
python3 -m freellmrouter add-key groq gsk_...    # Save encrypted API key
python3 -m freellmrouter list-keys               # Show configured providers
python3 -m freellmrouter providers               # List provider endpoints
python3 -m freellmrouter update                  # Pull latest updates from GitHub
```

## Community & Docs

- [Contributing Guide](./CONTRIBUTING.md)
- [Code of Conduct](./CODE_OF_CONDUCT.md)
- [Security Policy](./SECURITY.md)
- [MIT License](./LICENSE)
