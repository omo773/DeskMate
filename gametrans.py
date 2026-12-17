"""🎮 สกิลแปลเกม (เฟส 1: กดปุ่มแล้วแปล)

กด Ctrl+Alt+T (หรือเมนูในถาดไอคอน) → ถ่ายจอ → อ่านภาษาอังกฤษบนจอ (OCR ของ Windows)
→ ให้สมองแปลเป็นไทย (ค่าเริ่มต้น Claude) → ร่างเดแม็กโชว์ในกรอบคำพูด

พจนานุกรมเกม: แก้ไฟล์ game_dictionary.txt (บรรทัดละคำ: คำอังกฤษ = คำไทย)
"""

import ctypes
import re
import subprocess
from ctypes import wintypes

import brains
import ocr
import petctl
from chip import APP_DIR

DICT_FILE = APP_DIR / "game_dictionary.txt"
DEFAULT_BRAIN = "builtin:qwen3.5-4b"  # ค่าเริ่มต้นของเดแม็กตัวใหม่ = สมองในตัว เปลี่ยนเป็น Claude ได้ใน 🧩

# เกม/ระบบกันโกงที่ห้ามจับภาพจอระหว่างเล่น (เสี่ยงโดนแบน) — เจอโปรแกรมพวกนี้เปิดอยู่ สกิลจะไม่ทำงาน
BLOCKED = {
    "valorant-win64-shipping.exe": "VALORANT",
    "league of legends.exe": "League of Legends",
    "fortniteclient-win64-shipping.exe": "Fortnite",
    "easyanticheat.exe": "เกมที่ใช้ระบบกันโกง EasyAntiCheat",
    "easyanticheat_eos.exe": "เกมที่ใช้ระบบกันโกง EasyAntiCheat",
    "beservice.exe": "เกมที่ใช้ระบบกันโกง BattlEye",
    "faceit.exe": "FACEIT",
}

DEFAULT_DICT = """# พจนานุกรมเกมของเดแม็ก — บรรทัดละคำ:  คำอังกฤษ = คำไทยที่อยากให้แปล
# บรรทัดที่ขึ้นต้นด้วย # คือคำอธิบาย เดแม็กไม่อ่าน
Health Potion = ยาเพิ่มเลือด
Mana Potion = ยาเพิ่มมานา
Quest = เควสต์
"""

TRANSLATE_PROMPT = """คุณคือนักแปลเกมของเดแม็ก ข้อความข้างล่างอ่านมาจากหน้าจอเกมด้วยโปรแกรมอ่านตัวหนังสือ (อาจมีเศษที่อ่านผิดปนมา)
- แปลบทพูดและข้อความสำคัญเป็นภาษาไทยที่เป็นธรรมชาติ แบบคำพูดในเกม
- ข้ามตัวเลขบนหน้าจอ (HP, เวลา) ปุ่มเมนูทั่วไป และเศษตัวอักษรที่อ่านไม่ออก
- ชื่อคน ชื่อเมือง ให้คงไว้หรือทับศัพท์
- ตอบเฉพาะคำแปล ไม่ต้องอธิบาย ไม่ต้องใส่ข้อความเดิม ยาวไม่เกิน 6 บรรทัด
- ถ้าไม่มีข้อความที่แปลได้เลย ให้ตอบว่า: (ไม่เจอข้อความภาษาอังกฤษบนจอ)"""


def brain() -> str:
    return brains._read(brains.SETTINGS_FILE).get("translate_brain", DEFAULT_BRAIN)


def set_brain(brain_id: str) -> None:
    s = brains._read(brains.SETTINGS_FILE)
    s["translate_brain"] = brain_id
    brains._write(brains.SETTINGS_FILE, s)


def dictionary() -> dict[str, str]:
    if not DICT_FILE.exists():
        DICT_FILE.write_text(DEFAULT_DICT, encoding="utf-8")
    out = {}
    for line in DICT_FILE.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("#") or "=" not in line:
            continue
        en, _, th = line.partition("=")
        if en.strip() and th.strip():
            out[en.strip()] = th.strip()
    return out


def blocked_game() -> str | None:
    out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True,
                         creationflags=subprocess.CREATE_NO_WINDOW).stdout.lower()
    names = {line.split('","')[0].strip('"') for line in out.splitlines() if line}
    for exe, game in BLOCKED.items():
        if exe in names:
            return game
    return None


def _body_rects() -> list[tuple[int, int, int, int]]:
    """ตำแหน่งหน้าต่างร่างเดแม็ก (จะได้ไม่อ่านกรอบคำพูดของตัวเอง)"""
    pid = petctl._read_pid(petctl.GODOT_PID)
    rects = []
    if not pid:
        return rects
    u32 = ctypes.windll.user32

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        owner = wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and u32.IsWindowVisible(hwnd):
            r = wintypes.RECT()
            u32.GetWindowRect(hwnd, ctypes.byref(r))
            rects.append((r.left, r.top, r.right, r.bottom))
        return True

    u32.EnumWindows(cb, 0)
    return rects


def read_screen_text() -> str:
    png = ocr.screenshot_png(exclude=_body_rects())
    lines = [l["text"] for l in ocr.read_lines(png) if ocr.looks_like_text(l["text"])]
    return "\n".join(lines)[:2500]


def translate(text: str) -> tuple[str, str]:
    """แปลข้อความ คืน (คำแปล, หมายเหตุ)"""
    words = dictionary()
    used = {en: th for en, th in words.items() if re.search(re.escape(en), text, re.I)}
    system = TRANSLATE_PROMPT
    if used:
        system += "\nใช้คำแปลตามพจนานุกรมเกมของเจ้าของนี้เสมอ:\n" + "\n".join(f"- {en} = {th}" for en, th in used.items())
    msgs = [{"role": "user", "content": text}]
    note = ""
    try:
        reply = "".join(brains.stream(system, msgs, brain_id=brain()))
    except brains.BrainError as e:
        fallback = brains.local_brain()
        if brain() == fallback:
            raise
        note = f"(ใช้ qwen แปลแทน เพราะ: {e})"
        reply = "".join(brains.stream(system, msgs, brain_id=fallback))
    return reply.strip(), note


def run() -> str:
    """ทำทั้งสายพาน คืนข้อความที่จะให้ร่างเดแม็กพูด"""
    game = blocked_game()
    if game:
        return f"ตอนนี้เปิด {game} อยู่ ผมไม่แปลจอให้นะครับ เพราะเสี่ยงโดนระบบกันโกงแบน"
    text = read_screen_text()
    if not text.strip():
        return "ไม่เจอข้อความภาษาอังกฤษบนจอเลยครับ"
    reply, note = translate(text)
    return f"{plain(reply)}\n{note}".strip()


def plain(text: str) -> str:
    """เอาตัวหนา/หัวข้อออก (กรอบคำพูดกับซับไตเติลแสดงไม่ได้)"""
    return re.sub(r"^#+\s*", "", text.replace("**", ""), flags=re.M)


def scope_translate(text: str) -> dict:
    """🎯 สโคป (scope.py) ส่งข้อความในกรอบมา คืน {"text": คำแปล} หรือ {"text": คำเตือน, "stop": True}"""
    game = blocked_game()
    if game:
        return {"text": f"ตอนนี้เปิด {game} อยู่ ผมปิดสโคปให้นะครับ เพราะเสี่ยงโดนระบบกันโกงแบน", "stop": True}
    reply, note = translate(text)
    if "ไม่เจอข้อความภาษาอังกฤษ" in reply:
        return {"text": ""}
    return {"text": f"{plain(reply)}\n{note}".strip()}
