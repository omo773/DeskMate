"""🖱️ แต้มขับจอ — ให้เดแม็กช่วยกดเมาส์/พิมพ์บนคอมแทนเจ้าของ ทีละท่า และต้องกดอนุญาตก่อนทุกครั้ง

วงจร: ถ่ายจอ (ซ่อนหน้าต่างเดแม็กก่อน) → สมองที่มองเห็นได้ดูจอแล้วเสนอ "ท่าถัดไป 1 ท่า"
     → หน้าแชทโชว์การ์ด "จะคลิกตรงนี้" + รูปจุดที่จะกด → เจ้าของกด ✅ → ทำท่านั้น → ถ่ายจอใหม่ → เสนอท่าต่อไป
ไม่มีอะไรเกิดขึ้นเองโดยไม่ได้กดอนุญาต · กด ⏹ หยุดได้ทุกเมื่อ · สูงสุด MAX_STEPS ท่าต่อเรื่อง

ท่าที่ทำได้: click / double_click / right_click / type (พิมพ์ข้อความ) / key (ปุ่มลัด เช่น ctrl+s) / scroll / wait / done
"""
import base64
import ctypes
import io
import json
import re
import time
import uuid
from ctypes import wintypes

from PIL import Image, ImageDraw, ImageFont

import brains

MAX_STEPS = 20
SHOT_W = 1280  # ย่อจอให้สมองดูที่ความกว้างนี้ (พิกัดที่สมองตอบมาก็อยู่ในขนาดนี้)

SYSTEM = """คุณคือผู้ช่วยที่กำลังใช้คอมพิวเตอร์ Windows แทนเจ้าของ ทีละขั้น
คุณเห็นภาพหน้าจอตอนนี้ (มีเส้นตารางบาง ๆ และตัวเลขพิกัดทุก 100 จุด ช่วยกะตำแหน่ง ภาพกว้าง {w} สูง {h})
เป้าหมายของเจ้าของ: {goal}
ขั้นที่ทำไปแล้ว:
{done}

เสนอ "ท่าถัดไปท่าเดียว" ตอบเป็น JSON บรรทัดเดียวเท่านั้น ไม่มีข้อความอื่น:
{{"say": "บอกเจ้าของสั้น ๆ ภาษาไทยว่าจะทำอะไร", "action": "click|double_click|right_click|type|key|scroll|wait|done", "x": 0, "y": 0, "text": "", "clear": false, "keys": "", "dy": 0}}
- click/double_click/right_click: x,y = จุดกึ่งกลางของสิ่งที่จะกด (พิกัดในภาพนี้)
- type: text = ข้อความที่จะพิมพ์ · x,y = ช่องพิมพ์ข้อความ (ช่องกรอก/ช่องค้นหา) ที่จะคลิกก่อนพิมพ์
  ถ้าพิมพ์ใส่หน้าต่างที่ใช้อยู่ได้เลยโดยไม่ต้องคลิก (เช่น เครื่องคิดเลข) ให้ x=0, y=0 ห้ามชี้ไปที่ปุ่ม
  clear = true ถ้าเป็นช่องกรอกสั้น ๆ (ช่องค้นหา, ช่อง Run, ช่องที่อยู่เว็บ, ช่องในฟอร์ม) ที่อาจมีข้อความเก่าค้างอยู่ จะล้างช่องก่อนพิมพ์
  ห้ามใช้ clear ในเอกสารหรือโปรแกรมเขียนข้อความ (จะลบงานของเจ้าของ)
- key: ปุ่มพิเศษหรือปุ่มลัดเท่านั้น keys = เช่น "enter", "ctrl+s", "alt+tab", "win" (จะพิมพ์ตัวเลข/ตัวอักษร ใช้ type) (ใส่ x,y ของหน้าต่างที่ต้องการถ้าจำเป็น ไม่งั้นใส่ 0,0)
- scroll: x,y = ตำแหน่งที่จะเลื่อน, dy = จำนวนรอบ (ลบ = เลื่อนลง, บวก = เลื่อนขึ้น)
- wait: รอให้โปรแกรมโหลด
- done: เสร็จแล้ว หรือทำต่อไม่ได้ (say = สรุปผล หรือบอกเหตุผล)
กฎสำคัญ:
- ทำทีละท่าจริง ๆ "say" ต้องอธิบายเฉพาะท่านี้ท่าเดียว
- ถ้าโปรแกรมที่ต้องใช้อยู่ข้างหลังหรือโดนหน้าต่างอื่นบัง ให้คลิกที่หน้าต่างนั้น (ส่วนที่มองเห็น) หรือไอคอนบนแถบงานด้านล่างก่อน
- กดเฉพาะสิ่งที่เห็นชัดในภาพ ห้ามเดาตำแหน่งของสิ่งที่มองไม่เห็น
- ห้ามพิมพ์รหัสผ่าน รหัส OTP ข้อมูลบัตร/บัญชีธนาคาร ห้ามซื้อของ จ่ายเงิน ลบไฟล์ ส่งข้อความ/อีเมลหาคนอื่น หรือเปลี่ยนการตั้งค่าความปลอดภัย
  ถ้าเป้าหมายต้องทำแบบนั้น ให้ done แล้วบอกให้เจ้าของทำเอง
- ถ้าใช้คีย์บอร์ดได้ง่ายกว่า (เช่น พิมพ์ตัวเลขในเครื่องคิดเลข, ปุ่มลัด) ใช้คีย์บอร์ดได้เลย
- ถ้าท่าที่แล้วไม่ได้ผล อย่าทำซ้ำเหมือนเดิม ลองวิธีอื่น ถ้าลองแล้วยังไม่ได้ ให้ done"""

ACTIONS = {"click", "double_click", "right_click", "type", "key", "scroll", "wait", "done"}
NAMES = {"click": "คลิก", "double_click": "ดับเบิลคลิก", "right_click": "คลิกขวา", "type": "พิมพ์",
         "key": "กดปุ่ม", "scroll": "เลื่อน", "wait": "รอ", "done": "เสร็จ"}

SESSION: dict = {}  # เรื่องที่กำลังขับอยู่ (ทีละเรื่อง)


# ---------------- หลบ: ซ่อนหน้าต่างเดแม็ก + ร่างแต้ม ตอนดูจอและตอนกด ----------------
def _my_windows() -> list[int]:
    """หน้าต่างที่มองเห็นได้ของเดแม็กเอง (แอป กล่องแชท) และร่างบนจอ"""
    import os
    import petctl
    pids = {os.getpid(), petctl._read_pid(petctl.GODOT_PID), petctl._read_pid(petctl.PID_FILE)} - {0}
    found: list[int] = []
    u = ctypes.windll.user32

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(h, _):
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value in pids and u.IsWindowVisible(h):
            found.append(h)
        return True

    u.EnumWindows(each, 0)
    return found


def _step_aside() -> list[int]:
    hs = _my_windows()
    for h in hs:
        ctypes.windll.user32.ShowWindow(h, 0)  # SW_HIDE
    time.sleep(0.4)
    return hs


def _come_back(hs: list[int]) -> None:
    for h in hs:
        ctypes.windll.user32.ShowWindow(h, 8)  # SW_SHOWNA = โชว์กลับ แต่ไม่แย่งโฟกัสจากโปรแกรมที่เพิ่งกด


# ---------------- ตา: ถ่ายจอ ----------------
def _grab() -> Image.Image:
    from PIL import ImageGrab
    hs = _step_aside()
    try:
        SESSION["front"] = ctypes.windll.user32.GetForegroundWindow()  # หน้าต่างที่เจ้าของเห็นว่าใช้อยู่
        return ImageGrab.grab().convert("RGB")
    finally:
        _come_back(hs)


def _with_grid(img: Image.Image) -> Image.Image:
    g = img.copy()
    d = ImageDraw.Draw(g, "RGBA")
    try:
        font = ImageFont.truetype("arial.ttf", 13)
    except OSError:
        font = ImageFont.load_default()
    for x in range(100, g.width, 100):
        d.line([(x, 0), (x, g.height)], fill=(255, 0, 255, 70))
        d.text((x + 2, 2), str(x), fill=(255, 0, 255, 230), font=font, stroke_width=2, stroke_fill=(0, 0, 0, 200))
    for y in range(100, g.height, 100):
        d.line([(0, y), (g.width, y)], fill=(255, 0, 255, 70))
        d.text((2, y + 2), str(y), fill=(255, 0, 255, 230), font=font, stroke_width=2, stroke_fill=(0, 0, 0, 200))
    return g


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def _preview(img: Image.Image, act: dict) -> str:
    """รูปเล็กโชว์ในการ์ด: ซูมรอบจุดที่จะกด + วงแดง (ถ้าไม่มีจุด โชว์ทั้งจอย่อ)"""
    if act.get("action") in ("click", "double_click", "right_click", "type", "scroll") and act.get("x"):
        x, y = act["x"], act["y"]
        box = (max(0, x - 260), max(0, y - 150), min(img.width, x + 260), min(img.height, y + 150))
        crop = img.crop(box).copy()
        d = ImageDraw.Draw(crop)
        cx, cy = x - box[0], y - box[1]
        for r, w in ((18, 4), (4, 0)):
            d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 40, 40), width=w or 1,
                      fill=(255, 40, 40) if not w else None)
    else:
        crop = img.copy()
        crop.thumbnail((520, 320))
    return "data:image/png;base64," + base64.b64encode(_png(crop)).decode()


# ---------------- สมอง: เสนอท่าถัดไป ----------------
def _parse(reply: str, w: int, h: int) -> dict:
    m = re.search(r"\{.*\}", reply, re.S)
    if not m:
        return {"action": "done", "say": "แต้มคิดท่าต่อไปไม่ออก ลองบอกใหม่ให้ชัดขึ้นนะ"}
    try:
        a = json.loads(m.group(0))
    except json.JSONDecodeError:
        return {"action": "done", "say": "แต้มคิดท่าต่อไปไม่ออก ลองบอกใหม่ให้ชัดขึ้นนะ"}
    act = str(a.get("action", "done")).lower()
    out = {"action": act if act in ACTIONS else "done", "say": str(a.get("say", ""))[:200]}
    try:
        out["x"] = min(max(int(a.get("x") or 0), 0), w - 1)
        out["y"] = min(max(int(a.get("y") or 0), 0), h - 1)
    except (TypeError, ValueError):
        out["x"] = out["y"] = 0
    out["text"] = str(a.get("text") or "")[:500]
    out["clear"] = bool(a.get("clear")) and out["action"] == "type"
    out["keys"] = str(a.get("keys") or "").lower().replace(" ", "")[:40]
    try:
        out["dy"] = max(-15, min(15, int(a.get("dy") or 0)))
    except (TypeError, ValueError):
        out["dy"] = 0
    if out["action"] in ("click", "double_click", "right_click") and not (out["x"] or out["y"]):
        out = {"action": "done", "say": "แต้มหาจุดที่จะกดไม่เจอ"}
    if out["action"] == "key":
        parts = [k for k in out["keys"].split("+") if k] if out["keys"] != "+" else []
        if not parts or not all(_known(k) for k in parts):
            raw = str(a.get("keys") or "").strip()
            if raw and len(raw) <= 40 and not any(m in raw.lower() for m in ("ctrl", "alt", "win", "shift")):
                out.update(action="type", text=raw, x=0, y=0, clear=False)  # สมองเขียนตัวอักษรมาในช่องปุ่ม = พิมพ์
            else:
                out = {"action": "done", "say": "แต้มไม่รู้ว่าจะกดปุ่มอะไร"}
    return out


def _known(k: str) -> bool:
    try:
        _vk(k)
        return True
    except ValueError:
        return False


def _plan() -> dict:
    s = SESSION
    full = _grab()
    small = full.resize((SHOT_W, round(full.height * SHOT_W / full.width))) if full.width > SHOT_W else full
    s["full_size"], s["small_size"] = full.size, small.size
    done = "\n".join(f"{i}. {t}" for i, t in enumerate(s["log"], 1)) or "(ยังไม่ได้ทำอะไร)"
    system = SYSTEM.format(w=small.width, h=small.height, goal=s["goal"], done=done)
    reply = "".join(brains.stream(system, [{"role": "user", "content": "ดูจอแล้วเสนอท่าถัดไปเป็น JSON"}],
                                  images=[_png(_with_grid(small))]))
    act = _parse(reply, *small.size)
    if act["action"] == "type" and re.search(r"\d{12,}|password|รหัส", act["text"], re.I):
        act = {"action": "done", "say": "ขั้นต่อไปต้องพิมพ์ข้อมูลที่ดูเป็นรหัสหรือเลขบัตร แต้มไม่พิมพ์แทนนะคะ ทำเองจะปลอดภัยกว่าค่ะ"}
    if len(s["log"]) >= MAX_STEPS and act["action"] != "done":
        act = {"action": "done", "say": f"ทำไป {MAX_STEPS} ท่าแล้ว แต้มขอพักก่อน ถ้ายังไม่เสร็จสั่งต่อได้นะ"}
    s["pending"] = act
    return {"id": s["id"], "step": len(s["log"]) + 1, **act, "label": describe(act),
            "preview": _preview(small, act) if act["action"] != "done" else ""}


def describe(a: dict) -> str:
    n = NAMES.get(a["action"], a["action"])
    if a["action"] == "type":
        return ("ล้างช่องแล้ว" if a.get("clear") else "") + f"{n} “{a['text']}”"
    if a["action"] == "key":
        return f"{n} {a['keys']}"
    if a["action"] == "scroll":
        return f"{n}{'ลง' if a['dy'] < 0 else 'ขึ้น'} {abs(a['dy'])} รอบ"
    return n


# งานที่ไม่ยอมทำเลย ไม่ว่าสมองจะว่ายังไง (เช็กที่โค้ด ไม่ฝากสมอง): เงิน รหัส ลบ ส่งข้อความหาคนอื่น
FORBIDDEN = re.compile(
    r"ซื้อ|จ่าย|ชำระ|โอนเงิน|โอนให้|เติมเงิน|ถอนเงิน|บัตรเครดิต|เลขบัตร|บัญชีธนาคาร|รหัสผ่าน|พาสเวิร์ด|รหัส\s*otp|\botp\b|"
    r"ลบไฟล์|ลบโฟลเดอร์|ฟอร์แมต|ส่งอีเมล|ส่งเมล|ส่งข้อความหา|ส่งแชทหา|โพสต์|"
    r"\bbuy\b|\bpay\b|payment|checkout|purchase|password|credit\s*card|\bdelete\b|\bformat\b",
    re.I)
REFUSE = "เรื่องเงิน การซื้อของ รหัสผ่าน การลบไฟล์ หรือการส่งข้อความหาคนอื่น แต้มไม่ทำแทนนะคะ ทำเองจะปลอดภัยกว่าค่ะ 🙏"


def start(goal: str) -> dict:
    SESSION.clear()
    if FORBIDDEN.search(goal):
        return {"id": "", "step": 1, "action": "done", "say": REFUSE, "label": "ไม่ทำ", "preview": ""}
    SESSION.update(id=uuid.uuid4().hex[:8], goal=goal.strip()[:300], log=[], pending=None)
    user_abort()  # ล้างสถานะ Esc ที่ค้างจากก่อนหน้า
    return _plan()


def user_abort() -> bool:
    """เบรกฉุกเฉิน: เจ้าของกด Esc หรือลากเมาส์ไปมุมซ้ายบนสุดของจอ (เช็กก่อนทุกท่าในโหมดทำเอง)"""
    u = ctypes.windll.user32
    esc = u.GetAsyncKeyState(0x1B) & 0x8001  # กดค้างอยู่ หรือเคยกดตั้งแต่เช็กครั้งก่อน
    pt = wintypes.POINT()
    u.GetCursorPos(ctypes.byref(pt))
    return bool(esc) or (pt.x <= 2 and pt.y <= 2)


def go(sid: str, auto: bool = False) -> dict:
    s = SESSION
    if not s or s.get("id") != sid or not s.get("pending"):
        raise ValueError("เรื่องนี้จบไปแล้ว")
    if auto and user_abort():
        s["pending"] = None
        return {"id": sid, "action": "done", "say": "หยุดแล้ว (กด Esc หรือเอาเมาส์ไปมุมซ้ายบน)", "label": "หยุด", "preview": ""}
    act, s["pending"] = s["pending"], None
    if act["action"] == "done":
        return {"id": sid, "action": "done", "say": act["say"], "label": "เสร็จ", "preview": ""}
    hs = _step_aside()  # หลบก่อน จะได้ไม่กดโดนเดแม็ก/แต้มเอง
    try:
        front = s.get("front")
        if front and ctypes.windll.user32.IsWindow(front):
            ctypes.windll.user32.SetForegroundWindow(front)  # ปุ่มที่กดจะได้ไปที่หน้าต่างเดิม ไม่ใช่เดแม็ก
            time.sleep(0.2)
        do(act, s["small_size"], s["full_size"])
        time.sleep(1.2 if act["action"] != "wait" else 3)
    finally:
        _come_back(hs)
    s["log"].append(f"{describe(act)}" + (f" ที่ ({act['x']},{act['y']})" if act.get("x") else "") + f" — {act['say']}")
    return _plan()


def stop() -> list[str]:
    log = SESSION.get("log", [])
    SESSION.clear()
    return log


# ---------------- มือ: เมาส์ + คีย์บอร์ด (SendInput) ----------------
INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
MOVE, ABS, LDOWN, LUP, RDOWN, RUP, WHEEL = 0x1, 0x8000, 0x2, 0x4, 0x8, 0x10, 0x800
KEYUP, UNICODE = 0x2, 0x4


class _MI(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _KI(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _U(ctypes.Union):
    _fields_ = [("mi", _MI), ("ki", _KI), ("pad", ctypes.c_byte * 32)]


class _IN(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


def _send(*items: _IN) -> None:
    arr = (_IN * len(items))(*items)
    ctypes.windll.user32.SendInput(len(items), arr, ctypes.sizeof(_IN))


def _mouse(flags: int, x: int = 0, y: int = 0, data: int = 0) -> _IN:
    return _IN(INPUT_MOUSE, _U(mi=_MI(x, y, data & 0xFFFFFFFF, flags, 0, 0)))


def _key(vk: int = 0, up: bool = False, scan: int = 0, uni: bool = False) -> _IN:
    return _IN(INPUT_KEYBOARD, _U(ki=_KI(vk, scan, (KEYUP if up else 0) | (UNICODE if uni else 0), 0, 0)))


VK = {"ctrl": 0x11, "control": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B, "enter": 0x0D, "return": 0x0D,
      "tab": 0x09, "esc": 0x1B, "escape": 0x1B, "space": 0x20, "backspace": 0x08, "delete": 0x2E, "del": 0x2E,
      "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "home": 0x24, "end": 0x23,
      "pageup": 0x21, "pagedown": 0x22, "insert": 0x2D, "printscreen": 0x2C,
      **{f"f{i}": 0x6F + i for i in range(1, 13)}}


def _vk(name: str) -> int:
    if name in VK:
        return VK[name]
    if len(name) == 1 and name.isalnum():
        return ord(name.upper())
    raise ValueError(f"ไม่รู้จักปุ่ม {name}")


def _move_click(x: int, y: int, kind: str = "click") -> None:
    nx, ny = round(x * 65535 / max(1, _SCREEN[0] - 1)), round(y * 65535 / max(1, _SCREEN[1] - 1))
    _send(_mouse(MOVE | ABS, nx, ny))
    time.sleep(0.08)
    down, up = (RDOWN, RUP) if kind == "right_click" else (LDOWN, LUP)
    for _ in range(2 if kind == "double_click" else 1):
        _send(_mouse(down), _mouse(up))
        time.sleep(0.07)


_SCREEN = [1920, 1080]


def do(a: dict, small: tuple, full: tuple) -> None:
    _SCREEN[:] = full  # พิกัดจอจริง (ภาพที่ถ่ายเต็มจอ)
    sx, sy = full[0] / small[0], full[1] / small[1]
    x, y = round(a.get("x", 0) * sx), round(a.get("y", 0) * sy)
    act = a["action"]
    if act in ("click", "double_click", "right_click"):
        _move_click(x, y, act)
    elif act == "type":
        if x or y:
            _move_click(x, y)
            time.sleep(0.25)
        if a.get("clear"):  # เลือกข้อความเก่าในช่องทั้งหมด พิมพ์ทับ
            _send(_key(0x11), _key(ord("A")))
            _send(_key(ord("A"), up=True), _key(0x11, up=True))
            time.sleep(0.1)
        raw = a["text"].replace("\r\n", "\n").encode("utf-16-le")
        for i in range(0, len(raw), 2):  # ทีละหน่วย UTF-16 (อีโมจิ = 2 หน่วย)
            unit = int.from_bytes(raw[i:i + 2], "little")
            if unit == 10:  # ขึ้นบรรทัดใหม่ = Enter
                _send(_key(0x0D), _key(0x0D, up=True))
            else:
                _send(_key(scan=unit, uni=True), _key(scan=unit, uni=True, up=True))
            time.sleep(0.01)
    elif act == "key":
        if x or y:
            _move_click(x, y)
            time.sleep(0.25)
        keys = [_vk(k) for k in a["keys"].split("+") if k]
        _send(*[_key(k) for k in keys])
        time.sleep(0.05)
        _send(*[_key(k, up=True) for k in reversed(keys)])
    elif act == "scroll":
        nx, ny = round(x * 65535 / max(1, full[0] - 1)), round(y * 65535 / max(1, full[1] - 1))
        _send(_mouse(MOVE | ABS, nx, ny))
        time.sleep(0.05)
        _send(_mouse(WHEEL, data=a["dy"] * 120))
