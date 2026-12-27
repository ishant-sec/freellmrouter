"""24/7 Background Watchdog for FreeLLMRouter provider health & auto-recovery."""

import threading
import time
from typing import Dict, List, Optional


class RouterWatchdog:
    """Continuously monitors configured providers, detects failures, and auto-recovers healthy routes."""

    def __init__(self, router, interval_seconds: int = 300):
        self.router = router
        self.interval_seconds = max(30, int(interval_seconds))
        self.running = False
        self.last_check_ts: float = 0.0
        self.checks_run: int = 0
        self.events: List[dict] = []
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def check_once(self) -> List[dict]:
        """Probe configured providers once and update health/cooldown states."""
        now = time.time()
        results: List[dict] = []
        for p in self.router.all_providers():
            if p.id in self.router.disabled_providers:
                continue
            keys = self.router.vault.get_keys(p.id, p.env_var)
            if p.requires_key and not keys:
                continue
            api_key = keys[0] if keys else "ollama"
            url = f"{p.base_url.rstrip('/')}/chat/completions"
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
                "User-Agent": "FreeLLMRouter-Watchdog/1.3",
            }
            payload = {
                "model": p.default_model,
                "messages": [{"role": "user", "content": "ping"}],
                "max_tokens": 1,
                "stream": False,
            }
            st = self.router.stats[p.id]
            t0 = time.perf_counter()
            try:
                code, _ = self.router.http_caller(url, headers, payload, 8.0)
                ms = round((time.perf_counter() - t0) * 1000.0, 1)
                if 200 <= code < 300:
                    if st.cooldown_until > now:
                        self._log_event(p.id, "recovered", f"Recovered ({ms}ms)")
                    st.cooldown_until = 0.0
                    st.last_error = ""
                    st.avg_latency_ms = ms if st.avg_latency_ms == 0 else (st.avg_latency_ms * 0.7 + ms * 0.3)
                    results.append({"id": p.id, "ok": True, "status": "OK", "latency_ms": ms})
                else:
                    st.last_error = f"HTTP {code}"
                    if code in (401, 403, 429, 500, 502, 503, 504):
                        st.cooldown_until = now + self.router.cooldown_seconds
                    self._log_event(p.id, "alert", f"HTTP {code}")
                    results.append({"id": p.id, "ok": False, "status": f"HTTP {code}", "latency_ms": ms})
            except Exception as exc:
                ms = round((time.perf_counter() - t0) * 1000.0, 1)
                st.last_error = str(exc)[:80]
                st.cooldown_until = now + self.router.cooldown_seconds
                self._log_event(p.id, "alert", st.last_error)
                results.append({"id": p.id, "ok": False, "status": "ERROR", "latency_ms": ms})

        self.last_check_ts = time.time()
        self.checks_run += 1
        return results

    def _log_event(self, provider: str, kind: str, detail: str) -> None:
        self.events.append({
            "ts": round(time.time(), 2),
            "provider": provider,
            "kind": kind,
            "detail": detail,
        })
        if len(self.events) > 50:
            self.events = self.events[-50:]

    def start(self) -> None:
        if self.running:
            return
        self.running = True
        self._stop_event.clear()

        def _loop() -> None:
            while not self._stop_event.is_set():
                try:
                    self.check_once()
                except Exception:
                    pass
                self._stop_event.wait(self.interval_seconds)

        self._thread = threading.Thread(target=_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self.running = False
        self._stop_event.set()

    def snapshot(self) -> Dict[str, object]:
        return {
            "running": self.running,
            "interval_seconds": self.interval_seconds,
            "checks_run": self.checks_run,
            "last_check_ts": self.last_check_ts,
            "events": self.events[-15:],
        }
