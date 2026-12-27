"""Authenticated Encrypted Key Vault using Python stdlib (PBKDF2 + SHA256-CTR + HMAC)."""

import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
from typing import Dict, Optional

DEFAULT_VAULT_PATH = Path.home() / ".freellmrouter" / "vault.json"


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
        self.passphrase = passphrase or os.environ.get("FREELM_MASTER_KEY") or f"{os.getuid()}-freellmrouter-local"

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
        data[provider_id.lower()] = encrypt_secret(api_key.strip(), self.passphrase)
        self._save_raw(data)

    def remove_key(self, provider_id: str) -> bool:
        data = self._load_raw()
        if provider_id.lower() in data:
            del data[provider_id.lower()]
            self._save_raw(data)
            return True
        return False

    def get_key(self, provider_id: str, env_var: Optional[str] = None) -> Optional[str]:
        if env_var and os.environ.get(env_var):
            return os.environ[env_var].strip()
        data = self._load_raw()
        blob = data.get(provider_id.lower())
        if not blob:
            return None
        return decrypt_secret(blob, self.passphrase)

    def list_configured(self) -> Dict[str, str]:
        data = self._load_raw()
        out: Dict[str, str] = {}
        for k in data:
            out[k] = "encrypted-vault"
        return out
