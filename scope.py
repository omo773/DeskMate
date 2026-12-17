"""🎯 สโคปแปลเกม — เล็งกรอบไว้ที่ช่องบทพูดของเกม แล้วเดแม็กแปลให้เองทุกครั้งที่ข้อความในกรอบเปลี่ยน

เปิด/ปิด: Ctrl+Alt+S (หน้าต่างแชทของเดแม็กต้องเปิดอยู่ เพราะใช้สมองตัวเดียวกัน)
  1) จอมืดลงนิดหน่อย → ลากกรอบรอบข้อความที่อยากแปล (Esc = ยกเลิก)
  2) เหลือมุมกรอบสีพีชค้างบนจอ คลิกทะลุได้ ไม่บังเกม
  3) ข้อความในกรอบเปลี่ยน (และนิ่งแล้ว) → เดแม็กแปลแล้วส่งเป็นข้อความเข้าแชท (กล่องแชทข้างร่างเด้งขึ้นมาให้)
ปิด: ปุ่ม 🎯 ในกล่องแชท / ป้าย "🎯 สโคป ✕" ในแอป / Ctrl+Alt+S
รันแยกโปรแกรม: Demak.exe --scope  หรือ  python scope.py
"""

import ctypes
import difflib
import io
import json
import re
import sys
import threading
import time
import tkinter as tk
import urllib.request

from chip import APP_DIR

PEACH, CREAM, KEY = "#f4a67a", "#f6e8d8", "#010203"  # KEY = สีที่ทำให้โปร่งใส
PAD = 8  # มุมกรอบอยู่นอกพื้นที่อ่านนิดหน่อย จะได้ไม่ถูกอ่านไปด้วย
POLL = 0.7  # ดูในกรอบทุกกี่วินาที

u32 = ctypes.windll.user32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # ใช้พิกเซลจริงของจอ (ตรงกับภาพที่ถ่าย)
except OSError:
    pass


def _post(path: str, data: dict, timeout: float = 120) -> dict:
    port = (APP_DIR / "demak_port.txt").read_text(encoding="utf-8").strip()
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", json.dumps(data).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def click_through(win: tk.Toplevel) -> None:
    """ให้เมาส์คลิกทะลุหน้าต่างนี้ไปโดนเกมข้างใต้ และไม่แย่งโฟกัสจากเกม"""
    win.update_idletasks()
    hwnd = u32.GetParent(win.winfo_id())
    ex = u32.GetWindowLongW(hwnd, -20)
    # WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
    u32.SetWindowLongW(hwnd, -20, ex | 0x80000 | 0x20 | 0x80 | 0x08000000)


def read_text(rect: tuple[int, int, int, int]) -> str:
    """อ่านภาษาอังกฤษเฉพาะในกรอบ"""
    import ocr
    from PIL import Image, ImageGrab

    img = ImageGrab.grab(bbox=rect)
    if img.height < 200:  # ตัวหนังสือเล็ก: ขยายก่อน ตัวอ่านจะอ่านแม่นขึ้น
        img = img.resize((img.width * 2, img.height * 2), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    lines = [l["text"] for l in ocr.read_lines(buf.getvalue()) if ocr.looks_like_text(l["text"])]
    return "\n".join(lines)[:1500]


def same(a: str, b: str) -> bool:
    """ข้อความเดิมไหม (ยอมให้ตัวอ่านอ่านเพี้ยนไปนิดหน่อย)"""
    na, nb = (re.sub(r"\W+", " ", s).strip().lower() for s in (a, b))
    return na == nb or (bool(na) and bool(nb) and difflib.SequenceMatcher(None, na, nb).ratio() > 0.9)


class Scope:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.withdraw()
        self.rect: tuple[int, int, int, int] | None = None

    # ---------- 1) ลากกรอบ ----------
    def choose(self) -> None:
        sw, sh = u32.GetSystemMetrics(0), u32.GetSystemMetrics(1)
        w = tk.Toplevel(self.root)
        w.overrideredirect(True)
        w.geometry(f"{sw}x{sh}+0+0")
        w.attributes("-topmost", True)
        w.attributes("-alpha", 0.45)
        c = tk.Canvas(w, bg="black", highlightthickness=0, cursor="crosshair")
        c.pack(fill="both", expand=True)
        c.create_text(sw // 2, 40, text="🎯 ลากกรอบรอบข้อความที่อยากแปล  ·  Esc = ยกเลิก",
                      fill=CREAM, font=("Leelawadee UI", 18, "bold"))
        box = {"start": None, "id": None}

        def press(e):
            box["start"] = (e.x, e.y)

        def drag(e):
            if not box["start"]:
                return
            if box["id"]:
                c.delete(box["id"])
            x0, y0 = box["start"]
            box["id"] = c.create_rectangle(x0, y0, e.x, e.y, outline=PEACH, width=4)

        def release(e):
            if not box["start"]:
                return
            x0, y0 = box["start"]
            x0, x1 = sorted((x0, e.x))
            y0, y1 = sorted((y0, e.y))
            if x1 - x0 < 30 or y1 - y0 < 12:  # กรอบเล็กเกินไป (คลิกเฉย ๆ) ลากใหม่
                box["start"] = None
                return
            self.rect = (x0, y0, x1, y1)
            w.destroy()
            self.start_frame()

        c.bind("<ButtonPress-1>", press)
        c.bind("<B1-Motion>", drag)
        c.bind("<ButtonRelease-1>", release)
        w.bind("<Escape>", lambda e: self.root.destroy())
        w.after(50, w.focus_force)

    # ---------- 2) มุมกรอบค้างบนจอ ----------
    def start_frame(self) -> None:
        x0, y0, x1, y1 = self.rect
        w, h = x1 - x0 + PAD * 2, y1 - y0 + PAD * 2
        f = tk.Toplevel(self.root)
        f.overrideredirect(True)
        f.geometry(f"{w}x{h}+{x0 - PAD}+{y0 - PAD}")
        f.attributes("-topmost", True)
        f.attributes("-transparentcolor", KEY)
        c = tk.Canvas(f, bg=KEY, highlightthickness=0)
        c.pack(fill="both", expand=True)
        L, t = 22, 4
        for (cx, cy, dx, dy) in ((0, 0, 1, 1), (w, 0, -1, 1), (0, h, 1, -1), (w, h, -1, -1)):
            c.create_line(cx, cy + dy * t / 2, cx + dx * L, cy + dy * t / 2, fill=PEACH, width=t)
            c.create_line(cx + dx * t / 2, cy, cx + dx * t / 2, cy + dy * L, fill=PEACH, width=t)
        click_through(f)
        threading.Thread(target=self.watch, daemon=True).start()

    def ui(self, fn, *args) -> None:
        self.root.after(0, fn, *args)  # งานหน้าจอต้องทำในเธรดของ tk

    # ---------- ดูในกรอบ แล้วแปลเมื่อข้อความเปลี่ยน ----------
    def watch(self) -> None:
        prev, done, fails = "", "", 0
        try:
            _post("/scope/ready", {}, timeout=10)  # แอปบอกในแชทว่าเล็งแล้ว + เปิดกล่องแชทข้างร่าง
        except Exception:
            pass
        while True:
            time.sleep(POLL)
            try:
                text = read_text(self.rect)
            except Exception:
                continue
            if not text.strip():
                prev = ""
                continue
            # รอให้ข้อความนิ่งก่อน (เกมที่ตัวหนังสือค่อย ๆ พิมพ์ออกมา จะได้ไม่แปลครึ่งประโยค)
            stable = same(text, prev)
            prev = text
            if not stable or same(text, done):
                continue
            done = text
            try:
                r = _post("/scope/translate", {"text": text})
                fails = 0
            except Exception:
                fails += 1
                if fails >= 3:  # หน้าต่างแชทของเดแม็กปิดไปแล้ว: ปิดสโคปด้วย
                    self.ui(self.root.destroy)
                    return
                done = ""
                continue
            if r.get("stop"):  # เปิดเกมที่มีระบบกันโกง
                time.sleep(5)
                self.ui(self.root.destroy)
                return

    def run(self) -> None:
        self.choose()
        self.root.mainloop()


def main() -> None:
    Scope().run()


if __name__ == "__main__":
    sys.exit(main())
