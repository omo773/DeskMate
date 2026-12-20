"""📊 มิเตอร์โทเคน (รุ่น 1.3): นับว่าแต่ละวันใช้สมองไหนไปกี่ข้อความ กี่โทเคน

ทุกงานที่ใช้สมอง (แชท แปลเกม ทำบนจอ) ผ่าน brains.stream ที่เดียว เลยนับตรงนั้นที่เดียวครบทุกค่าย
- สมองบอกจำนวนจริงมาได้ (Claude API, Claude แพ็กเกจ, Gemini) → ใช้เลขจริง
- สมองที่ไม่บอก (สมองในตัว, Ollama, ChatGPT) → ประมาณจากจำนวนตัวอักษร
เก็บใน demak_usage.json (ข้อมูลส่วนตัว ไม่เข้า git ไม่เข้าชุดแจก) ย้อนหลัง 31 วัน
"""

import datetime
import json
import threading
import re
import secrets
import time
from functools import wraps

from chip import APP_DIR

USAGE_FILE = APP_DIR / "demak_usage.json"
KEEP_DAYS = 31
IMAGE_TOKENS = 1500  # รูปหนึ่งรูปกินประมาณนี้ (แล้วแต่ขนาดรูปและค่าย)
_lock = threading.Lock()


def estimate(text: str) -> int:
    """ประมาณโทเคนจากตัวอักษร: ภาษาไทยกินโทเคนเยอะกว่าอังกฤษราว 2-3 เท่า"""
    thai = sum(1 for c in text if "\u0e00" <= c <= "\u0e7f")
    return int(thai / 1.6 + (len(text) - thai) / 4) + (1 if text else 0)


def _read() -> dict:
    try:
        data = json.loads(USAGE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def record(brain_id: str, tokens_in: int, tokens_out: int, exact: bool) -> None:
    today = datetime.date.today().isoformat()
    with _lock:
        data = _read()
        days = data.setdefault("days", {})
        row = days.setdefault(today, {}).setdefault(brain_id, {"n": 0, "in": 0, "out": 0, "exact": 0})
        row["n"] += 1
        row["in"] += int(tokens_in)
        row["out"] += int(tokens_out)
        row["exact"] += 1 if exact else 0
        for old in sorted(days)[:-KEEP_DAYS]:
            days.pop(old, None)
        _write(data)


def _write(data):
    tmp = USAGE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(USAGE_FILE)


PROVIDERS = {"codex": "Codex", "antigravity": "Antigravity", "claudecode": "Claude Code", "local": "สมองในตัว"}
_HANDLERS = {"codex": "_codex", "antigravity": "_antigravity", "claudecode": "_claude_code"}
_chat = threading.local()
_pending = {}


def _quota(data, kind):
    q = data.get("quota", {}).get(kind, {})
    if not isinstance(q, dict) or not q.get("full"):
        return {}
    reset = q.get("reset")
    if not isinstance(reset, (float, int)):
        return {"full": True}
    return {} if reset <= time.time() else q


def _reset_at(error):
    # ไม่มีเวลาจากค่ายให้แสดงว่าไม่ทราบ ห้ามใช้ยอดโทเคนคำนวณเวลาหรือยอดคงเหลือ
    raw = getattr(error, "resets_at", None) or getattr(error, "reset_at", None)
    match = re.search(r'(?i)\bresets?_at["\s:=]+(\d{10,13})', str(error))
    try:
        ts = int(raw or (match and match[1]) or 0)
        if ts > 10**12:
            ts //= 1000
        if time.time() < ts < 10**10:
            return ts
    except (ValueError, TypeError, OverflowError):
        pass
    retry = re.search(r"(?i)(?:retry after|try again in|resets in)\s+(\d+)\s*(second|minute|hour|day|s|m|h|d)", str(error))
    if retry:
        return int(time.time()) + int(retry[1]) * {"s":1, "m":60, "h":3600, "d":86400}[retry[2][0].lower()]
    return None


def _mark(kind, error=None):
    # บันทึกเฉพาะสถานะและเวลา ไม่เก็บข้อความผิดพลาดจากบัญชี
    try:
        with _lock:
            data = _read()
            quotas = data.setdefault("quota", {})
            if error:
                if kind == "codex":
                    _limits.pop(kind, None)
                quotas[kind] = {"full": True, "reset": _reset_at(error)}
            elif kind in quotas:
                del quotas[kind]
            else:
                return
            _write(data)
    except OSError:
        pass  # ดิสก์เต็มต้องไม่ทำให้แชทพัง


def automatic():
    return _read().get("automatic") is True


def set_automatic(enabled):
    with _lock:
        data = _read()
        data["automatic"] = enabled is True
        _write(data)


def pending():
    with _lock:
        return {k: _pending[k] for k in ("id", "question") if k in _pending}


def decide(request_id, allow):
    with _lock:
        if not request_id or request_id != _pending.get("id") or _pending["event"].is_set():
            return False
        _pending["allowed"] = allow is True
        _pending["event"].set()
        return True


def _approve(question):
    if automatic():
        return True
    # คำถามหนึ่งครั้งต่อข้อความ ต้องตอบก่อนจึงส่งให้ค่ายสำรอง
    event = threading.Event()
    with _lock:
        if _pending:
            return False
        _pending.update(id=secrets.token_hex(12), event=event, question=question)
    answered = event.wait(60)
    with _lock:
        ok = answered and _pending.get("allowed", False)
        _pending.clear()
        return ok


class _NoSwitch(Exception):
    """จบคำขอก่อนระบบสำรองเดิมลองอีกครั้งโดยไม่ได้รับอนุญาต"""


def chat(stream, *args, can_prompt=True, **kwargs):
    _chat.can_prompt = can_prompt
    _chat.active = True
    try:
        yield from stream(*args, **kwargs)
    except _NoSwitch as error:
        yield f"\n[{error}]"
    finally:
        _chat.active = False


def _guard(router, kind, provider):
    @wraps(provider)
    def checked(system, history, model="", images=None, **kwargs):
        active = getattr(_chat, "active", False)
        sent = False
        try:
            q = _quota(_read(), kind)
            if q.get("reset") and active:
                raise router.BrainError("โควตาเต็ม")
            for chunk in provider(system, history, model, images, **kwargs):
                sent = True
                yield chunk
            if sent:
                _mark(kind)
            return
        except router.BrainError as error:
            full = bool(re.search(r"โควตา.*(?:เต็ม|หมด)|quota.*(?:exceeded|exhausted)|usage limit|rate.limit|\b429\b", str(error), re.I))
            if full and not q.get("reset"):
                _mark(kind, error)
            if not active or sent or (not full and kind != "claudecode"):
                raise
            reason = PROVIDERS[kind] + (" โควตาหมด" if full else " ตอบไม่ได้")
            original = str(error)

        backup = router.role("backup")
        target, _, name = backup.partition(":")
        if (target not in ("codex", "antigravity") or not name or target == kind
                or (images and target == "antigravity") or not router.ready(target)
                or _quota(_read(), target).get("full")):
            raise _NoSwitch(original + " · ไม่มีสมองสำรองที่พร้อมสำหรับงานนี้")
        label = PROVIDERS[target]
        if not _chat.can_prompt and not automatic():
            raise _NoSwitch(reason + " · เปิดหน้าแชทเพื่อยืนยันการสลับสมอง")
        if not _approve(f"{reason} ส่งคำถามและบริบทของแชทนี้ให้ {label} ตอบแทนครั้งนี้ไหม"):
            raise _NoSwitch(reason + " · ไม่ได้ส่งให้สมองสำรอง")
        # ใช้เฉพาะตัวสำรองที่ตั้งไว้ ไม่เปลี่ยนสมองหลัก ไม่วนสลับเมื่อสำรองก็ล้มเหลว
        if router.role("backup") != backup or not router.ready(target) or _quota(_read(), target).get("full"):
            raise _NoSwitch("สมองสำรองเปลี่ยนหรือไม่พร้อมแล้ว กรุณาลองใหม่")
        _chat.active = False
        try:
            router._tl.exact = None
            announced = False
            for chunk in router._route(system, history, backup, images):
                if not announced:
                    yield f"💬 {reason} แต้มเปลี่ยนไปใช้ {label} สำหรับข้อความนี้นะ\n\n"
                    announced = True
                yield chunk
            if not announced:
                raise _NoSwitch(f"{label} ไม่ได้ส่งคำตอบกลับมา")
        except router.BrainError as error:
            raise _NoSwitch(f"{reason} · สำรอง {label} ตอบไม่ได้ · {error}") from error
        finally:
            _chat.active = True
    return checked


def connect(router):
    """ดักผลจากตัวเชื่อมก่อน Claude Code สลับเงียบ ใช้นโยบายถามเฉพาะเธรดแชท"""
    for kind, attr in _HANDLERS.items():
        provider = getattr(router, attr, None)
        if provider and not getattr(provider, "_quota_checked", False):
            wrapped = _guard(router, kind, provider)
            wrapped._quota_checked = True
            setattr(router, attr, wrapped)



API_NAMES = {"openai": "OpenAI", "claude": "Claude", "gemini": "Gemini"}
_limits = {}
_last_query = -100.0


def observe_limits(kind, event):
    """เก็บเฉพาะข้อมูลรอบโควตาที่ค่ายส่งมา ในหน่วยความจำระหว่างเปิดแอป"""
    try:
        info = event.get("rate_limit_info") or {}
        windows = info.get("unifiedWindows") or info.get("unified_windows") or event.get("rate_limits") or {}
        rows = []
        for key, w in windows.items():
            if not isinstance(w, dict):
                continue
            minutes = w.get("windowDurationMins", w.get("window_minutes", {"five_hour":300, "seven_day":10080}.get(key)))
            used = w.get("usedPercent", w.get("used_percent"))
            if used is None and "utilization" in w:
                used = float(w["utilization"]) * 100
            end = w.get("resetsAt") or w.get("resets_at")
            if not minutes or used is None or not end:
                continue
            end = int(end)
            if end > 10**12:
                end //= 1000
            if time.time() < end < 10**10 and 0 <= float(used) <= 100:
                rows.append(dict(minutes=int(minutes), left=round(100-float(used), 2), reset=end))
        if rows:
            with _lock:
                _limits[kind] = (time.time(), rows)
    except (AttributeError, ValueError, TypeError, OverflowError):
        return


def refresh_codex(exe):
    """ถาม CLI ที่เชื่อมไว้เมื่อเปิดมิเตอร์ ไม่อ่านประวัติแชทหรือไฟล์บัญชี"""
    import subprocess
    global _last_query
    with _lock:
        if not exe or time.monotonic() - _last_query < 60:
            return
        _last_query = time.monotonic()
    init = {"method":"initialize","id":1,"params":{"clientInfo":{"name":"deskmate","version":"1.0"}}}
    request = {"method":"account/rateLimits/read","id":2,"params":{}}
    try:
        with subprocess.Popen([exe, "app-server"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
            timer = threading.Timer(8, proc.kill)
            timer.start()
            try:
                proc.stdin.write(json.dumps(init) + "\n")
                proc.stdin.flush()
                for line in proc.stdout:
                    msg = json.loads(line)
                    if msg.get("id") == 1:
                        if "error" in msg:
                            break
                        proc.stdin.write('{"method":"initialized"}\n' + json.dumps(request) + "\n")
                        proc.stdin.flush()
                    elif msg.get("id") == 2:
                        limits = (msg.get("result") or {}).get("rateLimits")
                        if limits:
                            observe_limits("codex", {"rate_limits": limits})
                            rows = _limits.get("codex", (0, []))[1]
                            if rows and all(w["left"] > 0 for w in rows) and not _quota(_read(), "codex").get("reset"):
                                _mark("codex")
                        break
            finally:
                timer.cancel()
                if proc.poll() is None:
                    proc.terminate()
    except (OSError, ValueError, AttributeError):
        pass


def summary(label=lambda b: b, ready=lambda k: False) -> dict:
    """วันนี้ + 7 วันล่าสุด แยกตามสมอง สำหรับหน้า ⚙️"""
    data = _read()
    days = data.get("days", {})
    today = datetime.date.today()
    week = {(today - datetime.timedelta(days=i)).isoformat() for i in range(7)}

    def rows(keys):
        total: dict[str, dict] = {}
        for d in keys:
            for b, r in days.get(d, {}).items():
                t = total.setdefault(b, {"n": 0, "in": 0, "out": 0, "exact": 0})
                for k in t:
                    t[k] += r.get(k, 0)
        out = [{"id": b, "label": label(b), "free": b.partition(":")[0] in ("builtin", "ollama"),
                "estimated": r["exact"] < r["n"], **r} for b, r in total.items()]
        return sorted(out, key=lambda r: -(r["in"] + r["out"]))

    result = {"today": rows([today.isoformat()]), "week": rows(week), "automatic": data.get("automatic") is True}
    providers = []
    for kind, title in PROVIDERS.items():
        q = _quota(data, kind)
        available = kind == "local" or ready(kind)
        state = "free" if kind == "local" else "full" if q.get("full") else "ready" if available else "off"
        item = {"id": kind, "label": title, "state": state, "reset": q.get("reset")}
        observed, windows = _limits.get(kind, (0, []))
        now = time.time()
        item["windows"] = [w for w in windows if w["reset"] > now] if available and now-observed < 600 else []
        empty = [w["reset"] for w in item["windows"] if w["left"] == 0]
        if empty:
            item.update(state="full", reset=max(empty))
        elif state == "full" and item["windows"] and not q.get("reset") and kind == "codex":
            item.update(state="ready", reset=None)
        elif state == "full":
            item["windows"] = []
        for period in ("today", "week"):
            group = [r for r in result[period] if ("local" if r["free"] else r["id"].partition(":")[0]) == kind]
            item[period] = {"tokens": sum(r["in"] + r["out"] for r in group),
                            "estimated": any(r["estimated"] for r in group)}
        providers.append(item)
    api = {}
    for period in ("today", "week"):
        api[period] = []
        for kind, title in API_NAMES.items():
            rows_for_kind = [r for r in result[period] if r["id"].startswith(kind + ":")]
            api[period].append(dict(label=title, tokens=sum(r["in"] + r["out"] for r in rows_for_kind),
                                    estimated=any(r["estimated"] for r in rows_for_kind)))
    return {**result, "providers": providers, "api": api}
