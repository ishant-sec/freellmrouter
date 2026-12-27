"""Command-line interface for FreeLLMRouter."""

import argparse
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from typing import List, Optional

from .providers import PROVIDERS, ordered_providers
from .router import SmartRouter
from .server import run_server
from .updater import apply_update, check_for_update, restart_process, start_auto_update_loop
from .vault import KeyVault


def _startup_auto_update() -> None:
    res = apply_update(timeout=5.0)
    if res.get("updated"):
        print(f"[+] Auto-update: {res['message']} Reloading with latest code...")
        restart_process(delay=0.1)
        time.sleep(2.0)
    start_auto_update_loop(interval_seconds=300)


def _open_desktop_window(url: str) -> None:
    time.sleep(0.7)
    for browser in ("google-chrome", "chromium", "chromium-browser", "msedge", "brave-browser"):
        exe = shutil.which(browser)
        if exe:
            try:
                subprocess.Popen([exe, f"--app={url}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
            except Exception:
                pass
    webbrowser.open(url)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="freellmrouter",
        description="FreeLLMRouter — OpenAI-compatible /v1 Free LLM Gateway with Smart Routing & Failover",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser("serve", help="Start the OpenAI-compatible /v1 HTTP gateway")
    p_serve.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    p_serve.add_argument("--port", type=int, default=8080, help="Bind port (default: 8080)")
    p_serve.add_argument("--no-auto-update", action="store_true", help="Skip background auto-update on startup")

    p_desk = sub.add_parser("desktop", help="Launch FreeLLMRouter as a Desktop App window")
    p_desk.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    p_desk.add_argument("--port", type=int, default=8080, help="Bind port (default: 8080)")
    p_desk.add_argument("--no-auto-update", action="store_true", help="Skip background auto-update on startup")

    sub.add_parser("update", help="Check and pull the latest FreeLLMRouter updates from GitHub")

    p_add = sub.add_parser("add-key", help="Encrypt and store a provider API key in local vault")
    p_add.add_argument("provider", choices=sorted(PROVIDERS.keys()), help="Provider ID")
    p_add.add_argument("api_key", help="API key value")

    p_rm = sub.add_parser("remove-key", help="Remove a provider API key from local vault")
    p_rm.add_argument("provider", choices=sorted(PROVIDERS.keys()), help="Provider ID")

    sub.add_parser("list-keys", help="Show configured providers (vault & env vars)")
    sub.add_parser("providers", help="List all supported free-tier LLM providers")
    sub.add_parser("agents", help="List all 23 coding agents and how to connect them")

    p_conn = sub.add_parser("connect", help="Show exact setup commands or apply backup-safe config for a coding agent")
    p_conn.add_argument("agent", help="Agent ID (run `freellmrouter agents` to list all 23)")
    p_conn.add_argument("--port", type=int, default=8080, help="Gateway port (default: 8080)")
    p_conn.add_argument("--url", default="", help="Override gateway base URL (e.g. http://127.0.0.1:8080)")
    p_conn.add_argument("--apply", action="store_true", help="Write backup-safe config file directly on this machine")
    p_conn.add_argument("--install", action="store_true", help="Install the agent CLI (if supported via npm/pip/go)")

    sub.add_parser("doctor", help="Live-test all configured API keys, latency, and remaining balance")

    p_gw = sub.add_parser("gateway-key", help="Manage Unified Gateway Key (sk-flr-...) for LAN/remote protection")
    p_gw.add_argument("action", nargs="?", default="show", choices=["generate", "show", "clear"], help="Action: generate, show, or clear")

    return parser


AGENT_GUIDES = {
    "claude": ("Claude Code", "Terminal", lambda u, b: (f'# Install once: npm install -g @anthropic-ai/claude-code\nexport ANTHROPIC_BASE_URL="{b}"\nexport ANTHROPIC_AUTH_TOKEN="freellmrouter"\nclaude', f'# Install once: npm install -g @anthropic-ai/claude-code\n$env:ANTHROPIC_BASE_URL="{b}"\n$env:ANTHROPIC_AUTH_TOKEN="freellmrouter"\nclaude')),
    "cline": ("Cline", "Editor", lambda u, b: (f"Install VS Code Extension: Cline\nCline Settings -> API Provider: OpenAI Compatible\nBase URL: {u}\nAPI Key: freellmrouter\nModel: auto", f"Install VS Code Extension: Cline\nCline Settings -> API Provider: OpenAI Compatible\nBase URL: {u}\nAPI Key: freellmrouter\nModel: auto")),
    "opencode": ("OpenCode", "CLI / Desktop", lambda u, b: (f'# Install once: npm install -g opencode-ai\nexport OPENAI_BASE_URL="{u}"\nexport OPENAI_API_KEY="freellmrouter"\nopencode', f'# Install once: npm install -g opencode-ai\n$env:OPENAI_BASE_URL="{u}"\n$env:OPENAI_API_KEY="freellmrouter"\nopencode')),
    "codex": ("Codex CLI", "Terminal", lambda u, b: (f'# Install once: npm install -g @openai/codex\nexport OPENAI_BASE_URL="{u}"\nexport OPENAI_API_KEY="freellmrouter"\ncodex', f'# Install once: npm install -g @openai/codex\n$env:OPENAI_BASE_URL="{u}"\n$env:OPENAI_API_KEY="freellmrouter"\ncodex')),
    "continue": ("Continue", "Editor", lambda u, b: (f'Install VS Code Extension: Continue\nAdd to ~/.continue/config.json:\n  "apiBase": "{u}", "apiKey": "freellmrouter", "model": "auto"', f'Install VS Code Extension: Continue\nAdd to %USERPROFILE%\\.continue\\config.json:\n  "apiBase": "{u}", "apiKey": "freellmrouter", "model": "auto"')),
    "aider": ("Aider", "Terminal", lambda u, b: (f'# Install once: pip install aider-chat\nexport OPENAI_API_BASE="{u}"\nexport OPENAI_API_KEY="freellmrouter"\naider --model openai/auto', f'# Install once: pip install aider-chat\n$env:OPENAI_API_BASE="{u}"\n$env:OPENAI_API_KEY="freellmrouter"\naider --model openai/auto')),
    "goose": ("Goose", "CLI / Desktop", lambda u, b: (f'# Install Goose CLI first (https://block.github.io/goose/)\nexport OPENAI_HOST="{b}"\nexport OPENAI_API_KEY="freellmrouter"\ngoose session', f'# Install Goose CLI first (https://block.github.io/goose/)\n$env:OPENAI_HOST="{b}"\n$env:OPENAI_API_KEY="freellmrouter"\ngoose session')),
    "qwen": ("Qwen Code", "Terminal", lambda u, b: (f'# Install once: npm install -g @qwen-code/qwen-code\nexport OPENAI_BASE_URL="{u}"\nexport OPENAI_API_KEY="freellmrouter"\nqwen', f'# Install once: npm install -g @qwen-code/qwen-code\n$env:OPENAI_BASE_URL="{u}"\n$env:OPENAI_API_KEY="freellmrouter"\nqwen')),
    "roo": ("Roo Code", "Editor", lambda u, b: (f"Install VS Code Extension: Roo Code\nSettings -> OpenAI Compatible\nBase URL: {u}\nAPI Key: freellmrouter\nModel: auto", f"Install VS Code Extension: Roo Code\nSettings -> OpenAI Compatible\nBase URL: {u}\nAPI Key: freellmrouter\nModel: auto")),
    "kilocode": ("Kilo Code", "Editor / CLI", lambda u, b: (f"Install VS Code Extension: Kilo Code\nSettings -> OpenAI Compatible\nBase URL: {u}\nAPI Key: freellmrouter\nModel: auto", f"Install VS Code Extension: Kilo Code\nSettings -> OpenAI Compatible\nBase URL: {u}\nAPI Key: freellmrouter\nModel: auto")),
    "crush": ("Crush", "Terminal", lambda u, b: (f'# Install once: go install github.com/charmbracelet/crush@latest\nexport OPENAI_BASE_URL="{u}"\nexport OPENAI_API_KEY="freellmrouter"\ncrush', f'# Install once: go install github.com/charmbracelet/crush@latest\n$env:OPENAI_BASE_URL="{u}"\n$env:OPENAI_API_KEY="freellmrouter"\ncrush')),
    "deepseek-harness": ("DeepSeek Harness", "Terminal", lambda u, b: (f'# Requires DeepSeek Harness CLI installed\nexport OPENAI_BASE_URL="{u}"\nexport OPENAI_API_KEY="freellmrouter"\ndeepseek-harness', f'# Requires DeepSeek Harness CLI installed\n$env:OPENAI_BASE_URL="{u}"\n$env:OPENAI_API_KEY="freellmrouter"\ndeepseek-harness')),
    "mimo": ("MiMo Code", "Terminal", lambda u, b: (f'# Requires MiMo Code CLI installed\nexport OPENAI_BASE_URL="{u}"\nexport OPENAI_API_KEY="freellmrouter"\nmimo', f'# Requires MiMo Code CLI installed\n$env:OPENAI_BASE_URL="{u}"\n$env:OPENAI_API_KEY="freellmrouter"\nmimo')),
    "atomcode": ("AtomCode", "Terminal", lambda u, b: (f'# Requires AtomCode CLI installed\nexport OPENAI_BASE_URL="{u}"\nexport OPENAI_API_KEY="freellmrouter"\natomcode', f'# Requires AtomCode CLI installed\n$env:OPENAI_BASE_URL="{u}"\n$env:OPENAI_API_KEY="freellmrouter"\natomcode')),
    "openclaw": ("OpenClaw", "Agent", lambda u, b: (f'# Install once: npm install -g openclaw\nexport OPENAI_BASE_URL="{u}"\nexport OPENAI_API_KEY="freellmrouter"\nopenclaw', f'# Install once: npm install -g openclaw\n$env:OPENAI_BASE_URL="{u}"\n$env:OPENAI_API_KEY="freellmrouter"\nopenclaw')),
    "hermes": ("Hermes Agent", "Agent", lambda u, b: (f'# Install Hermes Agent first\nexport OPENAI_BASE_URL="{u}"\nexport OPENAI_API_KEY="freellmrouter"\nhermes', f'# Install Hermes Agent first\n$env:OPENAI_BASE_URL="{u}"\n$env:OPENAI_API_KEY="freellmrouter"\nhermes')),
    "pi": ("Pi", "Terminal", lambda u, b: (f'# Install once: npm install -g @mariozechner/pi-coding-agent\nexport OPENAI_BASE_URL="{u}"\nexport OPENAI_API_KEY="freellmrouter"\npi', f'# Install once: npm install -g @mariozechner/pi-coding-agent\n$env:OPENAI_BASE_URL="{u}"\n$env:OPENAI_API_KEY="freellmrouter"\npi')),
    "reasonix": ("Reasonix", "CLI / Desktop", lambda u, b: (f'# Requires Reasonix CLI installed\nexport OPENAI_BASE_URL="{u}"\nexport OPENAI_API_KEY="freellmrouter"\nreasonix', f'# Requires Reasonix CLI installed\n$env:OPENAI_BASE_URL="{u}"\n$env:OPENAI_API_KEY="freellmrouter"\nreasonix')),
    "zcode": ("ZCode", "Desktop / CLI", lambda u, b: (f'# Requires ZCode CLI installed\nexport OPENAI_BASE_URL="{u}"\nexport OPENAI_API_KEY="freellmrouter"\nzcode', f'# Requires ZCode CLI installed\n$env:OPENAI_BASE_URL="{u}"\n$env:OPENAI_API_KEY="freellmrouter"\nzcode')),
    "zero": ("Zero", "Terminal", lambda u, b: (f'# Install once: npm install -g @twigpine/zero\nexport OPENAI_BASE_URL="{u}"\nexport OPENAI_API_KEY="freellmrouter"\nzero', f'# Install once: npm install -g @twigpine/zero\n$env:OPENAI_BASE_URL="{u}"\n$env:OPENAI_API_KEY="freellmrouter"\nzero')),
    "dyad": ("Dyad", "Desktop", lambda u, b: (f"Download Dyad: https://dyad.sh\nDyad Settings -> Add Custom Provider\nBase URL: {u}\nAPI Key: freellmrouter\nModel: auto", f"Download Dyad: https://dyad.sh\nDyad Settings -> Add Custom Provider\nBase URL: {u}\nAPI Key: freellmrouter\nModel: auto")),
    "cursor": ("Cursor", "Editor", lambda u, b: (f"Download Cursor: https://cursor.com\nSettings -> Models -> Override OpenAI Base URL\nBase URL: {u}\nAPI Key: freellmrouter\nModel: auto", f"Download Cursor: https://cursor.com\nSettings -> Models -> Override OpenAI Base URL\nBase URL: {u}\nAPI Key: freellmrouter\nModel: auto")),
    "generic": ("Generic OpenAI client", "API", lambda u, b: (f'curl {u}/chat/completions \\\n  -H "Content-Type: application/json" \\\n  -d \'{{"model":"auto","messages":[{{"role":"user","content":"Hi"}}]}}\'', f'Invoke-RestMethod -Uri "{u}/chat/completions" -Method Post -ContentType "application/json" -Body \'{{"model":"auto","messages":[{{"role":"user","content":"Hi"}}]}}\'')),
}


def main(argv: Optional[List[str]] = None) -> int:
    raw_args = list(sys.argv[1:] if argv is None else argv)
    if raw_args and raw_args[0].lower().startswith("setup-"):
        aid = raw_args[0][6:].lower()
        raw_args = ["connect", aid, "--apply", *raw_args[1:]]
    parser = build_parser()
    args = parser.parse_args(raw_args)
    vault = KeyVault()

    if args.command == "serve":
        if not args.no_auto_update:
            _startup_auto_update()
        run_server(host=args.host, port=args.port, router=SmartRouter(vault=vault))
    elif args.command == "desktop":
        if not args.no_auto_update:
            _startup_auto_update()
        url = f"http://{args.host}:{args.port}/"
        threading.Thread(target=_open_desktop_window, args=(url,), daemon=True).start()
        run_server(host=args.host, port=args.port, router=SmartRouter(vault=vault))
    elif args.command == "update":
        info = check_for_update()
        print(f"[*] {info.get('message')} (local={info.get('local', '?')})")
        res = apply_update()
        print(f"[+] {res.get('message')}")
    elif args.command == "agents":
        print("Supported Coding Agents (23):")
        for aid, (name, cat, _) in AGENT_GUIDES.items():
            print(f"  {aid:<18} | {cat:<14} | {name}")
        print("\nRun: python3 -m freellmrouter connect <agent>   (e.g. connect claude)")
    elif args.command == "connect":
        from .agent_setup import apply_agent_config, get_agent_setup_info, install_agent_cli

        aid = args.agent.lower()
        if aid not in AGENT_GUIDES:
            print(f"[!] Unknown agent '{aid}'. Run `python -m freellmrouter agents` to see all 23.")
            return 1
        name, cat, fn = AGENT_GUIDES[aid]
        base = (args.url.strip().rstrip("/") if args.url else f"http://127.0.0.1:{args.port}")
        if base.endswith("/v1"):
            base = base[:-3]
        if args.install:
            print(f"[*] Installing {name} CLI...")
            ires = install_agent_cli(aid)
            print(f"[{'+' if ires.get('ok') else '!'}] {ires.get('message')}")
            if not args.apply:
                return 0 if ires.get("ok") else 1
        if args.apply:
            gw_key = vault.get_key("__gateway__") or "freellmrouter"
            res = apply_agent_config(aid, gateway_url=base, api_key=gw_key)
            info = get_agent_setup_info(aid, gateway_url=base)
            print(f"[+] {name} configuration saved!")
            print(f"    Config file : {res['config_path']}")
            if res.get("backup_path"):
                print(f"    Backup saved: {res['backup_path']}")
            print(f"    Gateway URL : {base}/v1")
            if info.get("cli_bin") and not info.get("cli_installed"):
                icmd = info.get("install_cmd") or info.get("docs_url")
                print(f"[!] '{info['cli_bin']}' CLI is not installed yet. Install it with:")
                print(f"    {icmd}")
                if info.get("can_auto_install"):
                    print(f"    (Or run: python -m freellmrouter connect {aid} --install --apply)")
            return 0
        unix_cmd, win_cmd = fn(f"{base}/v1", base)
        print(f"=== Connect {name} ({cat}) to FreeLLMRouter ===")
        print(f"\nQuick auto-setup (writes backup-safe config):")
        print(f"   python -m freellmrouter connect {aid} --apply --url {base}")
        print("\n1. Start FreeLLMRouter in one terminal:")
        print(f"   python -m freellmrouter serve --port {args.port}")
        print("\n2. Connect on Linux / macOS:")
        for line in unix_cmd.splitlines():
            print(f"   {line}")
        print("\n3. Connect on Windows PowerShell:")
        for line in win_cmd.splitlines():
            print(f"   {line}")
    elif args.command == "doctor":
        r = SmartRouter(vault=vault)
        results = run_doctor(r)
        if not results:
            print("[!] No configured cloud/local keys found. Add one with `add-key <provider> <key>`.")
            return 0
        print("=== FreeLLMRouter Doctor (Live Key Check) ===")
        for item in results:
            print(f"  {item['id']:<14} | {item['status']:<16} | {item['latency_ms']:>6} ms | bal: {item['balance']}")
    elif args.command == "gateway-key":
        import secrets
        if args.action == "generate":
            gk = "sk-flr-" + secrets.token_hex(16)
            vault.set_key("__gateway__", gk)
            print(f"[+] Generated Unified Gateway Key: {gk}")
            print("    Use this key in your apps/phone over LAN (`--host 0.0.0.0`).")
        elif args.action == "clear":
            vault.remove_key("__gateway__")
            print("[+] Unified Gateway Key cleared (gateway is now open locally).")
        else:
            gk = vault.get_key("__gateway__")
            if gk:
                print(f"[+] Unified Gateway Key: {gk}")
            else:
                print("[*] No Unified Gateway Key set. Run `gateway-key generate` to create one.")
    elif args.command == "add-key":
        vault.set_key(args.provider, args.api_key)
        print(f"[+] Encrypted and saved API key for '{args.provider}' in {vault.path}")
    elif args.command == "remove-key":
        if vault.remove_key(args.provider):
            print(f"[+] Removed API key for '{args.provider}'")
        else:
            print(f"[!] No key found for '{args.provider}'")
    elif args.command == "list-keys":
        for p in ordered_providers():
            key = vault.get_key(p.id, p.env_var)
            status = "CONFIGURED" if (key or not p.requires_key) else "missing"
            print(f"  {p.id:<12} ({p.name:<18}) : {status}")
    elif args.command == "providers":
        for p in ordered_providers():
            print(f"  {p.id:<12} | {p.default_model:<42} | {p.base_url}")
    return 0


def run_doctor(router: SmartRouter) -> List[dict]:
    """Live-probe every configured provider and return status, latency, and remaining balance."""
    results: List[dict] = []
    for p in router.all_providers():
        keys = router.vault.get_keys(p.id, p.env_var)
        if p.requires_key and not keys:
            continue
        api_key = keys[0] if keys else "ollama"
        t0 = time.perf_counter()
        url = f"{p.base_url.rstrip('/')}/chat/completions"
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}", "User-Agent": "FreeLLMRouter-Doctor/1.3"}
        payload = {"model": p.default_model, "messages": [{"role": "user", "content": "hi"}], "max_tokens": 1, "stream": False}
        try:
            code, data = router.http_caller(url, headers, payload, 10.0)
            ms = round((time.perf_counter() - t0) * 1000.0, 1)
            if 200 <= code < 300:
                status = "OK"
            elif code == 429:
                status = "RATE_LIMITED"
            elif code in (401, 403):
                status = "INVALID_KEY"
            else:
                status = f"HTTP_{code}"
        except Exception as exc:
            ms = round((time.perf_counter() - t0) * 1000.0, 1)
            status = f"ERR ({str(exc)[:18]})"
        rem = max(0, p.monthly_token_limit - router.stats[p.id].total_tokens)
        results.append({"id": p.id, "status": status, "latency_ms": ms, "balance": f"{rem:,} tok"})
    return results


if __name__ == "__main__":
    sys.exit(main())
