"""ทดสอบตัวเลือกและการส่งต่อผ่านทางเดินแชทจริง โดยใช้ค่ายจำลองทั้งหมด"""
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import brains
import usage


class QuotaTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.enterContext(patch.object(usage, "USAGE_FILE", Path(directory.name) / "usage.json"))
        self.enterContext(patch.object(usage, "_limits", {}))
        self.calls = []
        self.backup = "antigravity:auto"
        self.error = "โควตา Claude Code เต็มชั่วคราว"
        self.partial = False

        def primary(*args):
            self.calls.append("primary")
            if self.partial:
                yield "เริ่ม"
            if self.error:
                raise brains.BrainError(self.error)
            yield "พร้อมแล้ว"

        def alternate(*args):
            self.calls.append("backup")
            brains._tl.exact = (11, 22)
            yield "คำตอบ"

        self.enterContext(patch.multiple(brains, _claude_code=primary, _codex=primary,
                          _antigravity=alternate, ready=lambda kind: True,
                          role=lambda role: self.backup if role == "backup" else ""))
        usage.connect(brains)
        usage.connect(brains)

    def ask(self, brain="claudecode:sonnet", images=None):
        return "".join(usage.chat(brains.stream, "system", [{"role":"user", "content":"hi"}], brain, images))

    def status(self):
        return {p["id"]: p for p in usage.summary(ready=lambda k: True)["providers"]}

    def test_consent_once_per_question(self):
        self.assertFalse(usage.automatic())
        with ThreadPoolExecutor(1) as executor:
            for allow in (False, True):
                self.calls.clear()
                future = executor.submit(self.ask)
                for _ in range(200):
                    q = usage.pending()
                    if q or future.done():
                        break
                    time.sleep(.01)
                self.assertIn("Antigravity", q["question"])
                self.assertEqual(self.calls, ["primary"])
                self.assertFalse(usage.decide("wrong", True))
                self.assertTrue(usage.decide(q["id"], allow))
                reply = future.result(timeout=3)
                self.assertFalse(usage.decide(q["id"], True))
                self.assertEqual("คำตอบ" in reply, allow)
                self.assertEqual("backup" in self.calls, allow)
                self.assertFalse(usage.pending())

    def test_no_prompt_window_does_not_send_or_wait(self):
        reply = "".join(usage.chat(brains.stream, "system", [], "claudecode:test", can_prompt=False))
        self.assertIn("เปิดหน้าแชท", reply)
        self.assertEqual(self.calls, ["primary"])

    def test_automatic_and_totals(self):
        usage.set_automatic(True)
        reply = self.ask()
        self.assertIn("Claude Code โควตาหมด", reply)
        self.assertIn("Antigravity", reply)
        self.assertEqual(self.calls, ["primary", "backup"])
        usage.record("builtin:a", 1, 3, False)
        usage.record("ollama:b", 4, 2, False)
        usage.record("codex:m1", 10, 2, True)
        usage.record("codex:m2", 8, 1, False)
        info = self.status()
        self.assertEqual(info["local"]["state"], "free")
        self.assertEqual(info["local"]["week"]["tokens"], 10)
        self.assertEqual(info["codex"]["today"], {"tokens":21, "estimated":True})
        self.assertEqual(info["antigravity"]["today"], {"tokens":33, "estimated":False})
        self.assertEqual(info["claudecode"]["state"], "full")
        self.assertIsNone(info["claudecode"]["reset"])
        self.error = None
        self.assertIn("พร้อมแล้ว", self.ask())
        self.assertEqual(self.status()["claudecode"]["state"], "ready")

    def test_known_reset(self):
        usage.set_automatic(True)
        now = int(time.time())
        self.error = f"โควตา Codex เต็ม resets_at: {now + 90}"
        self.ask("codex:test")
        self.assertEqual(self.status()["codex"]["reset"], now + 90)
        self.ask("codex:test")
        self.assertEqual(self.calls, ["primary", "backup", "backup"])
        with patch.object(usage.time, "time", return_value=now+91):
            self.assertEqual(self.status()["codex"]["state"], "ready")

    def test_block_unsafe_fallback(self):
        usage.set_automatic(True)
        self.assertIn("ไม่มีสมองสำรอง", self.ask(images=[b"sample"]))
        usage._mark("antigravity", brains.BrainError("429"))
        self.assertIn("ไม่มีสมองสำรอง", self.ask())
        self.backup = "codex:test"
        self.assertIn("ไม่มีสมองสำรอง", self.ask("codex:test"))
        self.partial = True
        with self.assertRaises(brains.BrainError):
            self.ask()
        self.assertEqual(self.calls, ["primary"] * 4)

    def test_login_limits_expire(self):
        now = int(time.time())
        usage.observe_limits("claudecode", {"rate_limit_info":{"unifiedWindows":{
            "five_hour":{"utilization":0.32, "resetsAt":now+50},
            "seven_day":{"utilization":1, "resetsAt":now+30}}}})
        usage.observe_limits("codex", {"rate_limits":{"primary":{
            "usedPercent":41, "windowDurationMins":300, "resetsAt":now+60}}})
        self.assertEqual(self.status()["codex"]["windows"][0]["left"],59)
        self.assertEqual(self.status()["claudecode"]["state"], "full")
        with patch.object(usage.time, "time", return_value=now+40):
            self.assertEqual(self.status()["claudecode"]["windows"][0]["left"],68)
        with patch.object(usage.time, "time", return_value=now+70):
            self.assertEqual(self.status()["codex"]["windows"], [])

    def test_openai_image_and_billing(self):
        import httpx
        self.enterContext(patch.object(brains, "SECRETS_FILE", usage.USAGE_FILE.with_name("mock.json")))
        brains.set_key("fake", "openai")
        lines = ['data: {"type":"response.output_text.delta","delta":"ok"}',
                 'data: {"type":"response.completed","response":{"usage":{"input_tokens":15,"output_tokens":5}}}']
        with patch.object(httpx, "stream") as stream:
            response = stream.return_value.__enter__.return_value
            response.status_code = 200
            response.iter_lines.return_value = lines
            self.assertEqual(self.ask("openai:gpt-5.4-mini", [b"sample"]), "ok")
            body = stream.call_args.kwargs["json"]
            self.assertFalse(body["store"])
            self.assertEqual(body["input"][-1]["content"][-1]["type"], "input_image")
            response.status_code = 401
            with self.assertRaises(brains.BrainError):
                self.ask("openai:gpt-5.4")
        usage.record("codex:a", 30, 12, True)
        usage.record("claude:a", 2, 3, True)
        usage.record("gemini:b", 1, 2, False)
        totals = usage.summary()["api"]
        for period in ("today","week"):
            self.assertEqual([r["tokens"] for r in totals[period]], [20,5,3])
        brains.set_key("", "openai")
        self.assertFalse(brains.has_key("openai"))
