# FreeLLMRouter

A zero-dependency, self-hosted **OpenAI & Anthropic-compatible `/v1` Free LLM Gateway** inspired by `freellmapi` — featuring **Smart Routing**, **Automatic Failover**, an **Authenticated Encrypted Key Vault**, and a **Live Web Dashboard**.

## Features
- **OpenAI & Anthropic Compatible**: Supports `/v1/chat/completions`, `/v1/models`, and `/v1/messages` (works with **Claude Code**, **Cursor**, **Continue**, **OpenAI SDK**, and `curl`).
- **8 Free-Tier Providers Built-In**: `groq`, `cerebras`, `gemini`, `cohere`, `openrouter`, `nvidia`, `mistral`, and local `ollama`.
- **Smart Routing & Automatic Failover**: Automatically switches to the next healthy provider on `429` rate limits or `5xx` errors, and falls back across models on `404`.
- **Encrypted Key Vault**: API keys are encrypted at rest (`PBKDF2-HMAC-SHA256` + `SHA256-CTR` + `HMAC-SHA256`) in `~/.freellmrouter/vault.json`.
- **Live Web Dashboard**: Open `http://127.0.0.1:8080/` to monitor provider health, latency, failover counts, and test prompts.

---

## Installation

### Linux / macOS
```bash
git clone https://github.com/parjapatuishant-lgtm/freellmrouter.git
cd freellmrouter
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

### Windows (PowerShell)
```powershell
git clone https://github.com/parjapatuishant-lgtm/freellmrouter.git
cd freellmrouter
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
```

---

## CLI Commands

```bash
# List all supported providers & default models
freellmrouter providers

# Add free API keys (stored encrypted in ~/.freellmrouter/vault.json)
freellmrouter add-key groq YOUR_GROQ_KEY
freellmrouter add-key gemini YOUR_GEMINI_KEY
freellmrouter add-key cerebras YOUR_CEREBRAS_KEY

# Check configured providers
freellmrouter list-keys

# Remove a key
freellmrouter remove-key groq

# Start the gateway & dashboard
freellmrouter serve --port 8080
```

Open **http://127.0.0.1:8080/** in your browser for the Live Dashboard.

---

## Use with Claude Code (`claude` CLI)

### Linux / macOS
```bash
export ANTHROPIC_BASE_URL="http://127.0.0.1:8080"
export ANTHROPIC_AUTH_TOKEN="local"
claude
```

### Windows (PowerShell)
```powershell
$env:ANTHROPIC_BASE_URL="http://127.0.0.1:8080"
$env:ANTHROPIC_AUTH_TOKEN="local"
claude
```

---

## Use with `curl` & Python OpenAI SDK

### `curl`
```bash
curl http://127.0.0.1:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"auto","messages":[{"role":"user","content":"Hello!"}]}'
```

### Python (`openai` SDK)
```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:8080/v1", api_key="local")
res = client.chat.completions.create(
    model="auto",
    messages=[{"role": "user", "content": "Explain DNS in 2 lines"}],
)
print(res.choices[0].message.content)
```

---

## Run Without Installing (`.pyz` from Releases)
Download `freellmrouter.pyz` from [GitHub Releases](https://github.com/parjapatuishant-lgtm/freellmrouter/releases/latest) and run directly on **Windows**, **Linux**, or **macOS**:
```bash
python3 freellmrouter.pyz serve --port 8080   # Windows: python freellmrouter.pyz serve --port 8080
```

## Update Existing Clone
```bash
cd freellmrouter
git pull origin main
freellmrouter serve --port 8080
```
