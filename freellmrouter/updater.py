"""Self-updating helper for FreeLLMRouter using git / GitHub."""

from pathlib import Path
import subprocess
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
    rc_remote, remote_out = _run_git("ls-remote", "origin", "refs/heads/main")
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


def apply_update() -> Dict[str, object]:
    """Fast-forward pull latest changes from origin/main."""
    if not (REPO_ROOT / ".git").exists():
        return {"ok": False, "updated": False, "message": "Not a git install"}
    rc_before, before = _run_git("rev-parse", "--short", "HEAD")
    rc, out = _run_git("pull", "--ff-only", "origin", "main", timeout=20.0)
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
