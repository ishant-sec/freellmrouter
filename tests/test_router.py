import json
from pathlib import Path
import tempfile
import unittest

from freellmrouter.router import SmartRouter
from freellmrouter.vault import KeyVault, decrypt_secret, encrypt_secret


class TestFreeLLMRouter(unittest.TestCase):
    def test_encrypted_vault_roundtrip(self):
        blob = encrypt_secret("sk-test-secret-123", "my-passphrase")
        self.assertNotIn("sk-test-secret-123", json.dumps(blob))
        self.assertEqual(decrypt_secret(blob, "my-passphrase"), "sk-test-secret-123")
        with self.assertRaises(ValueError):
            decrypt_secret(blob, "wrong-passphrase")

    def test_vault_set_get_remove(self):
        with tempfile.TemporaryDirectory() as tmp:
            v = KeyVault(path=Path(tmp) / "vault.json", passphrase="test")
            v.set_key("groq", "gsk_12345")
            self.assertEqual(v.get_key("groq"), "gsk_12345")
            self.assertTrue(v.remove_key("groq"))
            self.assertIsNone(v.get_key("groq"))

    def test_smart_router_automatic_failover(self):
        with tempfile.TemporaryDirectory() as tmp:
            v = KeyVault(path=Path(tmp) / "vault.json", passphrase="test")
            v.set_key("groq", "gsk_fake")
            v.set_key("cerebras", "csk_fake")

            calls = []

            def fake_http(url, headers, payload, timeout):
                calls.append(url)
                if "api.groq.com" in url:
                    return 429, {"error": {"message": "Rate limit exceeded"}}
                return 200, {
                    "id": "chatcmpl-test",
                    "choices": [{"message": {"role": "assistant", "content": "Hello from failover!"}}],
                }

            router = SmartRouter(vault=v, http_caller=fake_http, cooldown_seconds=60.0)
            status, resp = router.route_chat({"model": "auto", "messages": [{"role": "user", "content": "hi"}]})

            self.assertEqual(status, 200)
            self.assertEqual(resp["choices"][0]["message"]["content"], "Hello from failover!")
            self.assertEqual(resp["x_router"]["provider"], "cerebras")
            self.assertTrue(resp["x_router"]["failover_used"])
            self.assertEqual(router.total_failovers, 1)
            self.assertFalse(router.stats["groq"].is_healthy())

            # Next call skips cooling groq and goes directly to cerebras
            calls.clear()
            status2, _ = router.route_chat({"model": "auto", "messages": [{"role": "user", "content": "hi again"}]})
            self.assertEqual(status2, 200)
            self.assertEqual(len(calls), 1)
            self.assertIn("cerebras", calls[0])

    def test_list_models_and_health(self):
        with tempfile.TemporaryDirectory() as tmp:
            v = KeyVault(path=Path(tmp) / "vault.json", passphrase="test")
            v.set_key("gemini", "AIza_fake")
            router = SmartRouter(vault=v)
            models = router.list_models()
            ids = [m["id"] for m in models["data"]]
            self.assertIn("auto", ids)
            self.assertIn("gemini/gemini-2.5-flash", ids)
            health = router.health_snapshot()
            self.assertEqual(health["status"], "ok")

    def test_anthropic_claude_code_translation(self):
        from freellmrouter.server import anthropic_to_openai, openai_to_anthropic

        req = {
            "model": "claude-3-5-sonnet-20241022",
            "system": [{"type": "text", "text": "Be concise."}],
            "messages": [{"role": "user", "content": [{"type": "text", "text": "Hi Claude"}]}],
            "max_tokens": 256,
        }
        oa = anthropic_to_openai(req)
        self.assertEqual(oa["model"], "auto")
        self.assertEqual(oa["messages"][0], {"role": "system", "content": "Be concise."})
        self.assertEqual(oa["messages"][1], {"role": "user", "content": "Hi Claude"})

        ant = openai_to_anthropic(
            {"id": "123", "choices": [{"message": {"content": "Hello!"}}], "usage": {"prompt_tokens": 5, "completion_tokens": 2}},
            "claude-3-5-sonnet-20241022",
        )
        self.assertEqual(ant["type"], "message")
        self.assertEqual(ant["content"][0]["text"], "Hello!")

    def test_multi_key_rotation(self):
        with tempfile.TemporaryDirectory() as tmp:
            v = KeyVault(path=Path(tmp) / "vault.json", passphrase="test")
            v.set_key("groq", "gsk_first_limited")
            v.set_key("groq", "gsk_second_healthy")

            seen_auth = []

            def fake_http(url, headers, payload, timeout):
                seen_auth.append(headers["Authorization"])
                if headers["Authorization"] == "Bearer gsk_first_limited":
                    return 429, {"error": {"message": "Rate limit"}}
                return 200, {"choices": [{"message": {"content": "Key 2 succeeded"}}], "usage": {"total_tokens": 12}}

            router = SmartRouter(vault=v, http_caller=fake_http)
            status, resp = router.route_chat({"model": "auto", "messages": [{"role": "user", "content": "test"}]})
            self.assertEqual(status, 200)
            self.assertEqual(resp["x_router"]["key_index"], 1)
            self.assertEqual(router.stats["groq"].total_tokens, 12)
            self.assertEqual(len(seen_auth), 2)

    def test_streaming_sse_failover(self):
        with tempfile.TemporaryDirectory() as tmp:
            v = KeyVault(path=Path(tmp) / "vault.json", passphrase="test")
            v.set_key("groq", "gsk_bad")
            v.set_key("cerebras", "csk_ok")

            def fake_stream(url, headers, payload, timeout):
                if "groq.com" in url:
                    raise RuntimeError("Upstream down")
                return [
                    b'data: {"choices":[{"delta":{"content":"Hello "}}]}\n\n',
                    b'data: {"choices":[{"delta":{"content":"World"}}]}\n\n',
                    b'data: [DONE]\n\n',
                ]

            router = SmartRouter(vault=v, stream_caller=fake_stream)
            chunks = list(router.route_chat_stream({"model": "auto", "messages": [{"role": "user", "content": "hi"}], "stream": True}))
            joined = b"".join(chunks).decode("utf-8")
            self.assertIn("Hello ", joined)
            self.assertIn("World", joined)
            self.assertIn("[DONE]", joined)
            self.assertEqual(router.stats["cerebras"].successes, 1)

    def test_doctor_and_gateway_key(self):
        from freellmrouter.cli import run_doctor
        with tempfile.TemporaryDirectory() as tmp:
            v = KeyVault(path=Path(tmp) / "vault.json", passphrase="test")
            v.set_key("groq", "gsk_ok")
            v.set_key("__gateway__", "sk-flr-123456")

            def fake_http(url, headers, payload, timeout):
                if "groq.com" in url:
                    return 200, {"choices": [{"message": {"content": "ok"}}]}
                return 401, {"error": {"message": "bad"}}

            r = SmartRouter(vault=v, http_caller=fake_http)
            res = run_doctor(r)
            groq_res = [x for x in res if x["id"] == "groq"][0]
            self.assertEqual(groq_res["status"], "OK")
            self.assertEqual(v.get_key("__gateway__"), "sk-flr-123456")

    def test_watchdog_probe_and_recovery(self):
        from freellmrouter.watchdog import RouterWatchdog
        with tempfile.TemporaryDirectory() as tmp:
            v = KeyVault(path=Path(tmp) / "vault.json", passphrase="test")
            v.set_key("groq", "gsk_test")
            state = {"healthy": False}

            def fake_http(url, headers, payload, timeout):
                if "groq.com" in url:
                    return (200, {"choices": [{"message": {"content": "pong"}}]}) if state["healthy"] else (429, {"error": {"message": "limit"}})
                return 503, {}

            r = SmartRouter(vault=v, http_caller=fake_http)
            wd = RouterWatchdog(r, interval_seconds=60)
            res1 = wd.check_once()
            self.assertFalse([x for x in res1 if x["id"] == "groq"][0]["ok"])
            self.assertFalse(r.stats["groq"].is_healthy())

            state["healthy"] = True
            res2 = wd.check_once()
            self.assertTrue([x for x in res2 if x["id"] == "groq"][0]["ok"])
            self.assertTrue(r.stats["groq"].is_healthy())


if __name__ == "__main__":
    unittest.main()
