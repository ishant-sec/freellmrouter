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
- **3-Pane Playground**: Chat interface with System Prompt, sampling controls, and automatic browser `localStorage` chat history.
- **Analytics & 2026 Wrapped**: Requests, success rate, input/output tokens, P95 latency, Avg TTFT, error breakdowns, and estimated API savings.
- **Auto-Update & Desktop Mode**: Launches in an app window (`desktop` command) and automatically pulls & hot-reloads updates from GitHub.

## Quick Start

```bash
git clone https://github.com/parjapatuishant-lgtm/freellmrouter.git
cd freellmrouter

# Launch as a Desktop App (auto-updates on startup)
python3 -m freellmrouter desktop --port 8080

# Or start the HTTP server only
python3 -m freellmrouter serve --port 8080
```

### Windows (PowerShell)

```powershell
git clone https://github.com/parjapatuishant-lgtm/freellmrouter.git
cd freellmrouter
python -m freellmrouter desktop --port 8080
```

## CLI Commands

```bash
python3 -m freellmrouter desktop --port 8080   # Open Desktop App window
python3 -m freellmrouter serve --port 8080     # Start /v1 gateway server
python3 -m freellmrouter add-key groq gsk_...  # Save encrypted API key
python3 -m freellmrouter list-keys             # Show configured providers
python3 -m freellmrouter providers             # List provider endpoints
python3 -m freellmrouter update                # Pull latest updates
```

## Community & Docs

- [Contributing Guide](./CONTRIBUTING.md)
- [Code of Conduct](./CODE_OF_CONDUCT.md)
- [Security Policy](./SECURITY.md)
- [MIT License](./LICENSE)
