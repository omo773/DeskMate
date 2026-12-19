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
import threading
import zipfile
from pathlib import Path

APP = "DeskMate"
VERSION = "1.3.10"
REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Demak"
# ไฟล์ในชุดแจกที่ผู้ใช้อาจแก้เองแล้ว: ถ้ามีอยู่แล้วไม่ทับ
KEEP_IF_EXISTS = {"game_dictionary.txt"}
KEEP_DIRS = ("notes/",)

UNINSTALL_PS1 = r'''# ถอนการติดตั้ง DeskMate (ตัวติดตั้งสร้างไฟล์นี้ให้)
Add-Type -AssemblyName System.Windows.Forms
$dir = $PSScriptRoot
$ans = [System.Windows.Forms.MessageBox]::Show(
  "ถอนการติดตั้ง DeskMate ไหม?`n`nความจำ โน้ต และสมองที่โหลดไว้ จะถูกลบด้วย (กู้คืนไม่ได้)`nถ้าอยากเก็บไว้ ให้กด 📦 สำรองชิป ในแอปก่อน",
  "ถอนการติดตั้ง DeskMate", "YesNo", "Warning")
if ($ans -ne "Yes") { exit 0 }
Get-Process Demak, Godot*, llama-server -ErrorAction SilentlyContinue |
  Where-Object { $_.Path -like "$dir\*" } | Stop-Process -Force
Start-Sleep 1
$d = [Environment]::GetFolderPath('Desktop'); $p = [Environment]::GetFolderPath('Programs')
foreach ($l in "$d\DeskMate.lnk", "$p\DeskMate.lnk", "$d\เดแม็ก.lnk", "$p\เดแม็ก.lnk") {
  Remove-Item $l -ErrorAction SilentlyContinue }
Remove-Item "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Demak" -Recurse -ErrorAction SilentlyContinue
Set-Location $env:TEMP
cmd /c start "" /min cmd /c "timeout /t 2 >nul & rmdir /s /q `"$dir`""
[System.Windows.Forms.MessageBox]::Show("ถอนการติดตั้ง DeskMate เรียบร้อยแล้ว", "DeskMate") | Out-Null
'''


def payload() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    for p in (base / "Demak.zip", base / "release" / "Demak.zip"):
        if p.is_file():
            return p
    raise FileNotFoundError("ไม่เจอไฟล์ Demak.zip ในตัวติดตั้ง")


def default_dir() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Programs" / "Demak"


def install(target: Path, progress=lambda f, msg: None) -> None:
    target.mkdir(parents=True, exist_ok=True)
    # ปิดเดแม็กตัวเก่าที่อยู่ในโฟลเดอร์นี้ก่อน ไม่งั้นทับไฟล์ไม่ได้
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    f"Get-Process Demak, Godot*, llama-server -ErrorAction SilentlyContinue | "
                    f"Where-Object {{ $_.Path -like '{target}\\*' }} | Stop-Process -Force"],
                   creationflags=subprocess.CREATE_NO_WINDOW)
    with zipfile.ZipFile(payload()) as z:
        items = [i for i in z.infolist() if not i.is_dir()]
        total = sum(i.file_size for i in items) or 1
        done = 0
        for i in items:
            rel = i.filename.replace("\\", "/")
            rel = rel.split("/", 1)[1] if rel.startswith("Demak/") else rel  # zip เก็บไว้ในโฟลเดอร์ Demak
            dest = target / rel
            keep = rel in KEEP_IF_EXISTS or rel.startswith(KEEP_DIRS)
            if not (keep and dest.exists()):
                dest.parent.mkdir(parents=True, exist_ok=True)
                with z.open(i) as src, open(dest, "wb") as out:
                    while chunk := src.read(1 << 20):
                        out.write(chunk)
                        done += len(chunk)
                        progress(done / total, f"กำลังคัดลอก {Path(rel).name}")
            else:
                done += i.file_size
    (target / "uninstall.ps1").write_text(UNINSTALL_PS1, encoding="utf-8-sig")


def shortcut(link: Path, exe: Path) -> None:
    link.parent.mkdir(parents=True, exist_ok=True)
    tmp = link.with_name("Demak-setup-tmp.lnk")  # ตัวทำทางลัดของ Windows ตั้งชื่อไทยไม่ได้ ทำชื่ออังกฤษแล้วค่อยเปลี่ยนชื่อ
    ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{tmp}');"
          f"$s.TargetPath='{exe}';$s.WorkingDirectory='{exe.parent}';"
          f"$s.IconLocation='{exe},0';$s.Description='DeskMate เพื่อนบนจอ ผู้ช่วย AI ส่วนตัว';$s.Save()")
    import base64  # ส่งแบบเข้ารหัส ภาษาไทยในชื่อไฟล์จะไม่เพี้ยน
    enc = base64.b64encode(ps.encode("utf-16-le")).decode()
    subprocess.run(["powershell", "-NoProfile", "-EncodedCommand", enc], check=True,
                   creationflags=subprocess.CREATE_NO_WINDOW)
    os.replace(tmp, link)


def register(target: Path) -> None:
    import winreg
    exe = target / "Demak.exe"
    size_kb = sum(f.stat().st_size for f in target.rglob("*") if f.is_file()) // 1024
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_KEY) as k:
        for name, val in {
            "DisplayName": APP, "DisplayVersion": VERSION, "Publisher": "DeskMate",
            "DisplayIcon": str(exe), "InstallLocation": str(target),
            "UninstallString": f'powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "{target / "uninstall.ps1"}"',
        }.items():
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, val)
        winreg.SetValueEx(k, "EstimatedSize", 0, winreg.REG_DWORD, size_kb)
        winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)


def link_dirs(args) -> list[Path]:
    if args.links:
        return [Path(args.links)]
    import ctypes.wintypes
    def known(csidl):
        buf = ctypes.create_unicode_buffer(260)
        ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf)
        return Path(buf.value)
    return [known(0x10), known(0x02)]  # เดสก์ท็อป, เมนู Start > Programs


def run_all(args, progress) -> Path:
    target = Path(args.dir) if args.dir else default_dir()
    install(target, progress)
    progress(1.0, "กำลังทำทางลัด…")
    for d in link_dirs(args):
        (d / "เดแม็ก.lnk").unlink(missing_ok=True)  # ทางลัดชื่อเก่า (ก่อนเปลี่ยนชื่อแอปเป็น DeskMate)
        shortcut(d / f"{APP}.lnk", target / "Demak.exe")
    if not args.no_register:
        register(target)
    return target


def gui(args) -> None:
    import tkinter as tk
    from tkinter import ttk
    root = tk.Tk()
    root.title("ติดตั้ง DeskMate")
    root.resizable(False, False)
    try:
        root.iconbitmap(str(Path(getattr(sys, "_MEIPASS", ".")) / "demak.ico"))
    except tk.TclError:
        pass
    bg, fg, accent = "#1f1a24", "#f3ece4", "#ffb77e"
    root.configure(bg=bg, padx=28, pady=22)
    font = ("Leelawadee UI", 11)
    tk.Label(root, text="DeskMate", font=("Leelawadee UI", 22, "bold"), bg=bg, fg=accent).pack(anchor="w")
    tk.Label(root, text="ผู้ช่วย AI ส่วนตัว พร้อมตัวละคร \"แต้ม\" บนหน้าจอ", font=font, bg=bg, fg=fg).pack(anchor="w")
    target = Path(args.dir) if args.dir else default_dir()
    tk.Label(root, text=f"\nจะติดตั้งไว้ที่:\n{target}\n\nใช้พื้นที่ประมาณ 400 MB (สมองโหลดทีหลังอีก 3.4 GB ถ้าเลือกใช้)",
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
