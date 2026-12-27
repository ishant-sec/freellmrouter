# FreeLLMRouter

A zero-dependency, self-hosted **OpenAI-compatible `/v1` Free LLM Gateway** inspired by `freellmapi` — featuring **Smart Routing**, **Automatic Failover**, an **Authenticated Encrypted Key Vault**, and a **Live Web Dashboard**.

## Features
- **Single OpenAI-Compatible `/v1` Endpoint**: Drop-in replacement for OpenAI SDK, Cursor, Claude Code, Continue, or `curl` (`http://127.0.0.1:8080/v1`).
- **8 Free-Tier Providers Built-In**: `groq`, `cerebras`, `gemini`, `cohere`, `openrouter`, `nvidia`, `mistral`, and local `ollama`.
- **Smart Routing & Automatic Failover**: If a provider returns `429` (rate limit) or `5xx`, FreeLLMRouter puts it into cooldown and transparently fails over to the next healthy provider.
- **Encrypted Key Vault**: API keys are encrypted at rest (`PBKDF2-HMAC-SHA256` + `SHA256-CTR` + `HMAC-SHA256`) in `~/.freellmrouter/vault.json`.
- **Live Web Dashboard**: Open `http://127.0.0.1:8080/` to monitor provider health, latency, failover counts, and test prompts.

## Quick Start (Linux / macOS / Windows)
```bash
git clone https://github.com/parjapatuishant-lgtm/freellmrouter.git
cd freellmrouter
python3 -m venv .venv
source .venv/bin/activate   # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e .
```

Add your free API keys (stored encrypted):
```bash
freellmrouter add-key groq YOUR_GROQ_KEY
freellmrouter add-key gemini YOUR_GEMINI_KEY
freellmrouter add-key cerebras YOUR_CEREBRAS_KEY
```

Start the gateway:
```bash
freellmrouter serve --port 8080
```

Send a request with `curl` or any OpenAI SDK:
```bash
curl http://127.0.0.1:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"auto","messages":[{"role":"user","content":"Hello!"}]}'
```

## Use with Claude Code (`claude` CLI)
FreeLLMRouter also supports the Anthropic `/v1/messages` endpoint, so you can point **Claude Code** directly at your free providers:

```bash
export ANTHROPIC_BASE_URL="http://127.0.0.1:8080"
export ANTHROPIC_AUTH_TOKEN="local"
claude
```
