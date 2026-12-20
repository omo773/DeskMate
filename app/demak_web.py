"""เดแม็กแบบหน้าเว็บ — คุยผ่านเบราว์เซอร์ รันบนเครื่องตัวเองเท่านั้น

วิธีใช้:  python app/demak_web.py
แล้วเปิด http://127.0.0.1:8765 (โปรแกรมจะเปิดให้เอง)
ปิดด้วย Ctrl+C ในหน้าต่าง terminal
"""

import json
import os
import re
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import ollama

import brains
import chatgpt_account
import antigravity
import gemini_login
import saver
import chip
import engine
import feedback
import gametrans
import petctl
import theme
import voice
import usage
from demak import BRAIN, NAME, PET_STYLE, REPLACE, chat_stream, load_history, load_settings, save_history, save_setting

usage.connect(brains)

HOST, PORT = "127.0.0.1", 8765  # 127.0.0.1 = เปิดได้เฉพาะเครื่องนี้
# หน้าแอปอยู่ข้างไฟล์นี้ (แก้แล้วแค่เปิดแอปใหม่) ถ้าไม่มี ใช้ตัวสำรองที่แพ็กไว้ใน Demak.exe
PAGE = Path(__file__).parent / "demak_web.html"
if not PAGE.is_file():
    PAGE = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "demak_web.html"

history = load_history()
lock = threading.Lock()  # ให้ตอบทีละข้อความ ไม่ตีกัน

# ---------- กล่องข้อความถึงร่างเดแม็ก (ร่าง Godot มาเช็กทุกไม่กี่วินาที) ----------
events: list[dict] = []
events_lock = threading.Lock()
translating = threading.Event()


def default_model() -> str:
    """ตัวละครมีตัวเดียวแล้ว = แต้ม (18 ธ.ค. โอม: เจอที่ถูกใจแล้ว เอาเหมาออกจากตัวเลือก)"""
    return "taem"


PIC_DIR = chip.APP_DIR / "chat_images"  # รูปที่แนบในแชท (ข้อมูลส่วนตัว ไม่ใส่ชุดแจก)


def save_pics(urls: list) -> tuple[list[bytes], list[str]]:
    """รูปจากหน้าแชท (data URL) -> ย่อไม่เกิน 1600px เก็บเป็น PNG ใน chat_images คืน (ข้อมูลรูป, ชื่อไฟล์)"""
    import base64, io, time
    from PIL import Image
    PIC_DIR.mkdir(exist_ok=True)
    datas, names = [], []
    for i, u in enumerate(urls[:4]):  # ครั้งละไม่เกิน 4 รูป
        try:
            im = Image.open(io.BytesIO(base64.b64decode(str(u).split(",", 1)[-1])))
            im.load()
        except Exception:
            continue
        im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
        im.thumbnail((1600, 1600))
        buf = io.BytesIO()
        im.save(buf, "PNG")
        name = f"{time.strftime('%Y%m%d-%H%M%S')}-{i}.png"
        (PIC_DIR / name).write_bytes(buf.getvalue())
        datas.append(buf.getvalue())
        names.append(name)
    return datas, names


DOC_LIMIT = 30000  # ตัวอักษรสูงสุดต่อไฟล์ที่แนบ (ยาวกว่านี้ตัดท้าย สมองจะได้ไม่อืด)


def read_docs(files: list) -> tuple[str, list[str]]:
    """ไฟล์เอกสารที่แนบในแชท (PDF / ข้อความ / โค้ด) -> (ข้อความให้สมองอ่าน, ชื่อไฟล์) ไม่เก็บไฟล์ไว้"""
    import base64, io
    blocks, names = [], []
    for f in files[:3]:  # ครั้งละไม่เกิน 3 ไฟล์
        name = Path(str(f.get("name", "ไฟล์"))).name[:80]
        try:
            raw = base64.b64decode(str(f.get("data", "")).split(",", 1)[-1])
        except Exception:
            continue
        if name.lower().endswith(".pdf"):
            try:
                from pypdf import PdfReader
                pages = PdfReader(io.BytesIO(raw)).pages
                text = "\n".join(f"(หน้า {i}) {(p.extract_text() or '').strip()}" for i, p in enumerate(pages, 1))
            except Exception:
                text = ""
            if not text.replace("(หน้า", "").strip(" 0123456789)\n"):
                text = "(PDF นี้อ่านตัวหนังสือไม่ได้ อาจเป็นรูปสแกน)"
        else:
            text = next((raw.decode(enc) for enc in ("utf-8-sig", "cp874") if _decodes(raw, enc)), "")
            if not text or "\x00" in text[:2000]:
                text = "(ไฟล์นี้ไม่ใช่ไฟล์ข้อความ อ่านไม่ได้)"
        cut = len(text) > DOC_LIMIT
        blocks.append(f"\n\n=== ไฟล์ที่ผู้ใช้แนบมา: {name} ===\n{text[:DOC_LIMIT]}"
                      + ("\n(…ไฟล์ยาวมาก ตัดส่วนท้ายออก)" if cut else "") + f"\n=== จบไฟล์ {name} ===")
        names.append(name)
    return "".join(blocks), names


def _decodes(raw: bytes, enc: str) -> bool:
    try:
        raw.decode(enc)
        return True
    except UnicodeDecodeError:
        return False


def _drive_note(goal: str, log: list[str], end: str) -> None:
    """จดเรื่องที่แต้มขับจอลงแชท จะได้คุยต่อได้ว่าทำอะไรไปแล้ว"""
    steps = "\n".join(f"{i}. {s}" for i, s in enumerate(log, 1)) or "(ยังไม่ได้ทำอะไร)"
    with lock:
        h = load_history()
        h.append({"role": "user", "content": f"🖱️ ช่วยทำบนจอให้หน่อย: {goal}"})
        h.append({"role": "assistant", "content": f"🖱️ {end}\n\nสิ่งที่ทำไป:\n{steps}"})
        save_history(h)


def push_event(kind: str, text: str = "") -> None:
    with events_lock:
        events.append({"type": kind, "text": text})


# ---------- สวิตช์เปิด/ปิดแต่ละฟังก์ชัน (หน้า ⚙️ ตั้งค่า) ----------
FEATURES = {"drive": True, "web": True, "teach": True, "eye": True, "trans": True, "rate": True, "notes": True, "mini": True}


NEEDS_EYES = ("eye", "drive")  # งานดูจอ: ต้องใช้สมองที่ดูรูปได้ (brains.fast_eyes)
NEEDS_SMART = ("web", "teach")  # สมองในตัวช้าเกินไป: เหลือแค่แปลเกม (brains.smart)


def features(effective: bool = True) -> dict:
    """ค่าสวิตช์ · effective=True: งานดูจอถือว่าปิด ถ้าสมองตอนนี้ดูจอไม่ไหว (ค่าที่ผู้ใช้เลือกยังเก็บไว้)"""
    saved = load_settings().get("features", {})
    f = {k: bool(saved.get(k, v)) for k, v in FEATURES.items()}
    if effective and not brains.fast_eyes():
        for k in NEEDS_EYES:
            f[k] = False
    if effective and not brains.smart():
        for k in NEEDS_SMART:
            f[k] = False
    return f


# ---------- กล่องแชทแบบ Messenger ข้างร่างอวาตาร์ (demak_app ใส่ตัวควบคุมหน้าต่างไว้ให้) ----------
MINI: dict = {}  # "window" = หน้าต่างกล่องแชท, "main" = หน้าต่างแอปหลัก
mini_state = {"open": False}


def _dodge_scope(left, top, cw, ch, body, gap, area, scale):
    """🎯 สโคปเปิดอยู่: อย่าวางกล่องแชททับกรอบสโคป (ไม่งั้นบังบทพูดในเกม สโคปอ่านไม่ออก)
    ลอง: ที่เดิม, อีกฝั่งของร่าง, ข้างกรอบ, เหนือ/ใต้กรอบ (หดกล่องให้เตี้ยลงได้) คืน (left, top, ch)"""
    s = SCOPE.get("rect")
    if not s:
        return left, top, ch
    sx0, sy0, sx1, sy1 = s[0] - gap, s[1] - gap, s[2] + gap, s[3] + gap
    x, y, w, h = body
    min_h = int(220 * scale)
    tries = [(left, top, ch), (x - cw - gap, top, ch), (x + w + gap, top, ch),
             (sx0 - cw, top, ch), (sx1, top, ch)]
    for room_top, room_bottom in ((area.top, sy0), (sy1, area.bottom)):  # เหนือกรอบ / ใต้กรอบ
        hh = min(ch, room_bottom - room_top)
        if hh >= min_h:
            t = room_bottom - hh if room_top == area.top else room_top
            for l in (left, x + w + gap, x - cw - gap, area.left, area.right - cw):
                tries.append((l, t, hh))
    for l, t, hh in tries:
        inside = area.left <= l and l + cw <= area.right and area.top <= t and t + hh <= area.bottom
        overlap = l < sx1 and l + cw > sx0 and t < sy1 and t + hh > sy0
        if inside and not overlap:
            return l, t, hh
    return left, top, ch


def place_mini(rect: list, scale: float) -> None:
    """วางกล่องแชทข้างตัวอวาตาร์ rect = [x, y, w, h] บนจอจริง (พิกเซลจริง)"""
    win = MINI.get("window")
    if not win or not rect:
        return
    import ctypes
    from ctypes import wintypes

    area = wintypes.RECT()
    ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0)  # SPI_GETWORKAREA
    x, y, w, h = rect
    cw, ch = int(380 * scale), int((area.bottom - area.top) * 0.66)  # สูงขึ้น อ่านได้ทีละหลายบรรทัด
    gap = int(8 * scale)
    left = x - cw - gap
    if left < area.left:  # ชิดขอบซ้าย: ไปเปิดฝั่งขวาแทน
        left = min(x + w + gap, area.right - cw)
    top = max(area.top, min(y + h - ch, area.bottom - ch))
    left, top, ch = _dodge_scope(left, top, cw, ch, (x, y, w, h), gap, area, scale)
    try:
        win.resize(round(cw / scale), round(ch / scale))
        win.move(round(left / scale), round(top / scale))
    except Exception:
        pass


def show_mini(on: bool) -> None:
    win = MINI.get("window")
    if not win:
        return
    mini_state["open"] = on
    push_event("mini", "1" if on else "0")  # บอกร่างว่ากล่องแชทเปิดอยู่ไหม (เปิดอยู่ = หยุดเดิน แต่ตามไปถ้าถูกลาก)
    try:
        if on:
            win.show()
            win.evaluate_js("log.scrollTop = log.scrollHeight; input.focus();")  # เลื่อนไปข้อความล่าสุด พร้อมพิมพ์
        else:
            win.hide()
    except Exception:
        pass


def start_translation() -> None:
    """🎮 แปลเกม: ทำเบื้องหลัง แล้วส่งผลไปให้ร่างเดแม็กพูด (กด Ctrl+Alt+T หรือเมนูในถาดไอคอน)"""
    if translating.is_set() or not features()["trans"]:
        return
    translating.set()
    if not petctl.is_running():
        petctl.start()
    push_event("thinking", "กำลังแปลจอให้…")

    def work():
        try:
            push_event("translation", gametrans.run())
        except Exception as e:
            push_event("translation", f"แปลไม่สำเร็จ: {type(e).__name__}")
        finally:
            translating.clear()

    threading.Thread(target=work, daemon=True).start()


SCOPE: dict = {"proc": None, "rect": None, "note": ""}  # rect = กรอบสโคปบนจอ (กล่องแชทจะหลบ) note = สถานะล่าสุด
# 🎯 บทพูดที่สโคปเก็บมา อยู่ในกล่อง "แปลเกม" ของมันเอง แยกจากแชท (สมองไม่อ่าน ลบทิ้งได้)
SCOPE_FILE = chip.APP_DIR / "demak_scope.json"
SCOPE_MAX = 300
scope_lock = threading.Lock()


def scope_lines() -> list[dict]:
    try:
        return json.loads(SCOPE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def scope_save(lines: list[dict]) -> None:
    tmp = SCOPE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(lines[-SCOPE_MAX:], ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(SCOPE_FILE)


scope_auto = gametrans.ScopeAuto(scope_lock, scope_lines, scope_save)  # 🔁 สโคปแปลบทใหม่เอง (รุ่น 1.3, Codex)


def scope_add(en: str) -> None:
    from datetime import datetime

    with scope_lock:
        lines = scope_lines()
        lines.append({"id": (lines[-1]["id"] + 1) if lines else 1, "en": en, "th": "",
                      "t": datetime.now().strftime("%d/%m %H:%M")})
        scope_save(lines)
        scope_auto.added(lines[-1])


def scope_on() -> bool:
    proc = SCOPE["proc"]
    return bool(proc and proc.poll() is None)


def toggle_scope(on: bool | None = None) -> None:
    """🎯 เปิดสโคปแปลเกม (ลากกรอบ) / ปิดสโคป — Ctrl+Alt+S, ปุ่ม 🎯 ในแชท หรือป้ายสโคปในแชท
    ตัวสโคปรันแยกโปรแกรม (scope.py) บทพูดไปอยู่ในแท็บ 🎯 แปลเกม (demak_scope.json)"""
    if on is None:
        on = not scope_on()
    proc = SCOPE["proc"]
    if not on:
        if not scope_on():
            return
        import subprocess

        # Demak.exe เปิดตัวเองซ้อน 2 ชั้น: ปิดทั้งต้นทั้งลูก (/T) ไม่งั้นสโคปค้างบนจอ
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
        SCOPE["proc"] = SCOPE["rect"] = None
        SCOPE["note"] = "ปิดสโคปแล้ว"
        gametrans.warm.stop()
        return
    if scope_on() or not features()["trans"]:
        return
    game = gametrans.blocked_game()
    if game:
        push_event("translation", f"ตอนนี้เปิด {game} อยู่ เราไม่เปิดสโคปให้นะคะ เพราะเสี่ยงโดนระบบกันโกงแบน")
        SCOPE["note"] = f"ไม่เปิดสโคป: ตอนนี้เปิด {game} อยู่ เสี่ยงโดนระบบกันโกงแบน"
        return
    import subprocess

    if getattr(sys, "frozen", False):  # Demak.exe --scope
        cmd = [sys.executable, "--scope"]
    else:
        cmd = [sys.executable, str(Path(__file__).with_name("scope.py"))]
    for win in (MINI.get("main"), MINI.get("window")):  # หลบหน้าต่างเดแม็กก่อน จะได้เห็นเกมตอนลากกรอบ
        try:
            win.minimize() if win is MINI.get("main") else show_mini(False)
        except Exception:
            pass
    SCOPE["note"] = "ลากกรอบรอบช่องบทพูดของเกม (Esc = ยกเลิก)"
    SCOPE["proc"] = subprocess.Popen(cmd, cwd=str(Path(__file__).parent), env=petctl.fresh_env(),
                                     creationflags=subprocess.CREATE_NO_WINDOW)


def _brain_allowed(brain_id: str) -> bool:
    """สมองที่ต้องล็อกอิน (Claude Code / Codex / Antigravity) เลือกได้เมื่อผู้ใช้กดเปิดใช้และล็อกอินแล้วเท่านั้น"""
    kind = brain_id.partition(":")[0]
    if kind == "openai":
        return brains.has_key(kind) and brain_id.partition(":")[2] in brains.OPENAI_MODELS
    return kind not in ("claudecode", "codex", "antigravity") or brains.ready(kind)




INCLUDE_RE = re.compile(r"<!--#include web/([\w.-]+)-->\r?\n?")


def page_html() -> str:
    """หน้าแอป = demak_web.html (โครงหน้า) + ไฟล์ในโฟลเดอร์ web/ ที่บรรทัด <!--#include web/...--> ชี้ไว้
    (19 ธ.ค. แยกไฟล์ จะได้แก้ทีละส่วน ไม่ต้องเปิดไฟล์ยาว 2,000 บรรทัด)"""
    web = PAGE.parent / "web"
    return INCLUDE_RE.sub(lambda m: (web / m.group(1)).read_text(encoding="utf-8"), PAGE.read_text(encoding="utf-8"))


# ⏱️ สถานะนาฬิกาเรียนล่าสุด (end = เวลาหมดแบบวินาที unix, left = วินาทีที่เหลือตอนหยุดชั่วคราว)
STUDY = {"mode": "idle", "end": 0.0, "left": 0.0, "paused": False}

UI_THEMES = ("pink", "pencil", "mint", "ink", "graph")  # สมุดสีชมพู ดินสอถ่าน สตูดิโอมินต์ หมึกม่วง เส้นกราฟ


def ui_theme() -> str:
    t = load_settings().get("ui_theme")
    return t if t in UI_THEMES else "pink"

def ram_gb() -> float:
    """แรมทั้งหมดของเครื่อง (GB) ไว้เตือนก่อนโหลดสมองในตัว (19 ธ.ค. เครื่องเพื่อนพี่โอมแรมไม่พอ)"""
    import ctypes

    class MS(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                    ("avail", ctypes.c_ulonglong), ("pt", ctypes.c_ulonglong), ("pa", ctypes.c_ulonglong),
                    ("vt", ctypes.c_ulonglong), ("va", ctypes.c_ulonglong), ("ve", ctypes.c_ulonglong)]
    try:
        m = MS(); m.len = ctypes.sizeof(MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return round(m.total / 1024 ** 3, 1)
    except Exception:
        return 0.0

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # ไม่ต้องพิมพ์ log ทุกครั้ง
        pass

    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, code: int = 200) -> None:
        self._send(code, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        if self.path in ("/", "/?mini=1"):  # ?mini=1 = กล่องแชทเล็กข้างร่าง (หน้าเดียวกัน)
            html = page_html().replace("{{NAME}}", chip.name()).replace("{{THEME}}", ui_theme())
            if load_settings().get("side_closed"):
                html = html.replace("<body>", '<body class="side-closed">', 1)
            self._send(200, html.encode(), "text/html; charset=utf-8")
        elif self.path == "/history":
            with lock:
                history[:] = load_history()
                self._json(history)
        elif self.path == "/engine":
            # สมองในตัว: โหลดแล้วหรือยัง / กำลังโหลดถึงไหน
            self._json({**engine.status(), "needed": brains.current().startswith("builtin:"), "ram_gb": ram_gb()})
        elif self.path == "/teach":
            self._json({"on": bool(load_settings().get("teach", False))})
        elif self.path == "/feedback":
            self._json(feedback.load())
        elif self.path == "/pet":
            self._json({"running": petctl.is_running(), "body": petctl.body(), "godot": petctl.godot_exe() is not None,
                        "model": default_model(),
                        "size": load_settings().get("body_size", 1.0)})
        elif self.path.startswith("/theme.css"):
            self._send(200, theme.css().encode(), "text/css; charset=utf-8")
        elif self.path.startswith("/chat_image/"):
            name = Path(self.path.split("/chat_image/", 1)[1].split("?")[0]).name  # กันชื่อไฟล์แบบ ../
            f = PIC_DIR / name
            if name.endswith(".png") and f.is_file():
                self._send(200, f.read_bytes(), "image/png", {"Cache-Control": "max-age=86400"})
            else:
                self._send(404, b"", "text/plain")
        elif self.path.startswith("/avatar.png"):
            # รูปหน้าตัวละครที่เลือก ไว้โชว์ในหัวแอปและข้างคำตอบ (เหมา = ไม่มีไฟล์ ใช้รูปแม่มดในหน้าแอป)
            f = chip.APP_DIR / "pet" / str(default_model()) / "avatar.png"
            if f.is_file():
                self._send(200, f.read_bytes(), "image/png")
            else:
                self._send(404, b"", "text/plain")
        elif self.path.startswith("/theme/"):
            from urllib.parse import unquote

            path, ctype = theme.image_file(unquote(self.path[len("/theme/") :].split("?")[0]))
            if path:
                self._send(200, path.read_bytes(), ctype)
            else:
                self._send(404, b"not found", "text/plain")
        elif self.path == "/features":
            self._json({**features(), "eyes_ok": brains.fast_eyes(), "smart": brains.smart()})
        elif self.path == "/scope":
            lines = scope_lines()
            self._json({"on": scope_on(), "note": SCOPE["note"], "count": len(lines),
                        "last": lines[-1]["id"] if lines else 0, **scope_auto.status()})
        elif self.path == "/scope/lines":
            self._json(scope_lines())
        elif self.path == "/code":
            # โค้ดเดแม็กโหลดมาจากไฟล์ไหน (ไว้เช็กว่าแก้โค้ดแล้วมีผลโดยไม่ต้องสร้าง Demak.exe ใหม่)
            names = ("demak_app", "demak_web", "demak", "voice", "brains", "petctl")
            self._json({n: getattr(sys.modules.get(n), "__file__", None) for n in names} | {"page": str(PAGE)})
        elif self.path == "/study":
            self._json(STUDY)
        elif self.path == "/events":
            with events_lock:
                out = events[:]
                events.clear()
            self._json(out)
        elif self.path.startswith("/speak_live"):
            # ขอเสียงท่อนที่ i ของคำตอบที่กำลังพูด (รอจนท่อนนั้นพร้อม) หมดแล้ว = 204
            from urllib.parse import parse_qs, urlparse

            q = parse_qs(urlparse(self.path).query)
            live = LIVE.get(q.get("id", [""])[0])
            piece = live.part(int(q.get("i", ["0"])[0])) if live else None
            audio, mime, used = b"", "audio/wav", ""
            if piece:
                try:
                    audio, mime, used = voice.speak_cached(piece, live.voice)
                except Exception:
                    audio = b""
            if piece and not audio:
                audio, mime = b"", "audio/x-skip"  # ท่อนนี้ทำเสียงไม่ได้ ข้ามไปท่อนถัดไป
            self._send(200 if audio else (202 if piece else 204), audio, mime or "audio/wav",
                       {"X-Voice-Used": used} if used else None)
        elif self.path == "/voice":
            s = load_settings()
            c = voice.eleven_config()  # ไม่ส่งรหัสกลับไปที่หน้าแอป บอกแค่ว่ามีหรือไม่มี
            self._json({"on": s.get("voice", True), "voice": voice.pick(s.get("voice_name")),
                        "voices": [{"id": v, "label": l} for v, l in voice.VOICES],
                        "eleven": {"has_key": bool(c["key"]), "voice_id": c["voice_id"], "model": c["model"],
                                   "models": [{"id": m, "label": l} for m, l in voice.ELEVEN_MODELS],
                                   "status": voice.eleven_status()}})
        elif self.path == "/chatgpt/status":
            self._json(chatgpt_account.status())
        elif self.path == "/saver":  # 💰 ประหยัดสุด (Codex, 1.3.5)
            self._json(saver.get_status())
        elif self.path == "/antigravity/status":  # 🚀 1.3.9 Antigravity บัญชี Google (+ บอกว่ามีล็อกอิน Gemini เก่าค้างไหม)
            self._json({**antigravity.info(), **brains.link_info("antigravity"),
                        "old_gemini": gemini_login.logged_in()})
        elif self.path == "/geminicli/status":  # 1.3.5 Gemini บัญชี Google
            self._json({**gemini_login.info(), **brains.link_info("geminicli")})
        elif self.path == "/chatgpt/models":
            result = chatgpt_account.call("models")
            self._json(result.get("result", []) if result.get("ok") else [], 200 if result.get("ok") else 503)
        elif self.path == "/update":  # 🔔 อัปเดตอัตโนมัติ (รุ่น 1.3) หน้าแชทถามทุกครั้งที่เปิด
            import updater
            on = load_settings().get("update_check", True)
            if on and updater.status.get("state") == "idle":
                updater.status["state"] = "checking"
                threading.Thread(target=updater.check, daemon=True).start()  # เช็กวันละครั้ง (จำไว้ในไฟล์)
            st = {k: v for k, v in updater.status.items() if k != "pid"}
            self._json({**st, "version": updater.VERSION, "auto": on, "just_updated": updater.just_updated()})
        elif self.path in ("/usage", "/usage/limits"):
            if self.path == "/usage/limits" and brains.ready("codex"):
                usage.refresh_codex(brains.codex_exe())
            self._json(usage.summary(brains.label, brains.ready))
        elif self.path == "/usage/pending":
            self._json(usage.pending())
        elif self.path == "/brains":
            cur = brains.current()
            self._json({
                "current": cur,
                "current_label": brains.label(cur),
                "brains": brains.list_brains(),
                "has_key": brains.has_key(),
                "keys": brains.keys(),  # ค่ายไหนใส่กุญแจแล้ว {"claude": bool, "gemini": bool}
                "translate_brain": gametrans.brain(),
                "pulling": brains.pulling,
                "links": {k: brains.link_info(k) for k in ("claudecode", "codex", "geminicli", "antigravity")},
            })
        elif self.path == "/chip":
            self._json({"text": chip.read_text(), "name": chip.name(), "sees": chip.persona(),
                        "owner_known": chip.owner_known()})
        elif self.path == "/chips":
            self._json({"chips": chip.chips()})  # 🔌 ชิปทั้งหมด (สลับได้ แต่ละชิปมีแชทของตัวเอง)
        elif self.path == "/train":
            import train  # 🎓 สมุดฝึกแต้ม
            self._json({"items": train.load(), "ideas": train.IDEAS})
        elif self.path == "/notes":
            self._json({**BRAIN.stats(), "items": list(reversed(BRAIN.notes))})
        else:
            self._send(404, b"not found", "text/plain")

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        data = json.loads(self.rfile.read(length) or b"{}")

        if self.path in ("/geminicli/login", "/geminicli/logout", "/antigravity/login", "/antigravity/logout",
                         "/brains/key", "/usage/switch", "/usage/decide", "/side", "/saver", "/brains/link"):
            # เปิดเบราว์เซอร์/ลบข้อมูลล็อกอิน/เปลี่ยนสมอง: รับเฉพาะจากหน้าแอปเอง (กันเว็บอื่นแอบสั่ง · Codex รีวิว 1.3.5)
            if self.headers.get("Origin", "") != f"http://127.0.0.1:{self.server.server_port}" \
                    or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                self._json({"ok": False}, 403)
                return
        if self.path in ("/antigravity/login", "/antigravity/logout"):
            msg = ""
            if self.path == "/antigravity/login":
                antigravity.start_login()
            else:
                msg = antigravity.logout()
                brains.set_link("antigravity", False)
            self._json({"ok": not msg, "msg": msg, **antigravity.info()})
            return
        if self.path in ("/geminicli/login", "/geminicli/logout"):
            msg = ""
            if self.path == "/geminicli/login":
                gemini_login.start_login()
            else:
                msg = gemini_login.logout()
                brains.set_link("geminicli", False)
            self._json({"ok": not msg, "msg": msg, **gemini_login.info()})
            return

        if self.path in ("/chatgpt/login", "/chatgpt/logout"):
            origin = self.headers.get("Origin", "")
            expected = f"http://127.0.0.1:{self.server.server_port}"
            if origin != expected or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                self._json({"ok": False}, 403)
                return
            if self.path == "/chatgpt/login":
                self._json({"ok": chatgpt_account.start_login()})
            else:
                self._json({"ok": chatgpt_account.disconnect()})
            return

        if self.path.startswith("/drive/"):
            # 🖱️ แต้มขับจอ: เสนอทีละท่า เจ้าของกด ✅ ถึงจะทำ (ดู driver.py)
            import driver
            try:
                if self.path == "/drive/start":
                    if not features().get("drive"):
                        raise ValueError("ปิดความสามารถนี้ไว้ใน ⚙️")
                    goal = str(data.get("goal", "")).strip()
                    if not goal:
                        raise ValueError("บอกก่อนว่าจะให้ทำอะไร")
                    res = driver.start(goal)
                    if res["action"] == "done":  # ทำไม่ได้ตั้งแต่แรก (เช่น ขอให้จ่ายเงิน)
                        _drive_note(goal, driver.stop(), res["say"])
                    self._json(res)
                elif self.path == "/drive/go":
                    res = driver.go(str(data.get("id", "")), auto=bool(data.get("auto")))
                    if res["action"] == "done":
                        _drive_note(driver.SESSION.get("goal", ""), driver.stop(), res["say"])
                    self._json(res)
                elif self.path == "/drive/stop":
                    goal = driver.SESSION.get("goal", "")
                    log = driver.stop()
                    if goal:
                        _drive_note(goal, log, "เจ้าของกดหยุด")
                    self._json({"ok": True})
                else:
                    self._json({"error": "ไม่รู้จัก"}, 404)
            except Exception as e:  # noqa: BLE001 — แจ้งในการ์ดให้เจ้าของเห็น
                self._json({"error": str(e) or type(e).__name__}, 400)
            return

        if self.path == "/update":
            import updater
            act = str(data.get("action", ""))
            if act == "auto":  # สวิตช์ใน ⚙️: เช็กรุ่นใหม่อัตโนมัติ
                save_setting("update_check", bool(data.get("on")))
            elif act == "check":
                updater.check(force=True)
            elif act == "start":
                msg = updater.start()
                if msg:
                    self._json({"ok": False, "msg": msg})
                    return
            st = {k: v for k, v in updater.status.items() if k != "pid"}
            self._json({"ok": True, **st, "version": updater.VERSION, "auto": load_settings().get("update_check", True)})
            return

        if self.path == "/saver":
            self._json(saver.post(data))
            return

        if self.path == "/brains/link":
            kind = str(data.get("kind", ""))
            if kind not in ("claudecode", "codex", "geminicli", "antigravity"):
                self._json({"ok": False, "msg": "ไม่รู้จักสมองนี้"}, 400)
                return
            msg = brains.set_link(kind, bool(data.get("on")))
            self._json({"ok": not msg, "msg": msg})
            return

        if self.path == "/reset":
            with lock:
                history.clear()
                save_history(history)
            self._json({"ok": True})
            return

        if self.path == "/features":
            # ⚙️ เปิด/ปิดฟังก์ชัน: {"web": false} แบบนี้ ส่งมาทีละตัวหรือหลายตัวก็ได้
            f = features(effective=False)
            for k, v in data.items():
                if k in FEATURES:
                    f[k] = bool(v)
            save_setting("features", f)
            f = features()
            if not f["teach"]:
                save_setting("teach", False)
            if not f["mini"]:
                show_mini(False)
            self._json({**f, "eyes_ok": brains.fast_eyes(), "smart": brains.smart()})
            return
        if self.path == "/mini":
            # ร่างอวาตาร์ถูกคลิก (toggle) หรือย้ายที่ (move) / ปุ่มในกล่องแชท (show:false)
            if not MINI.get("window") or not features()["mini"]:
                self._json({"ok": False})  # ไม่มีกล่องแชท: ร่างจะใช้ช่องพิมพ์แบบเดิม
                return
            scale = float(data.get("scale") or 1.0)
            if data.get("toggle"):
                place_mini(data.get("rect"), scale)
                show_mini(not mini_state["open"])
            elif "show" in data:
                show_mini(bool(data["show"]))
            elif data.get("move") and mini_state["open"]:
                place_mini(data.get("rect"), scale)
            self._json({"ok": True, "open": mini_state["open"]})
            return
        if self.path == "/main/show":
            # ปุ่ม ⤢ ในกล่องแชท: เปิดแอปเต็ม
            win = MINI.get("main")
            if win:
                try:
                    win.restore(); win.show()
                except Exception:
                    pass
            show_mini(False)
            self._json({"ok": True})
            return
        if self.path == "/body_event":
            # กล่องแชทข้างอวาตาร์: บอกร่างให้ทำหน้ากำลังคิด / พูดคำตอบ (ร่างเป็นคนพูด ปากจะได้ขยับตาม)
            if data.get("type") in ("mini_thinking", "mini_reply", "mini_reply_live", "mini_live"):
                push_event(data["type"], str(data.get("text", "")))
            self._json({"ok": True})
            return
        if self.path == "/scope/auto":
            self._json(scope_auto.set_enabled(data.get("on")))
            return
        if self.path == "/scope/text":
            # สโคปส่งบทพูดภาษาอังกฤษในกรอบมา: เก็บไว้ในกล่องแปลเกมเลย ยังไม่แปล (เร็ว ไม่เปลืองสมอง) อยากรู้ค่อยกดแปล
            game = gametrans.blocked_game()
            if game:
                SCOPE["rect"] = None
                SCOPE["note"] = f"ปิดสโคปแล้ว: ตอนนี้เปิด {game} อยู่ เสี่ยงโดนระบบกันโกงแบน"
                self._json({"stop": True})
                return
            text = str(data.get("text", "")).strip()
            if text:
                scope_add(text)
            self._json({"ok": True})
            return
        if self.path == "/scope/th":
            # ปุ่ม 🇹🇭 แปล ใต้บทพูด: แปลแล้วจำคำแปลไว้กับบทนั้น
            line = next((l for l in scope_lines() if l["id"] == data.get("id")), None)
            if not line:
                self._json({"th": "(บทนี้ถูกลบไปแล้ว)"})
                return
            try:
                th = gametrans.scope_translate(line["en"]).get("text") or "(ไม่เจอข้อความที่แปลได้)"
            except Exception as e:  # ไม่บันทึกข้อความผิดพลาดเป็นคำแปล → ปุ่มแปลยังอยู่ กดใหม่ได้ (Codex ตรวจ 19 ธ.ค.)
                self._json({"th": f"แปลไม่สำเร็จ ลองกดแปลใหม่ ({type(e).__name__})", "error": True})
                return
            with scope_lock:
                lines = scope_lines()
                for l in lines:
                    if l["id"] == line["id"]:
                        l["th"] = th
                scope_save(lines)
            self._json({"th": th})
            return
        if self.path == "/scope/del":
            # ✕ ลบบทเดียว {"id": ...} หรือ 🗑️ ล้างทั้งหมด {"all": true}
            with scope_lock:
                lines = [] if data.get("all") else [l for l in scope_lines() if l["id"] != data.get("id")]
                scope_save(lines)
            self._json({"count": len(lines)})
            return
        if self.path == "/scope/ready":
            # ลากกรอบเสร็จ: เปิดกล่องแชทข้างร่าง (หลบไม่ให้ทับกรอบ) หน้าแชทจะสลับไปแท็บแปลเกมเอง
            SCOPE["rect"] = data.get("rect")
            SCOPE["note"] = "เล็งไว้แล้ว บทพูดเปลี่ยนเมื่อไหร่จะเด้งมาที่นี่"
            gametrans.warm.warm()  # เปิด Claude รอไว้ กดแปลจะได้เร็ว
            if MINI.get("window") and features()["mini"]:
                show_mini(True)
            self._json({"ok": True})
            return
        if self.path == "/scope/closed":
            # สโคปปิดตัวเอง (ปิดเกมแล้ว / ไม่มีบทพูดนาน)
            SCOPE["rect"] = None
            SCOPE["note"] = f"ปิดสโคปให้เองแล้ว ({str(data.get('why', ''))[:80]})"
            gametrans.warm.stop()
            self._json({"ok": True})
            return
        if self.path == "/scope":
            toggle_scope(data.get("on"))
            self._json({"on": scope_on()})
            return
        if self.path == "/translate_game":
            start_translation()
            self._json({"ok": True})
            return
        if self.path == "/translate_brain":
            bid = str(data.get("id", ""))
            if bid.startswith(("builtin:", "ollama:", "claude:", "gemini:", "claudecode:", "codex:", "antigravity:")) and _brain_allowed(bid):
                gametrans.set_brain(bid)
            self._json({"id": gametrans.brain()})
            return
        if self.path == "/voice":
            # เปิด/ปิดเสียงพูดของเดแม็ก (ทุกร่างใช้ค่าเดียวกัน)
            save_setting("voice", bool(data.get("on")))
            self._json({"on": bool(data.get("on"))})
            return
        if self.path == "/speak":
            # แปลงข้อความเป็นเสียงภาษาไทย ให้ร่างไหนก็ได้เอาไปเล่น (MP3 จากเสียง Edge หรือ WAV จากเสียง Windows)
            audio, mime, used = b"", "audio/wav", ""
            # if_enabled = ร่างอื่นขอเสียงเฉพาะตอนที่ผู้ใช้เปิดเสียงไว้ (ปุ่ม 🔊)
            if not data.get("if_enabled") or load_settings().get("voice", True):
                name = voice.pick(data.get("voice") or load_settings().get("voice_name"))
                try:
                    audio, mime, used = voice.speak_cached(str(data.get("text", "")), name)
                except Exception:
                    audio = b""
            # X-Voice-Used = เสียงที่ใช้จริง (ถ้าเสียงที่เลือกล่ม จะเป็นเสียงสำรอง) ชื่อเป็นภาษาอังกฤษล้วน ใส่ใน header ได้
            self._send(200 if audio else 204, audio, mime or "audio/wav", {"X-Voice-Used": used} if used else None)
            return
        if self.path == "/speak_parts":
            # แบ่งคำตอบเป็นท่อน ร่างต่าง ๆ จะขอเสียงทีละท่อน (เริ่มพูดได้เร็ว)
            on = not data.get("if_enabled") or load_settings().get("voice", True)
            self._json({"parts": voice.split_for_speech(str(data.get("text", ""))) if on else []})
            return
        if self.path == "/engine/download":
            engine.start_download()
            self._json(engine.status())
            return
        if self.path == "/owner":
            # เปิดครั้งแรก: จดชื่อเล่นของเจ้าของคนใหม่ลงชิป
            nick = " ".join(str(data.get("name", "")).split())[:40]
            if nick:
                chip.add_owner_fact(f"ชื่อเล่นของเจ้าของคือ {nick} (เรียกเขาว่า {nick})")
            self._json({"ok": bool(nick)})
            return
        if self.path == "/copy":
            # ปุ่ม "คัดลอก" บนกล่องโค้ด (หน้าต่างแอปบางทีไม่ยอมให้หน้าเว็บใช้คลิปบอร์ดเอง)
            self._json({"ok": copy_to_clipboard(str(data.get("text", "")))})
            return
        if self.path == "/teach":
            # 🎓 โหมดครูทำเกม: เปิด/ปิด (ทุกร่างใช้ค่าเดียวกัน)
            save_setting("teach", bool(data.get("on")))
            self._json({"on": bool(data.get("on"))})
            return
        if self.path == "/feedback":
            # 👍👎 ให้คะแนนคำตอบ: good = true / false / null (ยกเลิก)
            good = data.get("good")
            feedback.rate(str(data.get("question", "")), str(data.get("answer", "")),
                          None if good is None else bool(good), str(data.get("why", "")))
            self._json({"ok": True})
            return
        if self.path == "/voice/eleven":
            # 🎙️ ElevenLabs: key ไม่ส่งมา = ไม่แตะรหัสเดิม, key ว่าง = ลบรหัส
            voice.set_eleven(data.get("key"), data.get("voice_id"), data.get("model"))
            self._json({"status": voice.eleven_status()})
            return
        if self.path == "/voice_name":
            if data.get("voice") in {v for v, _ in voice.VOICES}:
                save_setting("voice_name", data["voice"])
            self._json({"voice": voice.pick(load_settings().get("voice_name"))})
            return
        if self.path == "/study":
            # ⏱️ นาฬิกาเรียน (Pomodoro): หน้าแอปบอกสถานะ แล้วส่งต่อให้ร่างแต้มบนจอโชว์เวลา (19 ธ.ค.)
            mode = data.get("mode") if data.get("mode") in ("study", "break", "idle") else "idle"
            try:
                STUDY.update(mode=mode, end=float(data.get("end") or 0), left=max(0.0, float(data.get("left") or 0)),
                             paused=bool(data.get("paused")), minutes=min(120, max(5, int(data.get("minutes", 25)))),
                             rest=min(60, max(1, int(data.get("rest", 5)))), finished=float(data.get("finished") or 0))
            except (TypeError, ValueError):
                STUDY.update(mode="idle", end=0.0, left=0.0, paused=False)
            push_event("study", json.dumps(STUDY))
            self._json(STUDY)
            return
        if self.path == "/usage/switch":
            usage.set_automatic(data.get("automatic"))
            self._json({"automatic": usage.automatic()})
            return
        if self.path == "/usage/decide":
            self._json({"ok": usage.decide(data.get("id"), data.get("allow"))})
            return
        if self.path == "/side":
            save_setting("side_closed", data.get("closed") is True)
            self._json({"ok": True})
            return
        if self.path == "/ui_theme":
            # 🎨 สีของแอป 5 แบบ (19 ธ.ค. โอมเลือกแบบ 5 สมุดสีชมพู + ให้เลือกสีได้) หน้าเว็บโหลดใหม่เอง
            if data.get("theme") in UI_THEMES:
                save_setting("ui_theme", data["theme"])
            for w in (MINI.get("main"), MINI.get("window")):
                try:
                    if w:
                        w.evaluate_js("location.reload()")
                except Exception:
                    pass
            self._json({"theme": ui_theme()})
            return
        if self.path == "/body_size":
            # 🧩 ขนาดตัวละคร (1 = ขนาดเดิม) แล้วเปิดร่างใหม่ให้เห็นทันที
            try:
                size = min(1.0, max(0.4, float(data.get("size", 1.0))))
            except (TypeError, ValueError):
                size = 1.0
            save_setting("body_size", size)
            if petctl.is_running():
                petctl.restart()
            self._json({"size": size})
            return
        if self.path == "/pet":
            # ปุ่ม 🤖: เรียกตัวเดินออกมา / เก็บกลับ และจำไว้สำหรับครั้งหน้า
            on = bool(data.get("on"))
            petctl.start() if on else petctl.stop()
            save_setting("pet", on)
            self._json({"running": on})
            return
        if self.path == "/brains":
            brain_id = str(data.get("id", ""))
            # 1.3.10: เพิ่ม antigravity (1.3.9 ลืม → กดเลือกแล้วไม่เปลี่ยน)
            if brain_id.startswith(("openai:", "builtin:", "ollama:", "claude:", "gemini:", "claudecode:", "codex:", "chatgpt:",
                                    "antigravity:")) and _brain_allowed(brain_id):
                brains.set_current(brain_id)
                if brain_id.startswith("builtin:"):
                    engine.use(brain_id.partition(":")[2])
                    engine.start_download(brain_id.partition(":")[2])  # เลือกสมองในตัวแต่ยังไม่มี: เริ่มโหลดให้เลย
            self._json({"current": brains.current(), "current_label": brains.label(brains.current())})
            return
        if self.path == "/brains/key":
            provider = str(data.get("provider", "claude"))
            if provider not in brains.KEY_NAMES:
                self._json({"error": "ไม่รู้จักค่ายนี้"}, 400)
                return
            brains.set_key(str(data.get("key", "")), provider)  # ว่าง = ลบรหัสทิ้ง
            self._json({"has_key": brains.has_key(), "keys": brains.keys()})
            return
        if self.path == "/brains/pull":
            name = str(data.get("name", "")).strip()
            if name:
                brains.pull(name)
            self._json({"ok": bool(name)})
            return
        if self.path == "/chip":
            try:
                chip.save_text(str(data.get("text", "")))
                self._json({"ok": True, "name": chip.name(), "sees": chip.persona()})
            except ValueError as e:
                self._json({"ok": False, "error": str(e)}, 400)
            return
        if self.path in ("/chips/switch", "/chips/create", "/chips/delete"):
            # 🔌 หลายชิป (18 ธ.ค. โอม): สลับรอแชทที่ค้างอยู่ให้จบก่อน (lock) แชทจะได้ไม่ไปลงผิดชิป
            with lock:
                if self.path == "/chips/switch":
                    r = chip.switch(str(data.get("id", "")))
                    if r.get("changed"):
                        history[:] = load_history()
                        # อีกหน้าต่างเปิดหน้าไว้ก่อนสลับ: เปิดหน้าใหม่ให้ชื่อ/แชทเปลี่ยนตาม (18 ธ.ค. โอมเจอชื่อค้าง)
                        # หน้าที่กดสลับจะโหลดตัวเองแล้วให้ตัวละครแนะนำตัว · 19 ธ.ค. สลับจากกล่องเล็กได้ด้วย
                        other = MINI.get("main") if data.get("from") == "mini" else MINI.get("window")
                        try:
                            if other:
                                other.evaluate_js("location.reload()")
                        except Exception:
                            pass
                elif self.path == "/chips/create":
                    r = chip.create(str(data.get("name", "")), str(data.get("role", "")))
                else:
                    r = chip.delete(str(data.get("id", "")))
            self._json(r, 200 if r.get("ok") else 400)
            return
        if self.path == "/backup":
            dest = chip.backup()
            os.startfile(dest.parent)  # เปิดโฟลเดอร์ให้เห็นไฟล์สำรอง จะได้ก๊อปไปเก็บที่อื่นต่อ
            self._json({"ok": True, "file": dest.name})
            return
        if self.path == "/notes/add":
            text = str(data.get("text", "")).strip()
            self._json(BRAIN.add(text) if text else {"error": "ข้อความว่าง"}, 200 if text else 400)
            return
        if self.path == "/notes/delete":
            self._json({"ok": BRAIN.delete(int(data.get("id", 0)))})
            return
        if self.path == "/open":
            # เปิดลิงก์แหล่งที่มาในเบราว์เซอร์ปกติของเครื่อง (เฉพาะ http/https)
            url = str(data.get("url", ""))
            ok = url.startswith(("http://", "https://"))
            if ok:
                webbrowser.open(url)
            self._json({"ok": ok})
            return
        if self.path.startswith("/train/"):
            import train  # 🎓 สมุดฝึกแต้ม: ร่างจากสมองในตัวเท่านั้น (ห้ามเอาคำตอบ Claude/ChatGPT ไปฝึก)
            try:
                if self.path == "/train/drafts":
                    self._json({"drafts": train.drafts(str(data.get("user", "")))})
                elif self.path == "/train/add":
                    self._json({"count": train.add(str(data.get("user", "")), str(data.get("taem", "")),
                                                   str(data.get("from", "owner")))})
                elif self.path == "/train/delete":
                    self._json({"count": train.delete(int(data.get("index", -1)))})
                else:
                    self._send(404, b"not found", "text/plain")
            except Exception as e:
                self._json({"error": str(e)}, 400)
            return
        if self.path == "/notes/open-folder":
            os.startfile(BRAIN.folder)  # เปิดโฟลเดอร์ notes ใน File Explorer
            self._json({"ok": True})
            return

        if self.path != "/chat":
            self._send(404, b"not found", "text/plain")
            return

        text = str(data.get("text", "")).strip()
        intro = bool(data.get("intro"))  # 🔌 เพิ่งสลับชิป: ให้ตัวละครแนะนำตัวก่อน (ไม่เก็บข้อความสั่งในแชท)
        if intro:
            text = chip.INTRO_TEXT
            data = {"short": data.get("short")}
        pics, pic_names = save_pics(data.get("images") or []) if data.get("images") else ([], [])
        docs, doc_names = read_docs(data.get("files") or []) if data.get("files") else ("", [])
        if not text and pics:
            text = "ช่วยดูรูปนี้ให้หน่อย"
        if not text and doc_names:
            text = "ช่วยสรุปไฟล์นี้ให้หน่อย"
        if not text:
            self._json({"error": "ข้อความว่าง"}, 400)
            return

        live = new_live()
        if data.get("whole"):
            # ร่างที่อ่านคำตอบแบบไหลไม่ได้ (เช่น Godot): รอให้ตอบจบ แล้วส่งทีเดียวพร้อมบอกความยาว
            # (เสียงเริ่มทำระหว่างคิดแล้ว ร่างขอเสียงจาก X-Speech-Id ได้เลย)
            extra = (PET_STYLE if data.get("short") else "") + docs
            with lock:
                history[:] = load_history()
                reply = ""
                try:
                    for piece in usage.chat(chat_stream, history, text, can_prompt=False, web=bool(data.get("web")), extra=extra, skill=data.get("skill"), pics=pics, pic_names=pic_names, doc_names=doc_names):
                        reply += piece
                        if live:
                            live.feed(reply)
                        if REPLACE in reply:  # ใช้ฉบับที่แก้คำภาษาจีนแล้ว
                            reply = reply.split(REPLACE)[-1]
                except Exception as e:
                    reply += f"\n[ผิดพลาด: {type(e).__name__}]"
            if live:
                live.feed(reply if not reply.lstrip().startswith("[") else "", final=True)
            self._send(200, reply.encode(), "text/plain; charset=utf-8", {"X-Speech-Id": live.id} if live else None)
            return

        # ส่งคำตอบแบบไหลต่อเนื่อง (ไม่บอกความยาว แล้วปิดการเชื่อมต่อตอนจบ)
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        if live:
            self.send_header("X-Speech-Id", live.id)  # หน้าแชทเริ่มขอเสียงได้เลย ไม่ต้องรอคำตอบจบ
        self.end_headers()
        with lock:
            # อ่านความจำล่าสุดจากไฟล์ก่อน เผื่อเดแม็กตัวเดินเพิ่งคุยไป จะได้ไม่ทับกัน
            history[:] = load_history()
            try:
                extra = (PET_STYLE if data.get("short") else "") + docs  # ร่างเล็ก (เช่น Godot) ขอคำตอบสั้น
                reply = ""
                for piece in usage.chat(chat_stream, history, text, web=bool(data.get("web")), extra=extra, skill=data.get("skill"), pics=pics, pic_names=pic_names, doc_names=doc_names):
                    reply += piece
                    if live:
                        live.feed(reply)
                    self.wfile.write(piece.encode())
                    self.wfile.flush()
            except ollama.ResponseError as e:
                self.wfile.write(f"\n[ผิดพลาดจาก Ollama: {e.error}]".encode())
            except ConnectionError:
                self.wfile.write("\n[เชื่อมต่อ Ollama ไม่ได้ — เปิดโปรแกรม Ollama ก่อนนะคะ]".encode())
            except (BrokenPipeError, ConnectionResetError):
                pass  # ผู้ใช้ปิดหน้าเว็บกลางคัน
            finally:
                if intro:
                    # เอาข้อความสั่งแนะนำตัวออกจากแชท ให้เหลือแค่คำแนะนำตัว
                    history[:] = [m for m in history if not (m.get("role") == "user" and m.get("content") == text)]
                    save_history(history)
                if live:
                    ok = reply and not reply.lstrip().startswith("[")
                    live.feed(reply.split(REPLACE)[-1] if ok else "", final=True)


class LiveSpeech:
    """🔊 พูดแบบสายพาน: คำตอบยังมาไม่จบ ก็ตัดเป็นประโยคแล้วทำเสียงทีละท่อนไปเลย
    หน้าแชท/ร่างเหมาขอเสียงท่อนที่ i จาก /speak_live?id=...&i=... (รอจนท่อนนั้นพร้อม)"""

    FIRST, REST, HARD = 20, 80, 240  # ท่อนแรกสั้น (เริ่มพูดไว) ท่อนต่อไปยาวขึ้น

    def __init__(self, voice_name: str):
        import itertools

        LiveSpeech._ids = getattr(LiveSpeech, "_ids", itertools.count(1))
        self.id = str(next(LiveSpeech._ids))
        self.voice = voice_name
        self.parts: list[str] = []
        self.used = 0  # ตัวอักษรที่ตัดเป็นท่อนไปแล้ว (นับในข้อความที่พูดได้)
        self.done = False
        self.cond = threading.Condition()

    @staticmethod
    def speakable(full: str) -> str | None:
        """ส่วนของคำตอบที่อ่านออกเสียงได้ (ตัดกล่องโค้ด แหล่งที่มา บรรทัดค้นเน็ต) None = เลิกพูดแบบสายพาน"""
        if REPLACE in full:
            return None  # สมองในตัวแก้คำภาษาจีน: คำตอบจะถูกเขียนใหม่
        if full.startswith("🔎"):
            if "\n" not in full:
                return ""
            full = full.split("\n", 1)[1]
        full = full.split("**แหล่งที่มา**")[0]
        full = re.sub(r"```.*?```", " ", full, flags=re.S)
        if "```" in full:
            full = full[:full.index("```")]  # กล่องโค้ดยังไม่ปิด: รอก่อน
        return full

    def feed(self, full: str, final: bool = False) -> None:
        s = self.speakable(full)
        new = []
        if s is not None:
            while True:
                rest = s[self.used:]
                if not rest.strip():
                    self.used = len(s) if final else self.used
                    break
                limit = self.FIRST if not self.parts and not new else self.REST
                cut = -1
                if final:
                    cut = len(rest)
                elif len(rest) >= limit:
                    if not self.parts and not new:  # ท่อนแรก: ตัดที่ช่องว่างแรกหลัง 20 ตัวอักษร
                        m = re.search(r"[\s]", rest[limit:])
                        cut = limit + m.start() if m else -1
                    else:
                        cut = max(rest.rfind(" ", 0, len(rest)), rest.rfind("\n"))
                        cut = cut if cut >= limit // 2 else -1
                    if cut < 0 and len(rest) > self.HARD:
                        cut = len(rest)
                if cut <= 0:
                    break
                piece = rest[:cut]
                self.used += cut
                if voice.clean_for_speech(piece):
                    new.append(piece)
        with self.cond:
            for piece in new:
                voice._job(piece, self.voice)  # เริ่มทำเสียงเลย
                self.parts.append(piece)
            if final or s is None:
                self.done = True
            self.cond.notify_all()

    def part(self, i: int, wait: float = 120.0) -> str | None:
        import time

        end = time.time() + wait
        with self.cond:
            while i >= len(self.parts) and not self.done and time.time() < end:
                self.cond.wait(0.5)
            return self.parts[i] if i < len(self.parts) else None


LIVE: dict[str, LiveSpeech] = {}


def new_live() -> LiveSpeech | None:
    s = load_settings()
    if not s.get("voice", True):
        return None
    live = LiveSpeech(voice.pick(s.get("voice_name")))
    LIVE[live.id] = live
    for old in list(LIVE)[:-5]:  # เก็บไว้แค่ 5 คำตอบล่าสุด
        LIVE.pop(old, None)
    return live


def copy_to_clipboard(text: str) -> bool:
    """ใส่ข้อความลงคลิปบอร์ดของ Windows (ใช้ตอนหน้าแชทคัดลอกเองไม่ได้)"""
    import ctypes
    from ctypes import wintypes

    k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
    k32.GlobalAlloc.restype = wintypes.HGLOBAL
    k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    u32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    u32.SetClipboardData.restype = wintypes.HANDLE
    data = (text.replace("\r\n", "\n").replace("\n", "\r\n") + "\0").encode("utf-16-le")
    for _ in range(5):  # โปรแกรมอื่นอาจเปิดคลิปบอร์ดค้างอยู่ รอแป๊บแล้วลองใหม่
        if u32.OpenClipboard(None):
            break
        threading.Event().wait(0.1)
    else:
        return False
    try:
        u32.EmptyClipboard()
        h = k32.GlobalAlloc(0x0002, len(data))  # GMEM_MOVEABLE
        ctypes.memmove(k32.GlobalLock(h), data, len(data))
        k32.GlobalUnlock(h)
        return bool(u32.SetClipboardData(13, h))  # CF_UNICODETEXT
    finally:
        u32.CloseClipboard()


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    url = f"http://{HOST}:{PORT}"
    print(f"{NAME} พร้อมแล้วที่ {url}  (กด Ctrl+C เพื่อปิด)")
    if "--no-browser" not in sys.argv:
        threading.Timer(1, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nปิดเดแม็กแล้วค่ะ")


if __name__ == "__main__":
    main()
