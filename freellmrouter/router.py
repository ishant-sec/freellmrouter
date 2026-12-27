"""Smart LLM Router with Health Tracking & Automatic Failover."""

from dataclasses import dataclass, field
import json
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import urllib.error
import urllib.request

from .providers import PROVIDERS, ProviderConfig, ordered_providers
from .vault import KeyVault


@dataclass
class ProviderStats:
    requests: int = 0
    successes: int = 0
    failures: int = 0
    total_tokens: int = 0
    cooldown_until: float = 0.0
    avg_latency_ms: float = 0.0
    last_error: str = ""

    def is_healthy(self, now: Optional[float] = None) -> bool:
        t = now if now is not None else time.time()
        return t >= self.cooldown_until


def default_http_caller(url: str, headers: Dict[str, str], payload: dict, timeout: float = 30.0) -> Tuple[int, dict]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8", errors="ignore"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="ignore")
        try:
            parsed = json.loads(err_body)
        except Exception:
            parsed = {"error": {"message": err_body or f"HTTP {exc.code}"}}
        return exc.code, parsed


class SmartRouter:
    """Routes OpenAI-compatible /v1/chat/completions requests with automatic failover."""

    def __init__(
        self,
        vault: Optional[KeyVault] = None,
        http_caller: Callable[[str, Dict[str, str], dict, float], Tuple[int, dict]] = default_http_caller,
        cooldown_seconds: float = 45.0,
    ):
        self.vault = vault or KeyVault()
        self.http_caller = http_caller
        self.cooldown_seconds = cooldown_seconds
        self.stats: Dict[str, ProviderStats] = {pid: ProviderStats() for pid in PROVIDERS}
        self.total_requests = 0
        self.total_failovers = 0

    def _candidate_chain(self, requested_model: str) -> List[Tuple[ProviderConfig, str]]:
        """Build ordered (provider, model_name) candidates based on model string and health."""
        now = time.time()
        candidates: List[Tuple[ProviderConfig, str]] = []

        if requested_model and requested_model != "auto" and "/" in requested_model:
            prefix, model_part = requested_model.split("/", 1)
            if prefix in PROVIDERS:
                p = PROVIDERS[prefix]
                key = self.vault.get_key(p.id, p.env_var)
                if key or not p.requires_key:
                    candidates.append((p, model_part))

        # Add remaining healthy configured providers as failover chain
        healthy: List[Tuple[ProviderConfig, str]] = []
        cooling: List[Tuple[ProviderConfig, str]] = []
        already = {c[0].id for c in candidates}

        for p in ordered_providers():
            if p.id in already:
                continue
            key = self.vault.get_key(p.id, p.env_var)
            if p.requires_key and not key:
                continue
            models_to_try = (p.default_model, *p.fallback_models)
            for m in models_to_try:
                if self.stats[p.id].is_healthy(now):
                    healthy.append((p, m))
                else:
                    cooling.append((p, m))

        return candidates + healthy + cooling

    def route_chat(self, request_body: dict) -> Tuple[int, dict]:
        """Execute chat completion with automatic failover across healthy providers."""
        self.total_requests += 1
        requested_model = str(request_body.get("model") or "auto")
        candidates = self._candidate_chain(requested_model)

        if not candidates:
            return 503, {
                "error": {
                    "message": "No LLM providers configured. Run `freellmrouter add-key <provider> <key>` or set an API key env var.",
                    "type": "no_providers_configured",
                }
            }

        errors: List[str] = []
        skip_providers = set()
        attempt = 0
        for provider, model_name in candidates:
            if provider.id in skip_providers:
                continue

            keys = self.vault.get_keys(provider.id, provider.env_var)
            if not keys:
                keys = ["ollama"]

            for key_idx, api_key in enumerate(keys):
                if attempt > 0:
                    self.total_failovers += 1
                attempt += 1

                st = self.stats[provider.id]
                st.requests += 1

                headers = {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                    "User-Agent": "FreeLLMRouter/1.1",
                }
                forward_body = dict(request_body)
                forward_body["model"] = model_name
                forward_body["stream"] = False

                url = f"{provider.base_url.rstrip('/')}/chat/completions"
                t0 = time.perf_counter()
                try:
                    status, data = self.http_caller(url, headers, forward_body, 30.0)
                    elapsed_ms = (time.perf_counter() - t0) * 1000.0
                    if 200 <= status < 300:
                        st.successes += 1
                        st.last_error = ""
                        st.avg_latency_ms = elapsed_ms if st.avg_latency_ms == 0 else (st.avg_latency_ms * 0.7 + elapsed_ms * 0.3)
                        if isinstance(data, dict):
                            usage = data.get("usage") or {}
                            st.total_tokens += int(usage.get("total_tokens", 0) or 0)
                            data.setdefault("x_router", {})
                            data["x_router"] = {
                                "provider": provider.id,
                                "model": model_name,
                                "key_index": key_idx,
                                "latency_ms": round(elapsed_ms, 1),
                                "failover_used": attempt > 1,
                            }
                        return status, data

                    err_msg = ""
                    if isinstance(data, dict):
                        err_msg = data.get("error", {}).get("message", "")
                    st.failures += 1
                    st.last_error = f"HTTP {status}" + (f": {err_msg}" if err_msg else "")
                    errors.append(f"{provider.id}[k{key_idx}]/{model_name}: HTTP {status}" + (f" ({err_msg})" if err_msg else ""))
                    # If 404 (bad model), try next model; if 429/401, try next key if available, else cooldown provider
                    if status == 404:
                        break
                    if key_idx == len(keys) - 1:
                        skip_providers.add(provider.id)
                        if status in (401, 403, 429, 500, 502, 503, 504):
                            st.cooldown_until = time.time() + self.cooldown_seconds
                except Exception as exc:
                    st.failures += 1
                    st.last_error = str(exc)
                    errors.append(f"{provider.id}[k{key_idx}]/{model_name}: {exc}")
                    if key_idx == len(keys) - 1:
                        skip_providers.add(provider.id)
                        st.cooldown_until = time.time() + self.cooldown_seconds

        return 502, {
            "error": {
                "message": "All configured providers failed: " + " | ".join(errors),
                "type": "all_providers_failed",
            }
        }

    def list_models(self) -> dict:
        now = time.time()
        models: List[dict] = [
            {
                "id": "auto",
                "object": "model",
                "created": int(now),
                "owned_by": "freellmrouter",
            }
        ]
        for p in ordered_providers():
            key = self.vault.get_key(p.id, p.env_var)
            if key or not p.requires_key:
                models.append(
                    {
                        "id": f"{p.id}/{p.default_model}",
                        "object": "model",
                        "created": int(now),
                        "owned_by": p.id,
                    }
                )
        return {"object": "list", "data": models}

    def health_snapshot(self) -> dict:
        now = time.time()
        providers_status = []
        for p in ordered_providers():
            key = self.vault.get_key(p.id, p.env_var)
            st = self.stats[p.id]
            configured = bool(key) or not p.requires_key
            state = "unconfigured"
            if configured:
                state = "healthy" if st.is_healthy(now) else "cooldown"
            limit = p.monthly_token_limit if configured else 0
            remaining = max(0, limit - st.total_tokens) if configured else 0
            providers_status.append(
                {
                    "id": p.id,
                    "name": p.name,
                    "default_model": p.default_model,
                    "state": state,
                    "requests": st.requests,
                    "successes": st.successes,
                    "failures": st.failures,
                    "total_tokens": st.total_tokens,
                    "monthly_limit": limit,
                    "remaining_tokens": remaining,
                    "avg_latency_ms": round(st.avg_latency_ms, 1),
                    "last_error": st.last_error,
                }
            )
        total_used = sum(s.total_tokens for s in self.stats.values())
        total_budget = sum(ps["monthly_limit"] for ps in providers_status)
        return {
            "status": "ok",
            "total_requests": self.total_requests,
            "total_failovers": self.total_failovers,
            "total_tokens": total_used,
            "total_budget": total_budget,
            "total_remaining": max(0, total_budget - total_used),
            "providers": providers_status,
        }
