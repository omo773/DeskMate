"""ระบบเปลี่ยนสมองของเดแม็ก

สมอง = โมเดลที่ใช้คิด สลับได้ตลอด ส่วน "ตัวตน" (ชิปหลัก ความจำ โน้ต) ยังเป็นของเดิมเสมอ
  builtin:<ชื่อ>  สมองในตัวเดแม็ก (engine.py) ไม่ต้องมี Ollama — ค่าเริ่มต้นของเดแม็กตัวใหม่
  ollama:<ชื่อ>   โมเดลใน Ollama (ในเครื่อง ฟรี / หรือโมเดลคลาวด์ของ Ollama ที่ชื่อมีคำว่า cloud)
  claude:<ชื่อ>   Claude ผ่าน Claude API (คิดเงินตามการใช้ จากเครดิตที่เติมไว้ใน console.anthropic.com)
  gemini:<ชื่อ>   Gemini ผ่าน Gemini API ของ Google (กุญแจจาก aistudio.google.com มีแบบฟรีให้ลอง)
"""

import json
import threading

import anthropic
import ollama

import engine
import chatgpt_account

from chip import APP_DIR

SETTINGS_FILE = APP_DIR / "demak_settings.json"
SECRETS_FILE = APP_DIR / "demak_secrets.json"  # เก็บรหัส Claude ไว้ในเครื่องนี้เท่านั้น (ไม่อยู่ในไฟล์สำรองชิป)
DEFAULT_BRAIN = "builtin:qwen3.5-4b"
BUILTIN_LABEL = "สมองในตัว (qwen3.5 4B)"
OLLAMA_OPTIONS = {"num_ctx": 8192}

CLAUDE_MODELS = [
    ("claude-opus-5-5", "Claude Opus 5.5", "ฉลาดที่สุด แพงสุดในสามตัว"),
    ("claude-sonnet-5-5", "Claude Sonnet 5.5", "ฉลาดและเร็ว ราคากลาง ๆ"),
    ("claude-haiku-5-5", "Claude Haiku 5.5", "เร็วและถูกที่สุด"),
]
# Gemini (19 ธ.ค. เช็กกับหน้าเว็บทางการ aistudio.google.com/docs/models): เอาแค่ 3 ตัว รายการจะได้ไม่ยาว
GEMINI_MODELS = [
    ("gemini-3.8-flash", "Gemini 3.8 Flash", "ฉลาดและเร็ว ใช้แบบฟรีได้"),
    ("gemini-3.5-flash-lite", "Gemini 3.5 Flash-Lite", "เร็วและถูกที่สุด"),
    ("gemini-3.1-pro-preview", "Gemini 3.1 Pro", "ฉลาดที่สุด ต้องเปิดจ่ายเงินก่อน (ไม่มีแบบฟรี)"),
]
# ช่องเก็บกุญแจแต่ละค่ายใน demak_secrets.json
OPENAI_MODELS = {"gpt-5.4-mini": "GPT-5.4 mini", "gpt-5.4": "GPT-5.4"}
KEY_NAMES = {"openai": "openai_api_key", "claude": "anthropic_api_key", "gemini": "gemini_api_key"}
# รุ่นที่รองรับ "สมองสำรอง": ถ้า Claude ปฏิเสธจะตอบด้วยเหตุผลด้านความปลอดภัย ระบบของ Anthropic จะลองรุ่นอื่นให้เอง
FALLBACK_MODELS = {"claude-opus-5-5", "claude-sonnet-5-5"}


class BrainError(Exception):
    """สมองตอบไม่ได้ ข้อความเป็นภาษาไทยไว้โชว์ผู้ใช้"""


# ---------- ตั้งค่า ----------
def _read(path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _write(path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def current() -> str:
    brain_id = _read(SETTINGS_FILE).get("brain", DEFAULT_BRAIN)
    if brain_id.startswith("builtin:"):
        engine.use(brain_id.partition(":")[2])  # บอกสมองในตัวว่าเลือกขนาดไหนไว้ (4B/9B)
    return brain_id


def set_current(brain_id: str) -> None:
    s = _read(SETTINGS_FILE)
    s["brain"] = brain_id
    _write(SETTINGS_FILE, s)


def has_key(provider: str = "claude") -> bool:
    return bool(_read(SECRETS_FILE).get(KEY_NAMES[provider]))


def keys() -> dict:
    """ค่ายไหนใส่กุญแจแล้วบ้าง (ไม่ส่งตัวกุญแจออกไป)"""
    return {p: has_key(p) for p in KEY_NAMES}


def set_key(key: str, provider: str = "claude") -> None:
    s = _read(SECRETS_FILE)
    if key.strip():
        s[KEY_NAMES[provider]] = key.strip()
    else:
        s.pop(KEY_NAMES[provider], None)
    _write(SECRETS_FILE, s)


def label(brain_id: str) -> str:
    kind, _, name = brain_id.partition(":")
    if kind == "builtin":
        return engine.MODELS.get(name, engine.MODELS[engine.DEFAULT])["label"]
    if kind == "openai":
        return OPENAI_MODELS.get(name, name) + " (OpenAI API)"
    if kind == "claude":
        return next((l for m, l, _ in CLAUDE_MODELS if m == name), name) + " (API)"
    if kind == "gemini":
        return next((l for m, l, _ in GEMINI_MODELS if m == name), name) + " (API)"
    if kind == "claudecode":
        return next((l for m, l, _ in CLAUDE_CODE_MODELS if m == name), name)
    if kind == "codex":
        return next((l for m, l, _ in CODEX_MODELS if m == name), "Codex")
    if kind == "chatgpt":
        return "ChatGPT " + name + " (บัญชีที่เชื่อม)"
    if kind == "geminicli":
        return next((l for m, l, _ in GEMINI_CLI_MODELS if m == name), "Gemini (บัญชี Google)")
    if kind == "antigravity":
        return next((l for m, l, _ in ANTIGRAVITY_MODELS if m == name), "Antigravity")
    return name


# ---------- รายการสมอง ----------
pulling: dict[str, str] = {}  # โมเดลที่กำลังดาวน์โหลด -> สถานะ


# ---------- แพ็กเกจรายเดือนผ่านโปรแกรมในเครื่อง (Claude Code / Codex) ----------
# ซ่อนไว้ก่อนจนกว่าผู้ใช้จะกด "ใช้" ในหน้า 🧩 เอง และต้องล็อกอินโปรแกรมนั้นไว้แล้ว
# (เก็บใน demak_settings.json ของแอปชุดนั้น ๆ: ติดตั้งชุดใหม่ = เริ่มแบบซ่อน)
def _login_file(kind: str):
    import os
    from pathlib import Path

    home = Path(os.environ.get("USERPROFILE", Path.home()))
    if kind == "claudecode":
        return Path(os.environ.get("CLAUDE_CONFIG_DIR") or home / ".claude") / ".credentials.json"
    return Path(os.environ.get("CODEX_HOME") or home / ".codex") / "auth.json"


def link_info(kind: str) -> dict:
    if kind == "geminicli":  # 1.3.5: Gemini บัญชี Google (gemini_login.py) — Google ปิดแล้ว
        import gemini_login
        installed, logged = gemini_login.installed(), gemini_login.logged_in()
    elif kind == "antigravity":  # 🚀 1.3.9: Antigravity ด้วยบัญชี Google (antigravity.py)
        import antigravity
        installed = antigravity.installed()
        logged = installed and antigravity.logged_in()
    else:
        installed = bool(claude_code_exe() if kind == "claudecode" else codex_exe())
        logged = installed and _login_file(kind).is_file()
    s = _read(SETTINGS_FILE)
    on = s.get("linked", {}).get(kind)
    if on is None and kind in ("geminicli", "antigravity"):  # ล็อกอินผ่านปุ่มในแอปแล้ว = อยากใช้
        on = logged
    if on is None:  # ยังไม่เคยกด: ถ้ากำลังใช้สมองนี้อยู่ ถือว่าเปิดไว้แล้ว (กันสมองหายกลางคัน)
        on = s.get("brain", "").startswith(kind + ":")
    return {"installed": installed, "logged_in": logged, "on": bool(on)}


def ready(kind: str) -> bool:
    i = link_info(kind)
    return i["installed"] and i["logged_in"] and i["on"]


def set_link(kind: str, on: bool) -> str:
    """เปิด/ปิดสมองแพ็กเกจรายเดือน คืนข้อความบอกผู้ใช้ถ้าเปิดไม่ได้ ("" = สำเร็จ)"""
    app = {"claudecode": "Claude Code", "geminicli": "Gemini", "antigravity": "Antigravity"}.get(kind, "Codex")
    if on:
        i = link_info(kind)
        if not i["installed"]:
            return f"ยังไม่มีโปรแกรม {app} ในเครื่องนี้ ติดตั้งก่อนนะคะ"
        if not i["logged_in"]:
            return f"ยังไม่ได้ล็อกอิน {app} เปิด {app} แล้วล็อกอินก่อน แล้วค่อยกดอีกครั้งนะคะ"
    s = _read(SETTINGS_FILE)
    s.setdefault("linked", {})[kind] = on
    if not on:  # เลิกใช้: สมองที่เลือกไว้เป็นของแพ็กเกจนี้ ให้กลับไปใช้สมองในตัวที่โหลดไว้แล้ว
        free = next((f"builtin:{n}" for n in engine.installed()), local_brain())
        for key in ("brain", "translate_brain"):
            if s.get(key, "").startswith(kind + ":"):
                s[key] = free
    _write(SETTINGS_FILE, s)
    return ""


# ---------- สกิลตามสมอง (18 ธ.ค. โอม) ----------
# สมองในตัวช้าเกินไป: ใช้ได้แค่ 🎮 แปลเกม · เปลี่ยนเป็น Claude / ChatGPT แล้วสกิลอื่นเด้งมาเอง
# งานดูจอ (👁️ อ่านจอ / 🖱️ ให้ช่วยทำบนจอ) ต้องเป็นสมองที่ดูรูปได้: Claude แพ็กเกจ, Codex, Claude API
# (ChatGPT แบบเชื่อมบัญชีในแอปยังรับรูปไม่ได้ เลยได้แค่ ค้นเน็ต/โหมดครู)
EYES_NEED = "ต้องใช้สมอง Claude Code หรือ Codex ก่อน สมองในตัวช้าเกินไปสำหรับงานดูจอ เปลี่ยนสมองที่ปุ่ม 🧩"


def smart(brain_id: str | None = None) -> bool:
    """ไม่ใช่สมองในตัว (เร็วพอสำหรับสกิลเสริม)"""
    return (brain_id or current()).partition(":")[0] not in ("builtin", "ollama")


def fast_eyes(brain_id: str | None = None) -> bool:
    kind = (brain_id or current()).partition(":")[0]
    if kind in ("codex", "claudecode", "geminicli"):
        return ready(kind)
    return kind in KEY_NAMES and has_key(kind)


def local_brain() -> str:
    """สมองฟรีในเครื่องที่ใช้ได้ตอนนี้ (ไว้เป็นสมองสำรอง): สมองในตัวถ้าโหลดแล้ว ไม่งั้น qwen ใน Ollama"""
    return DEFAULT_BRAIN if engine.ready() else "ollama:qwen3.5:4b"


def list_brains() -> list[dict]:
    out = [{
        "id": f"builtin:{name}",
        "label": m["label"],
        "kind": "local",
        "note": "อยู่ในตัวแอป ฟรี ไม่ต้องต่อเน็ต ไม่ต้องมี Ollama · ดูภาพได้" if engine.ready(name)
        else f"กดเลือกแล้วจะโหลดสมองให้ {m['size']} (ครั้งเดียว)",
    } for name, m in engine.MODELS.items()]
    try:
        for m in ollama.list().models:
            name = m.model
            cloud = "cloud" in name
            # qwen3.5 ใน Ollama = ตัวเดียวกับสมองในตัว ซ้ำกันเฉย ๆ (18 ธ.ค. โอมให้เอาออก) ยกเว้นตอนกำลังใช้อยู่
            if name.startswith("qwen3.5:") and not cloud and current() != f"ollama:{name}":
                continue
            out.append({
                "id": f"ollama:{name}",
                "label": name,
                "kind": "cloud" if cloud else "local",
                "note": "คลาวด์ของ Ollama (ต้องล็อกอิน Ollama + ต่อเน็ต)" if cloud else "ในเครื่อง ฟรี ไม่ต้องต่อเน็ต",
            })
    except Exception:
        pass  # ไม่มี Ollama หรือไม่ได้เปิดไว้: ใช้สมองในตัวแทนได้
    if ready("claudecode"):
        for alias, name, note in CLAUDE_CODE_MODELS:
            out.append({"id": f"claudecode:{alias}", "label": name, "kind": "claude", "note": note})
    if ready("codex"):
        for model, name, note in CODEX_MODELS:
            out.append({"id": f"codex:{model}", "label": name, "kind": "cloud", "note": note})
    import gemini_login  # นำเข้าในฟังก์ชันแบบเดียวกับที่อื่นในไฟล์นี้ (1.3.7 ลืม → รายการสมองพังบนเครื่องที่ล็อกอิน Google ไว้)
    if ready("geminicli") and not gemini_login.CLOSED:  # Google ปิดแบบล็อกอินฟรีแล้ว (19 ธ.ค., ดู gemini_login.CLOSED)
        for model, name, note in GEMINI_CLI_MODELS:
            out.append({"id": f"geminicli:{model}", "label": name, "kind": "gemini", "note": note})
    if ready("antigravity"):
        for model, name, note in ANTIGRAVITY_MODELS:
            out.append({"id": f"antigravity:{model}", "label": name, "kind": "gemini", "note": note})
    # Claude แบบคีย์ API: โผล่เมื่อใส่กุญแจแล้ว (19 ธ.ค.) หรือกำลังเลือกใช้อยู่
    for model, name, note in CLAUDE_MODELS:
        if has_key() or current() == f"claude:{model}":
            out.append({"id": f"claude:{model}", "label": name + " (API)", "kind": "claude", "note": note + " · จ่ายตามใช้ด้วยกุญแจ API"})
    for model, name, note in GEMINI_MODELS:
        if has_key("gemini") or current() == f"gemini:{model}":
            out.append({"id": f"gemini:{model}", "label": name + " (API)", "kind": "gemini", "note": note + " · ใช้กุญแจ Gemini"})
    if has_key("openai"):
        for model in OPENAI_MODELS:
            out.append({"id": "openai:" + model, "label": label("openai:" + model), "kind": "cloud",
                        "note": "แชทและดูรูป · คิดค่าบริการ API แยกจาก ChatGPT"})
    for b in out:  # 🗂️ กลุ่มตามค่าย ให้หน้าเลือกสมองพับเป็นหมวด ไม่ยาวเป็นหางว่าว
        b["group"] = GROUPS.get(b["id"].partition(":")[0], "other")
    return out


GROUPS = {"openai": "chatgpt", "builtin": "local", "ollama": "local", "claude": "claude", "claudecode": "claude",
          "codex": "chatgpt", "chatgpt": "chatgpt", "gemini": "gemini", "geminicli": "gemini", "antigravity": "gemini"}


# ---------- Claude ผ่าน Claude Code (ใช้แพ็กเกจรายเดือนของเจ้าของ ไม่ต้องมีคีย์) ----------
CLAUDE_CODE_MODELS = [
    ("opus", "Claude Code Opus", "ฉลาดที่สุด ใช้โควตาเยอะสุด"),
    ("sonnet", "Claude Code Sonnet", "ฉลาดและเร็ว"),
    ("haiku", "Claude Code Haiku", "เร็วที่สุด ประหยัดโควตาสุด"),
]


def claude_code_exe():
    import os
    import shutil
    from pathlib import Path

    p = Path(os.environ.get("USERPROFILE", "")) / ".local" / "bin" / "claude.exe"
    if p.is_file():
        return str(p)
    return shutil.which("claude")


def _claude_code(system, history, model, images=None):
    """เรียก Claude Code แบบสั่งงานครั้งเดียว (claude -p) ใช้การล็อกอินแพ็กเกจรายเดือนของเจ้าของ
    ใช้ส่วนตัวเท่านั้น: ถ้าจะแจก/ขายเดแม็กให้คนอื่น ต้องเปลี่ยนไปใช้คีย์ API"""
    import subprocess
    import tempfile

    exe = claude_code_exe()
    if not exe:
        raise BrainError("ยังไม่ได้ติดตั้ง Claude Code")
    # ประวัติแชทล่าสุดเขียนเป็นบทสนทนา แล้วต่อด้วยคำถามล่าสุด
    import json

    turns = history[-8:]
    convo = "\n\n".join(("ผู้ใช้: " if m["role"] == "user" else "คุณ: ") + m["content"] for m in turns[:-1])
    prompt = (f"บทสนทนาก่อนหน้า:\n{convo}\n\n" if convo else "") + (turns[-1]["content"] if turns else "")
    # ส่งคำตอบมาทีละคำ (stream-json) ได้คำแรกก็ส่งต่อเลย เดแม็กจะเริ่มพูดได้ก่อนคิดจบ
    # 18 ธ.ค.: ส่งรูปได้แล้ว (ข้อความแบบ stream-json ใส่รูปไปด้วย) ทดสอบแล้ว Claude ดูรูปออก
    if images:
        import base64
        content = [{"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                "data": base64.b64encode(img).decode()}} for img in images]
        content.append({"type": "text", "text": prompt})
        stdin_data = (json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n").encode("utf-8")
    else:
        stdin_data = prompt.encode("utf-8")
    args = [exe, "-p", *(["--input-format", "stream-json"] if images else []), "--output-format", "stream-json", "--verbose", "--include-partial-messages",
            "--model", model, "--system-prompt", system,
            "--tools", "", "--no-session-persistence", "--strict-mcp-config", "--setting-sources", ""]
    import json
    import threading

    with tempfile.TemporaryDirectory() as empty:  # โฟลเดอร์ว่าง: ไม่ให้ไปอ่านไฟล์โปรเจกต์ไหน
        proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                cwd=empty, creationflags=subprocess.CREATE_NO_WINDOW)
        err_buf = []
        threading.Thread(target=lambda: err_buf.append(proc.stderr.read()), daemon=True).start()
        timer = threading.Timer(180, proc.kill)  # ค้างนานเกิน: ตัดทิ้ง
        timer.start()
        sent, final, failed = "", "", False
        try:
            proc.stdin.write(stdin_data)
            proc.stdin.close()
            for line in proc.stdout:
                try:
                    m = json.loads(line)
                except ValueError:
                    continue
                kind = m.get("type")
                if kind == "rate_limit_event":
                    import usage
                    usage.observe_limits("claudecode", m)
                if kind == "stream_event":
                    e = m.get("event", {})
                    d = e.get("delta", {})
                    if e.get("type") == "content_block_delta" and d.get("type") == "text_delta" and d.get("text"):
                        sent += d["text"]
                        yield d["text"]
                elif kind == "result":
                    failed = bool(m.get("is_error"))
                    u = m.get("usage") or {}
                    if u:  # 📊 โทเคนจริง (รวมส่วนที่ Claude จำไว้ให้)
                        _exact(u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
                               + u.get("cache_creation_input_tokens", 0), u.get("output_tokens", 0))
                    final = str(m.get("result") or "")
            proc.wait(10)
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
    if final.startswith(sent) and len(final) > len(sent) and not failed:
        yield final[len(sent):]  # เผื่อท่อนท้ายไม่ได้มาทีละคำ
    if sent and not failed:
        return
    out = final.strip()
    err = (err_buf[0] if err_buf else b"").decode("utf-8", "replace")
    low = (out + err).lower()
    if "login" in low or "auth" in low:
        raise BrainError("Claude Code ยังไม่ได้ล็อกอิน: เปิด PowerShell แล้วพิมพ์  claude auth login  (ด้วยบัญชีแพ็กเกจรายเดือน)")
    if "limit" in low or "quota" in low:
        raise BrainError("โควตา Claude Code เต็มชั่วคราว รอสักพักแล้วลองใหม่ หรือสลับไปใช้ qwen")
    if not (out or err):
        raise BrainError("Claude Code ตอบช้าเกินไปหรือไม่ตอบ ลองใหม่อีกครั้ง")
    raise BrainError(f"Claude Code ตอบไม่ได้: {(err or out).strip()[:200]}")


# ---------- ChatGPT ผ่าน Codex (ใช้แพ็กเกจ ChatGPT Plus ของเจ้าของ ไม่ต้องมีคีย์) ----------
# ใช้แพ็กเกจ ChatGPT Plus ของเจ้าของ ดูภาพ/อ่านจอได้ · ตอบทีเดียวตอนคิดเสร็จ (คิดแบบเบา ๆ ให้เร็ว)
CODEX_MODELS = [
    ("gpt-6.3-astra", "Codex Astra 6.3", "ฉลาดที่สุด ~8 วิ · อ่านจอได้"),
    ("gpt-6.2-sol", "Codex Sol 6.2", "ฉลาดและเร็ว ~6 วิ · อ่านจอได้"),
    ("gpt-6-luna", "Codex Luna 6", "เร็วที่สุด ประหยัดสุด ~6 วิ · อ่านจอได้"),
]


# 🔑 Gemini ด้วยบัญชี Google (Gemini CLI) — ชื่อย่อของ Gemini CLI เอง ไม่ต้องตามชื่อรุ่นจริง (มันเลือกรุ่นล่าสุดให้)
GEMINI_CLI_MODELS = [
    ("flash", "Gemini Flash (บัญชี Google)", "เร็ว ฟรีด้วยบัญชี Google (มีโควตาต่อวัน) · ดูรูปได้"),
    ("auto", "Gemini อัตโนมัติ (บัญชี Google)", "Gemini เลือกรุ่นเอง เรื่องยากใช้ Pro · ฟรีมีโควตา · ช้ากว่านิด"),
]


# 🚀 Antigravity (บัญชี Google ส่วนตัว ฟรีมีโควตารายสัปดาห์) — "auto" = ไม่ส่ง --model ให้ Antigravity เลือกรุ่นที่บัญชีใช้ได้เอง
#   รหัสรุ่นจาก agy models · เก็บ auto ไว้ตัวแรกสำหรับผู้ใช้เดิมและบัญชีที่มีรุ่นให้เลือกต่างกัน
ANTIGRAVITY_MODELS = [
    ("auto", "Antigravity อัตโนมัติ", "Gemini ของ Google · ฟรีด้วยบัญชี Google (โควตารายสัปดาห์) · ยังดูรูปไม่ได้"),
    ("gemini-helium-low", "Antigravity Helium Low", "ไว กินโควตาน้อย"),
    ("gemini-helium-medium", "Antigravity Helium Medium", "คิดพอประมาณ เหมาะกับงานทั่วไป"),
    ("gemini-helium-high", "Antigravity Helium High", "คิดลึกขึ้น กินโควตามากขึ้น"),
    ("gemini-helium-xhigh", "Antigravity Helium XHigh", "คิดลึกสุด ช้า กินโควตามาก"),
    ("gemini-4-hydrogen-low", "Antigravity Hydrogen Low", "ไว กินโควตาน้อย"),
    ("gemini-4-hydrogen-medium", "Antigravity Hydrogen Medium", "คิดพอประมาณ เหมาะกับงานทั่วไป"),
    ("gemini-4-hydrogen-high", "Antigravity Hydrogen High", "คิดลึกขึ้น กินโควตามากขึ้น"),
    ("gemini-4-hydrogen-xhigh", "Antigravity Hydrogen XHigh", "คิดลึกสุด ช้า กินโควตามาก"),
]


# 🧩 หน้าที่ของแต่ละสมอง (แก้ได้ใน demak_settings.json คีย์ "roles")
#   คุยหลัก = สมองที่เลือกในหน้าเลือกสมอง (Claude Opus: เริ่มพูดไวสุด ~2 วิ)
#   แปลเกม = สมองแปลเกม (Claude Haiku เปิดค้างไว้ ~1 วิ)
ROLES = {
    "vision": "codex:gpt-6.3-astra",  # ดูจอ/ดูรูป: Claude แพ็กเกจดูภาพไม่ได้ ใช้ ChatGPT ตัวฉลาดสุด (อ่านจอต้องแม่น)
    "backup": "codex:gpt-6.2-sol",  # Claude ล่ม/โควตาเต็ม: ChatGPT ตัวเร็วตอบแทน
}


def role(name: str) -> str:
    return {**ROLES, **_read(SETTINGS_FILE).get("roles", {})}.get(name, ROLES.get(name, ""))


def codex_exe():
    import os
    import shutil
    from pathlib import Path

    exe = shutil.which("codex")
    if exe:
        return exe
    pkgs = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    found = sorted(pkgs.glob("OpenAI.Codex_*/codex.exe")) if pkgs.is_dir() else []
    return str(found[-1]) if found else None


def _codex(system, history, model="", images=None):
    """ถาม ChatGPT ผ่าน Codex (codex exec) ด้วยการล็อกอิน ChatGPT ของเจ้าของ
    Codex ไม่ส่งทีละคำ ได้คำตอบทีเดียวตอนคิดเสร็จ · ใช้ส่วนตัวเท่านั้น"""
    import json
    import subprocess
    import tempfile
    from pathlib import Path

    exe = codex_exe()
    if not exe:
        raise BrainError("ยังไม่ได้ติดตั้ง Codex")
    turns = history[-8:]
    convo = "\n\n".join(("ผู้ใช้: " if m["role"] == "user" else "คุณ: ") + m["content"] for m in turns[:-1])
    prompt = (f"<คำสั่งของคุณ>\n{system}\n\nตอบเป็นข้อความคุยกันเท่านั้น ไม่ต้องใช้เครื่องมือ ไม่ต้องรันคำสั่ง ไม่ต้องอ่านไฟล์\n</คำสั่งของคุณ>\n\n"
              + (f"บทสนทนาก่อนหน้า:\n{convo}\n\n" if convo else "")
              + "ข้อความล่าสุดของผู้ใช้:\n" + (turns[-1]["content"] if turns else ""))
    with tempfile.TemporaryDirectory() as empty:  # โฟลเดอร์ว่าง อ่านอย่างเดียว: ไม่ให้แตะไฟล์ไหน
        args = [exe, "exec", "--skip-git-repo-check", "--ephemeral", "--sandbox", "read-only", "--json",
                "-c", 'model_reasoning_effort="low"']  # คุยเล่นไม่ต้องคิดลึก (ค่าในเครื่องตั้งไว้สูงสุด ช้ามาก)
        if model and model != "default":
            args += ["-m", model]
        for i, png in enumerate(images or []):
            p = Path(empty) / f"img{i}.png"
            p.write_bytes(png)
            args += ["-i", str(p)]
        args.append("-")
        try:
            r = subprocess.run(args, input=prompt.encode("utf-8"), capture_output=True, cwd=empty, timeout=180,
                               creationflags=subprocess.CREATE_NO_WINDOW)
        except subprocess.TimeoutExpired:
            raise BrainError("Codex ตอบช้าเกินไป ลองใหม่อีกครั้ง")
    texts, errs = [], []
    for line in r.stdout.decode("utf-8", "replace").splitlines():
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if m.get("rate_limits"):
            import usage
            usage.observe_limits("codex", m)
        item = m.get("item") or {}
        if m.get("type") == "item.completed" and item.get("type") == "agent_message" and item.get("text"):
            texts.append(item["text"])
        elif m.get("type") in ("error", "turn.failed"):
            errs.append(str(m.get("message") or (m.get("error") or {}).get("message") or m))
    if texts:
        yield texts[-1]
        return
    low = (" ".join(errs) + r.stderr.decode("utf-8", "replace")).lower()
    if "login" in low or "auth" in low or "401" in low:
        raise BrainError("Codex ยังไม่ได้ล็อกอิน: เปิด PowerShell แล้วพิมพ์  codex login  (ด้วยบัญชี ChatGPT)")
    if "limit" in low or "quota" in low or "429" in low:
        raise BrainError("โควตา Codex เต็มชั่วคราว รอสักพักแล้วลองใหม่ หรือสลับไปใช้ Claude Code")
    raise BrainError("Codex ตอบไม่ได้: " + (" ".join(errs) or low)[:200])


def _geminicli(system, history, model="flash", images=None):
    """ถาม Gemini ด้วยบัญชี Google ผ่าน Gemini CLI (gemini_login.py) ส่งคำตอบทีละชิ้น"""
    import json
    import tempfile
    from pathlib import Path

    import gemini_login

    if not gemini_login.installed() or not gemini_login.logged_in():
        raise BrainError("ยังไม่ได้เชื่อมบัญชี Google: ไปที่ปุ่มสมอง → Gemini → เชื่อมบัญชี Google")
    turns = history[-8:]
    def text(m):
        c = m["content"]
        return c if isinstance(c, str) else " ".join(p.get("text", "") for p in c if isinstance(p, dict))
    convo = "\n\n".join(("ผู้ใช้: " if m["role"] == "user" else "คุณ: ") + text(m) for m in turns[:-1])
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:  # โฟลเดอร์ว่าง: Gemini อ่านได้แค่รูปที่แนบ
        sysfile = Path(work) / "system.md"
        sysfile.write_text(system + "\n\nตอบเป็นข้อความคุยกันเท่านั้น ไม่ต้องใช้เครื่องมือ", encoding="utf-8")
        refs = ""
        for i, png in enumerate(images or []):
            (Path(work) / f"img{i}.png").write_bytes(png)
            refs += f" @img{i}.png"
        prompt = ((f"บทสนทนาก่อนหน้า:\n{convo}\n\n" if convo else "")
                  + "ข้อความล่าสุดของผู้ใช้:\n" + (text(turns[-1]) if turns else ""))
        p = gemini_login.run(prompt, ask=("ดูรูปที่แนบ:" + refs) if refs else "", model=model or "flash", cwd=work,
                             system_file=str(sysfile), timeout=180)
        got, err, ok = False, "", False
        try:
            for line in p.stdout:
                try:
                    m = json.loads(line)
                except ValueError:
                    continue
                if m.get("type") == "message" and m.get("role") == "assistant" and m.get("content"):
                    got = True
                    yield m["content"]
                elif m.get("type") == "result":
                    st = m.get("stats") or {}
                    _exact(st.get("input_tokens") or st.get("input"), st.get("output_tokens") or st.get("output"))
                    ok = m.get("status") == "success"
                    if not ok:
                        err = str((m.get("error") or {}).get("message") or "")
                elif m.get("type") == "error":
                    err = str(m.get("message") or m)
        finally:
            stderr = gemini_login.done(p)  # Gemini CLI แตกตัวลูกได้: ปิดทั้งกอ
        if got and ok:
            return
        if got and not err:  # ตอบแล้วแต่ไม่มีบรรทัดสรุปผล (โปรแกรมถูกปิดกลางทาง/เกินเวลา)
            err = "คำตอบขาดกลางทาง (ช้าเกินไปหรือเน็ตหลุด)"
        low = (err + " " + stderr).lower()
    if "no longer supported" in low or "antigravity" in low:
        raise BrainError("Google ปิดการใช้ Gemini ฟรีด้วยบัญชีส่วนตัวแบบนี้แล้ว: ไปที่ปุ่มสมอง → Gemini → ใส่กุญแจ API (มีแบบฟรี) แทน")
    if "quota" in low or "429" in low or "exhausted" in low:
        raise BrainError("โควตาฟรีของ Gemini วันนี้หมดแล้ว พรุ่งนี้ใช้ได้ใหม่ หรือสลับไปใช้สมองอื่นก่อน")
    if "auth" in low or "login" in low or "credential" in low or "401" in low:
        raise BrainError("บัญชี Google หลุด: ไปที่ปุ่มสมอง → Gemini → เชื่อมบัญชี Google อีกครั้ง")
    raise BrainError("Gemini ตอบไม่ได้: " + (err or low.strip() or "ไม่มีคำตอบ (ช้าเกินไปหรือเน็ตหลุด)")[:200])


def _antigravity(system, history, model="auto", images=None):
    """ถาม Gemini ผ่าน Antigravity CLI ด้วยบัญชี Google (antigravity.py) ส่งคำตอบทีละชิ้น"""
    import antigravity

    if not antigravity.installed() or not antigravity.logged_in():
        raise BrainError("ยังไม่ได้เชื่อม Antigravity: ไปที่ปุ่มสมอง → Antigravity → เชื่อมบัญชี Google")
    turns = history[-8:]

    def text(m):
        c = m["content"]
        return c if isinstance(c, str) else " ".join(p.get("text", "") for p in c if isinstance(p, dict))
    convo = "\n\n".join(("ผู้ใช้: " if m["role"] == "user" else "คุณ: ") + text(m) for m in turns[:-1])
    # Antigravity ไม่มีช่องคำสั่งระบบ → ใส่ไว้หัวข้อความ · ไม่ให้ใช้เครื่องมือ (โหมด plan + โฟลเดอร์ว่างอยู่แล้ว)
    prompt = ("คำสั่งของคุณ (ทำตามนี้):\n" + system
              + "\n\nตอบเป็นข้อความคุยกันเท่านั้น ไม่ต้องใช้เครื่องมือ ไม่ต้องวางแผน ไม่ต้องอ่านไฟล์"
              + (f"\n\nบทสนทนาก่อนหน้า:\n{convo}" if convo else "")
              + "\n\nข้อความล่าสุดของผู้ใช้:\n" + (text(turns[-1]) if turns else "")
              + ("\n(ผู้ใช้แนบรูปมาด้วย แต่คุณดูรูปไม่ได้ บอกผู้ใช้สั้น ๆ ให้สลับไปสมองที่ดูรูปได้)" if images else ""))
    got, err, res = False, "", None
    for kind, val in antigravity.ask(prompt, model):
        if kind == "text":
            got = True
            yield val
        elif kind == "result":
            res = val
        else:
            err = val
    if res is not None:
        u = res.get("usage") or {}
        _exact(u.get("input_tokens"), u.get("output_tokens"))
        if res.get("status") == "SUCCESS":
            if not got and res.get("response"):  # บางรุ่นไม่ส่งทีละชิ้น ส่งทีเดียวตอนจบ
                yield str(res["response"])
            return
        e = res.get("error")
        err = (e.get("message") if isinstance(e, dict) else e) or f"สถานะ {res.get('status')}"
    if got and not err:
        err = "คำตอบขาดกลางทาง (ช้าเกินไปหรือเน็ตหลุด)"
    low = str(err).lower()
    if "authentication required" in low or "login" in low or "sign in" in low or "unauthenticated" in low:
        raise BrainError("บัญชี Google หลุด: ไปที่ปุ่มสมอง → Antigravity → เชื่อมบัญชี Google อีกครั้ง")
    if "quota" in low or "rate limit" in low or "429" in low or "exhausted" in low:
        raise BrainError("โควตาฟรีของ Antigravity สัปดาห์นี้หมดแล้ว (รีเซ็ตทุกสัปดาห์) สลับไปใช้สมองอื่นก่อนนะคะ")
    raise BrainError("Antigravity ตอบไม่ได้: " + str(err)[:200])


def pull(name: str) -> None:
    """ดาวน์โหลดโมเดลเข้า Ollama (ทำเบื้องหลัง)"""
    def work():
        pulling[name] = "กำลังโหลด…"
        try:
            for p in ollama.pull(name, stream=True):
                if p.total:
                    pulling[name] = f"กำลังโหลด {int((p.completed or 0) * 100 / p.total)}%"
            pulling[name] = "เสร็จแล้ว ✅"
        except Exception as e:
            pulling[name] = f"โหลดไม่สำเร็จ: {getattr(e, 'error', e)}"
    threading.Thread(target=work, daemon=True).start()


# ---------- คิด ----------
_tl = threading.local()  # 📊 สมองที่ตอบจริง + โทเคนจริงที่ค่ายบอกมา (ถ้ามี) ของคำขอนี้


def _exact(tokens_in, tokens_out) -> None:
    """สมองบอกจำนวนโทเคนจริงมา: จดไว้ให้มิเตอร์ใช้แทนตัวเลขประมาณ"""
    try:
        _tl.exact = (int(tokens_in or 0), int(tokens_out or 0))
    except (TypeError, ValueError):
        pass


def stream(system: str, history: list[dict], brain_id: str | None = None, images: list[bytes] | None = None,
           context: str = ""):
    """ด่านกลาง: ทุกงานที่ใช้สมองผ่านตรงนี้ (แชท แปลเกม ทำบนจอ) → นับโทเคนลงมิเตอร์ แล้วส่งต่อให้ _route
    (ของที่ช่วยประหยัดโทเคนในอนาคต เช่น ย่อแชทเก่า ย่อรูป ใส่ที่นี่ที่เดียวได้ผลทุกค่าย)"""
    import usage

    _tl.exact, _tl.used = None, None
    if (brain_id or current()).partition(":")[0] not in ("builtin", "ollama"):
        history = _trim(history)  # 💰 สมองออนไลน์คิดโทเคน: ตัดแชทเก่าที่ยาวเกิน (สมองในเครื่องฟรี ส่งครบเหมือนเดิม)
    out = []
    try:
        for piece in _route(system, history, brain_id, images, context):
            out.append(piece)
            yield piece
    finally:
        if out:  # ตอบได้อย่างน้อยบางส่วน = คิดโทเคนไปแล้ว
            try:
                if _tl.exact:
                    t_in, t_out, exact = *_tl.exact, True
                else:
                    sent = system + context + "".join(str(m.get("content", "")) for m in history)
                    t_in = usage.estimate(sent) + usage.IMAGE_TOKENS * len(images or [])
                    t_out, exact = usage.estimate("".join(out)), False
                usage.record(_tl.used or brain_id or current(), t_in, t_out, exact)
            except Exception as e:  # noqa: BLE001 — มิเตอร์พังต้องไม่ทำให้แชทพัง
                print(f"[usage] จดไม่ได้: {e}")


# 💰 ประหยัดโทเคน (รุ่น 1.3) — ใช้กับสมองออนไลน์ทุกค่าย
KEEP_RECENT = 6        # ข้อความล่าสุดกี่ข้อความที่ส่งครบทุกตัวอักษร
OLD_CHARS = 600        # ข้อความเก่ากว่านั้น ตัดเหลือเท่านี้ (โค้ดยาว ๆ ในคำตอบเก่ากินโทเคนมาก)
HISTORY_BUDGET = 5000  # แชทย้อนหลังรวมไม่เกินประมาณกี่โทเคน (เกินแล้วทิ้งข้อความเก่าสุดก่อน)


def _trim(history: list[dict]) -> list[dict]:
    import usage

    out = []
    for i, m in enumerate(history):
        text = str(m.get("content", ""))
        if i < len(history) - KEEP_RECENT and len(text) > OLD_CHARS:
            m = {**m, "content": text[:OLD_CHARS] + " …(ข้อความเก่า ตัดให้สั้นเพื่อประหยัด)"}
        out.append(m)
    while len(out) > KEEP_RECENT and sum(usage.estimate(str(m.get("content", ""))) for m in out) > HISTORY_BUDGET:
        out.pop(0)
    while out and out[0].get("role") != "user":  # ข้อความแรกต้องเป็นของผู้ใช้
        out.pop(0)
    return out


def _ctx_in_last(history: list[dict], context: str) -> list[dict]:
    """ข้อมูลที่เปลี่ยนทุกคำถาม (โน้ต ผลค้นเน็ต) ใส่ท้ายคำถามล่าสุด แทนการต่อท้ายชิป
    → ส่วนชิปเหมือนเดิมทุกครั้ง ค่ายสมองจำไว้ได้ (แคช) คิดโทเคนถูกลง/ตอบเร็วขึ้น"""
    if not context.strip() or not history or history[-1].get("role") != "user":
        return history
    last = history[-1]
    return history[:-1] + [{**last, "content": f"{last['content']}\n\n[ข้อมูลประกอบคำถามนี้]\n{context.strip()}"}]


def _route(system: str, history: list[dict], brain_id: str | None = None, images: list[bytes] | None = None,
           context: str = ""):
    """ส่งข้อความให้สมองที่เลือก แล้วส่งคำตอบออกมาทีละชิ้น
    images = รูป (PNG) ที่แนบไปกับข้อความล่าสุด ให้สมองที่มองเห็นได้ดู (เช่น ภาพหน้าจอ)
    context = ข้อมูลที่เปลี่ยนทุกคำถาม (โน้ต ผลค้นเน็ต) สมองในตัวจะได้รับแยก ส่วนสมองอื่นต่อท้าย system"""
    brain_id = brain_id or current()
    _tl.used = brain_id
    kind, _, name = brain_id.partition(":")
    # 🧩 แบ่งหน้าที่ (18 ธ.ค. โอมให้เลือก): Claude แพ็กเกจดูภาพไม่ได้ → งานดูจอ/ดูรูปส่งให้ ChatGPT เอง
    if images and kind == "claudecode":
        vision = role("vision")
        if vision and ready("codex") and vision.partition(":")[0] not in ("claudecode", "builtin"):
            got = False
            try:
                for piece in _route(system, history, vision, images, context):
                    if piece:
                        got = True
                    yield piece
                return
            except BrainError:
                if got:
                    raise
        # ไม่มี Codex หรือยังไม่ทันตอบ → Claude ดูรูปเอง (18 ธ.ค. ส่งรูปให้ Claude แพ็กเกจได้แล้ว)
    if kind in ("claude", "gemini", "claudecode"):
        history = _ctx_in_last(history, context)  # 💰 ชิปคงที่ → แคชได้
    elif kind != "builtin":
        system += context
    if kind == "builtin":
        engine.use(name if brain_id.startswith("builtin:") else engine.DEFAULT)
        try:
            yield from engine.stream(system, history, images, context)
        except engine.EngineError as e:
            raise BrainError(str(e)) from e
    elif kind == "claude":
        yield from _claude(system, history, name, images)
    elif kind == "openai":
        yield from _openai(system, history, name, images)
    elif kind == "gemini":
        yield from _gemini(system, history, name, images)
    elif kind == "geminicli":
        yield from _geminicli(system, history, name, images)
    elif kind == "antigravity":
        yield from _antigravity(system, history, name, images)
    elif kind == "claudecode":
        got = False
        try:
            for piece in _claude_code(system, history, name, images):
                got = True
                yield piece
        except BrainError as e:
            backup = role("backup")
            bkind = backup.partition(":")[0]
            # สมองสำรองต้องเปิดใช้+ล็อกอินอยู่ · Antigravity ดูรูปไม่ได้ → มีรูปไม่สลับไปหา (Codex ตรวจ 1.3.10)
            if got or bkind not in ("codex", "antigravity") or not ready(bkind) or (bkind == "antigravity" and images):
                raise
            # Claude Code ล่ม/โควตาเต็ม/ช้าเกิน ก่อนตอบสักคำ → ให้สมองสำรองตอบแทน (คนคุยไม่ต้องสลับสมองเอง)
            print(f"[brains] Claude Code ตอบไม่ได้ ({str(e)[:80]}) ใช้ {backup} แทน")
            _tl.used = backup
            if bkind == "codex":
                yield from _codex(system, history, backup.partition(":")[2], images)
            else:
                yield from _antigravity(system, history, backup.partition(":")[2], images)
    elif kind == "codex":
        yield from _codex(system, history, name, images)
    elif kind == "chatgpt":
        if images:
            raise BrainError("การเชื่อม ChatGPT แบบใหม่นี้ยังรับรูปไม่ได้ เลือกสมองในตัวหรือสมองอื่นที่ดูรูปได้ก่อนนะคะ")
        else:
            messages = [{"role": m["role"], "content": m["content"]} for m in history
                        if m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)]
            result = chatgpt_account.call("chat", model=name, instructions=system, input=messages)
            if not result.get("ok"):
                raise BrainError("ChatGPT ตอบไม่ได้ ตรวจการเชื่อมบัญชีและโควตา แล้วลองอีกครั้ง")
            yield result["result"]["text"]
    else:
        yield from _ollama(system, history, name or "qwen3.5:4b", images)


def _ollama(system, history, model, images=None):
    messages = [{"role": "system", "content": system}, *[dict(m) for m in history]]
    if images and len(messages) > 1:
        messages[-1]["images"] = images
    try:
        for chunk in ollama.chat(model=model, messages=messages, stream=True, think=False, options=OLLAMA_OPTIONS):
            yield chunk.message.content or ""
    except ollama.ResponseError as e:
        if e.status_code == 401:
            raise BrainError("สมองคลาวด์ของ Ollama ต้องล็อกอินก่อน: เปิดแอป Ollama แล้วกด Sign in") from e
        if e.status_code == 404:
            raise BrainError(f"ไม่มีโมเดล {model} ในเครื่อง ลองโหลดจากหน้าเลือกสมองก่อน") from e
        raise BrainError(f"Ollama ตอบกลับว่า: {e.error}") from e
    except ConnectionError as e:
        raise BrainError("เชื่อมต่อ Ollama ไม่ได้ เปิดโปรแกรม Ollama ก่อนนะคะ") from e



def _openai(system, history, model, images=None):
    import base64
    import httpx
    key = _read(SECRETS_FILE).get(KEY_NAMES["openai"])
    if not key or model not in OPENAI_MODELS:
        raise BrainError("ตรวจรุ่นและกุญแจ OpenAI ในหน้าเลือกสมอง")
    messages = [{"role": m["role"], "content": str(m["content"])} for m in history]
    if images:
        if not messages or messages[-1]["role"] != "user":
            raise BrainError("กรุณาแนบรูปพร้อมคำถาม")
        parts = [{"type": "input_text", "text": messages[-1]["content"]}]
        for png in images:
            parts.append({"type": "input_image", "image_url": "data:image/png;base64," + base64.b64encode(png).decode()})
        messages[-1]["content"] = parts
    body = dict(model=model, instructions=system, input=messages, store=False, stream=True)
    try:
        with httpx.stream("POST", "https://api.openai.com/v1/responses", json=body,
                          headers={"Authorization": "Bearer " + key}, timeout=120) as response:
            if response.status_code != 200:
                raise BrainError({401:"ตรวจสอบกุญแจ OpenAI", 403:"บัญชีไม่มีสิทธิ์ใช้รุ่นนี้",
                                  429:"OpenAI API จำกัดการใช้งาน ตรวจเครดิตหรือรอสักครู่"}.get(
                                      response.status_code, "OpenAI API ตอบไม่ได้ กรุณาลองอีกครั้ง"))
            sent = False
            for line in response.iter_lines():
                if not line.startswith("data:"):
                    continue
                event = json.loads(line[5:])
                kind = event.get("type")
                if kind in ("response.output_text.delta", "response.refusal.delta") and event.get("delta"):
                    sent = True
                    yield event["delta"]
                elif kind == "response.completed":
                    u = event["response"].get("usage") or {}
                    if "input_tokens" in u and "output_tokens" in u:
                        _exact(u["input_tokens"], u["output_tokens"])
                    if sent:
                        return
                    break
                elif kind in ("error", "response.failed", "response.incomplete"):
                    break
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        raise BrainError("เชื่อมต่อ OpenAI API ไม่สำเร็จ ตรวจเครือข่ายและกุญแจ") from None
    raise BrainError("OpenAI API ส่งคำตอบไม่ครบ กรุณาลองอีกครั้ง")


def _gemini(system, history, model, images=None):
    """Gemini API (Google) แบบส่งทีละคำ · ใช้ httpx ที่มากับไลบรารี anthropic อยู่แล้ว ไม่ต้องสร้างแอปใหม่"""
    import base64

    import httpx

    key = _read(SECRETS_FILE).get(KEY_NAMES["gemini"])
    if not key:
        raise BrainError("ยังใช้ Gemini ไม่ได้: ใส่กุญแจ Gemini ในหน้าเลือกสมองก่อน")
    contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": str(m["content"])}]}
                for m in history if m["role"] in ("user", "assistant")]
    while contents and contents[0]["role"] != "user":  # ข้อความแรกต้องเป็นของผู้ใช้
        contents.pop(0)
    if images and contents:
        contents[-1]["parts"] = [{"inline_data": {"mime_type": "image/png", "data": base64.b64encode(img).decode()}}
                                 for img in images] + contents[-1]["parts"]
    body = {"contents": contents, "systemInstruction": {"parts": [{"text": system}]},
            "generationConfig": {"maxOutputTokens": 8000}}
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:streamGenerateContent?alt=sse"
    try:
        with httpx.stream("POST", url, json=body, headers={"x-goog-api-key": key}, timeout=httpx.Timeout(120, connect=15)) as r:
            if r.status_code != 200:
                r.read()
                try:
                    err = r.json().get("error", {})
                except ValueError:
                    err = {}
                msg = str(err.get("message", ""))
                if r.status_code in (400, 401, 403) and ("API key" in msg or "API_KEY" in str(err)):
                    raise BrainError("ยังใช้ Gemini ไม่ได้: กุญแจไม่ถูกต้อง ใส่กุญแจใหม่ในหน้าเลือกสมอง")
                if r.status_code == 403:
                    raise BrainError("กุญแจ Gemini นี้ไม่มีสิทธิ์ใช้รุ่นนี้")
                if r.status_code == 404:
                    raise BrainError(f"ไม่พบรุ่น {model}")
                if r.status_code == 429:
                    raise BrainError("ใช้ Gemini ถี่เกินไป หรือโควตาฟรีหมด รอสักครู่แล้วลองใหม่ (รุ่น Pro ต้องเปิดจ่ายเงินก่อน)")
                raise BrainError(f"Gemini มีปัญหา ({r.status_code}) {msg[:120]}".strip())
            blocked = False
            for line in r.iter_lines():
                if not line.startswith("data:"):
                    continue
                try:
                    chunk = json.loads(line[5:])
                except ValueError:
                    continue
                for c in chunk.get("candidates", []):
                    for part in c.get("content", {}).get("parts", []):
                        if part.get("text") and not part.get("thought"):
                            yield part["text"]
                    if c.get("finishReason") in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST"):
                        blocked = True
                if chunk.get("promptFeedback", {}).get("blockReason"):
                    blocked = True
                um = chunk.get("usageMetadata")
                if um:  # 📊 โทเคนจริงจาก Google (ก้อนท้ายมีครบ)
                    _exact(um.get("promptTokenCount", 0),
                           um.get("candidatesTokenCount", 0) + um.get("thoughtsTokenCount", 0))
            if blocked:
                yield "\n\n(Gemini ขอไม่ตอบเรื่องนี้)"
    except httpx.TimeoutException as e:
        raise BrainError("Gemini ตอบช้าเกินไป ลองใหม่อีกครั้ง") from e
    except httpx.HTTPError as e:
        raise BrainError("ต่ออินเทอร์เน็ตไม่ได้ (สมอง Gemini ต้องใช้เน็ต)") from e


def _claude(system, history, model, images=None):
    key = _read(SECRETS_FILE).get("anthropic_api_key")
    # ไม่มีรหัสในแอป: ให้ SDK หาเอง (ตัวแปร ANTHROPIC_API_KEY หรือการล็อกอินด้วย `ant auth login`)
    client = anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()

    msgs = [{"role": m["role"], "content": m["content"]} for m in history if m["role"] in ("user", "assistant")]
    while msgs and msgs[0]["role"] != "user":  # ข้อความแรกต้องเป็นของผู้ใช้
        msgs.pop(0)
    if images and msgs:
        import base64

        blocks = [{"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                               "data": base64.b64encode(img).decode()}} for img in images]
        msgs[-1]["content"] = blocks + [{"type": "text", "text": msgs[-1]["content"]}]

    args = dict(
        model=model,
        max_tokens=8000,
        # 💰 ชิปเหมือนเดิมทุกข้อความ: ให้ Claude จำไว้ (ส่วนที่จำไว้คิดราคาแค่ ~10%)
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=msgs,
        output_config={"effort": "low"},  # คุยเล่น/ถามตอบ: effort ต่ำพอ และตอบเร็ว
    )
    try:
        if model in FALLBACK_MODELS:
            ctx = client.beta.messages.stream(**args, betas=["server-side-fallback-2026-07-01"], fallbacks="default")
        else:
            ctx = client.messages.stream(**args)
        with ctx as s:
            for text in s.text_stream:
                yield text
            final = s.get_final_message()
        u = final.usage
        _exact(u.input_tokens + (u.cache_read_input_tokens or 0) + (u.cache_creation_input_tokens or 0), u.output_tokens)
        if final.stop_reason == "refusal":
            yield "\n\n(Claude ขอไม่ตอบเรื่องนี้)"
    except anthropic.AuthenticationError as e:
        raise BrainError("ยังใช้ Claude ไม่ได้: กุญแจไม่ถูกต้อง ใส่กุญแจใหม่ในหน้าเลือกสมอง") from e
    except anthropic.PermissionDeniedError as e:
        raise BrainError("กุญแจ Claude นี้ไม่มีสิทธิ์ใช้รุ่นนี้") from e
    except anthropic.NotFoundError as e:
        raise BrainError(f"ไม่พบรุ่น {model}") from e
    except anthropic.RateLimitError as e:
        raise BrainError("ใช้ Claude ถี่เกินไป รอสักครู่แล้วลองใหม่") from e
    except anthropic.BadRequestError as e:
        if "credit" in str(e).lower():
            raise BrainError("เครดิต Claude หมด: เติมได้ที่ console.anthropic.com หัวข้อ Billing") from e
        raise BrainError(f"Claude ไม่รับคำขอนี้: {e.message}") from e
    except anthropic.APIStatusError as e:
        raise BrainError(f"Claude มีปัญหาชั่วคราว ({e.status_code}) ลองใหม่อีกครั้ง") from e
    except anthropic.APIConnectionError as e:
        raise BrainError("ต่ออินเทอร์เน็ตไม่ได้ (สมอง Claude ต้องใช้เน็ต)") from e
    except anthropic.AnthropicError as e:
        raise BrainError(f"Claude มีปัญหา: {e}") from e
    except TypeError as e:  # SDK แจ้งแบบนี้เมื่อไม่มีรหัส/ไม่ได้ล็อกอินเลย
        if "authentication" not in str(e):
            raise
        raise BrainError("ยังใช้ Claude ไม่ได้: ใส่กุญแจ Claude ในหน้าเลือกสมองก่อน") from e
