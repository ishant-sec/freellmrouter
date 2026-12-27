"""Authenticated Encrypted Key Vault using Python stdlib (PBKDF2 + SHA256-CTR + HMAC)."""

import base64
import getpass
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
from typing import Dict, Optional

DEFAULT_VAULT_PATH = Path.home() / ".freellmrouter" / "vault.json"


def _default_user_id() -> str:
    if hasattr(os, "getuid"):
        return str(os.getuid())
    try:
        return getpass.getuser()
    except Exception:
        return os.environ.get("USERNAME") or os.environ.get("USER") or "local"


def _derive_keys(passphrase: str, salt: bytes) -> tuple[bytes, bytes]:
    dk = hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), salt, 120_000, dklen=64)
    return dk[:32], dk[32:]


def _keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hashlib.sha256(enc_key + nonce + counter.to_bytes(4, "big")).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def encrypt_secret(plaintext: str, passphrase: str) -> dict:
    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(16)
    enc_key, mac_key = _derive_keys(passphrase, salt)
    pt_bytes = plaintext.encode("utf-8")
    ks = _keystream(enc_key, nonce, len(pt_bytes))
    ct = bytes(a ^ b for a, b in zip(pt_bytes, ks))
    tag = hmac.new(mac_key, salt + nonce + ct, hashlib.sha256).digest()
    return {
        "salt": base64.b64encode(salt).decode("ascii"),
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "ct": base64.b64encode(ct).decode("ascii"),
        "tag": base64.b64encode(tag).decode("ascii"),
    }


def decrypt_secret(blob: dict, passphrase: str) -> str:
    salt = base64.b64decode(blob["salt"])
    nonce = base64.b64decode(blob["nonce"])
    ct = base64.b64decode(blob["ct"])
    tag = base64.b64decode(blob["tag"])
    enc_key, mac_key = _derive_keys(passphrase, salt)
    expected_tag = hmac.new(mac_key, salt + nonce + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Invalid vault passphrase or tampered ciphertext")
    ks = _keystream(enc_key, nonce, len(ct))
    pt = bytes(a ^ b for a, b in zip(ct, ks))
    return pt.decode("utf-8")


class KeyVault:
    """Manage encrypted API keys at rest."""

    def __init__(self, path: Path = DEFAULT_VAULT_PATH, passphrase: Optional[str] = None):
        self.path = Path(path)
        self.passphrase = passphrase or os.environ.get("FREELM_MASTER_KEY") or f"{_default_user_id()}-freellmrouter-local"

    def _load_raw(self) -> Dict[str, dict]:
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _save_raw(self, data: Dict[str, dict]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass

    def set_key(self, provider_id: str, api_key: str) -> None:
        data = self._load_raw()
        pid = provider_id.lower()
        existing = data.get(pid)
        new_blob = encrypt_secret(api_key.strip(), self.passphrase)
        if isinstance(existing, list):
            # Avoid duplicate plaintext key
            plain_existing = [decrypt_secret(b, self.passphrase) for b in existing]
            if api_key.strip() not in plain_existing:
                existing.append(new_blob)
            data[pid] = existing
        elif isinstance(existing, dict):
            if decrypt_secret(existing, self.passphrase) == api_key.strip():
                data[pid] = [existing]
            else:
                data[pid] = [existing, new_blob]
        else:
            data[pid] = [new_blob]
        self._save_raw(data)

    def remove_key(self, provider_id: str) -> bool:
        data = self._load_raw()
        if provider_id.lower() in data:
            del data[provider_id.lower()]
            self._save_raw(data)
            return True
        return False

    def get_keys(self, provider_id: str, env_var: Optional[str] = None) -> list[str]:
        keys: list[str] = []
        if env_var and os.environ.get(env_var):
            for part in os.environ[env_var].split(","):
                if part.strip():
                    keys.append(part.strip())
        data = self._load_raw()
        entry = data.get(provider_id.lower())
        if isinstance(entry, list):
            for blob in entry:
                k = decrypt_secret(blob, self.passphrase)
                if k not in keys:
                    keys.append(k)
        elif isinstance(entry, dict):
            k = decrypt_secret(entry, self.passphrase)
            if k not in keys:
                keys.append(k)
        return keys

    def get_key(self, provider_id: str, env_var: Optional[str] = None) -> Optional[str]:
        keys = self.get_keys(provider_id, env_var)
        return keys[0] if keys else None

    def list_configured(self) -> Dict[str, str]:
        data = self._load_raw()
        out: Dict[str, str] = {}
        for k, v in data.items():
            cnt = len(v) if isinstance(v, list) else 1
            out[k] = f"encrypted-vault ({cnt} key{'s' if cnt > 1 else ''})"
        return out
