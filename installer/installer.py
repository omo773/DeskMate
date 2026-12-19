"""ตัวติดตั้ง DeskMate — ไฟล์เดียว ดับเบิลคลิกแล้วได้ทุกอย่าง (แอป + ตัวรันสมอง + Godot + ร่างแต้ม)

สร้างด้วย make_installer.ps1 (ใส่ release\\Demak.zip ไว้ข้างในไฟล์นี้)
ติดตั้งไปที่ %LOCALAPPDATA%\\Programs\\Demak (ไม่ต้องใช้สิทธิ์ผู้ดูแลเครื่อง)
ทำทางลัดบนเดสก์ท็อปและเมนู Start · ลงทะเบียนใน "แอป > แอปที่ติดตั้ง" ให้ถอนการติดตั้งได้
ติดตั้งทับของเดิม = อัปเดต: ความจำ โน้ต ตัวตน การตั้งค่า และสมองที่โหลดไว้ ไม่หาย

ใช้ทดสอบ:  ติดตั้ง DeskMate.exe --dir <โฟลเดอร์> --links <โฟลเดอร์ทางลัด> --quiet --no-register --no-run
"""
import argparse
import os
import subprocess
import sys
import tempfile
import threading
import zipfile
from pathlib import Path

APP = "DeskMate"


def payload() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    for p in (base / "Demak.zip", base / "release" / "Demak.zip"):
        if p.is_file():
            return p
    raise FileNotFoundError("ไม่เจอไฟล์ Demak.zip ในตัวติดตั้ง")


def default_dir() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Programs" / "Demak"


def run_all(args, progress) -> Path:
    """ตัวติดตั้ง .exe และ .bat ใช้วิธีติดตั้ง อัปเดต และทำทางลัดชุดเดียวกัน"""
    target = Path(args.dir).resolve() if args.dir else default_dir()
    with tempfile.TemporaryDirectory(prefix="DeskMate-setup-") as tmp:
        with zipfile.ZipFile(payload()) as z:
            total = sum(i.file_size for i in z.infolist()) or 1
            done = 0
            for item in z.infolist():
                z.extract(item, tmp)
                done += item.file_size
                progress(0.85 * done / total, f"กำลังแตกไฟล์ {Path(item.filename).name}")
        progress(0.9, "กำลังติดตั้งและทำทางลัด…")
        script = Path(tmp) / "Demak" / "app" / "install.ps1"
        cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
               "-File", str(script), "-Dir", str(target), "-NoRun", "-Quiet"]
        if args.links:
            cmd.extend(["-Links", str(Path(args.links).resolve())])
        if args.no_register:
            cmd.append("-NoRegister")
        result = subprocess.run(cmd, creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode:
            raise RuntimeError("ตรวจพื้นที่ว่างและโฟลเดอร์ปลายทาง แล้วลองติดตั้งใหม่")
    progress(1, "ติดตั้งเสร็จแล้ว")
    return target


def gui(args) -> None:
    import tkinter as tk
    from tkinter import ttk
    root = tk.Tk()
    root.title("ติดตั้ง DeskMate")
    root.resizable(False, False)
    try:
        root.iconbitmap(str(Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1] / "tools")) / "demak.ico"))
    except tk.TclError:
        pass
    bg, fg, accent = "#1f1a24", "#f3ece4", "#ffb77e"
    root.configure(bg=bg, padx=28, pady=22)
    font = ("Leelawadee UI", 11)
    tk.Label(root, text="DeskMate", font=("Leelawadee UI", 22, "bold"), bg=bg, fg=accent).pack(anchor="w")
    tk.Label(root, text="ผู้ช่วย AI ส่วนตัว พร้อมตัวละคร \"แต้ม\" บนหน้าจอ", font=font, bg=bg, fg=fg).pack(anchor="w")
    target = Path(args.dir) if args.dir else default_dir()
    tk.Label(root, text=f"\nจะติดตั้งไว้ที่:\n{target}\n\nเผื่อพื้นที่ว่าง 1.5 GB ตอนติดตั้ง (สมองโหลดทีหลังถ้าเลือกใช้)",
             font=("Leelawadee UI", 9), bg=bg, fg="#b9aea6", justify="left").pack(anchor="w")
    style = ttk.Style(); style.theme_use("clam")
    style.configure("D.Horizontal.TProgressbar", troughcolor="#3a3140", background=accent, bordercolor=bg)
    bar = ttk.Progressbar(root, length=380, maximum=1.0, style="D.Horizontal.TProgressbar")
    status = tk.Label(root, text="", font=("Leelawadee UI", 9), bg=bg, fg="#b9aea6")
    btn = tk.Button(root, text="ติดตั้ง", font=("Leelawadee UI", 12, "bold"), bg=accent, fg="#2a1f1a",
                    activebackground="#ffc99c", relief="flat", padx=26, pady=6, cursor="hand2")
    bar.pack(pady=(14, 4)); status.pack(anchor="w"); btn.pack(pady=(12, 0))

    def ui(fn):
        root.after(0, fn)

    def progress(f, msg):
        ui(lambda: (bar.configure(value=f), status.configure(text=msg[:60])))

    def work():
        try:
            t = run_all(args, progress)
        except Exception as e:  # noqa: BLE001 — แสดงให้ผู้ใช้เห็น
            err = str(e)  # เก็บข้อความไว้ก่อน: พ้นบล็อกนี้ Python ลบตัวแปร e ทิ้ง ข้อความเลยไม่ขึ้น
            ui(lambda: (status.configure(text=f"ติดตั้งไม่สำเร็จ: {err}", fg="#ff8a80"),
                        btn.configure(text="ลองอีกครั้ง", state="normal")))
            return

        def finished():
            status.configure(text="ติดตั้งเสร็จแล้ว! มีทางลัด \"DeskMate\" บนเดสก์ท็อปและเมนู Start", fg=accent)
            btn.configure(text="เปิด DeskMate", state="normal", command=lambda: (open_app(t), root.destroy()))
        ui(finished)

    def start():
        btn.configure(state="disabled", text="กำลังติดตั้ง…")
        threading.Thread(target=work, daemon=True).start()

    btn.configure(command=start)
    root.mainloop()


def open_app(target: Path) -> None:
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")  # เดแม็กเป็นแอปแยก ไม่ใช่ลูกของตัวติดตั้ง
    subprocess.Popen([str(target / "Demak.exe")], cwd=str(target), env=env)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir"); ap.add_argument("--links")
    ap.add_argument("--quiet", action="store_true"); ap.add_argument("--no-register", action="store_true")
    ap.add_argument("--no-run", action="store_true")
    args = ap.parse_args()
    if args.quiet:
        t = run_all(args, lambda f, m: None)
        if not args.no_run:
            open_app(t)
    else:
        gui(args)


if __name__ == "__main__":
    main()
