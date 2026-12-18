"""เชื่อมบัญชี ChatGPT ผ่านตัวช่วยในเครื่อง โดยไม่ส่งข้อมูลลับให้หน้าเว็บ"""
import json
import os
import shutil
import subprocess
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HELPER = ROOT / "chatgpt_login" / "runtime.mjs"
NODE = ROOT / "chatgpt_login" / "node.exe"
_lock = threading.Lock()
_login_thread = None
_login_error = ""


def available():
    return HELPER.is_file() and (NODE.is_file() or bool(shutil.which("node")))


def call(action, **options):
    executable = str(NODE) if NODE.is_file() else shutil.which("node")
    if not executable or not HELPER.is_file():
        return {"ok": False, "code": "not_installed"}
    try:
        result = subprocess.run(
            [executable, str(HELPER)],
            input=json.dumps({"action": action, **options}, ensure_ascii=False).encode("utf-8"),
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=620 if action == "login" else 200,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            env={**os.environ, "NODE_OPTIONS": "", "OPENAI_LOG": ""},
        )
        return json.loads(result.stdout.decode("utf-8"))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {"ok": False, "code": "unavailable"}


def status():
    if _login_thread and _login_thread.is_alive():
        return {"status": "connecting", "sharing": False}
    result = call("status")
    if not result.get("ok"):
        return {"status": "unavailable", "sharing": False, "error": result.get("code")}
    return {**result["result"], "error": _login_error}


def start_login():
    global _login_thread, _login_error
    with _lock:
        if _login_thread and _login_thread.is_alive():
            return False
        _login_error = ""
        def work():
            global _login_error
            result = call("login")
            if not result.get("ok"):
                _login_error = result.get("code", "unavailable")
        _login_thread = threading.Thread(target=work, daemon=True)
        _login_thread.start()
        return True


def disconnect():
    with _lock:
        if _login_thread and _login_thread.is_alive():
            return False
        return bool(call("logout").get("ok"))
