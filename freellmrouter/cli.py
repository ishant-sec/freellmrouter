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

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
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


if __name__ == "__main__":
    sys.exit(main())
