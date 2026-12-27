"""OpenAI-compatible /v1 HTTP Server + Built-in Gateway Dashboard."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from typing import Optional

from .router import SmartRouter

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>FreeLLMRouter — OpenAI-Compatible /v1 Gateway</title>
<style>
  :root { --bg:#0b0f17; --surf:#121927; --surf2:#0d131f; --border:rgba(255,255,255,0.1); --text:#f8fafc; --muted:#94a3b8; --accent:#f97316; --cyan:#22d3ee; --ok:#4ade80; --warn:#fbbf24; }
  * { box-sizing:border-box; margin:0; padding:0; }
  body { background:var(--bg); color:var(--text); font-family:system-ui,sans-serif; padding:28px 20px; line-height:1.5; }
  .wrap { max-width:1040px; margin:0 auto; display:flex; flex-direction:column; gap:20px; }
  .head { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; }
  h1 { font-size:1.6rem; }
  .badge { font-family:monospace; font-size:0.75rem; background:rgba(34,211,238,0.12); color:var(--cyan); padding:4px 10px; border-radius:6px; }
  .stats { display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:14px; }
  .card { background:var(--surf); border:1px solid var(--border); border-radius:12px; padding:18px; }
  .stat-val { font-size:1.8rem; font-weight:700; color:var(--cyan); }
  .stat-lbl { font-size:0.8rem; color:var(--muted); text-transform:uppercase; }
  table { width:100%; border-collapse:collapse; font-size:0.88rem; }
  th, td { text-align:left; padding:10px 8px; border-bottom:1px solid var(--border); }
  th { color:var(--muted); font-size:0.75rem; text-transform:uppercase; }
  .st-healthy { color:var(--ok); font-weight:600; }
  .st-cooldown { color:var(--warn); font-weight:600; }
  .st-unconfigured { color:var(--muted); }
  pre { background:var(--surf2); border:1px solid var(--border); padding:14px; border-radius:8px; overflow-x:auto; font-size:0.82rem; color:#cbd5e1; }
  .row { display:flex; gap:10px; margin-top:10px; }
  input { flex:1; background:var(--surf2); border:1px solid var(--border); color:#fff; padding:10px 12px; border-radius:8px; }
  button { background:var(--accent); color:#fff; border:none; padding:10px 18px; border-radius:8px; font-weight:700; cursor:pointer; }
</style>
</head>
<body>
<div class="wrap">
  <div class="head">
    <div><span class="badge">OPENAI /v1 GATEWAY</span><h1>FreeLLMRouter</h1></div>
    <button onclick="refresh()">Refresh Stats</button>
  </div>

  <div class="stats">
    <div class="card"><div class="stat-lbl">Total Requests</div><div class="stat-val" id="m-req">0</div></div>
    <div class="card"><div class="stat-lbl">Auto Failovers</div><div class="stat-val" id="m-fail">0</div></div>
    <div class="card"><div class="stat-lbl">Endpoint</div><div class="stat-val" style="font-size:1rem;padding-top:8px">/v1/chat/completions</div></div>
  </div>

  <div class="card">
    <h3 style="margin-bottom:12px">Provider Health &amp; Routing Priority</h3>
    <table>
      <thead><tr><th>Provider</th><th>Default Model</th><th>Status</th><th>Req / OK / Fail</th><th>Avg Latency</th></tr></thead>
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
</div>
<script>
async function refresh() {
  const res = await fetch('/health');
  const data = await res.json();
  document.getElementById('m-req').textContent = data.total_requests;
  document.getElementById('m-fail').textContent = data.total_failovers;
  document.getElementById('prov-body').innerHTML = data.providers.map(p => `
    <tr>
      <td><strong>${p.name}</strong> <span style="color:#94a3b8">(${p.id})</span></td>
      <td style="font-family:monospace;font-size:0.8rem">${p.default_model}</td>
      <td class="st-${p.state}">${p.state.toUpperCase()}</td>
      <td>${p.requests} / ${p.successes} / ${p.failures}</td>
      <td>${p.avg_latency_ms} ms</td>
    </tr>`).join('');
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


def make_handler(router: SmartRouter):
    class RouterHandler(BaseHTTPRequestHandler):
        def _send_cors(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")

        def _send_json(self, status: int, payload: dict) -> None:
            body = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self._send_cors()
            self.end_headers()
            self.wfile.write(body)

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

        def do_POST(self) -> None:
            if self.path != "/v1/chat/completions":
                self._send_json(404, {"error": {"message": "Not found"}})
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                req_json = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                self._send_json(400, {"error": {"message": "Invalid JSON body"}})
                return
            status, resp_json = router.route_chat(req_json)
            self._send_json(status, resp_json)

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
