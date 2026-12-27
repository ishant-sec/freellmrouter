"""OpenAI & Anthropic-compatible /v1 HTTP Server + Interactive Gateway Dashboard."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from typing import Optional

from .providers import PROVIDERS
from .router import SmartRouter

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>FreeLLMRouter — Free LLM Gateway &amp; Model Catalog</title>
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='14' fill='%23090d16'/%3E%3Ctext x='32' y='41' text-anchor='middle' font-family='monospace' font-weight='bold' font-size='26' fill='%23f97316'%3EFL%3C/text%3E%3C/svg%3E">
<style>
  :root { --bg:#090d16; --sidebar:#0d1320; --surf:#111827; --surf2:#0b101b; --border:rgba(255,255,255,0.09); --text:#f8fafc; --muted:#94a3b8; --accent:#f97316; --cyan:#22d3ee; --ok:#4ade80; --warn:#fbbf24; --bad:#f87171; }
  [data-theme="light"] { --bg:#f8fafc; --sidebar:#ffffff; --surf:#ffffff; --surf2:#f1f5f9; --border:rgba(15,23,42,0.1); --text:#0f172a; --muted:#475569; --accent:#ea580c; --cyan:#0891b2; --ok:#16a34a; --warn:#d97706; --bad:#dc2626; }
  * { box-sizing:border-box; margin:0; padding:0; }
  body { background:var(--bg); color:var(--text); font-family:Inter,system-ui,sans-serif; min-height:100vh; display:flex; }
  .sidebar { width:240px; background:var(--sidebar); border-right:1px solid var(--border); padding:22px 14px; display:flex; flex-direction:column; gap:20px; flex-shrink:0; }
  .logo { display:flex; align-items:center; gap:10px; padding:0 8px; }
  .logo-mark { width:30px; height:30px; border-radius:8px; background:var(--accent); color:#fff; display:flex; align-items:center; justify-content:center; font-weight:800; font-family:monospace; }
  .logo span { font-weight:700; font-size:1.05rem; letter-spacing:-0.01em; }
  .nav { display:flex; flex-direction:column; gap:4px; }
  .nav-btn { text-align:left; background:transparent; border:none; color:var(--muted); padding:10px 12px; border-radius:8px; font-size:0.9rem; font-weight:500; cursor:pointer; display:flex; align-items:center; gap:10px; }
  .nav-btn:hover { background:var(--surf2); color:var(--text); }
  .nav-btn.active { background:rgba(249,115,22,0.14); color:var(--accent); font-weight:600; }
  .side-foot { margin-top:auto; padding:12px; background:var(--surf2); border:1px solid var(--border); border-radius:10px; font-size:0.78rem; color:var(--muted); }
  .side-foot strong { color:var(--ok); }
  .main { flex:1; display:flex; flex-direction:column; min-width:0; }
  .topbar { height:62px; border-bottom:1px solid var(--border); padding:0 28px; display:flex; align-items:center; justify-content:space-between; gap:12px; background:var(--sidebar); }
  .endpoint-pill { font-family:monospace; font-size:0.8rem; background:var(--surf2); border:1px solid var(--border); padding:6px 12px; border-radius:999px; color:var(--cyan); }
  .top-actions { display:flex; gap:10px; align-items:center; }
  .content { padding:26px 28px; max-width:1180px; width:100%; display:flex; flex-direction:column; gap:20px; }
  .view { display:none; flex-direction:column; gap:20px; }
  .view.active { display:flex; }
  .stats { display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:14px; }
  .card { background:var(--surf); border:1px solid var(--border); border-radius:14px; padding:20px; }
  .stat-lbl { font-size:0.74rem; color:var(--muted); text-transform:uppercase; letter-spacing:0.06em; margin-bottom:6px; }
  .stat-val { font-size:1.75rem; font-weight:700; color:var(--cyan); }
  .budget-bar { height:10px; background:var(--surf2); border-radius:999px; overflow:hidden; margin:10px 0 6px; border:1px solid var(--border); }
  .budget-fill { height:100%; background:linear-gradient(90deg, var(--cyan), var(--accent)); width:2%; transition:width 0.3s; }
  .grid-cards { display:grid; grid-template-columns:repeat(auto-fill,minmax(270px,1fr)); gap:14px; }
  .prov-card { background:var(--surf); border:1px solid var(--border); border-radius:12px; padding:16px; display:flex; flex-direction:column; gap:10px; }
  .prov-head { display:flex; justify-content:space-between; align-items:center; }
  .pill { font-size:0.7rem; font-weight:700; padding:3px 8px; border-radius:999px; text-transform:uppercase; }
  .pill-healthy { background:rgba(74,222,128,0.15); color:var(--ok); }
  .pill-cooldown { background:rgba(251,191,36,0.15); color:var(--warn); }
  .pill-unconfigured { background:var(--surf2); color:var(--muted); }
  .row { display:flex; flex-wrap:wrap; gap:10px; align-items:center; }
  input, select, textarea { background:var(--surf2); border:1px solid var(--border); color:var(--text); padding:10px 12px; border-radius:8px; font-size:0.88rem; font-family:inherit; }
  input[type="text"], input[type="password"], textarea { flex:1; min-width:180px; }
  button.btn { background:var(--accent); color:#fff; border:none; padding:9px 16px; border-radius:8px; font-weight:600; cursor:pointer; font-size:0.86rem; }
  button.sec { background:var(--surf2); border:1px solid var(--border); color:var(--text); padding:8px 13px; border-radius:8px; font-weight:500; cursor:pointer; font-size:0.84rem; }
  button.del { background:rgba(248,113,113,0.14); border:none; color:var(--bad); padding:6px 10px; border-radius:6px; font-size:0.76rem; font-weight:600; cursor:pointer; }
  pre { background:var(--surf2); border:1px solid var(--border); padding:14px; border-radius:10px; overflow-x:auto; font-family:monospace; font-size:0.82rem; color:var(--text); }
  .chat-box { display:flex; flex-direction:column; gap:12px; min-height:260px; max-height:420px; overflow-y:auto; padding:14px; background:var(--surf2); border:1px solid var(--border); border-radius:12px; }
  .msg { padding:12px 14px; border-radius:10px; font-size:0.9rem; max-width:88%; white-space:pre-wrap; }
  .msg.user { align-self:flex-end; background:var(--accent); color:#fff; }
  .msg.ai { align-self:flex-start; background:var(--surf); border:1px solid var(--border); }
  .msg-meta { font-family:monospace; font-size:0.72rem; color:var(--cyan); margin-bottom:4px; }
  @media (max-width: 780px) {
    body { flex-direction:column; }
    .sidebar { width:100%; flex-direction:row; align-items:center; overflow-x:auto; padding:12px 16px; }
    .nav { flex-direction:row; }
    .side-foot { display:none; }
  }
</style>
</head>
<body>
<aside class="sidebar">
  <div class="logo">
    <div class="logo-mark">FL</div>
    <span>FreeLLMRouter</span>
  </div>
  <nav class="nav">
    <button class="nav-btn active" data-view="overview" onclick="switchView('overview', this)">📊 Overview</button>
    <button class="nav-btn" data-view="models" onclick="switchView('models', this)">🧠 Models Catalog</button>
    <button class="nav-btn" data-view="providers" onclick="switchView('providers', this)">🔑 Providers &amp; Keys</button>
    <button class="nav-btn" data-view="playground" onclick="switchView('playground', this)">💬 Playground</button>
    <button class="nav-btn" data-view="clients" onclick="switchView('clients', this)">⚡ Clients &amp; Claude</button>
  </nav>
  <div class="side-foot">
    <div>Gateway: <strong>ONLINE</strong></div>
    <div>Encrypted Vault Active</div>
  </div>
</aside>

<div class="main">
  <header class="topbar">
    <span class="endpoint-pill">Base URL: http://127.0.0.1:8080/v1</span>
    <div class="top-actions">
      <button class="sec" id="theme-btn" onclick="toggleTheme()">☀️ White</button>
      <button class="sec" onclick="refresh()">↻ Refresh</button>
    </div>
  </header>

  <div class="content">
    <!-- VIEW 1: OVERVIEW -->
    <section id="view-overview" class="view active">
      <div class="stats">
        <div class="card"><div class="stat-lbl">Active Providers</div><div class="stat-val" id="m-active">0 / 14</div></div>
        <div class="card"><div class="stat-lbl">Total Requests</div><div class="stat-val" id="m-req">0</div></div>
        <div class="card"><div class="stat-lbl">Auto Failovers</div><div class="stat-val" id="m-fail">0</div></div>
        <div class="card"><div class="stat-lbl">Tokens Routed</div><div class="stat-val" id="m-tok">0</div></div>
      </div>

      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
          <div>
            <h3>Monthly Free-Tier Token Budget</h3>
            <p style="font-size:0.84rem;color:var(--muted)">Stacked free-tier capacity across your configured providers</p>
          </div>
          <span style="font-family:monospace;font-size:0.85rem;color:var(--cyan)" id="budget-label">0 / 10,000,000+ est. tokens</span>
        </div>
        <div class="budget-bar"><div class="budget-fill" id="budget-fill"></div></div>
      </div>

      <div class="card">
        <h3 style="margin-bottom:12px">Active Provider Health</h3>
        <div class="grid-cards" id="overview-providers"></div>
      </div>
    </section>

    <!-- VIEW 2: MODELS CATALOG -->
    <section id="view-models" class="view">
      <div class="card">
        <div class="row" style="justify-content:space-between;margin-bottom:14px">
          <div><h3>Free Model Catalog</h3><p style="font-size:0.84rem;color:var(--muted)">Click any model to test it in Playground or copy its router ID</p></div>
          <input type="text" id="model-search" placeholder="Search models (gpt-oss, gemini)..." oninput="renderModels()" style="max-width:320px" />
        </div>
        <div class="grid-cards" id="models-grid"></div>
      </div>
    </section>

    <!-- VIEW 3: PROVIDERS & KEYS -->
    <section id="view-providers" class="view">
      <div class="card">
        <h3 style="margin-bottom:6px">Add API Key to Encrypted Vault</h3>
        <p style="font-size:0.84rem;color:var(--muted);margin-bottom:12px">Add multiple keys per provider for automatic key rotation on 429 rate limits.</p>
        <div class="row">
          <select id="key-provider"></select>
          <input id="key-value" type="password" placeholder="Paste API key (e.g. gsk_..., AIza..., hf_...)" />
          <button class="btn" onclick="saveKey()">+ Save Encrypted Key</button>
        </div>
        <div id="key-msg" style="font-size:0.82rem;color:var(--ok);margin-top:8px"></div>
      </div>
      <div class="grid-cards" id="providers-grid"></div>
    </section>

    <!-- VIEW 4: PLAYGROUND -->
    <section id="view-playground" class="view">
      <div class="card" style="display:flex;flex-direction:column;gap:14px">
        <div class="row" style="justify-content:space-between">
          <h3>Live AI Playground</h3>
          <select id="play-model" style="min-width:240px"><option value="auto">auto (Smart Failover)</option></select>
        </div>
        <div class="chat-box" id="chat-box">
          <div class="msg ai"><div class="msg-meta">FreeLLMRouter</div>Ask anything below — requests route through your encrypted free-tier providers with automatic failover.</div>
        </div>
        <div class="row">
          <input id="play-input" type="text" placeholder="Type a prompt and press Enter..." onkeydown="if(event.key==='Enter')sendChat()" />
          <button class="btn" onclick="sendChat()">Send &rarr;</button>
        </div>
      </div>
    </section>

    <!-- VIEW 5: CLIENTS & CLAUDE CODE -->
    <section id="view-clients" class="view">
      <div class="card">
        <h3 style="margin-bottom:8px">Claude Code (<code>claude</code> CLI)</h3>
        <pre>export ANTHROPIC_BASE_URL="http://127.0.0.1:8080"
export ANTHROPIC_AUTH_TOKEN="local"
claude</pre>
      </div>
      <div class="card">
        <h3 style="margin-bottom:8px">Python OpenAI SDK</h3>
        <pre>from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:8080/v1", api_key="local")
res = client.chat.completions.create(
    model="auto",
    messages=[{"role": "user", "content": "Hello!"}],
)
print(res.choices[0].message.content)</pre>
      </div>
      <div class="card">
        <h3 style="margin-bottom:8px">cURL (Streaming SSE)</h3>
        <pre>curl http://127.0.0.1:8080/v1/chat/completions \\
  -H "Content-Type: application/json" \\
  -d '{"model":"auto","stream":true,"messages":[{"role":"user","content":"Hi!"}]}'</pre>
      </div>
    </section>
  </div>
</div>

<script>
let cachedData = null;

function toggleTheme() {
  const cur = document.documentElement.getAttribute('data-theme') || 'dark';
  const next = cur === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', next);
  document.getElementById('theme-btn').textContent = next === 'light' ? '🌙 Black' : '☀️ White';
}

function switchView(id, btn) {
  document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
  document.getElementById('view-' + id).classList.add('active');
  if (btn) btn.classList.add('active');
}

async function refresh() {
  const res = await fetch('/health');
  cachedData = await res.json();
  const activeCount = cachedData.providers.filter(p => p.state !== 'unconfigured').length;
  document.getElementById('m-active').textContent = activeCount + ' / ' + cachedData.providers.length;
  document.getElementById('m-req').textContent = cachedData.total_requests;
  document.getElementById('m-fail').textContent = cachedData.total_failovers;
  const tok = cachedData.total_tokens || 0;
  document.getElementById('m-tok').textContent = tok.toLocaleString();
  document.getElementById('budget-label').textContent = tok.toLocaleString() + ' / 10,000,000+ est. tokens';
  document.getElementById('budget-fill').style.width = Math.min(100, Math.max(2, (tok / 1000000) * 100)) + '%';

  const sel = document.getElementById('key-provider');
  if (!sel.options.length) {
    cachedData.providers.filter(p => p.id !== 'ollama').forEach(p => {
      const opt = document.createElement('option');
      opt.value = p.id;
      opt.textContent = p.name + ' (' + p.id + ')';
      sel.appendChild(opt);
    });
  }

  const playSel = document.getElementById('play-model');
  const prevPlay = playSel.value;
  playSel.innerHTML = '<option value="auto">auto (Smart Failover)</option>';
  cachedData.providers.forEach(p => {
    if (p.state !== 'unconfigured') {
      const o = document.createElement('option');
      o.value = p.id + '/' + p.default_model;
      o.textContent = p.name + ' • ' + p.default_model;
      playSel.appendChild(o);
    }
  });
  if ([...playSel.options].some(o => o.value === prevPlay)) playSel.value = prevPlay;

  const cardHtml = (p) => `
    <div class="prov-card">
      <div class="prov-head">
        <strong>${p.name}</strong>
        <span class="pill pill-${p.state}">${p.state}</span>
      </div>
      <div style="font-family:monospace;font-size:0.78rem;color:var(--muted)">${p.default_model}</div>
      <div style="font-size:0.8rem;color:var(--muted)">Req: ${p.requests} &bull; OK: ${p.successes} &bull; Fail: ${p.failures} &bull; ${p.avg_latency_ms}ms</div>
      <div class="row" style="justify-content:space-between;margin-top:auto">
        <span style="font-family:monospace;font-size:0.76rem;color:var(--cyan)">${(p.total_tokens || 0).toLocaleString()} tokens</span>
        ${p.state !== 'unconfigured' && p.id !== 'ollama' ? `<button class="del" onclick="delKey('${p.id}')">Remove Keys</button>` : ''}
      </div>
    </div>`;

  document.getElementById('overview-providers').innerHTML = cachedData.providers.filter(p => p.state !== 'unconfigured').map(cardHtml).join('') || '<p style="color:var(--muted)">No API keys configured yet. Go to Providers &amp; Keys to add one.</p>';
  document.getElementById('providers-grid').innerHTML = cachedData.providers.map(cardHtml).join('');
  renderModels();
}

function renderModels() {
  if (!cachedData) return;
  const q = (document.getElementById('model-search').value || '').toLowerCase();
  const list = cachedData.providers.filter(p => p.name.toLowerCase().includes(q) || p.default_model.toLowerCase().includes(q));
  document.getElementById('models-grid').innerHTML = list.map(p => {
    const mid = p.id + '/' + p.default_model;
    return `
      <div class="prov-card">
        <div class="prov-head"><strong>${p.default_model}</strong><span class="pill pill-${p.state}">${p.id}</span></div>
        <div style="font-size:0.8rem;color:var(--muted)">Provider: ${p.name}</div>
        <div class="row" style="margin-top:auto">
          <button class="sec" onclick="navigator.clipboard.writeText('${mid}')">Copy ID</button>
          <button class="btn" onclick="useInPlay('${mid}')">Test</button>
        </div>
      </div>`;
  }).join('');
}

function useInPlay(mid) {
  switchView('playground', document.querySelector('[data-view="playground"]'));
  const sel = document.getElementById('play-model');
  if ([...sel.options].some(o => o.value === mid)) sel.value = mid;
}

async function saveKey() {
  const provider = document.getElementById('key-provider').value;
  const api_key = document.getElementById('key-value').value.trim();
  if (!api_key) return;
  const res = await fetch('/api/keys', { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({ provider, api_key }) });
  const d = await res.json();
  document.getElementById('key-value').value = '';
  document.getElementById('key-msg').textContent = d.message || 'Saved!';
  refresh();
}

async function delKey(provider) {
  await fetch('/api/keys/' + encodeURIComponent(provider), { method:'DELETE' });
  refresh();
}

async function sendChat() {
  const inp = document.getElementById('play-input');
  const prompt = inp.value.trim();
  if (!prompt) return;
  inp.value = '';
  const box = document.getElementById('chat-box');
  box.innerHTML += `<div class="msg user">${prompt.replace(/</g,'&lt;')}</div>`;
  const model = document.getElementById('play-model').value;
  const res = await fetch('/v1/chat/completions', {
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({ model, messages:[{role:'user', content:prompt}] })
  });
  const data = await res.json();
  const reply = data.choices?.[0]?.message?.content || data.error?.message || JSON.stringify(data);
  const meta = data.x_router ? `${data.x_router.provider} • ${data.x_router.model} • ${data.x_router.latency_ms}ms` : 'Error';
  box.innerHTML += `<div class="msg ai"><div class="msg-meta">${meta}</div>${String(reply).replace(/</g,'&lt;')}</div>`;
  box.scrollTop = box.scrollHeight;
  refresh();
}

refresh();
</script>
</body>
</html>
"""


def _extract_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(parts)
    return str(content or "")


def anthropic_to_openai(req: dict) -> dict:
    messages = []
    if req.get("system"):
        messages.append({"role": "system", "content": _extract_text(req["system"])})
    for m in req.get("messages", []):
        role = m.get("role", "user")
        messages.append({"role": role, "content": _extract_text(m.get("content", ""))})

    model = str(req.get("model") or "auto")
    if model.startswith("claude-"):
        model = "auto"

    out = {"model": model, "messages": messages, "stream": False}
    if "max_tokens" in req:
        out["max_tokens"] = req["max_tokens"]
    if "temperature" in req:
        out["temperature"] = req["temperature"]
    return out


def openai_to_anthropic(resp: dict, requested_model: str) -> dict:
    choices = resp.get("choices") or []
    text = ""
    if choices:
        text = choices[0].get("message", {}).get("content", "") or ""
    usage = resp.get("usage") or {}
    return {
        "id": resp.get("id", "msg_freellmrouter"),
        "type": "message",
        "role": "assistant",
        "model": requested_model,
        "content": [{"type": "text", "text": text}],
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {
            "input_tokens": usage.get("prompt_tokens", 0),
            "output_tokens": usage.get("completion_tokens", 0),
        },
        "x_router": resp.get("x_router", {}),
    }


def make_handler(router: SmartRouter):
    class RouterHandler(BaseHTTPRequestHandler):
        def _send_cors(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, x-api-key, anthropic-version")

        def _send_json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self._send_cors()
            self.end_headers()
            self.wfile.write(body)

        def _send_sse(self, resp_json: dict) -> None:
            choices = resp_json.get("choices") or []
            text = choices[0].get("message", {}).get("content", "") if choices else ""
            chunk = {
                "id": resp_json.get("id", "chatcmpl-stream"),
                "object": "chat.completion.chunk",
                "model": resp_json.get("model", "auto"),
                "choices": [{"index": 0, "delta": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
            }
            payload = f"data: {json.dumps(chunk)}\n\ndata: [DONE]\n\n".encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(payload)))
            self._send_cors()
            self.end_headers()
            self.wfile.write(payload)

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self._send_cors()
            self.end_headers()

        def do_GET(self) -> None:
            if self.path == "/" or self.path.startswith("/?"):
                body = DASHBOARD_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif self.path == "/health":
                self._send_json(200, router.health_snapshot())
            elif self.path == "/v1/models":
                self._send_json(200, router.list_models())
            else:
                self._send_json(404, {"error": {"message": "Not found"}})

        def do_DELETE(self) -> None:
            if self.path.startswith("/api/keys/"):
                pid = self.path.split("/api/keys/", 1)[1].strip("/")
                removed = router.vault.remove_key(pid)
                self._send_json(200, {"removed": removed, "provider": pid})
            else:
                self._send_json(404, {"error": {"message": "Not found"}})

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                req_json = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                self._send_json(400, {"error": {"message": "Invalid JSON body"}})
                return

            if self.path == "/api/keys":
                pid = str(req_json.get("provider", "")).lower()
                key = str(req_json.get("api_key", "")).strip()
                if pid not in PROVIDERS or not key:
                    self._send_json(400, {"error": {"message": "Valid provider and api_key required"}})
                    return
                router.vault.set_key(pid, key)
                self._send_json(200, {"ok": True, "message": f"Encrypted key saved for {pid}!"})
            elif self.path == "/v1/chat/completions":
                status, resp_json = router.route_chat(req_json)
                if req_json.get("stream") and 200 <= status < 300:
                    self._send_sse(resp_json)
                else:
                    self._send_json(status, resp_json)
            elif self.path == "/v1/messages":
                oa_req = anthropic_to_openai(req_json)
                status, resp_json = router.route_chat(oa_req)
                if 200 <= status < 300:
                    self._send_json(status, openai_to_anthropic(resp_json, str(req_json.get("model") or "auto")))
                else:
                    self._send_json(status, resp_json)
            else:
                self._send_json(404, {"error": {"message": "Not found"}})

        def log_message(self, format: str, *args) -> None:
            return

    return RouterHandler


def run_server(host: str = "127.0.0.1", port: int = 8080, router: Optional[SmartRouter] = None) -> None:
    r = router or SmartRouter()
    srv = ThreadingHTTPServer((host, port), make_handler(r))
    print(f"[+] FreeLLMRouter listening on http://{host}:{port}")
    print(f"[+] OpenAI Base URL : http://{host}:{port}/v1")
    print(f"[+] Live Dashboard  : http://{host}:{port}/")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n[!] Shutting down FreeLLMRouter...")
        srv.server_close()
