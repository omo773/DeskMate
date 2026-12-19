"""🔔 อัปเดตอัตโนมัติ (รุ่น 1.3)

1) เปิดแอปแล้วถาม GitHub ว่ารุ่นล่าสุดคือรุ่นไหน (วันละครั้ง ปิดได้ใน ⚙️) — ส่งแค่คำขอธรรมดา ไม่มีข้อมูลผู้ใช้
2) มีรุ่นใหม่ → หน้าแชทขึ้นแถบถาม "อัปเดตเลย / ไว้ทีหลัง" (ไม่อัปเดตเองแอบ ๆ)
3) กดอัปเดต → สำรองชิปก่อน → โหลดไฟล์ → เทียบลายนิ้วมือไฟล์ (sha256) กับที่ GitHub บอก ไม่ตรง = ไม่ติดตั้ง
4) แตกไฟล์แล้วให้ app\\install.ps1 ตัวใหม่ทำต่อ: ปิดแอป ก๊อปทับเฉพาะไฟล์ของแอป (ข้อมูลผู้ใช้ไม่หาย) แล้วเปิดแอปใหม่

ชุดอัปเดต:
- update.zip  = เฉพาะโค้ด (app\\, godot\\ ฯลฯ) ไม่กี่ MB · ใช้เมื่อ Demak.exe/ตัวรันสมองไม่เปลี่ยน
- Demak.zip   = ชุดเต็ม ~220 MB · ใช้เมื่อรุ่นนั้นไม่มี update.zip
ใช้ได้เฉพาะแอปที่ติดตั้งแล้ว (มีโฟลเดอร์ app\\ ข้าง Demak.exe) · โฟลเดอร์ที่โอมเขียนโค้ด (มี .git) ไม่อัปเดตตัวเอง
"""

import hashlib
import json
import os
import subprocess
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

from demak_paths import APP_DIR, CODE_DIR

VERSION = (CODE_DIR / "VERSION").read_text(encoding="ascii").strip()
REPO = "omo773/DeskMate"
API = os.environ.get("DEMAK_UPDATE_API") or f"https://api.github.com/repos/{REPO}/releases/latest"  # ตัวแปรนี้ไว้ทดสอบเท่านั้น
HEADERS = {"User-Agent": "DeskMate-updater", "Accept": "application/vnd.github+json"}
STATE_FILE = APP_DIR / "demak_update.json"  # เช็กล่าสุดเมื่อไร / เพิ่งอัปเดตจากรุ่นไหน

status: dict = {"state": "idle"}  # idle / checking / latest / available / downloading / installing / error / dev
_lock = threading.Lock()


def parse(tag: str) -> tuple:
    """'v1.10' → (1, 10) เทียบรุ่นแบบตัวเลข (1.10 ใหม่กว่า 1.9)"""
    out = []
    for p in tag.strip().lstrip("vV").split("."):
        digits = "".join(c for c in p if c.isdigit())
        out.append(int(digits) if digits else 0)
    return tuple(out)


def newer(tag: str, than: str | None = None) -> bool:
    a, b = parse(tag), parse(than or VERSION)
    n = max(len(a), len(b))
    return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def can_update() -> str:
    """ว่าง = อัปเดตได้ · ไม่ว่าง = เหตุผล (ภาษาไทย)"""
    if os.environ.get("DEMAK_UPDATE_DIR"):
        return ""
    if (APP_DIR / ".git").exists() or (APP_DIR / "launcher.py").exists():
        return "นี่คือโฟลเดอร์เขียนโค้ด อัปเดตด้วย git แทน"
    if not all((APP_DIR / name).is_file() for name in ("app/demak_app.py", "app/install.ps1", "Demak.exe")):
        return "อัปเดตอัตโนมัติใช้ได้กับแอปที่ติดตั้งแล้วเท่านั้น"
    return ""


def _state() -> dict:
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_state(**kv) -> None:
    s = _state()
    s.update(kv)
    STATE_FILE.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")


def just_updated() -> str:
    """รุ่นที่เพิ่งอัปเดตมา (โชว์ "อัปเดตเป็น 1.x แล้ว" ครั้งเดียว) แล้วลืม"""
    s = _state()
    frm = s.pop("updated_from", "")
    to = s.pop("updated_to", VERSION)
    if frm:
        STATE_FILE.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
    return frm if frm and frm != VERSION and to == VERSION else ""


def check(force: bool = False) -> dict:
    """ถาม GitHub ว่ามีรุ่นใหม่ไหม (force=False: วันละครั้ง)"""
    why = can_update()
    if why:
        status.update(state="dev", msg=why, version=VERSION)
        return status
    s = _state()
    if not force and time.time() - s.get("checked", 0) < 20 * 3600 and s.get("latest"):
        info = s["latest"]
    else:
        status.update(state="checking")
        try:
            req = urllib.request.Request(API, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=15) as r:
                rel = json.load(r)
        except Exception as e:  # noqa: BLE001 — ไม่มีเน็ต/GitHub ล่ม: ไม่ต้องรบกวนผู้ใช้
            status.update(state="error", msg="เช็กรุ่นใหม่ไม่ได้ (ต่อเน็ตไม่ได้หรือ GitHub ไม่ตอบ)", version=VERSION)
            return status
        assets = {a.get("name"): a for a in rel.get("assets", [])}
        pack = assets.get("update.zip") or assets.get("Demak.zip")
        info = {"tag": rel.get("tag_name", ""), "name": rel.get("name", ""), "notes": (rel.get("body") or "")[:1500],
                "url": rel.get("html_url", ""), "small": "update.zip" in assets,
                "file": pack and {"name": pack.get("name"), "url": pack.get("browser_download_url"),
                                  "size": pack.get("size", 0), "digest": pack.get("digest", "")}}
        _save_state(checked=time.time(), latest=info)
    if info.get("tag") and newer(info["tag"]) and info.get("file"):
        status.update(state="available", version=VERSION, new=info["tag"].lstrip("vV"), info=info)
    else:
        status.update(state="latest", version=VERSION, info=None)
    return status


def start() -> str:
    """กดอัปเดต: ทำในเบื้องหลัง ความคืบหน้าดูจาก status"""
    with _lock:
        if status.get("state") in ("downloading", "installing"):
            return ""
        # "error" + มีข้อมูลรุ่นใหม่ = ปุ่ม "ลองอีกครั้ง" (Codex ตรวจ 19 ธ.ค.)
        if status.get("state") not in ("available", "error") or not status.get("info"):
            return "ยังไม่มีรุ่นใหม่ให้อัปเดต"
        info = status["info"]
        status.update(state="downloading", got=0, total=info["file"].get("size", 0), msg="")
    threading.Thread(target=_work, args=(info,), daemon=True).start()
    return ""


def _fail(msg: str) -> None:
    status.update(state="error", msg=msg)
    print(f"[update] {msg}")


def _work(info: dict) -> None:
    f = info["file"]
    digest = str(f.get("digest") or "")
    if not digest.startswith("sha256:"):
        return _fail("ไฟล์อัปเดตไม่มีลายนิ้วมือให้เช็ก เลยไม่ติดตั้ง (ปลอดภัยไว้ก่อน) โหลดเองจากหน้า GitHub ได้")
    try:
        import chip
        chip.backup()  # 💾 สำรองชิป แชท โน้ต ไว้ก่อนเสมอ
    except Exception as e:  # noqa: BLE001
        return _fail(f"สำรองชิปไม่สำเร็จ เลยยังไม่อัปเดต: {e}")

    work = Path(tempfile.mkdtemp(prefix="DeskMate-update-"))
    zpath = work / f["name"]
    h = hashlib.sha256()
    try:
        req = urllib.request.Request(f["url"], headers={"User-Agent": HEADERS["User-Agent"]})
        with urllib.request.urlopen(req, timeout=60) as r, open(zpath, "wb") as out:
            status["total"] = int(r.headers.get("Content-Length") or f.get("size") or 0)
            while chunk := r.read(1 << 20):
                out.write(chunk)
                h.update(chunk)
                status["got"] = status.get("got", 0) + len(chunk)
    except Exception as e:  # noqa: BLE001
        return _fail(f"โหลดไม่สำเร็จ ลองใหม่อีกครั้ง ({e})")
    if h.hexdigest() != digest.split(":", 1)[1].lower():
        return _fail("ไฟล์ที่โหลดมาไม่ตรงกับของแท้ เลยไม่ติดตั้ง ลองใหม่อีกครั้ง")

    status.update(state="installing", msg="")
    try:
        with zipfile.ZipFile(zpath) as z:
            z.extractall(work / "x")  # zipfile กันชื่อไฟล์แปลก ๆ ที่พยายามออกนอกโฟลเดอร์ให้แล้ว
        roots = [p for p in (work / "x").iterdir() if p.is_dir()]
        src = roots[0] if len(roots) == 1 and not (work / "x" / "app").exists() else work / "x"
        script = src / "app" / "install.ps1"
        if not script.is_file():
            return _fail("ชุดอัปเดตไม่ครบ (ไม่มีตัวติดตั้ง)")
        version_file = src / "app" / "VERSION"
        if not version_file.is_file() or version_file.read_text(encoding="ascii").strip() != info["tag"].lstrip("vV"):
            return _fail("เลขรุ่นในชุดอัปเดตไม่ตรงกับที่เลือก จึงยังไม่ติดตั้ง")
        target = os.environ.get("DEMAK_UPDATE_DIR") or str(APP_DIR)
        _save_state(updated_from=VERSION, updated_to=info["tag"].lstrip("vV"))
        args = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
                "-File", str(script), "-Dir", target, "-Update", "-Quiet"]
        if os.environ.get("DEMAK_UPDATE_DIR"):  # ทดสอบ: ไม่เปิดแอป ไม่ลงทะเบียน ไม่ทำทางลัดจริง
            args += ["-NoRun", "-NoRegister", "-Links", str(work / "links")]
        # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP: ตัวติดตั้งต้องอยู่ต่อตอนแอปถูกปิด
        # (ห้ามใช้ DETACHED_PROCESS: powershell ไม่มีหน้าต่างให้เกาะแล้วจะปิดตัวเงียบ ๆ ไม่ติดตั้ง — ทดสอบแล้ว 19 ธ.ค.)
        flags = 0x08000000 | 0x00000200
        try:
            proc = subprocess.Popen(args, creationflags=flags | 0x01000000, cwd=str(work))  # + BREAKAWAY_FROM_JOB
        except OSError:
            proc = subprocess.Popen(args, creationflags=flags, cwd=str(work))
        status.update(state="installing", msg="กำลังติดตั้ง แอปจะปิดแล้วเปิดใหม่เอง", pid=proc.pid)
        # ถ้าตัวติดตั้งหยุดก่อนปิดแอป ให้ปลดหน้ารอเพื่อให้ลองใหม่ได้
        if proc.wait() != 0:
            _save_state(updated_from="", updated_to="")
            _fail("อัปเดตไม่สำเร็จ ตรวจพื้นที่ว่างและไฟล์ชุดติดตั้งก่อนลองอีกครั้ง")
    except Exception as e:  # noqa: BLE001
        _fail(f"ติดตั้งไม่สำเร็จ: {e}")


def auto_check_later(enabled) -> None:
    """เปิดแอปแล้วรอสักพักค่อยเช็ก (ไม่แย่งเวลาตอนเปิดแอป)"""
    def run():
        time.sleep(8)
        if enabled():
            check()
    threading.Thread(target=run, daemon=True).start()
