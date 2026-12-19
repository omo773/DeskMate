"""🚀 Antigravity — ใช้สมอง Gemini ของ Google ด้วยบัญชี Google ส่วนตัว (ฟรี มีโควตารายสัปดาห์) ผ่าน Antigravity CLI (agy)

ทำไมต้องตัวนี้ (19 ธ.ค. 2026): Google ปิด Gemini CLI สำหรับบัญชีส่วนตัวแล้ว ให้ย้ายมา Antigravity CLI แทน
ข้อตกลงของ Antigravity (ข้อ 6) อนุญาต "เรียกเป็นเครื่องมือจากโปรแกรมอื่น / ใช้แบบ headless" ✅
แต่ห้ามดึงกุญแจล็อกอินออกมาใช้เอง → เราเรียก agy.exe ตัวจริงเท่านั้น ไม่แตะข้อมูลล็อกอิน (เก็บใน Windows Credential Manager)

- ติดตั้ง: ทำแบบเดียวกับตัวติดตั้งทางการ (antigravity.google/cli/install.ps1): อ่าน manifest → โหลด agy.exe
  → เช็ก sha512 ตาม manifest → เก็บที่ APP_DIR\\antigravity\\agy.exe (ไม่ยุ่ง PATH) · ถ้ามี agy ทางการอยู่แล้ว ใช้ตัวนั้น
- ล็อกอิน: เปิดหน้าต่าง `agy login` ให้ผู้ใช้เห็น (เปิดเบราว์เซอร์ Google เอง / ถ้าต้องวางรหัส ผู้ใช้วางในหน้าต่างนั้น)
  แล้วคอยเช็ก `agy login --status` (0 = ล็อกอินแล้ว)
- ถาม: `agy --input-format stream-json --output-format stream-json --mode plan` ส่งข้อความทาง stdin
  (ไม่ติดขีดจำกัดความยาวบรรทัดคำสั่ง) · โหมด plan + โฟลเดอร์ว่าง = ไม่ไปแก้ไฟล์ใคร
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else ROOT
DATA = APP_DIR / "antigravity"
EXE = DATA / "agy.exe"
OFFICIAL = Path(os.environ.get("LOCALAPPDATA", "")) / "agy" / "bin" / "agy.exe"  # ติดตั้งด้วยตัวติดตั้งทางการ
MANIFEST = "https://antigravity-cli-auto-updater-974169037036.us-central1.run.app/manifests/windows_{arch}.json"
NOWIN = subprocess.CREATE_NO_WINDOW

status = {"state": "", "msg": ""}  # state: "" / installing / login / error
_lock = threading.Lock()
_login_cache = {"t": 0.0, "ok": False}


def exe() -> Path | None:
    for p in (EXE, OFFICIAL):
        if p.is_file():
            return p
    return None


def installed() -> bool:
    return exe() is not None


def logged_in(fresh: bool = False) -> bool:
    """`agy login --status` = 0 → ล็อกอินแล้ว (จำผลไว้ 30 วิ ไม่ให้เปิดโปรแกรมถี่)"""
    e = exe()
    if not e:
        return False
    if not fresh and time.time() - _login_cache["t"] < 30:
        return _login_cache["ok"]
    try:
        ok = subprocess.run([str(e), "login", "--status"], capture_output=True, timeout=20,
                            stdin=subprocess.DEVNULL, creationflags=NOWIN).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        ok = False
    _login_cache.update(t=time.time(), ok=ok)
    return ok


def info() -> dict:
    return {"installed": installed(), "logged_in": logged_in(), **status}


def _install() -> None:
    if installed():
        return
    status.update(state="installing", msg="กำลังโหลด Antigravity ~330 MB (ครั้งแรกครั้งเดียว อาจใช้หลายนาที)…")
    arch = "arm64" if os.environ.get("PROCESSOR_ARCHITECTURE", "").upper() == "ARM64" else "amd64"
    with urllib.request.urlopen(MANIFEST.format(arch=arch), timeout=30) as r:
        m = json.load(r)
    url, want = m.get("url", ""), str(m.get("sha512", "")).lower()
    if not url.startswith("https://") or len(want) != 128:
        raise RuntimeError("ข้อมูลตัวติดตั้ง Antigravity ผิดรูปแบบ ลองใหม่ภายหลัง")
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = DATA / "agy.exe.part"
    h = hashlib.sha512()
    with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:  # ~325 MB (รุ่น 1.6.1)
        while chunk := r.read(1 << 20):
            h.update(chunk)
            f.write(chunk)
    if h.hexdigest() != want:  # ไม่ตรงลายนิ้วมือ = ไม่ใช้ (กันไฟล์ปลอม/โหลดไม่ครบ)
        tmp.unlink(missing_ok=True)
        raise RuntimeError("ไฟล์ Antigravity ที่โหลดมาไม่ตรงกับของจริง ไม่ได้ติดตั้ง ลองใหม่อีกครั้ง")
    os.replace(tmp, EXE)


def _login_work() -> None:
    try:
        _install()
        if logged_in(fresh=True):
            status.update(state="", msg="")
            return
        status.update(state="login", msg="เปิดหน้าต่างล็อกอินแล้ว: เลือกบัญชี Google ในเบราว์เซอร์ แล้วกดยอมรับ "
                                         "(ถ้าหน้าต่างขอรหัส ให้คัดลอกรหัสจากเบราว์เซอร์ไปวาง)")
        p = subprocess.Popen([str(exe()), "login"], cwd=str(DATA if DATA.is_dir() else APP_DIR),
                             creationflags=subprocess.CREATE_NEW_CONSOLE)  # หน้าต่างให้ผู้ใช้เห็น
        end = time.time() + 300
        while time.time() < end:
            time.sleep(3)
            if logged_in(fresh=True):
                break
            if p.poll() is not None and not logged_in(fresh=True):
                raise RuntimeError("ยังล็อกอินไม่สำเร็จ (หน้าต่างล็อกอินถูกปิด) กดเชื่อมใหม่ได้เลย")
        else:
            stop(p)
            raise RuntimeError("รอล็อกอินนานเกินไป (5 นาที) กดเชื่อมใหม่อีกครั้ง")
        status.update(state="", msg="")
    except Exception as e:  # noqa: BLE001
        status.update(state="error", msg=str(e) if isinstance(e, RuntimeError)
                      else f"เชื่อมไม่สำเร็จ (ต่อเน็ตได้ไหม?): {type(e).__name__}")


def start_login() -> None:
    with _lock:
        if status.get("state") in ("installing", "login"):
            return
        status.update(state="installing", msg="")
        threading.Thread(target=_login_work, daemon=True).start()


def logout() -> str:
    e = exe()
    if e:
        try:
            subprocess.run([str(e), "logout"], capture_output=True, timeout=30, stdin=subprocess.DEVNULL,
                           creationflags=NOWIN)
        except (OSError, subprocess.TimeoutExpired):
            pass
    _login_cache.update(t=0.0)
    status.update(state="", msg="")
    return "ออกจากบัญชีไม่สำเร็จ ลองอีกครั้ง" if logged_in(fresh=True) else ""


def stop(p) -> None:
    if p and p.poll() is None:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, creationflags=NOWIN)


def ask(prompt: str, model: str = "", timeout: int = 180):
    """ถามหนึ่งครั้ง: yield ("text", ชิ้นคำตอบ) ระหว่างทาง แล้ว ("result", dict) ตอนจบ · ("error", ข้อความ) ถ้าพัง"""
    e = exe()
    args = [str(e), "--input-format", "stream-json", "--output-format", "stream-json", "--mode", "plan",
            "--disable-slash-commands", "--print-timeout", f"{timeout}s"]
    if model and model != "auto":
        args += ["--model", model]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:  # โฟลเดอร์ว่าง: ไม่มีไฟล์ให้ไปยุ่ง
        errf = tempfile.TemporaryFile()
        p = subprocess.Popen(args, cwd=work, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errf,
                             creationflags=NOWIN)
        timer = threading.Timer(timeout + 15, stop, [p])  # กันค้าง: เกินเวลา = ปิดทั้งกอ
        timer.daemon = True
        timer.start()

        def feed():
            try:
                p.stdin.write((json.dumps({"event": "user", "message": {"content": prompt}}, ensure_ascii=False)
                               + "\n").encode("utf-8"))
                p.stdin.close()
            except OSError:
                pass
        threading.Thread(target=feed, daemon=True).start()
        result = None
        try:
            for line in p.stdout:
                try:
                    m = json.loads(line)
                except ValueError:
                    continue
                ev = m.get("event")
                if ev == "step_update":
                    s = m.get("step_update") or {}
                    if s.get("step_type") == "agent_response" and s.get("text_delta"):
                        yield "text", s["text_delta"]
                elif ev == "result":
                    result = m.get("result") or {}
        finally:
            timer.cancel()
            stop(p)
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
            errf.seek(0)
            err = errf.read().decode("utf-8", "replace")
            errf.close()
        if result is not None:
            yield "result", result
        else:
            yield "error", err.strip() or "ไม่มีคำตอบ (ช้าเกินไปหรือเน็ตหลุด)"


def remove_app_copy() -> None:
    """ลบ agy.exe ที่แอปโหลดมาเอง (ไม่แตะตัวที่ผู้ใช้ติดตั้งทางการ)"""
    shutil.rmtree(DATA, ignore_errors=True)
