"""Backup-safe configuration writer for 23 coding agents."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List


AGENT_DOCS: Dict[str, str] = {
    "claude": "https://docs.anthropic.com/en/docs/claude-code/overview",
    "cline": "https://docs.cline.bot/",
    "opencode": "https://opencode.ai/docs/",
    "codex": "https://github.com/openai/codex",
    "continue": "https://docs.continue.dev/",
    "aider": "https://aider.chat/docs/",
    "goose": "https://block.github.io/goose/",
    "qwen": "https://github.com/QwenLM/qwen-code",
    "roo": "https://docs.roocode.com/",
    "kilocode": "https://kilocode.ai/docs",
    "crush": "https://github.com/charmbracelet/crush",
    "deepseek-harness": "https://api-docs.deepseek.com/",
    "mimo": "https://github.com/XiaomiMiMo",
    "atomcode": "https://atomgit.com/",
    "openclaw": "https://docs.openclaw.ai/",
    "hermes": "https://github.com/NousResearch/hermes-agent",
    "pi": "https://github.com/badlogic/pi-mono",
    "reasonix": "https://github.com/reasonix",
    "zcode": "https://docs.z.ai/",
    "zero": "https://github.com/zero-cli",
    "dyad": "https://www.dyad.sh/docs",
    "cursor": "https://docs.cursor.com/",
    "generic": "https://platform.openai.com/docs/api-reference",
}

AGENT_CLI_INFO: Dict[str, Dict[str, Any]] = {
    "claude": {"bin": "claude", "install_cmd": "npm install -g @anthropic-ai/claude-code", "args": ["npm", "install", "-g", "@anthropic-ai/claude-code"]},
    "opencode": {"bin": "opencode", "install_cmd": "npm install -g opencode-ai", "args": ["npm", "install", "-g", "opencode-ai"]},
    "codex": {"bin": "codex", "install_cmd": "npm install -g @openai/codex", "args": ["npm", "install", "-g", "@openai/codex"]},
    "aider": {"bin": "aider", "install_cmd": "pip install aider-chat", "args": ["pip", "install", "aider-chat"]},
    "qwen": {"bin": "qwen", "install_cmd": "npm install -g @qwen-code/qwen-code", "args": ["npm", "install", "-g", "@qwen-code/qwen-code"]},
    "crush": {"bin": "crush", "install_cmd": "go install github.com/charmbracelet/crush@latest", "args": ["go", "install", "github.com/charmbracelet/crush@latest"]},
    "openclaw": {"bin": "openclaw", "install_cmd": "npm install -g openclaw", "args": ["npm", "install", "-g", "openclaw"]},
    "pi": {"bin": "pi", "install_cmd": "npm install -g @mariozechner/pi-coding-agent", "args": ["npm", "install", "-g", "@mariozechner/pi-coding-agent"]},
    "goose": {"bin": "goose", "install_cmd": "https://block.github.io/goose/", "args": []},
    "deepseek-harness": {"bin": "deepseek-harness", "install_cmd": "", "args": []},
    "mimo": {"bin": "mimo", "install_cmd": "", "args": []},
    "atomcode": {"bin": "atomcode", "install_cmd": "", "args": []},
    "hermes": {"bin": "hermes", "install_cmd": "https://github.com/NousResearch/hermes-agent", "args": []},
    "reasonix": {"bin": "reasonix", "install_cmd": "", "args": []},
    "zcode": {"bin": "zcode", "install_cmd": "", "args": []},
    "zero": {"bin": "zero", "install_cmd": "npm install -g @twigpine/zero", "args": ["npm", "install", "-g", "@twigpine/zero"]},
}


def get_agent_config_path(agent_id: str) -> Path:
    home = Path.home()
    mapping = {
        "claude": home / ".claude" / "settings.json",
        "cline": home / ".cline" / "data" / "settings" / "providers.json",
        "opencode": home / ".config" / "opencode" / "opencode.json",
        "codex": home / ".codex" / "config.toml",
        "continue": home / ".continue" / "config.json",
        "aider": home / ".aider.conf.yml",
        "goose": home / ".config" / "goose" / "config.yaml",
        "qwen": home / ".qwen" / "settings.json",
        "roo": home / ".roo" / "providers.json",
        "kilocode": home / ".kilocode" / "providers.json",
        "crush": home / ".config" / "crush" / "crush.json",
        "deepseek-harness": home / ".deepseek-harness" / "config.json",
        "mimo": home / ".config" / "mimo" / "config.json",
        "atomcode": home / ".config" / "atomcode" / "config.toml",
        "openclaw": home / ".openclaw" / "openclaw.json",
        "hermes": home / ".hermes" / "config.yaml",
        "pi": home / ".pi" / "agent" / "models.json",
        "reasonix": home / ".reasonix" / "config.json",
        "zcode": home / ".zcode" / "providers.json",
        "zero": (Path(os.environ.get("APPDATA", str(home / "AppData" / "Roaming"))) / "zero" / "config.json") if os.name == "nt" else (home / ".config" / "zero" / "config.json"),
        "dyad": home / ".dyad" / "providers.json",
        "cursor": home / ".cursor" / "freellmrouter.json",
        "generic": home / ".freellmrouter" / "client.env",
    }
    return mapping.get(agent_id, home / ".freellmrouter" / f"{agent_id}.json")


def _backup_if_exists(path: Path) -> str:
    if path.exists():
        ts = time.strftime("%Y%m%d-%H%M%S")
        bak = path.with_name(f"{path.name}.bak.{ts}")
        shutil.copy2(path, bak)
        return str(bak)
    return ""


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _upsert_lines(path: Path, updates: Dict[str, str], sep: str = ": ") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    seen = set()
    out = []
    for line in lines:
        stripped = line.strip()
        replaced = False
        for k, v in updates.items():
            if stripped.startswith(k + ":") or stripped.startswith(k + "="):
                out.append(f"{k}{sep}{v}")
                seen.add(k)
                replaced = True
                break
        if not replaced:
            out.append(line)
    for k, v in updates.items():
        if k not in seen:
            out.append(f"{k}{sep}{v}")
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def apply_agent_config(
    agent_id: str,
    gateway_url: str = "http://127.0.0.1:8080",
    api_key: str = "freellmrouter",
) -> Dict[str, Any]:
    """Write a backup-safe configuration file for the given coding agent."""
    aid = agent_id.strip().lower()
    root_url = gateway_url.rstrip("/")
    if root_url.endswith("/v1"):
        root_url = root_url[:-3]
    base_v1 = f"{root_url}/v1"
    path = get_agent_config_path(aid)
    backup_path = _backup_if_exists(path)

    if aid == "claude":
        data = _read_json(path)
        env = data.setdefault("env", {})
        if not isinstance(env, dict):
            env = {}
            data["env"] = env
        env["ANTHROPIC_BASE_URL"] = root_url
        env["ANTHROPIC_AUTH_TOKEN"] = api_key
        env["ANTHROPIC_API_KEY"] = api_key
        _write_json(path, data)
    elif aid in ("cline", "roo", "kilocode", "zcode", "dyad"):
        data = _read_json(path)
        data["freellmrouter"] = {
            "name": "FreeLLMRouter",
            "type": "openai",
            "baseUrl": base_v1,
            "apiKey": api_key,
            "modelId": "auto",
        }
        _write_json(path, data)
    elif aid == "opencode":
        data = _read_json(path)
        prov = data.setdefault("provider", {})
        if not isinstance(prov, dict):
            prov = {}
            data["provider"] = prov
        prov["freellmrouter"] = {
            "npm": "@ai-sdk/openai-compatible",
            "name": "FreeLLMRouter",
            "options": {"baseURL": base_v1, "apiKey": api_key},
            "models": {"auto": {"name": "FreeLLMRouter Auto"}},
        }
        _write_json(path, data)
    elif aid == "continue":
        data = _read_json(path)
        models = data.get("models")
        if not isinstance(models, list):
            models = []
        models = [m for m in models if not (isinstance(m, dict) and m.get("title") == "FreeLLMRouter Auto")]
        models.insert(0, {
            "title": "FreeLLMRouter Auto",
            "provider": "openai",
            "model": "auto",
            "apiBase": base_v1,
            "apiKey": api_key,
        })
        data["models"] = models
        _write_json(path, data)
    elif aid in ("crush", "pi"):
        data = _read_json(path)
        prov = data.setdefault("providers", {})
        if not isinstance(prov, dict):
            prov = {}
            data["providers"] = prov
        prov["freellmrouter"] = {
            "type": "openai",
            "api": "openai-completions",
            "base_url": base_v1,
            "baseUrl": base_v1,
            "api_key": api_key,
            "apiKey": api_key,
            "models": [{"id": "auto", "name": "FreeLLMRouter Auto"}],
        }
        _write_json(path, data)
    elif aid == "openclaw":
        data = _read_json(path)
        models_obj = data.setdefault("models", {})
        if not isinstance(models_obj, dict):
            models_obj = {}
            data["models"] = models_obj
        prov = models_obj.setdefault("providers", {})
        if not isinstance(prov, dict):
            prov = {}
            models_obj["providers"] = prov
        prov["freellmrouter"] = {
            "baseUrl": base_v1,
            "apiKey": api_key,
            "api": "openai-completions",
            "models": [{"id": "auto", "name": "FreeLLMRouter Auto"}],
        }
        _write_json(path, data)
    elif aid == "qwen":
        data = _read_json(path)
        data["openaiBaseUrl"] = base_v1
        data["openaiApiKey"] = api_key
        data["model"] = "auto"
        _write_json(path, data)
    elif aid == "mimo":
        data = _read_json(path)
        prov = data.setdefault("provider", {})
        if not isinstance(prov, dict):
            prov = {}
            data["provider"] = prov
        prov["freellmrouter"] = {"baseURL": base_v1, "apiKey": api_key, "model": "auto"}
        _write_json(path, data)
    elif aid in ("deepseek-harness", "reasonix", "zero", "cursor"):
        data = _read_json(path)
        data["provider"] = "openai"
        data["base_url"] = base_v1
        data["baseUrl"] = base_v1
        data["api_key"] = api_key
        data["apiKey"] = api_key
        data["model"] = "auto"
        _write_json(path, data)
    elif aid == "aider":
        _upsert_lines(path, {
            "openai-api-base": base_v1,
            "openai-api-key": api_key,
            "model": "openai/auto",
        }, sep=": ")
    elif aid == "goose":
        _upsert_lines(path, {
            "GOOSE_PROVIDER": "openai",
            "GOOSE_MODEL": "auto",
            "OPENAI_HOST": root_url,
            "OPENAI_BASE_PATH": "v1/chat/completions",
        }, sep=": ")
    elif aid == "hermes":
        _upsert_lines(path, {
            "openai_base_url": base_v1,
            "openai_api_key": api_key,
            "model": "auto",
        }, sep=": ")
    elif aid == "codex":
        path.parent.mkdir(parents=True, exist_ok=True)
        existing = path.read_text(encoding="utf-8") if path.exists() else ""
        block = (
            'model_provider = "freellmrouter"\n'
            'model = "auto"\n\n'
            "[model_providers.freellmrouter]\n"
            'name = "FreeLLMRouter"\n'
            f'base_url = "{base_v1}"\n'
            'env_key = "OPENAI_API_KEY"\n'
        )
        if "[model_providers.freellmrouter]" not in existing:
            content = (existing.rstrip() + "\n\n" + block).lstrip()
            path.write_text(content, encoding="utf-8")
    elif aid == "atomcode":
        _upsert_lines(path, {
            "base_url": f'"{base_v1}"',
            "api_key": f'"{api_key}"',
            "model": '"auto"',
        }, sep=" = ")
    elif aid == "generic":
        _upsert_lines(path, {
            "OPENAI_BASE_URL": base_v1,
            "OPENAI_API_KEY": api_key,
            "OPENAI_MODEL": "auto",
        }, sep="=")
    else:
        data = _read_json(path)
        data.update({"base_url": base_v1, "api_key": api_key, "model": "auto"})
        _write_json(path, data)

    return {
        "ok": True,
        "agent_id": aid,
        "config_path": str(path),
        "backup_path": backup_path,
        "cli_cmd": f"python -m freellmrouter connect {aid} --apply --url {root_url}",
        "docs_url": AGENT_DOCS.get(aid, "https://github.com/parjapatuishant-lgtm/freellmrouter"),
        "message": "Configuration saved",
    }


def _is_configured_for_router(path: Path, root_url: str) -> bool:
    if not path.exists():
        return False
    try:
        txt = path.read_text(encoding="utf-8", errors="ignore").lower()
        root = root_url.rstrip("/").lower()
        return ("freellmrouter" in txt) or ("sk-flr-" in txt) or (bool(root) and root in txt)
    except Exception:
        return False


def remove_agent_config(agent_id: str) -> Dict[str, Any]:
    """Disconnect an agent by restoring its latest backup or removing the generated config."""
    aid = agent_id.strip().lower()
    path = get_agent_config_path(aid)
    restored_from = ""
    backups = sorted(path.parent.glob(f"{path.name}.bak.*")) if path.parent.exists() else []
    if backups:
        latest = backups[-1]
        shutil.move(str(latest), str(path))
        restored_from = str(latest)
    elif path.exists():
        path.unlink()
    return {
        "ok": True,
        "agent_id": aid,
        "config_path": str(path),
        "restored_from": restored_from,
        "exists": False,
    }


def install_agent_cli(agent_id: str, timeout: float = 120.0) -> Dict[str, Any]:
    """Install the agent's CLI via npm/pip/go if supported."""
    aid = agent_id.strip().lower()
    info = AGENT_CLI_INFO.get(aid) or {}
    args: List[str] = list(info.get("args") or [])
    if not args:
        return {
            "ok": False,
            "agent_id": aid,
            "message": info.get("install_cmd") or "No automatic installer available for this tool; use Playground or VS Code extension.",
        }
    tool = args[0]
    if not shutil.which(tool):
        return {
            "ok": False,
            "agent_id": aid,
            "message": f"'{tool}' is not installed on PATH. Install {tool} first, then run: {info.get('install_cmd', '')}",
        }
    try:
        proc = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=(os.name == "nt"),
        )
        installed = bool(shutil.which(info["bin"]))
        if proc.returncode == 0:
            return {"ok": True, "agent_id": aid, "cli_installed": installed, "message": f"Installed {info['bin']}!"}
        err = (proc.stderr or proc.stdout or "Install failed").strip().splitlines()[-1][:180]
        return {"ok": False, "agent_id": aid, "cli_installed": installed, "message": err}
    except Exception as exc:
        return {"ok": False, "agent_id": aid, "cli_installed": False, "message": str(exc)}


def get_agent_setup_info(agent_id: str, gateway_url: str = "http://127.0.0.1:8080") -> Dict[str, Any]:
    aid = agent_id.strip().lower()
    root_url = gateway_url.rstrip("/")
    if root_url.endswith("/v1"):
        root_url = root_url[:-3]
    path = get_agent_config_path(aid)
    cli_meta = AGENT_CLI_INFO.get(aid) or {}
    cli_bin = cli_meta.get("bin", "")
    return {
        "agent_id": aid,
        "config_path": str(path),
        "exists": _is_configured_for_router(path, root_url),
        "cli_bin": cli_bin,
        "cli_installed": bool(shutil.which(cli_bin)) if cli_bin else True,
        "install_cmd": cli_meta.get("install_cmd", ""),
        "can_auto_install": bool(cli_meta.get("args")),
        "cli_cmd": f"python -m freellmrouter connect {aid} --apply --url {root_url}",
        "docs_url": AGENT_DOCS.get(aid, "https://github.com/parjapatuishant-lgtm/freellmrouter"),
    }
