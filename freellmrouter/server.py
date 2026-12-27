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
<title>FreeLLMRouter — OpenAI &amp; Claude /v1 Gateway</title>
<style>
  :root { --bg:#0b0f17; --surf:#121927; --surf2:#0d131f; --border:rgba(255,255,255,0.1); --text:#f8fafc; --muted:#94a3b8; --accent:#f97316; --cyan:#22d3ee; --ok:#4ade80; --warn:#fbbf24; --bad:#f87171; }
  * { box-sizing:border-box; margin:0; padding:0; }
  body { background:var(--bg); color:var(--text); font-family:system-ui,sans-serif; padding:28px 20px; line-height:1.5; }
  .wrap { max-width:1100px; margin:0 auto; display:flex; flex-direction:column; gap:20px; }
  .head { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; }
  h1 { font-size:1.65rem; }
  .badge { font-family:monospace; font-size:0.75rem; background:rgba(34,211,238,0.12); color:var(--cyan); padding:4px 10px; border-radius:6px; }
  .stats { display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:14px; }
  .card { background:var(--surf); border:1px solid var(--border); border-radius:12px; padding:18px; }
  .stat-val { font-size:1.75rem; font-weight:700; color:var(--cyan); }
  .stat-lbl { font-size:0.75rem; color:var(--muted); text-transform:uppercase; letter-spacing:0.06em; }
  table { width:100%; border-collapse:collapse; font-size:0.86rem; }
  th, td { text-align:left; padding:10px 8px; border-bottom:1px solid var(--border); }
  th { color:var(--muted); font-size:0.74rem; text-transform:uppercase; }
  .st-healthy { color:var(--ok); font-weight:600; }
  .st-cooldown { color:var(--warn); font-weight:600; }
  .st-unconfigured { color:var(--muted); }
  pre { background:var(--surf2); border:1px solid var(--border); padding:14px; border-radius:8px; overflow-x:auto; font-size:0.8rem; color:#cbd5e1; }
  .row { display:flex; flex-wrap:wrap; gap:10px; margin-top:10px; }
  input, select { background:var(--surf2); border:1px solid var(--border); color:#fff; padding:10px 12px; border-radius:8px; font-size:0.88rem; }
  input { flex:1; min-width:180px; }
  button { background:var(--accent); color:#fff; border:none; padding:10px 16px; border-radius:8px; font-weight:700; cursor:pointer; }
  button.sec { background:var(--surf2); border:1px solid var(--border); color:var(--text); font-weight:600; }
  button.del { background:rgba(248,113,113,0.16); color:var(--bad); padding:5px 10px; font-size:0.76rem; }
</style>
</head>
<body>
<div class="wrap">
  <div class="head">
    <div><span class="badge">OPENAI + ANTHROPIC /v1 GATEWAY</span><h1>FreeLLMRouter</h1></div>
    <button class="sec" onclick="refresh()">Refresh Stats</button>
  </div>

  <div class="stats">
    <div class="card"><div class="stat-lbl">Total Requests</div><div class="stat-val" id="m-req">0</div></div>
    <div class="card"><div class="stat-lbl">Auto Failovers</div><div class="stat-val" id="m-fail">0</div></div>
    <div class="card"><div class="stat-lbl">Tokens Routed</div><div class="stat-val" id="m-tok">0</div></div>
    <div class="card"><div class="stat-lbl">Endpoints</div><div class="stat-val" style="font-size:0.95rem;padding-top:8px">/v1/chat/completions<br>/v1/messages (Claude)</div></div>
  </div>

  <div class="card">
    <h3 style="margin-bottom:6px">Add API Key to Encrypted Vault</h3>
    <p style="font-size:0.84rem;color:var(--muted);margin-bottom:8px">Keys are encrypted locally in <code>~/.freellmrouter/vault.json</code>.</p>
    <div class="row">
      <select id="key-provider"></select>
      <input id="key-value" type="password" placeholder="Paste API key (e.g. gsk_..., AIza..., hf_...)" />
      <button onclick="saveKey()">Save Key</button>
    </div>
    <div id="key-msg" style="font-size:0.82rem;color:var(--ok);margin-top:8px"></div>
  </div>

  <div class="card" style="overflow-x:auto">
    <h3 style="margin-bottom:12px">14 Free Providers &amp; Routing Priority</h3>
    <table>
      <thead><tr><th>Provider</th><th>Default Model</th><th>Status</th><th>Req / OK / Fail</th><th>Tokens</th><th>Latency</th><th>Action</th></tr></thead>
      <tbody id="prov-body"></tbody>
    </table>
  </div>

  <div class="card">
    <h3 style="margin-bottom:8px">Quick Test (/v1/chat/completions)</h3>
    <div class="row">
      <input id="test-prompt" value="Say hello in one sentence." />
      <button onclick="testChat()">Send Test</button>
    </div>
    <pre id="test-out" style="margin-top:12px">Click "Send Test" to test smart routing...</pre>
  </div>

  <div class="card">
    <h3 style="margin-bottom:8px">Connect Claude Code / OpenAI SDK</h3>
    <pre>export ANTHROPIC_BASE_URL="http://127.0.0.1:8080"
export ANTHROPIC_AUTH_TOKEN="local"
claude</pre>
  </div>
</div>
<script>
async function refresh() {
  const res = await fetch('/health');
  const data = await res.json();
  document.getElementById('m-req').textContent = data.total_requests;
  document.getElementById('m-fail').textContent = data.total_failovers;
  document.getElementById('m-tok').textContent = (data.total_tokens || 0).toLocaleString();

  const sel = document.getElementById('key-provider');
  if (!sel.options.length) {
    data.providers.filter(p => p.id !== 'ollama').forEach(p => {
      const opt = document.createElement('option');
      opt.value = p.id;
      opt.textContent = p.name + ' (' + p.id + ')';
      sel.appendChild(opt);
    });
  }

  document.getElementById('prov-body').innerHTML = data.providers.map(p => `
    <tr>
      <td><strong>${p.name}</strong> <span style="color:#94a3b8">(${p.id})</span></td>
      <td style="font-family:monospace;font-size:0.78rem">${p.default_model}</td>
      <td class="st-${p.state}">${p.state.toUpperCase()}</td>
      <td>${p.requests} / ${p.successes} / ${p.failures}</td>
      <td>${(p.total_tokens || 0).toLocaleString()}</td>
      <td>${p.avg_latency_ms} ms</td>
      <td>${p.state !== 'unconfigured' && p.id !== 'ollama' ? `<button class="del" onclick="delKey('${p.id}')">Remove</button>` : '-'}</td>
    </tr>`).join('');
}

async function saveKey() {
  const provider = document.getElementById('key-provider').value;
  const api_key = document.getElementById('key-value').value.trim();
  if (!api_key) return;
  const res = await fetch('/api/keys', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ provider, api_key })
  });
  const d = await res.json();
  document.getElementById('key-value').value = '';
  document.getElementById('key-msg').textContent = d.message || 'Saved!';
  refresh();
}

async function delKey(provider) {
  await fetch('/api/keys/' + encodeURIComponent(provider), { method: 'DELETE' });
  refresh();
}

async function testChat() {
  const prompt = document.getElementById('test-prompt').value;
  const out = document.getElementById('test-out');
  out.textContent = 'Routing request...';
  const res = await fetch('/v1/chat/completions', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({ model: 'auto', messages: [{ role: 'user', content: prompt }] })
  });
  out.textContent = JSON.stringify(await res.json(), null, 2);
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
