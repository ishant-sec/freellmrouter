"""Smart LLM Router with Health Tracking & Automatic Failover."""

from dataclasses import dataclass, field
import json
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
import urllib.error
import urllib.request

from .providers import NO_QUOTA_MODELS, PROVIDERS, ProviderConfig, ordered_providers
from .vault import KeyVault


@dataclass
class ProviderStats:
    requests: int = 0
    successes: int = 0
    failures: int = 0
    total_tokens: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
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


def default_stream_caller(url: str, headers: Dict[str, str], payload: dict, timeout: float = 60.0):
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    resp = urllib.request.urlopen(req, timeout=timeout)
    return resp


class SmartRouter:
    """Routes OpenAI-compatible /v1/chat/completions requests with automatic failover."""

    def __init__(
        self,
        vault: Optional[KeyVault] = None,
        http_caller: Callable[[str, Dict[str, str], dict, float], Tuple[int, dict]] = default_http_caller,
        stream_caller: Callable[[str, Dict[str, str], dict, float], Any] = default_stream_caller,
        cooldown_seconds: float = 45.0,
    ):
        self.vault = vault or KeyVault()
        self.http_caller = http_caller
        self.stream_caller = stream_caller
        self.cooldown_seconds = cooldown_seconds
        self.stats: Dict[str, ProviderStats] = {pid: ProviderStats() for pid in PROVIDERS}
        self.custom_providers: Dict[str, ProviderConfig] = {}
        self._custom_path = self.vault.path.parent / "custom_providers.json"
        self._load_custom_providers()
        self.total_requests = 0
        self.total_failovers = 0
        self.routing_strategy = "fastest"
        self.disabled_providers: set = set()
        self.request_log: List[dict] = []

    def _load_custom_providers(self) -> None:
        if not self._custom_path.exists():
            return
        try:
            items = json.loads(self._custom_path.read_text(encoding="utf-8"))
            for item in items:
                pid = str(item["id"])
                cfg = ProviderConfig(
                    id=pid,
                    name=str(item["name"]),
                    base_url=str(item["base_url"]),
                    default_model=str(item["default_model"]),
                    env_var=f"CUSTOM_{pid.upper()}_API_KEY",
                    requires_key=bool(item.get("requires_key", True)),
                    priority=50,
                )
                self.custom_providers[pid] = cfg
                self.stats.setdefault(pid, ProviderStats())
        except Exception:
            pass

    def _save_custom_providers(self) -> None:
        self._custom_path.parent.mkdir(parents=True, exist_ok=True)
        payload = [
            {
                "id": p.id,
                "name": p.name,
                "base_url": p.base_url,
                "default_model": p.default_model,
                "requires_key": p.requires_key,
            }
            for p in self.custom_providers.values()
        ]
        self._custom_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def add_custom_provider(self, name: str, base_url: str, default_model: str, api_key: str = "") -> ProviderConfig:
        slug = "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-") or "custom"
        pid = f"custom-{slug}"
        cfg = ProviderConfig(
            id=pid,
            name=name.strip(),
            base_url=base_url.strip().rstrip("/"),
            default_model=default_model.strip(),
            env_var=f"CUSTOM_{slug.upper()}_API_KEY",
            requires_key=bool(api_key.strip()),
            priority=50,
        )
        self.custom_providers[pid] = cfg
        self.stats.setdefault(pid, ProviderStats())
        if api_key.strip():
            self.vault.set_key(pid, api_key.strip())
        self._save_custom_providers()
        return cfg

    def remove_custom_provider(self, pid: str) -> bool:
        if pid not in self.custom_providers:
            return False
        del self.custom_providers[pid]
        self.vault.remove_key(pid)
        self._save_custom_providers()
        return True

    def all_providers(self) -> List[ProviderConfig]:
        return ordered_providers() + list(self.custom_providers.values())

    def set_strategy(self, strategy: str) -> str:
        allowed = {"manual", "balanced", "smartest", "fastest", "reliable"}
        s = strategy.strip().lower()
        if s in allowed:
            self.routing_strategy = s
        return self.routing_strategy

    def toggle_provider(self, provider_id: str, enabled: bool) -> bool:
        if enabled:
            self.disabled_providers.discard(provider_id)
        else:
            self.disabled_providers.add(provider_id)
        return provider_id not in self.disabled_providers

    def _candidate_chain(self, requested_model: str) -> List[Tuple[ProviderConfig, str]]:
        """Build ordered (provider, model_name) candidates based on model string and health."""
        now = time.time()
        candidates: List[Tuple[ProviderConfig, str]] = []
        pmap = {p.id: p for p in self.all_providers()}

        if requested_model and requested_model != "auto" and "/" in requested_model:
            prefix, model_part = requested_model.split("/", 1)
            if prefix in pmap and prefix not in self.disabled_providers:
                p = pmap[prefix]
                key = self.vault.get_key(p.id, p.env_var)
                if key or not p.requires_key:
                    candidates.append((p, model_part))

        # Add remaining healthy configured providers as failover chain
        healthy: List[Tuple[ProviderConfig, str]] = []
        cooling: List[Tuple[ProviderConfig, str]] = []
        already = {c[0].id for c in candidates}

        providers_list = [p for p in self.all_providers() if p.id not in self.disabled_providers and p.id not in already]
        if self.routing_strategy == "fastest":
            providers_list.sort(key=lambda p: (self.stats[p.id].avg_latency_ms or 999999.0, p.priority))
        elif self.routing_strategy == "reliable":
            providers_list.sort(key=lambda p: (self.stats[p.id].failures, -self.stats[p.id].successes, p.priority))

        for p in providers_list:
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
                agent_name = str(request_body.get("_agent") or "API / Playground")
                forward_body = {k: v for k, v in request_body.items() if k != "_agent"}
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
                            in_tok = int(usage.get("prompt_tokens", 0) or 0)
                            out_tok = int(usage.get("completion_tokens", 0) or 0)
                            tot_tok = int(usage.get("total_tokens", 0) or (in_tok + out_tok))
                            st.input_tokens += in_tok
                            st.output_tokens += out_tok
                            st.total_tokens += tot_tok
                            self.request_log.append({
                                "ts": round(time.time(), 2),
                                "provider": provider.id,
                                "model": model_name,
                                "agent": agent_name,
                                "latency_ms": round(elapsed_ms, 1),
                                "tokens": tot_tok,
                                "input_tokens": in_tok,
                                "output_tokens": out_tok,
                                "ok": True,
                            })
                            if len(self.request_log) > 100:
                                self.request_log = self.request_log[-100:]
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
                    self.request_log.append({
                        "ts": round(time.time(), 2),
                        "provider": provider.id,
                        "model": model_name,
                        "agent": agent_name,
                        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                        "tokens": 0,
                        "ok": False,
                        "error": st.last_error,
                    })
                    if len(self.request_log) > 100:
                        self.request_log = self.request_log[-100:]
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
                    self.request_log.append({
                        "ts": round(time.time(), 2),
                        "provider": provider.id,
                        "model": model_name,
                        "agent": agent_name,
                        "latency_ms": round((time.perf_counter() - t0) * 1000.0, 1),
                        "tokens": 0,
                        "ok": False,
                        "error": st.last_error,
                    })
                    if len(self.request_log) > 100:
                        self.request_log = self.request_log[-100:]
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

    def route_chat_stream(self, request_body: dict):
        """Yield SSE chunks token-by-token from the first healthy upstream provider."""
        self.total_requests += 1
        requested_model = str(request_body.get("model") or "auto")
        candidates = self._candidate_chain(requested_model)
        if not candidates:
            err = {"error": {"message": "No LLM providers configured.", "type": "no_providers_configured"}}
            yield f"data: {json.dumps(err)}\n\ndata: [DONE]\n\n".encode("utf-8")
            return

        errors: List[str] = []
        skip_providers = set()
        attempt = 0
        for provider, model_name in candidates:
            if provider.id in skip_providers:
                continue
            keys = self.vault.get_keys(provider.id, provider.env_var) or ["ollama"]
            for key_idx, api_key in enumerate(keys):
                if attempt > 0:
                    self.total_failovers += 1
                attempt += 1
                st = self.stats[provider.id]
                st.requests += 1
                headers = {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                    "User-Agent": "FreeLLMRouter/1.3",
                }
                agent_name = str(request_body.get("_agent") or "API / Playground")
                forward_body = {k: v for k, v in request_body.items() if k != "_agent"}
                forward_body["model"] = model_name
                forward_body["stream"] = True
                url = f"{provider.base_url.rstrip('/')}/chat/completions"
                t0 = time.perf_counter()
                try:
                    resp = self.stream_caller(url, headers, forward_body, 60.0)
                    st.successes += 1
                    st.last_error = ""
                    saw_done = False
                    for raw_line in resp:
                        line = raw_line if isinstance(raw_line, bytes) else str(raw_line).encode("utf-8")
                        if b"[DONE]" in line:
                            saw_done = True
                        yield line if line.endswith(b"\n") else (line + b"\n")
                    elapsed_ms = (time.perf_counter() - t0) * 1000.0
                    st.avg_latency_ms = elapsed_ms if st.avg_latency_ms == 0 else (st.avg_latency_ms * 0.7 + elapsed_ms * 0.3)
                    self.request_log.append({
                        "ts": round(time.time(), 2),
                        "provider": provider.id,
                        "model": model_name,
                        "agent": agent_name,
                        "latency_ms": round(elapsed_ms, 1),
                        "tokens": 0,
                        "ok": True,
                    })
                    if len(self.request_log) > 100:
                        self.request_log = self.request_log[-100:]
                    if not saw_done:
                        yield b"data: [DONE]\n\n"
                    return
                except Exception as exc:
                    st.failures += 1
                    st.last_error = str(exc)
                    errors.append(f"{provider.id}[k{key_idx}]/{model_name}: {exc}")
                    if key_idx == len(keys) - 1:
                        skip_providers.add(provider.id)
                        st.cooldown_until = time.time() + self.cooldown_seconds

        err = {"error": {"message": "All configured providers failed: " + " | ".join(errors), "type": "all_providers_failed"}}
        yield f"data: {json.dumps(err)}\n\ndata: [DONE]\n\n".encode("utf-8")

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
        for p in self.all_providers():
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
        for p in self.all_providers():
            keys = self.vault.get_keys(p.id, p.env_var)
            st = self.stats[p.id]
            configured = bool(keys) or not p.requires_key
            disabled = p.id in self.disabled_providers
            state = "unconfigured"
            if disabled:
                state = "disabled"
            elif configured:
                state = "healthy" if st.is_healthy(now) else "cooldown"
            limit = p.monthly_token_limit if (configured and not disabled) else 0
            remaining = max(0, limit - st.total_tokens) if (configured and not disabled) else 0
            providers_status.append(
                {
                    "id": p.id,
                    "name": p.name,
                    "custom": p.id in self.custom_providers,
                    "default_model": p.default_model,
                    "requires_key": p.requires_key,
                    "key_count": len(keys) if keys else (1 if not p.requires_key else 0),
                    "disabled": disabled,
                    "state": state,
                    "requests": st.requests,
                    "successes": st.successes,
                    "failures": st.failures,
                    "total_tokens": st.total_tokens,
                    "input_tokens": st.input_tokens,
                    "output_tokens": st.output_tokens,
                    "monthly_limit": limit,
                    "remaining_tokens": remaining,
                    "avg_latency_ms": round(st.avg_latency_ms, 1),
                    "last_error": st.last_error,
                }
            )
        total_used = sum(s.total_tokens for s in self.stats.values())
        total_in = sum(s.input_tokens for s in self.stats.values())
        total_out = sum(s.output_tokens for s in self.stats.values())
        total_succ = sum(s.successes for s in self.stats.values())
        total_att = sum(s.requests for s in self.stats.values())
        success_rate = round((total_succ / total_att) * 100.0, 1) if total_att else 0.0
        latencies = sorted(r["latency_ms"] for r in self.request_log if r.get("ok"))
        avg_lat = round(sum(latencies) / len(latencies), 1) if latencies else 0.0
        p95_lat = round(latencies[int(0.95 * (len(latencies) - 1))], 1) if latencies else 0.0
        est_savings = round((total_in * 0.0000025) + (total_out * 0.000010), 2)
        total_budget = sum(ps["monthly_limit"] for ps in providers_status)
        hidden_providers = [ps["id"] for ps in providers_status if ps["state"] == "unconfigured"]

        scored_models = []
        seen_ids = set()
        catalog_entries = [(p.id, p.default_model) for p in self.all_providers()[:14]] + [
            (m["provider"], m["id"]) for m in NO_QUOTA_MODELS
        ]
        for idx, (pid, mid) in enumerate(catalog_entries):
            key_pair = f"{pid}/{mid}"
            if key_pair in seen_ids:
                continue
            seen_ids.add(key_pair)
            st = self.stats.get(pid, ProviderStats())
            rel = round((st.successes / st.requests) * 100.0, 1) if st.requests else None
            spd = round(st.avg_latency_ms, 0) if st.avg_latency_ms else None
            low = mid.lower()
            intel = 98 if "gemini-2.5" in low or "3.5" in low or "3.7" in low else (
                75 if "120b" in low or "70b" in low or "72b" in low or "405b" in low or "r1" in low or "v3" in low else (
                    51 if "32b" in low or "27b" in low or "24b" in low or "small" in low else 28
                )
            )
            rel_norm = (rel / 100.0) if rel is not None else 0.5
            spd_norm = max(0.1, min(1.0, 1.0 - ((spd or 800.0) / 5000.0))) if spd is not None else 0.5
            score = round(0.35 * rel_norm + 0.35 * spd_norm + 0.30 * (intel / 100.0), 3)
            ctx = 1000 if ("gemini" in low or "1m" in low) else (262 if "qwen3" in low or "llama-4" in low else (128 if "70b" in low or "r1" in low else 32))
            scored_models.append({
                "rank": len(scored_models) + 1,
                "id": mid,
                "provider": pid,
                "reliability": rel,
                "speed_ms": spd,
                "intelligence": intel,
                "score": score,
                "context_k": ctx,
                "vision": ("gemini" in low or "vl" in low or "vision" in low or "4o" in low),
                "tools": ("gemini" in low or "gpt" in low or "llama-3.3" in low or "qwen" in low or "mistral" in low),
            })
            if len(scored_models) >= 110:
                break

        return {
            "status": "ok",
            "updated_at": round(now, 2),
            "routing_strategy": self.routing_strategy,
            "total_requests": self.total_requests,
            "total_failovers": self.total_failovers,
            "success_rate": success_rate,
            "total_tokens": total_used,
            "input_tokens": total_in,
            "output_tokens": total_out,
            "avg_latency_ms": avg_lat,
            "p95_latency_ms": p95_lat,
            "est_savings_usd": est_savings,
            "total_budget": total_budget,
            "total_remaining": max(0, total_budget - total_used),
            "history": self.request_log[-30:],
            "no_quota_models": NO_QUOTA_MODELS,
            "scored_models": scored_models,
            "hidden_providers": hidden_providers,
            "providers": providers_status,
        }
