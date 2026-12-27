"""Self-updating helper for FreeLLMRouter using git / GitHub."""

import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from typing import Dict


REPO_ROOT = Path(__file__).resolve().parent.parent


def _run_git(*args: str, timeout: float = 10.0) -> tuple[int, str]:
    try:
        proc = subprocess.run(
            ["git", *args],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        out = (proc.stdout or proc.stderr or "").strip()
        return proc.returncode, out
    except Exception as exc:
        return 1, str(exc)


def check_for_update() -> Dict[str, object]:
    """Compare local HEAD with origin/main."""
    if not (REPO_ROOT / ".git").exists():
        return {"supported": False, "update_available": False, "message": "Not a git install"}
    rc_local, local_sha = _run_git("rev-parse", "--short", "HEAD")
    rc_remote, remote_out = _run_git("ls-remote", "origin", "refs/heads/main", timeout=5.0)
    if rc_local != 0 or rc_remote != 0 or not remote_out:
        return {"supported": True, "update_available": False, "local": local_sha, "message": "Offline or remote unreachable"}
    remote_sha = remote_out.split()[0][:len(local_sha)]
    return {
        "supported": True,
        "update_available": local_sha != remote_sha,
        "local": local_sha,
        "remote": remote_sha,
        "message": "Update available" if local_sha != remote_sha else "Up to date",
    }


def apply_update(timeout: float = 12.0) -> Dict[str, object]:
    """Fast-forward pull latest changes from origin/main."""
    if not (REPO_ROOT / ".git").exists():
        return {"ok": False, "updated": False, "message": "Not a git install"}
    rc_before, before = _run_git("rev-parse", "--short", "HEAD")
    rc, out = _run_git("pull", "--ff-only", "origin", "main", timeout=timeout)
    rc_after, after = _run_git("rev-parse", "--short", "HEAD")
    if rc != 0:
        return {"ok": False, "updated": False, "local": before, "message": out or "git pull failed"}
    updated = rc_before == 0 and rc_after == 0 and before != after
    return {
        "ok": True,
        "updated": updated,
        "local": after,
        "message": f"Updated {before} -> {after}!" if updated else f"Already up to date ({after})",
    }


def restart_process(delay: float = 0.6) -> None:
    """Restart the current Python process cleanly so pulled updates take effect immediately."""
    def _do_restart() -> None:
        if delay > 0:
            time.sleep(delay)
        if sys.argv and sys.argv[0].endswith("__main__.py"):
            cmd = [sys.executable, "-m", "freellmrouter", *sys.argv[1:]]
        else:
            cmd = [sys.executable, *sys.argv]
        if os.name == "nt":
            subprocess.Popen(cmd, cwd=str(REPO_ROOT))
            os._exit(0)
        else:
            os.execv(sys.executable, cmd)

    threading.Thread(target=_do_restart, daemon=True).start()


def start_auto_update_loop(interval_seconds: int = 300) -> None:
    """Periodically check GitHub and auto-restart when a new update is pulled."""
    def _loop() -> None:
        while True:
            time.sleep(interval_seconds)
            res = apply_update(timeout=10.0)
            if res.get("updated"):
                print(f"[+] Auto-update: {res['message']} Reloading server...")
                restart_process(delay=0.3)
                return

    threading.Thread(target=_loop, daemon=True).start()
