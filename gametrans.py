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
- ชื่อคน ชื่อเมือง ให้คงไว้หรือทับศัพท์ ถ้าขึ้นต้นด้วยชื่อคนพูด (เช่น Guard:) ให้ใส่ชื่อนั้นนำหน้าคำแปลด้วย
- ตอบเฉพาะคำแปล ไม่ต้องอธิบาย ไม่ต้องใส่ข้อความเดิม ยาวไม่เกิน 6 บรรทัด
- ถ้าไม่มีข้อความที่แปลได้เลย ให้ตอบว่า: (ไม่เจอข้อความภาษาอังกฤษบนจอ)"""


# 🎯 สโคป: โอมเลือกบทนี้มาเองแล้ว ต้องแปลเสมอ (เดิมใช้คำสั่งเดียวกับแปลทั้งจอ ซึ่งสั่งให้ข้ามปุ่ม/ข้อความสั้น
# Claude เลยตอบว่า "ไม่เจอข้อความ" กับคำง่าย ๆ อย่าง "New year goals." บางครั้ง)
SCOPE_PROMPT = """คุณคือนักแปลเกมของเดแม็ก เจ้าของเลือกข้อความแต่ละข้อความมาเองแล้ว ให้แปลเป็นภาษาไทยทุกครั้ง
- แปลเสมอ แม้จะสั้นเป็นคำเดียว เป็นชื่อเมนู ปุ่ม หัวข้อ หรือแคปชันโซเชียลที่มี #แฮชแท็ก
- แปลให้เป็นธรรมชาติแบบคำพูดในเกม ชื่อคน ชื่อเมือง คงไว้หรือทับศัพท์ ถ้าขึ้นต้นด้วยชื่อคนพูด (เช่น Guard:) ให้ใส่ชื่อนั้นนำหน้าคำแปล
- ข้อความอาจมีเศษที่ตัวอ่านอ่านผิดปนมา ให้เดาความหมายที่น่าจะเป็นแล้วแปล ข้ามเฉพาะเศษที่อ่านไม่ออกจริง ๆ
- ตอบเฉพาะคำแปล ไม่ต้องอธิบาย ไม่ต้องใส่ข้อความเดิม
- ถ้าทั้งข้อความเป็นเศษตัวอักษรมั่วที่ไม่มีความหมายเลย ให้ตอบเพียงบรรทัดเดียวตามนี้ ห้ามอธิบาย ห้ามยกข้อความเดิมหรือบอกว่าข้ามไป
(ไม่เจอข้อความภาษาอังกฤษบนจอ)"""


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


class WarmClaude:
    """🎯 Claude Code ที่เปิดค้างไว้ระหว่างเปิดสโคป: ไม่ต้องเปิดโปรแกรมใหม่ทุกครั้งที่กดแปล
    (เปิดใหม่ทุกครั้ง ~3 วิ, เปิดค้างไว้ ~1 วิ) ปิดเองเมื่อปิดสโคป ไม่ได้ใช้ 10 นาที
    หรือคุยครบ 40 บท (บทเก่าสะสมจะเปลืองขึ้นเรื่อยๆ เลยเริ่มใหม่)"""

    IDLE = 600
    MAX_TURNS = 40

    def __init__(self):
        import threading

        self.lock = threading.Lock()
        self.proc = None
        self.lines = None
        self.key = None
        self.turns = 0
        self.used = 0.0

    def _start(self, model: str, system: str) -> None:
        import queue
        import tempfile
        import threading

        self.stop()
        exe = brains.claude_code_exe()
        if not exe:
            raise brains.BrainError("ยังไม่ได้ติดตั้ง Claude Code")
        self.proc = subprocess.Popen(
            [exe, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
             "--model", model, "--system-prompt", system, "--tools", "", "--no-session-persistence",
             "--strict-mcp-config", "--setting-sources", ""],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd=tempfile.gettempdir(), creationflags=subprocess.CREATE_NO_WINDOW)
        self.lines = queue.Queue()
        out, lines = self.proc.stdout, self.lines

        def pump():
            for line in out:
                lines.put(line)
            lines.put(None)

        threading.Thread(target=pump, daemon=True).start()
        self.key, self.turns = (model, system), 0

    def stop(self) -> None:
        proc, self.proc = self.proc, None
        if proc and proc.poll() is None:
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)

    def warm(self) -> None:
        """เปิดรอไว้ก่อน (ตอนลากกรอบสโคปเสร็จ) กดแปลครั้งแรกจะได้เร็วด้วย
        Claude Code จะเริ่มจริงตอนได้ข้อความแรก เลยส่งคำสั้นๆ ไปหนึ่งคำ (ไม่แสดงที่ไหน)"""
        import threading

        threading.Thread(target=self.ask, args=("OK",), daemon=True).start()

    def _ensure(self) -> bool:
        import time

        kind, _, model = brain().partition(":")
        if kind != "claudecode":
            self.stop()
            return False
        key = (model, system_prompt())
        alive = self.proc and self.proc.poll() is None
        if not alive or key != self.key or self.turns >= self.MAX_TURNS or time.time() - self.used > self.IDLE:
            self._start(*key)
        self.used = time.time()
        return True

    def ask(self, text: str) -> str | None:
        """คืนคำแปล หรือ None ถ้าใช้ทางนี้ไม่ได้ (ให้ไปแปลแบบเดิม)"""
        import json
        import queue
        import time

        with self.lock:
            try:
                if not self._ensure():
                    return None
                msg = {"type": "user", "message": {"role": "user", "content": text}}
                self.proc.stdin.write((json.dumps(msg, ensure_ascii=False) + "\n").encode("utf-8"))
                self.proc.stdin.flush()
                self.turns += 1
                end = time.time() + 60
                while time.time() < end:
                    line = self.lines.get(timeout=max(0.1, end - time.time()))
                    if line is None:
                        break
                    try:
                        m = json.loads(line)
                    except ValueError:
                        continue
                    if m.get("type") == "result":
                        self.used = time.time()
                        if m.get("is_error") or not m.get("result"):
                            break
                        return str(m["result"]).strip()
            except (OSError, queue.Empty, brains.BrainError):
                pass
            self.stop()  # มีอะไรผิดปกติ: ปิดทิ้ง รอบหน้าเปิดใหม่ รอบนี้ไปแปลแบบเดิม
            return None


warm = WarmClaude()


def system_prompt() -> str:
    """คำสั่งนักแปล + ศัพท์จากพจนานุกรมเกมทั้งหมด (ใช้กับ Claude ที่เปิดค้างไว้)"""
    words = dictionary()
    if not words:
        return SCOPE_PROMPT
    return SCOPE_PROMPT + "\nใช้คำแปลตามพจนานุกรมเกมของเจ้าของนี้เสมอ:\n" + "\n".join(
        f"- {en} = {th}" for en, th in words.items())


def _scope_no_text(reply: str) -> bool:
    if "ไม่เจอข้อความภาษาอังกฤษ" in reply:
        return True
    # ดูทั้งคำเกริ่นและเหตุผลที่แปลไม่ได้ กันตัดบทพูดอย่าง "ฉันอ่านแผนที่นี้ไม่ออก"
    line = reply.strip().lstrip("* ")
    if not line.startswith(("ข้อความนี้", "ข้อความที่ให้มา", "ข้อความที่ส่งมา", "ข้อความต้นฉบับ",
                            "ตัวอักษรเหล่านี้", "เป็นเศษข้อความ", "เป็นเศษตัวอักษร")):
        return False
    if re.fullmatch(r"ข้อความนี้\s*ข้ามไป[.!]*", line):
        return True
    return any(reason in line for reason in (
        "อ่านไม่ออก", "อ่านไม่ได้", "ไม่มีความหมาย", "เป็นเศษตัวอักษร", "เป็นเศษข้อความ",
        "ตัวอักษรมั่ว", "ไม่สามารถแปล", "แปลไม่ได้", "จึงข้าม", "ขอข้าม", "เลยข้ามไป",
    ))


def scope_translate(text: str) -> dict:
    """🎯 แปลบทพูดที่สโคปเก็บมา (กดปุ่ม 🇹🇭 แปล) คืน {"text": คำแปล}
    ใช้ Claude ที่เปิดค้างไว้ก่อน (เร็ว) ไม่ได้ค่อยแปลแบบเดิม"""
    reply = warm.ask(text)
    note = ""
    if reply is None:
        reply, note = translate(text)
    if _scope_no_text(reply):
        return {"text": ""}
    return {"text": f"{plain(reply)}\n{note}".strip()}
