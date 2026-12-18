"""🎯 สโคปแปลเกม — เล็งกรอบไว้ที่ช่องบทพูดของเกม แล้วเดแม็กแปลให้เองทุกครั้งที่ข้อความในกรอบเปลี่ยน

เปิด/ปิด: Ctrl+Alt+S (หน้าต่างแชทของเดแม็กต้องเปิดอยู่ เพราะใช้สมองตัวเดียวกัน)
  1) จอมืดลงนิดหน่อย → ลากกรอบรอบข้อความที่อยากแปล (Esc = ยกเลิก)
  2) เหลือมุมกรอบสีพีชค้างบนจอ คลิกทะลุได้ ไม่บังเกม
     ย้ายกรอบ: ลากป้าย "✥ ย้าย" เหนือมุมซ้ายบน · ย่อ/ขยาย: ลากปุ่ม ◢ ที่มุมขวาล่าง
  3) ข้อความในกรอบเปลี่ยน (และนิ่งแล้ว) → ส่งบทพูดภาษาอังกฤษเข้าแชททันที (กล่องแชทข้างร่างเด้งขึ้นมาให้)
     ยังไม่แปล (เร็ว ไม่เปลืองสมอง) อยากรู้ความหมายกด 🇹🇭 แปล ใต้ข้อความนั้น
ปิด: ปุ่ม 🎯 ในกล่องแชท / ป้าย "🎯 สโคป ✕" ในแอป / Ctrl+Alt+S
ปิดเอง: ปิดเกมที่อยู่ใต้กรอบ / ไม่มีบทพูดใหม่ 15 นาที / ปิดหน้าต่างแชทเดแม็ก
รันแยกโปรแกรม: Demak.exe --scope  หรือ  python scope.py
"""

import ctypes
import difflib
import io
import json
import os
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
IDLE_MIN = 15  # ไม่มีบทพูดใหม่ให้แปลนานกี่นาที = ปิดสโคปเอง (เลิกเล่นแล้ว ลืมปิด)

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


def no_focus(win: tk.Toplevel) -> None:
    """กด/ลากได้ แต่ไม่แย่งโฟกัสจากเกม และไม่ขึ้นในแถบงาน"""
    win.update_idletasks()
    hwnd = u32.GetParent(win.winfo_id())
    ex = u32.GetWindowLongW(hwnd, -20)
    u32.SetWindowLongW(hwnd, -20, ex | 0x80 | 0x08000000)  # WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE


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
    return " ".join(lines)[:1500]  # ช่องบทพูดตัดบรรทัดเอง ต่อเป็นประโยคเดียว อ่านง่ายกว่า


def window_owner(x: int, y: int) -> int:
    """โปรแกรมไหนอยู่ตรงจุดนี้บนจอ (คืนเลขโปรแกรม pid, 0 = ไม่รู้)"""
    from ctypes import wintypes

    hwnd = u32.WindowFromPoint(wintypes.POINT(x, y))
    hwnd = u32.GetAncestor(hwnd, 2) if hwnd else 0  # GA_ROOT: หน้าต่างหลักของมัน
    pid = wintypes.DWORD()
    if hwnd:
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def alive(pid: int) -> bool:
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    code = ctypes.c_ulong()
    k32.GetExitCodeProcess(h, ctypes.byref(code))
    k32.CloseHandle(h)
    return code.value == 259  # STILL_ACTIVE


def _try(fn) -> None:
    try:
        fn()
    except Exception:
        pass


def norm(s: str) -> str:
    return re.sub(r"\W+", " ", s).strip().lower()


def same(a: str, b: str) -> bool:
    """ข้อความเดิมไหม (ยอมให้ตัวอ่านอ่านเพี้ยนไปนิดหน่อย) ใช้กันส่งบทเดิมซ้ำ"""
    na, nb = norm(a), norm(b)
    return na == nb or (bool(na) and bool(nb) and difflib.SequenceMatcher(None, na, nb).ratio() > 0.9)


class Scope:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.withdraw()
        self.rect: tuple[int, int, int, int] | None = None
        self.game = 0  # pid ของเกมใต้กรอบ ปิดเกม = ปิดสโคปเอง
        self.reset = False  # ย้ายกรอบแล้ว: ลืมข้อความเก่า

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
            self.root.update()  # รอจอมืดหายก่อน แล้วดูว่าใต้กรอบเป็นโปรแกรมอะไร
            pid = window_owner((x0 + x1) // 2, (y0 + y1) // 2)
            if pid and pid != os.getpid() and pid != os.getppid():
                self.game = pid
            self.start_frame()

        c.bind("<ButtonPress-1>", press)
        c.bind("<B1-Motion>", drag)
        c.bind("<ButtonRelease-1>", release)
        w.bind("<Escape>", lambda e: self.root.destroy())
        w.after(50, w.focus_force)

    # ---------- 2) มุมกรอบค้างบนจอ ----------
    def start_frame(self) -> None:
        f = tk.Toplevel(self.root)
        f.overrideredirect(True)
        f.attributes("-topmost", True)
        f.attributes("-transparentcolor", KEY)
        self.canvas = tk.Canvas(f, bg=KEY, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.frame = f
        click_through(f)
        # ป้ายลากย้ายกรอบ (เหนือมุมซ้ายบน) + ปุ่มลากย่อขยาย (มุมขวาล่าง) อยู่นอกพื้นที่อ่าน จะได้ไม่ถูกอ่านไปด้วย
        self.mover = self._handle("✥ ย้าย", "fleur", self._move)
        self.sizer = self._handle("◢", "size_nw_se", self._resize)
        self.place()
        threading.Thread(target=self.watch, daemon=True).start()

    def _handle(self, text: str, cursor: str, on_drag) -> tk.Toplevel:
        h = tk.Toplevel(self.root)
        h.overrideredirect(True)
        h.attributes("-topmost", True)
        h.attributes("-alpha", 0.9)
        lab = tk.Label(h, text=text, bg=PEACH, fg="#3a2418", font=("Leelawadee UI", 11, "bold"),
                       padx=8, pady=2, cursor=cursor)
        lab.pack()
        start = {}

        def press(e):
            start.update(x=e.x_root, y=e.y_root, rect=self.rect)

        def drag(e):
            if start:
                on_drag(start["rect"], e.x_root - start["x"], e.y_root - start["y"])
                self.place()

        def release(e):
            if start:
                start.clear()
                self.moved()

        lab.bind("<ButtonPress-1>", press)
        lab.bind("<B1-Motion>", drag)
        lab.bind("<ButtonRelease-1>", release)
        no_focus(h)
        return h

    def _move(self, r, dx, dy) -> None:
        sw, sh = u32.GetSystemMetrics(0), u32.GetSystemMetrics(1)
        w, h = r[2] - r[0], r[3] - r[1]
        x0 = max(0, min(sw - w, r[0] + dx))
        y0 = max(0, min(sh - h, r[1] + dy))
        self.rect = (x0, y0, x0 + w, y0 + h)

    def _resize(self, r, dx, dy) -> None:
        sw, sh = u32.GetSystemMetrics(0), u32.GetSystemMetrics(1)
        self.rect = (r[0], r[1], max(r[0] + 60, min(sw, r[2] + dx)), max(r[1] + 24, min(sh, r[3] + dy)))

    def place(self) -> None:
        """วาดมุมกรอบตามตำแหน่ง/ขนาดปัจจุบัน แล้วย้ายป้ายย้าย/ปุ่มย่อขยายตาม"""
        x0, y0, x1, y1 = self.rect
        w, h = x1 - x0 + PAD * 2, y1 - y0 + PAD * 2
        self.frame.geometry(f"{w}x{h}+{x0 - PAD}+{y0 - PAD}")
        c = self.canvas
        c.delete("all")
        L, t = 22, 4
        for (cx, cy, dx, dy) in ((0, 0, 1, 1), (w, 0, -1, 1), (0, h, 1, -1), (w, h, -1, -1)):
            c.create_line(cx, cy + dy * t / 2, cx + dx * L, cy + dy * t / 2, fill=PEACH, width=t)
            c.create_line(cx + dx * t / 2, cy, cx + dx * t / 2, cy + dy * L, fill=PEACH, width=t)
        self.mover.update_idletasks()
        mh = self.mover.winfo_reqheight()
        top = y0 - PAD - mh - 2
        self.mover.geometry(f"+{x0 - PAD}+{top if top >= 0 else y1 + PAD + 2}")  # ชิดขอบบนจอ: ย้ายไปไว้ใต้กรอบ
        self.sizer.geometry(f"+{x1 + PAD - 4}+{y1 + PAD - 4}")

    def area(self) -> list[int]:
        """พื้นที่ที่กล่องแชทต้องหลบ: กรอบ + ป้ายย้าย (ด้านบน) + ปุ่มย่อขยาย (มุมขวาล่าง)"""
        x0, y0, x1, y1 = self.rect
        return [x0 - PAD, max(0, y0 - PAD - 40), x1 + PAD + 40, y1 + PAD + 40]

    def moved(self) -> None:
        """ย้าย/ย่อขยายเสร็จ: ดูว่าใต้กรอบเป็นเกมไหน แล้วบอกแอปให้กล่องแชทหลบที่ใหม่"""
        x0, y0, x1, y1 = self.rect
        pid = window_owner((x0 + x1) // 2, (y0 + y1) // 2)
        if pid and pid != os.getpid() and pid != os.getppid():
            self.game = pid
        self.reset = True  # อ่านกรอบใหม่ตั้งแต่ต้น
        rect = self.area()
        threading.Thread(target=lambda: _try(lambda: _post("/scope/ready", {"rect": rect}, timeout=10)),
                         daemon=True).start()

    def ui(self, fn, *args) -> None:
        self.root.after(0, fn, *args)  # งานหน้าจอต้องทำในเธรดของ tk

    # ---------- ดูในกรอบ แล้วแปลเมื่อข้อความเปลี่ยน ----------
    def quit(self, why: str) -> None:
        """ปิดสโคปเอง แล้วบอกในแชทว่าทำไม (เรียกจากเธรดไหนก็ได้)"""
        try:
            _post("/scope/closed", {"why": why}, timeout=10)
        except Exception:
            pass
        self.ui(self.root.destroy)

    def watch(self) -> None:
        prev, done, fails, calm = "", "", 0, 0
        last_new = time.time()
        try:
            _post("/scope/ready", {"rect": self.area()}, timeout=10)  # แอปบอกในแชทว่าเล็งแล้ว + เปิดกล่องแชทข้างร่าง
        except Exception:
            pass
        while True:
            time.sleep(POLL)
            if not (APP_DIR / "demak_port.txt").exists():  # หน้าต่างแชทของเดแม็กปิดแล้ว
                self.ui(self.root.destroy)
                return
            if self.game and not alive(self.game):
                return self.quit("ปิดเกมแล้ว")
            if time.time() - last_new > IDLE_MIN * 60:
                return self.quit(f"ไม่มีบทพูดใหม่มา {IDLE_MIN} นาทีแล้ว")
            if self.reset:
                self.reset, prev, done, calm = False, "", "", 0
            try:
                text = read_text(self.rect)
            except Exception:
                continue
            if not text.strip():
                prev, calm = "", 0
                continue
            # รอให้ข้อความนิ่งก่อน (เกมที่ตัวหนังสือค่อย ๆ พิมพ์ออกมา จะได้ไม่ส่งครึ่งประโยค):
            # อ่าน 2 ครั้งติดได้เหมือนกันเป๊ะ หรือเกือบเหมือน 3 ครั้งติด (ตัวอ่านอ่านเพี้ยนสลับไปมา)
            growing = len(norm(text)) > len(norm(prev)) + 1  # ยังพิมพ์ไม่จบ
            calm = calm + 1 if same(text, prev) and not growing else 0
            stable = norm(text) == norm(prev) or calm >= 3
            prev = text
            if not stable or same(text, done):
                continue
            done = text
            last_new = time.time()
            try:
                r = _post("/scope/text", {"text": text}, timeout=15)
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
