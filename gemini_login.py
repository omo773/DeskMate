"""🔑 Gemini แบบล็อกอินบัญชี Google (รุ่น 1.3.5) — ฟรี ไม่ต้องใช้กุญแจ

ใช้ Gemini CLI ของ Google (โอเพนซอร์ส Apache-2.0) รันด้วย node.exe ที่มากับชุดแจกอยู่แล้ว (chatgpt_login\\node.exe)
- ไม่ได้ใส่ในชุดแจก (ใหญ่ ~118 MB): กด "เชื่อมบัญชี Google" แล้วแอปโหลดจาก npm เอง ~24 MB ครั้งเดียว
  เช็กลายนิ้วมือ (sha512 ที่ตรึงไว้ด้านล่าง) ไม่ตรง = ไม่ใช้
- ล็อกอิน: รัน Gemini CLI แบบไม่มีหน้าต่าง มันเปิดหน้าล็อกอิน Google ในเบราว์เซอร์ให้เอง ผู้ใช้กดยอมรับ เสร็จ
- ทุกอย่างอยู่ในโฟลเดอร์ gemini_cli\\ ข้าง Demak.exe (ตั้ง GEMINI_CLI_HOME) ไม่ไปปนกับ Gemini CLI ที่ผู้ใช้อาจลงไว้เอง
  gemini_cli\\home = ข้อมูลล็อกอิน (ส่วนตัว ห้ามแจก ห้าม commit)
อัปเกรด Gemini CLI: เปลี่ยน VERSION + INTEGRITY (ดูจาก https://registry.npmjs.org/@google/gemini-cli/<รุ่น> → dist.integrity)
"""
import base64
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import tempfile
import threading
import urllib.request
from pathlib import Path

from chip import APP_DIR

VERSION = "0.74.1"
INTEGRITY = "sha512-QeBEtT+qh/1nqv+MxV6gGlGNzitJ0X5B2cy77vmAz35vlcwxYYGua1H7KsSn38MUsEceL7IqV7Ok/kgoAb/ZJg=="
URL = f"https://registry.npmjs.org/@google/gemini-cli/-/gemini-cli-{VERSION}.tgz"
ROOT = Path(__file__).resolve().parent
NODE = ROOT / "chatgpt_login" / "node.exe"
DATA = APP_DIR / "gemini_cli"
HOME = DATA / "home"
PKG = DATA / VERSION / "package"
MAIN = PKG / "bundle" / "gemini.js"

status = {"state": "", "msg": ""}  # "" / installing / login / error
_lock = threading.Lock()
_proc = None


def node() -> str:
    return str(NODE) if NODE.is_file() else (shutil.which("node") or "")


def installed() -> bool:
    return MAIN.is_file() and bool(node())


def logged_in() -> bool:
    """Gemini CLI จดบัญชี Google ที่ล็อกอินไว้ใน google_accounts.json (active = อีเมลที่ใช้อยู่)"""
    try:
        d = json.loads((HOME / ".gemini" / "google_accounts.json").read_text(encoding="utf-8"))
        return bool(d.get("active"))
    except (OSError, ValueError, AttributeError):
        return False


def env() -> dict:
    return {**os.environ, "GEMINI_CLI_HOME": str(HOME), "GOOGLE_GENAI_USE_GCA": "true",
            "GEMINI_CLI_TRUST_WORKSPACE": "true", "NO_COLOR": "1", "NODE_OPTIONS": "",
            "GEMINI_CLI_NO_RELAUNCH": "true"}


# 19 ธ.ค. 2026: Google ตอบ "This client is no longer supported for Gemini Code Assist for individuals ... migrate to
# Antigravity" — ปิดการใช้ฟรีด้วยบัญชีส่วนตัวผ่าน Gemini CLI ฝั่งเซิร์ฟเวอร์ (รุ่นล่าสุด 0.74.1 ก็โดน) → ซ่อนปุ่มล็อกอิน
# ซ่อนสมอง geminicli ให้ไปใช้กุญแจ API (ยังมีแบบฟรี) แทน · ถ้า Google เปิดกลับมา เปลี่ยนเป็น False แล้วลองใหม่
CLOSED = True


def info() -> dict:
    return {"installed": installed(), "logged_in": logged_in(), "closed": CLOSED, **status}


def _install() -> None:
    """โหลด Gemini CLI จาก npm + เช็กลายนิ้วมือ + แตกไฟล์ (ทำครั้งเดียว)"""
    if installed():
        return
    if not node():
        raise RuntimeError("ไม่เจอ node.exe ในแอป ลองติดตั้ง DeskMate ใหม่")
    status.update(state="installing", msg="กำลังโหลดตัวเชื่อม Gemini (~24 MB ครั้งเดียว)…")
    DATA.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=DATA) as tmp:
        tgz = Path(tmp) / "g.tgz"
        req = urllib.request.Request(URL, headers={"User-Agent": "DeskMate"})
        h = hashlib.sha512()
        with urllib.request.urlopen(req, timeout=60) as r, open(tgz, "wb") as out:
            while chunk := r.read(1 << 20):
                out.write(chunk)
                h.update(chunk)
        if "sha512-" + base64.b64encode(h.digest()).decode() != INTEGRITY:
            raise RuntimeError("ไฟล์ที่โหลดมาไม่ตรงกับของแท้ เลยไม่ใช้ ลองใหม่อีกครั้ง")
        with tarfile.open(tgz) as t:
            t.extractall(Path(tmp) / "x", filter="data")  # filter=data: กันชื่อไฟล์แปลก ๆ ออกนอกโฟลเดอร์
        dest = DATA / VERSION
        shutil.rmtree(dest, ignore_errors=True)
        shutil.move(str(Path(tmp) / "x"), str(dest))
    for old in DATA.iterdir():  # รุ่นเก่าที่ไม่ใช้แล้ว
        if old.is_dir() and old.name not in (VERSION, "home") and old.name[:1].isdigit():
            shutil.rmtree(old, ignore_errors=True)


def run(prompt: str, ask: str = "", model: str = "", cwd: str | None = None, system_file: str | None = None,
        timeout: float = 180):
    """เปิด Gemini CLI แบบไม่มีหน้าต่าง คืน Popen (stdout = stream-json ทีละบรรทัด)
    prompt ยาว ๆ ส่งทาง stdin (บรรทัดคำสั่ง Windows รับได้แค่ ~32,000 ตัวอักษร) · ask = ท้ายข้อความ (ใส่ @รูป ได้)
    stderr ลงไฟล์ชั่วคราว (ไม่ให้ท่อเต็มแล้วค้าง) · เกินเวลา = ปิดทั้งกอเอง · ใช้เสร็จเรียก done(p)"""
    args = [node(), str(MAIN), "--skip-trust", "-o", "stream-json", "-p", ask or "(ตอบข้อความด้านบน)"]
    if model:
        args += ["-m", model]
    e = env()
    if system_file:
        e["GEMINI_SYSTEM_MD"] = system_file  # ใช้คำสั่งของแต้มแทนคำสั่งยาว ๆ ของ Gemini CLI (ประหยัดโทเคนด้วย)
    errf = tempfile.TemporaryFile()
    p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errf,
                         cwd=cwd or str(DATA), env=e, creationflags=subprocess.CREATE_NO_WINDOW)
    p.errfile = errf
    p.timer = threading.Timer(timeout, stop, [p])
    p.timer.daemon = True
    p.timer.start()

    def feed():
        try:
            p.stdin.write(prompt.encode("utf-8"))
            p.stdin.close()
        except OSError:
            pass
    threading.Thread(target=feed, daemon=True).start()
    return p


def done(p) -> str:
    """เลิกใช้โปรเซส: ปิดถ้ายังไม่ปิด หยุดนาฬิกา คืนข้อความ stderr"""
    p.timer.cancel()
    stop(p)
    try:
        p.wait(timeout=10)
    except subprocess.TimeoutExpired:
        pass
    try:
        p.errfile.seek(0)
        return p.errfile.read().decode("utf-8", "replace")
    except (OSError, ValueError):
        return ""
    finally:
        p.errfile.close()


def stop(p) -> None:
    """ปิด Gemini CLI พร้อมตัวลูกที่มันแตกออกมา"""
    if p and p.poll() is None:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)


def _login_work() -> None:
    global _proc
    try:
        _install()
        status.update(state="login", msg="เปิดหน้าล็อกอิน Google ในเบราว์เซอร์แล้ว เลือกบัญชีแล้วกดยอมรับ แล้วกลับมาที่นี่")
        HOME.mkdir(parents=True, exist_ok=True)
        # ก่อนเปิดหน้าล็อกอิน Gemini CLI ถามทางช่องพิมพ์ว่า "Do you want to continue? [Y/n]" → ตอบ y ให้เลย
        # (1.3.5 แรก: ส่งข้อความถามไปช่องเดียวกัน มันเลยอ่านเป็นคำตอบ "ไม่" แล้วยกเลิก · 1.3.6 แก้)
        _proc = run("y\n", ask="ตอบแค่คำว่า ok", model="flash", timeout=300)  # เกิน 5 นาที = ปิดเอง
        ok = False
        for line in _proc.stdout:
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if m.get("type") == "result":
                ok = m.get("status") == "success"
        err = done(_proc)
        if not (ok and _proc.returncode == 0 and logged_in()):
            low = err.lower()
            if "cancelled by user" in low:
                raise RuntimeError("ยกเลิกการล็อกอินแล้ว กดเชื่อมใหม่ได้เลย")
            if _proc.returncode not in (0, 1) and not low.strip():
                raise RuntimeError("รอล็อกอินนานเกินไป หรือหน้าล็อกอินถูกปิด กดเชื่อมใหม่อีกครั้ง")
            raise RuntimeError("ยังล็อกอินไม่สำเร็จ ลองกดเชื่อมใหม่ " + _hint(low))
        status.update(state="", msg="")
    except Exception as e:  # noqa: BLE001
        status.update(state="error", msg=str(e) if isinstance(e, RuntimeError) else f"เชื่อมไม่สำเร็จ: {e}")
    finally:
        _proc = None


def _hint(low: str) -> str:
    if "workspace" in low or "organization" in low or "not eligible" in low:
        return "(บัญชีบริษัท/โรงเรียนใช้แบบฟรีไม่ได้ ใช้ Gmail ส่วนตัว)"
    if "network" in low or "enotfound" in low or "econn" in low:
        return "(ต่อเน็ตไม่ได้)"
    return ""


def start_login() -> bool:
    with _lock:
        if status.get("state") in ("installing", "login"):
            return True
        status.update(state="installing", msg="")
        threading.Thread(target=_login_work, daemon=True).start()
        return True


def logout() -> str:
    """ออกจากบัญชี: ลบข้อมูลล็อกอินทั้งหมด คืนข้อความถ้าลบไม่หมด ("" = สำเร็จ)"""
    stop(_proc)
    shutil.rmtree(HOME, ignore_errors=True)
    status.update(state="", msg="")
    if HOME.exists():
        return "ลบข้อมูลล็อกอินไม่หมด ปิด DeskMate แล้วลบโฟลเดอร์ gemini_cli\\home ข้าง Demak.exe เอง"
    return ""
