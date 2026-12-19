"""เดแม็กตัวเดิน — เดินเล่นบนหน้าจอ คุยด้วยได้ ใช้สมองและความจำเดียวกับแอปเดแม็ก

วิธีใช้:  python app/pet.py   (หรือ Demak.exe --pet)
  คลิกที่ตัว        = คุยกับเดแม็ก
  ลากตัว            = ยกไปวางที่อื่น (ปล่อยแล้วมันจะตกลงพื้น)
  คลิกขวาที่ตัว     = เมนู

อยากวาดเดแม็กเอง: แก้ไฟล์ .png ในโฟลเดอร์ pet ด้วย Aseprite ได้เลย (ดู pet\อ่านก่อน.txt)
"""

import ctypes
import os
import queue
import random
import re
import subprocess
import sys
import threading
import tkinter as tk

from PIL import Image, ImageOps, ImageTk

try:  # ให้ภาพคมบนจอความละเอียดสูง (Legion Go)
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

from demak import APP_DIR, NAME, REPLACE, chat_stream, load_history, load_settings
from demak_paths import CODE_DIR
from petctl import MUTEX_NAME, PET_DIR, PID_FILE, fresh_env

KEY = "#ff00fe"  # สีนี้จะโปร่งใส (ห้ามใช้สีนี้ในตัวเดแม็ก)
SHORT = (
    "\nตอนนี้คุณกำลังเดินเล่นอยู่บนหน้าจอของผู้ใช้ในร่างหุ่นจิ๋ว คำตอบจะแสดงในกรอบคำพูดเล็ก ๆ "
    "จึงต้องตอบสั้นมาก 1-3 ประโยค เป็นกันเอง ไม่ใช้หัวข้อหรือรายการ"
)

# ---------- ตัวเดแม็กแบบพิกเซล (20x22) ----------
PALETTE = {
    "K": (27, 30, 46),  # เส้นขอบ
    "B": (124, 156, 255),  # ตัวสีฟ้า
    "L": (190, 205, 255),  # แสงสะท้อน
    "P": (160, 128, 255),  # ลำตัวสีม่วง
    "S": (15, 17, 21),  # จอหน้า
    "E": (127, 240, 255),  # ตา/ปาก
    "A": (255, 207, 90),  # ไฟเสาอากาศ
}
HEAD = [
    ".........AA.........",
    ".........AA.........",
    "..........K.........",
    "....KKKKKKKKKKKK....",
    "...KBBLLBBBBBBBBK...",
    "..KBLLBBBBBBBBBBBK..",
    "..KBSSSSSSSSSSSSBK..",
    "..KBSSEESSSSEESSBK..",
    "..KBSSEESSSSEESSBK..",
    "..KBSSSSSSSSSSSSBK..",
    "..KBSSSSSSSSSSSSBK..",
    "..KBBBBBBBBBBBBBBK..",
    "...KBBBBBBBBBBBBK...",
    "....KKKKKKKKKKKK....",
    ".....KPPPPPPPPK.....",
    "....KPPLLPPPPPPK....",
    "...KKPPPPPPPPPPKK...",
    "....KPPPPPPPPPPK....",
    ".....KKKKKKKKKK.....",
]
LEGS = {
    "stand": ["......KK....KK......", "......KK....KK......", ".....KKK....KKK....."],
    "walk1": [".....KK.....KK......", "....KK......KK......", "...KKK.......KKK...."],
    "walk2": ["......KK.....KK.....", "......KK......KK....", ".....KKK.......KKK.."],
}
MOUTH_OPEN = "..KBSSSSSEESSSSSBK.."
SCREEN = "..KBSSSSSSSSSSSSBK.."


def _frame(legs: str, blink=False, talk=False) -> list[str]:
    rows = HEAD.copy()
    if blink:
        rows[7] = SCREEN
    if talk:
        rows[9] = rows[10] = MOUTH_OPEN
    return rows + LEGS[legs]


DEFAULT_FRAMES = {
    "stand": _frame("stand"),
    "blink": _frame("stand", blink=True),
    "walk1": _frame("walk1"),
    "walk2": _frame("walk2"),
    "talk": _frame("stand", talk=True),
}


def _draw(rows: list[str]) -> Image.Image:
    img = Image.new("RGBA", (len(rows[0]), len(rows)), (0, 0, 0, 0))
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c in PALETTE:
                img.putpixel((x, y), (*PALETTE[c], 255))
    return img


def load_frames() -> dict[str, Image.Image]:
    """ใช้รูปในโฟลเดอร์ pet ถ้ายังไม่มี จะสร้างรูปตั้งต้นไว้ให้แก้"""
    PET_DIR.mkdir(exist_ok=True)
    readme = PET_DIR / "อ่านก่อน.txt"
    if not readme.exists():
        readme.write_text(
            "รูปของเดแม็กตัวเดิน แก้ด้วย Aseprite ได้เลย (บันทึกเป็น .png ชื่อเดิม พื้นหลังโปร่งใส)\n\n"
            "stand.png = ยืน   blink.png = กะพริบตา   walk1.png / walk2.png = ท่าเดิน 2 จังหวะ   talk.png = อ้าปากพูด\n\n"
            "ทุกรูปควรขนาดเท่ากัน และหันหน้าไปทางขวา (ตอนเดินซ้ายโปรแกรมจะกลับด้านให้เอง)\n"
            "อยากได้รูปเดิมคืน ลบไฟล์ .png ทิ้งแล้วเปิดเดแม็กตัวเดินใหม่\n",
            encoding="utf-8",
        )
    frames = {}
    for name, rows in DEFAULT_FRAMES.items():
        path = PET_DIR / f"{name}.png"
        if not path.exists():
            _draw(rows).save(path)
        try:
            frames[name] = Image.open(path).convert("RGBA")
        except OSError:
            frames[name] = _draw(rows)
    return frames


def play_mp3(data: bytes) -> None:
    """เล่นไฟล์ MP3 จนจบ (ใช้ตัวเล่นเสียงที่มากับ Windows ผ่าน MCI)"""
    import tempfile

    mci = ctypes.windll.winmm.mciSendStringW
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
        f.write(data)
        path = f.name
    try:
        mci(f'open "{path}" type mpegvideo alias demakvoice', None, 0, None)
        mci("play demakvoice wait", None, 0, None)
        mci("close demakvoice", None, 0, None)
    finally:
        os.unlink(path)


def work_area() -> tuple[int, int, int, int]:
    """พื้นที่จอที่ไม่รวมแถบ Taskbar"""
    rect = (ctypes.c_long * 4)()
    ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)
    return tuple(rect)


def clean(text: str) -> str:
    """ทำคำตอบให้พอดีกรอบคำพูด"""
    text = text.split("**แหล่งที่มา**")[0]
    text = re.sub(r"^#+\s*", "", text, flags=re.M).replace("**", "")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text if len(text) <= 420 else text[:420].rstrip() + "…\n(อ่านต่อในแอป DeskMate)"


class Pet:
    TICK = 90  # มิลลิวินาทีต่อเฟรม

    def __init__(self):
        self.root = root = tk.Tk()
        root.title(f"{NAME}ตัวเดิน")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.attributes("-transparentcolor", KEY)
        root.configure(bg=KEY)

        self.dpi = root.winfo_fpixels("1i") / 96
        raw = load_frames()
        h = next(iter(raw.values())).height
        scale = max(1, round(88 * self.dpi / h))  # สูงประมาณ 88 px (ปรับตามความละเอียดจอ)
        self.images = {}
        for name, img in raw.items():
            big = img.resize((img.width * scale, img.height * scale), Image.NEAREST)
            self.images[(name, 1)] = ImageTk.PhotoImage(big)
            self.images[(name, -1)] = ImageTk.PhotoImage(ImageOps.mirror(big))
        self.w, self.h = big.width, big.height

        self.canvas = tk.Canvas(root, width=self.w, height=self.h, bg=KEY, highlightthickness=0, bd=0)
        self.canvas.pack()
        self.sprite = self.canvas.create_image(0, 0, anchor="nw")

        self.left, self.top, self.right, self.bottom = work_area()
        self.x = random.randint(self.left, max(self.left, self.right - self.w))
        self.y = self.bottom - self.h
        self.vy = 0.0
        self.dir = random.choice((1, -1))
        self.state = "walk"
        self.timer = random.randint(40, 120)
        self.step = 0
        self.paused = False
        self.talking = False
        self.speaking = False
        self.reply = ""
        self.bubble_until = 0
        self.q: queue.Queue = queue.Queue()
        self.drag = None

        self._make_bubble()
        self.chatbox = None
        self.menu = tk.Menu(root, tearoff=0, font=("Leelawadee UI", 10))
        self.menu.add_command(label="💬 คุย", command=self.open_chat)
        self.menu.add_command(label="🪟 เปิดหน้าต่างแชทใหญ่", command=self.open_app)
        self.menu.add_command(label="⏸ ให้ยืนเฉย ๆ", command=self.toggle_pause)
        self.menu.add_separator()
        self.menu.add_command(label="✖ เก็บตัวเดิน", command=self.close)

        c = self.canvas
        c.bind("<ButtonPress-1>", self.on_press)
        c.bind("<B1-Motion>", self.on_drag)
        c.bind("<ButtonRelease-1>", self.on_release)
        c.bind("<Button-3>", lambda e: self.menu.tk_popup(e.x_root, e.y_root))

        self.place()
        self.say("สวัสดีค่ะ 👋 คลิกที่ตัวเราเพื่อคุยนะ", 5000)
        root.after(self.TICK, self.tick)

    # ---------- กรอบคำพูด ----------
    def _make_bubble(self):
        b = self.bubble = tk.Toplevel(self.root)
        b.overrideredirect(True)
        b.attributes("-topmost", True)
        b.configure(bg="#7c9cff")
        self.bubble_label = tk.Label(
            b, bg="#171a21", fg="#e8eaf0", font=("Leelawadee UI", 11), justify="left",
            wraplength=int(300 * self.dpi), padx=12, pady=8,
        )
        self.bubble_label.pack(padx=2, pady=2)
        b.withdraw()

    def say(self, text: str, ms: int | None = None):
        self.bubble_label.config(text=text)
        self.bubble.deiconify()
        self.place_bubble()
        if ms:
            self.bubble_until = self.root.tk.call("clock", "milliseconds") + ms

    def place_bubble(self):
        b = self.bubble
        b.update_idletasks()
        bw, bh = b.winfo_reqwidth(), b.winfo_reqheight()
        bx = min(max(self.x + self.w // 2 - bw // 2, self.left), self.right - bw)
        by = max(self.y - bh - 6, self.top)
        b.geometry(f"+{int(bx)}+{int(by)}")

    # ---------- คุย ----------
    def open_chat(self):
        if self.chatbox:
            self.chatbox.destroy()
        box = self.chatbox = tk.Toplevel(self.root)
        box.overrideredirect(True)
        box.attributes("-topmost", True)
        box.configure(bg="#7c9cff")
        inner = tk.Frame(box, bg="#171a21", padx=10, pady=8)
        inner.pack(padx=2, pady=2)
        tk.Label(inner, text=f"คุยกับ{NAME}  (Enter ส่ง · Esc ปิด · ขึ้นต้น \"ค้นเน็ต\" เพื่อค้น)",
                 bg="#171a21", fg="#8b93a7", font=("Leelawadee UI", 9)).pack(anchor="w")
        entry = tk.Entry(inner, width=34, font=("Leelawadee UI", 12), bg="#0f1115", fg="#e8eaf0",
                         insertbackground="#e8eaf0", relief="flat")
        entry.pack(pady=(4, 0), ipady=4)

        def send(_=None):
            text = entry.get().strip()
            box.destroy()
            self.chatbox = None
            if text:
                self.ask(text)

        def close(_=None):
            box.destroy()
            self.chatbox = None

        entry.bind("<Return>", send)
        entry.bind("<Escape>", close)
        box.update_idletasks()
        bw, bh = box.winfo_reqwidth(), box.winfo_reqheight()
        bx = min(max(self.x + self.w // 2 - bw // 2, self.left), self.right - bw)
        box.geometry(f"+{int(bx)}+{int(max(self.y - bh - 8, self.top))}")
        self.bubble.withdraw()
        box.focus_force()
        entry.focus_force()

    def ask(self, text: str):
        if self.talking:
            return
        self.talking, self.reply = True, ""
        self.state = "talk"
        self.say("…กำลังคิด…")

        def work():
            try:
                history = load_history()  # อ่านความจำล่าสุดก่อน จะได้ไม่ทับกับแอปแชท
                for piece in chat_stream(history, text, extra=SHORT):
                    self.q.put(("piece", piece))
            except Exception as e:  # Ollama ไม่ได้เปิด ฯลฯ
                self.q.put(("piece", f"เชื่อมต่อสมองไม่ได้ 😵 เปิดโปรแกรม Ollama ก่อนนะคะ\n({type(e).__name__})"))
            self.q.put(("done", None))

        threading.Thread(target=work, daemon=True).start()

    def open_app(self):
        if getattr(sys, "frozen", False):  # เป็น Demak.exe อยู่แล้ว เปิดตัวเองแบบหน้าต่างแชท
            subprocess.Popen([sys.executable], cwd=APP_DIR, env=fresh_env())
        else:
            subprocess.Popen([sys.executable, str(CODE_DIR / "demak_app.py")], cwd=APP_DIR)

    def speak(self, text: str):
        """พูดคำตอบออกเสียง (ถ้าเปิดเสียงไว้ด้วยปุ่ม 🔊 ในแอป) ขยับปากระหว่างพูด"""
        if not load_settings().get("voice", True) or not text:
            return

        def work():
            try:
                import winsound

                import voice

                from concurrent.futures import ThreadPoolExecutor

                name = load_settings().get("voice_name", voice.DEFAULT_VOICE)
                parts = voice.split_for_speech(text)
                # พูดทีละท่อน: ระหว่างพูดท่อนนี้ ทำเสียงท่อนถัดไปรอไว้ (เริ่มพูดได้เร็ว)
                with ThreadPoolExecutor(max_workers=1) as pool:
                    nxt = pool.submit(voice.speak, parts[0], name) if parts else None
                    for i in range(len(parts)):
                        audio, mime = nxt.result()
                        nxt = pool.submit(voice.speak, parts[i + 1], name) if i + 1 < len(parts) else None
                        if not audio:
                            continue
                        self.speaking = True
                        if mime == "audio/mpeg":
                            play_mp3(audio)  # เสียง AI ของ Edge
                        else:
                            winsound.PlaySound(audio, winsound.SND_MEMORY)  # เสียง Windows
            except Exception:
                pass
            self.speaking = False

        threading.Thread(target=work, daemon=True).start()

    def close(self):
        # เก็บแค่ครั้งนี้ เปิดแอปครั้งหน้าจะออกมาอีก (ถ้าไม่อยากให้ออกมาเลย ใช้ปุ่ม 🤖 ในแอป)
        self.root.destroy()

    def toggle_pause(self):
        self.paused = not self.paused
        self.menu.entryconfig(2, label="▶ ให้เดินต่อ" if self.paused else "⏸ ให้ยืนเฉย ๆ")
        if self.paused and self.state == "walk":
            self.state, self.timer = "idle", 10**9

        if not self.paused:
            self.state, self.timer = "walk", random.randint(40, 120)

    # ---------- เมาส์ ----------
    def on_press(self, e):
        self.drag = (e.x_root, e.y_root, self.x, self.y, False)

    def on_drag(self, e):
        if not self.drag:
            return
        sx, sy, ox, oy, moved = self.drag
        if moved or abs(e.x_root - sx) + abs(e.y_root - sy) > 6:
            self.drag = (sx, sy, ox, oy, True)
            self.x, self.y = ox + e.x_root - sx, oy + e.y_root - sy
            self.state = "held"
            self.place()

    def on_release(self, e):
        if self.drag and not self.drag[4]:
            self.open_chat()
        elif self.drag:
            self.state, self.vy = "fall", 0.0
        self.drag = None

    # ---------- ทุกเฟรม ----------
    def tick(self):
        try:
            self.update()
        finally:
            self.root.after(self.TICK, self.tick)

    def update(self):
        now = self.root.tk.call("clock", "milliseconds")
        self.step += 1

        # รับคำตอบที่ทยอยมาจากสมอง
        while not self.q.empty():
            kind, piece = self.q.get()
            if kind == "piece":
                self.reply += piece
                if REPLACE in self.reply:  # เดแม็กแก้คำที่หลุดเป็นภาษาจีน ใช้ฉบับแก้แทน
                    self.reply = self.reply.split(REPLACE)[-1]
                self.say(clean(self.reply) or "…")
            else:
                self.talking = False
                self.bubble_until = now + 7000 + len(clean(self.reply)) * 60
                self.state, self.timer = "idle", 60
                self.speak(clean(self.reply))

        if not self.talking and self.bubble_until and now > self.bubble_until:
            self.bubble.withdraw()
            self.bubble_until = 0

        frame = "stand"
        if self.state == "walk":
            self.x += self.dir * 3 * self.dpi
            if self.x <= self.left or self.x >= self.right - self.w:
                self.dir *= -1
                self.x = min(max(self.x, self.left), self.right - self.w)
            frame = "walk1" if self.step // 2 % 2 else "walk2"
            self.timer -= 1
            if self.timer <= 0:
                self.state, self.timer = "idle", random.randint(30, 90)
        elif self.state == "idle":
            if self.speaking:  # กำลังพูดออกเสียง: ขยับปาก
                frame = "talk" if self.step // 2 % 2 else "stand"
            else:
                frame = "blink" if self.step % 40 < 2 else "stand"
            self.timer -= 1
            if self.timer <= 0 and not self.paused and not self.talking:
                self.dir = random.choice((1, -1))
                self.state, self.timer = "walk", random.randint(40, 140)
        elif self.state == "talk":
            frame = "talk" if (self.reply and self.step // 2 % 2) else "stand"
        elif self.state == "held":
            frame = "walk1" if self.step // 3 % 2 else "walk2"  # ดิ้นขาตอนถูกยก
        elif self.state == "fall":
            self.vy += 2.2 * self.dpi
            self.y += self.vy
            frame = "walk1"
            if self.y >= self.bottom - self.h:
                self.y = self.bottom - self.h
                self.state = "talk" if self.talking else "idle"
                self.timer = 25

        if self.state not in ("held", "fall"):
            self.y = self.bottom - self.h
        self.canvas.itemconfig(self.sprite, image=self.images[(frame, self.dir)])
        self.place()

    def place(self):
        self.root.geometry(f"{self.w}x{self.h}+{int(self.x)}+{int(self.y)}")
        if self.bubble.winfo_viewable():
            self.place_bubble()

    def run(self):
        self.root.mainloop()


def main() -> None:
    k32 = ctypes.windll.kernel32
    k32.CreateMutexW.restype = ctypes.c_void_p
    mutex = k32.CreateMutexW(None, False, MUTEX_NAME)
    if k32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS: มีตัวเดินอยู่แล้ว ไม่ต้องเปิดซ้ำ
        return
    PET_DIR.mkdir(exist_ok=True)
    PID_FILE.write_text(str(os.getpid()))
    try:
        Pet().run()
    finally:
        PID_FILE.unlink(missing_ok=True)
        k32.CloseHandle(ctypes.c_void_p(mutex))


if __name__ == "__main__":
    main()
