"""รีโมตของร่างเดแม็กบนจอ: เช็กว่าออกมาอยู่ไหม / เรียกออกมา / เก็บกลับ

ร่างมี 2 แบบ (เลือกได้ในแอป):
  godot   ร่างใน Godot (โฟลเดอร์ godot) — ค่าเริ่มต้น ถ้าเจอโปรแกรม Godot ในเครื่อง
  python  ตัวเดินแบบเดิม (pet.py / Demak.exe --pet)
"""

import ctypes
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from demak_paths import APP_DIR, CODE_DIR

PET_DIR = APP_DIR / "pet"
PID_FILE = PET_DIR / ".pid"  # ตัวเดิน Python เขียนเลขโปรเซสของตัวเองไว้ที่นี่
MUTEX_NAME = "Local\\DemakPet"  # ป้ายบอกว่ามีตัวเดิน Python เปิดอยู่แล้ว (กันเปิดซ้ำ)
GODOT_DIR = APP_DIR / "godot"
GODOT_PID = GODOT_DIR / ".pid"  # ร่าง Godot เขียนเลขโปรเซสของตัวเองไว้ที่นี่
SETTINGS_FILE = APP_DIR / "demak_settings.json"

k32 = ctypes.windll.kernel32
k32.OpenMutexW.restype = ctypes.c_void_p
k32.OpenProcess.restype = ctypes.c_void_p


def _settings() -> dict:
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _alive(pid: int) -> bool:
    h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    code = ctypes.c_ulong()
    k32.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
    k32.CloseHandle(ctypes.c_void_p(h))
    return code.value == 259  # STILL_ACTIVE


def _read_pid(path: Path) -> int:
    try:
        return int(path.read_text().strip())
    except (OSError, ValueError):
        return 0


# ---------- หาโปรแกรม Godot ----------
def godot_exe() -> Path | None:
    saved = _settings().get("godot_exe")
    if saved and Path(saved).is_file():
        return Path(saved)
    bundled = APP_DIR / "godot_engine" / "Godot.exe"  # ชุดแจก/ตัวติดตั้ง: Godot มากับเดแม็กเลย ไม่ต้องลงเอง
    if bundled.is_file():
        return bundled
    home = Path(os.environ.get("USERPROFILE", ""))
    for root in (home / "Downloads", home / "Desktop", home / "OneDrive" / "Desktop", home / "Documents"):
        for pattern in ("Godot_v4*_win64.exe", "Godot_v4*/Godot_v4*_win64.exe"):
            for p in sorted(root.glob(pattern), reverse=True):  # รุ่นใหม่ก่อน
                if p.is_file() and "console" not in p.name:
                    return p
    return None


def body() -> str:
    """ร่างที่จะใช้: แต้มใน Godot เสมอ (18 ธ.ค. โอมเอาตัวเลือก "ตัวเดินแบบเดิม" ออก)
    ตัวเดินแบบเดิมเหลือไว้แค่กันพัง ตอนไม่มีโปรแกรม Godot ในเครื่องเท่านั้น"""
    godot_ok = godot_exe() is not None and (GODOT_DIR / "project.godot").exists()
    return "godot" if godot_ok else "python"


# ---------- สถานะ ----------
def python_running() -> bool:
    h = k32.OpenMutexW(0x00100000, False, MUTEX_NAME)  # SYNCHRONIZE
    if h:
        k32.CloseHandle(ctypes.c_void_p(h))
    return bool(h)


def godot_running() -> bool:
    pid = _read_pid(GODOT_PID)
    return bool(pid) and _alive(pid)


def is_running() -> bool:
    return python_running() or godot_running()


# ---------- เรียกออกมา / เก็บ ----------
def start() -> None:
    if is_running():
        return
    if body() == "godot":
        subprocess.Popen([str(godot_exe()), "--path", str(GODOT_DIR)], cwd=GODOT_DIR)
        return
    if getattr(sys, "frozen", False):  # Demak.exe --pet
        cmd = [sys.executable, "--pet"]
    else:
        cmd = [sys.executable, str(CODE_DIR / "pet.py")]
    subprocess.Popen(cmd, cwd=APP_DIR, env=fresh_env(), creationflags=subprocess.CREATE_NO_WINDOW)


def stop() -> None:
    for pid_file, check in ((PID_FILE, python_running), (GODOT_PID, godot_running)):
        pid = _read_pid(pid_file)
        if pid and check():
            try:
                os.kill(pid, 15)  # บน Windows = ปิดโปรแกรมนั้น
            except OSError:
                pass
        pid_file.unlink(missing_ok=True)


def switch(new_body: str) -> None:
    """เปลี่ยนร่าง ถ้ากำลังออกมาอยู่ ก็สลับร่างให้ทันที"""
    was_out = is_running()
    stop()
    for _ in range(50):  # รอร่างเก่าปิดสนิทก่อน ไม่งั้น start() จะนึกว่ายังมีร่างอยู่
        if not is_running():
            break
        time.sleep(0.1)
    s = _settings()
    s["body"] = new_body
    SETTINGS_FILE.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
    if was_out:
        start()


def restart() -> None:
    """ปิดร่างแล้วเปิดใหม่ (ใช้ตอนเปลี่ยนตัวละคร) ถ้าร่างไม่ได้ออกมาอยู่ ก็ไม่ต้องทำอะไร"""
    if not is_running():
        return
    stop()
    for _ in range(50):
        if not is_running():
            break
        time.sleep(0.1)
    start()


def keep_godot_off_taskbar() -> None:
    """ทำงานเบื้องหลังในแอปเดแม็ก: ซ่อนร่าง Godot ออกจากแถบงานด้านล่าง
    (Godot ซ่อนเองไม่ได้ ให้ไอคอนอยู่ในถาดไอคอนมุมขวาล่างแทน)"""
    from ctypes import wintypes

    u32 = ctypes.windll.user32
    u32.GetWindowLongW.restype = ctypes.c_long
    GWL_EXSTYLE, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW = -20, 0x80, 0x40000
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    while True:
        pid = _read_pid(GODOT_PID)
        if pid and _alive(pid):
            def fix(hwnd, _):
                owner = wintypes.DWORD()
                u32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
                if owner.value == pid and u32.IsWindowVisible(hwnd):
                    ex = u32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                    if not ex & WS_EX_TOOLWINDOW:
                        u32.ShowWindow(hwnd, 0)  # ต้องซ่อนแล้วโชว์ใหม่ แถบงานถึงจะเห็นการเปลี่ยน
                        u32.SetWindowLongW(hwnd, GWL_EXSTYLE, (ex | WS_EX_TOOLWINDOW) & ~WS_EX_APPWINDOW)
                        u32.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE
                return True
            u32.EnumWindows(proc(fix), 0)
        time.sleep(2)


def fresh_env() -> dict:
    """ให้โปรแกรมลูกแตกไฟล์ของตัวเองแยกต่างหาก ไม่ใช้โฟลเดอร์ชั่วคราวร่วมกับหน้าต่างแชท
    (ไม่งั้นตอนปิดหน้าต่างแชท จะลบโฟลเดอร์ชั่วคราวไม่ได้ เพราะตัวเดินยังใช้อยู่ แล้วขึ้นคำเตือน)"""
    env = os.environ.copy()
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env
