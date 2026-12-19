"""สมองในตัวเดแม็ก — ไม่ต้องติดตั้ง Ollama ไม่ต้องต่อเน็ต (ยกเว้นตอนโหลดสมองครั้งแรก)

ประกอบด้วย 2 ส่วน:
  engine\\   ตัวรันสมอง (llama-server จากโครงการ llama.cpp) มากับชุดแจกเลย ~30 MB
  models\\   ไฟล์สมอง qwen3.5 4B + ไฟล์สำหรับดูภาพ ~3.4 GB โหลดเองตอนเปิดครั้งแรก (โหลดค้างไว้ได้ เปิดใหม่โหลดต่อ)

ตอนใช้ครั้งแรก เดแม็กจะแอบเปิดตัวรันสมองไว้ข้างหลัง (ไม่มีหน้าต่าง) และปิดให้เองตอนปิดเดแม็ก
"""

import base64
import ctypes
import json
import os
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

from chip import APP_DIR

ENGINE_DIR = APP_DIR / "engine"
MODELS_DIR = APP_DIR / "models"
SERVER_EXE = ENGINE_DIR / "llama-server.exe"
# 18 ธ.ค.: ตัวรันแบบใช้การ์ดจอ (Vulkan ใช้ได้ทั้ง AMD/NVIDIA/Intel) อยู่ engine_gpu ถ้ามีและเปิดได้ใช้ตัวนี้ก่อน
# เปิดไม่ขึ้น (การ์ดจอไม่รองรับ/ไดรเวอร์เก่า) ถอยไปใช้ตัวซีพียูใน engine เอง
GPU_DIR = APP_DIR / "engine_gpu"
GPU_EXE = GPU_DIR / "llama-server.exe"
_gpu_ok = True  # เปิดแบบการ์ดจอพังไปแล้วรอบหนึ่ง = ไม่ลองอีกจนกว่าจะเปิดแอปใหม่
# สมองในตัวมีให้เลือกหลายขนาด (18 ธ.ค. โอมขอ "ลงสมองเผื่อ" ให้เลือกได้)
# ชื่อไฟล์ในเครื่อง -> ชื่อไฟล์บนเว็บ (ไฟล์ดูภาพของแต่ละรุ่นชื่อเหมือนกันบนเว็บ เลยตั้งชื่อในเครื่องแยกกัน)
MODELS = {
    "qwen3.5-4b": {
        "label": "สมองในตัว 4B (เร็ว)", "size": "3.4 GB",
        "hf": "https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/main/",
        "model": "Qwen3.5-4B-Q4_K_M.gguf", "mmproj": "mmproj-F16.gguf",
        "files": {"mmproj-F16.gguf": "mmproj-F16.gguf", "Qwen3.5-4B-Q4_K_M.gguf": "Qwen3.5-4B-Q4_K_M.gguf"},
    },
    "qwen3.5-9b": {
        "label": "สมองในตัว 9B (ฉลาดกว่า ช้ากว่า)", "size": "6.6 GB",
        "hf": "https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/resolve/main/",
        "model": "Qwen3.5-9B-Q4_K_M.gguf", "mmproj": "mmproj-9B-F16.gguf",
        "files": {"mmproj-9B-F16.gguf": "mmproj-F16.gguf", "Qwen3.5-9B-Q4_K_M.gguf": "Qwen3.5-9B-Q4_K_M.gguf"},
    },
}
DEFAULT = "qwen3.5-4b"
CTX = 8192  # ขนาดหน้าต่างความจำ เท่ากับตอนใช้ผ่าน Ollama

_lock = threading.Lock()
_proc: subprocess.Popen | None = None
_port = 0
_dl = {"running": False, "done": 0, "total": 0, "file": "", "error": "", "model": ""}
_want = DEFAULT  # สมองในตัวที่เลือกใช้อยู่ (brains.py บอกผ่าน use())
_loaded = ""  # สมองที่ตัวรันเปิดค้างไว้ตอนนี้


def use(name: str) -> None:
    """เลือกสมองในตัว (ชื่อแปลก ๆ = ใช้ตัวเริ่มต้น) ถ้าไม่ตรงกับที่เปิดค้างไว้ ครั้งหน้าจะเปิดตัวใหม่เอง"""
    global _want
    _want = name if name in MODELS else DEFAULT


class EngineError(Exception):
    """ข้อความภาษาไทยไว้โชว์ผู้ใช้"""


# ---------- โหลดสมองครั้งแรก ----------
def ready(name: str | None = None) -> bool:
    m = MODELS.get(name or _want, MODELS[DEFAULT])
    return SERVER_EXE.is_file() and all((MODELS_DIR / f).is_file() for f in m["files"])


def installed() -> list[str]:
    return [n for n in MODELS if ready(n)]


def status() -> dict:
    return {
        "ready": ready(),
        "engine": SERVER_EXE.is_file(),
        "downloading": _dl["running"],
        "done": _dl["done"],
        "total": _dl["total"],
        "error": _dl["error"],
        "model": _want,
        "downloading_model": _dl["model"],
        "installed": installed(),
        "label": MODELS.get(_dl["model"] or _want, MODELS[DEFAULT])["label"],
        "size": MODELS.get(_dl["model"] or _want, MODELS[DEFAULT])["size"],
    }


def _remote_size(url: str) -> int:
    req = urllib.request.Request(url, method="HEAD")
    with urllib.request.urlopen(req, timeout=30) as r:
        return int(r.headers.get("Content-Length") or 0)


def _kill_old_downloads(part: Path) -> None:
    """ปิด curl ที่ยังเขียนไฟล์ .part นี้อยู่ (ค้างจากแอปรุ่นก่อนที่ไม่ได้ผูกตัวโหลดไว้)"""
    try:
        name = part.name.replace("'", "''")
        subprocess.run(["powershell", "-NoProfile", "-Command",
                        "Get-CimInstance Win32_Process -Filter \"Name='curl.exe'\" | "
                        f"Where-Object {{ $_.CommandLine -like '*{name}*' }} | "
                        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"],
                       creationflags=subprocess.CREATE_NO_WINDOW, timeout=30)
        time.sleep(0.5)
    except Exception:
        pass


def _download_all(name: str) -> None:
    m = MODELS[name]
    try:
        MODELS_DIR.mkdir(exist_ok=True)
        todo = [f for f in m["files"] if not (MODELS_DIR / f).is_file()]
        sizes = {f: _remote_size(m["hf"] + m["files"][f]) for f in todo}
        _dl["total"] = sum(sizes.values())
        _dl["done"] = sum((MODELS_DIR / (f + ".part")).stat().st_size
                          for f in todo if (MODELS_DIR / (f + ".part")).is_file())
        for f in todo:
            _dl["file"] = f
            part = MODELS_DIR / (f + ".part")
            _kill_old_downloads(part)  # ตัวโหลดที่ค้างจากรอบก่อน (แอปรุ่นเก่า) ห้ามเขียนไฟล์ซ้อนกัน
            have = part.stat().st_size if part.is_file() else 0
            if have > sizes[f]:  # ไฟล์ค้างเกินขนาดจริง = เสีย เริ่มใหม่
                part.unlink()
                _dl["done"] -= have
                have = 0
            curl = shutil.which("curl.exe")
            if have < sizes[f] and curl:
                # 18 ธ.ค.: โหลดไฟล์ใหญ่ด้วย urllib แล้วได้ไฟล์เกินขนาดจริง (เสีย) 2 รอบ ใช้ curl ที่มากับ Windows แทน
                # -C - = โหลดต่อจากที่ค้างไว้ (ปิดแอปกลางคันก็ไม่ต้องเริ่มใหม่)
                proc = subprocess.Popen([curl, "-sSL", "--fail", "--retry", "3", "-C", "-", "-o", str(part),
                                         m["hf"] + m["files"][f]], creationflags=subprocess.CREATE_NO_WINDOW)
                # 18 ธ.ค.: เคยปิดแอปแล้ว curl ยังโหลดต่อเงียบ ๆ เปิดใหม่เลยมี 2 ตัวเขียนไฟล์เดียวกัน ไฟล์เกินขนาด = เสีย
                # ผูกไว้กับแอป: แอปปิด (แม้โดนบังคับปิด) Windows ปิดตัวโหลดให้ด้วย
                _kill_with_me(proc)
                base = _dl["done"] - have
                while proc.poll() is None:
                    time.sleep(0.5)
                    _dl["done"] = base + (part.stat().st_size if part.is_file() else 0)
                _dl["done"] = base + (part.stat().st_size if part.is_file() else 0)
            elif have < sizes[f]:
                # โหลดต่อจากที่ค้างไว้ (ปิดเดแม็กกลางคันก็ไม่ต้องเริ่มใหม่)
                req = urllib.request.Request(m["hf"] + m["files"][f], headers={"Range": f"bytes={have}-"} if have else {})
                with urllib.request.urlopen(req, timeout=60) as r, open(part, "ab" if have else "wb") as out:
                    if have and r.status != 206:  # เซิร์ฟเวอร์ไม่ยอมโหลดต่อ: เริ่มไฟล์นี้ใหม่
                        out.truncate(0)
                        _dl["done"] -= have
                    while chunk := r.read(1 << 20):
                        out.write(chunk)
                        _dl["done"] += len(chunk)
            if part.stat().st_size != sizes[f]:
                raise EngineError(f"ไฟล์ {f} โหลดมาไม่ครบ")
            part.replace(MODELS_DIR / f)
        _dl["error"] = ""
    except EngineError as e:
        _dl["error"] = str(e)
    except Exception as e:
        _dl["error"] = f"โหลดสมองไม่สำเร็จ ({type(e).__name__}) เช็กอินเทอร์เน็ตแล้วกดลองใหม่"
    finally:
        _dl["running"] = False


def start_download(name: str | None = None) -> None:
    name = name if name in MODELS else _want
    with _lock:
        if _dl["running"] or ready(name):
            return
        _dl.update(running=True, error="", model=name)
    threading.Thread(target=_download_all, args=(name,), daemon=True).start()


# ---------- เปิดตัวรันสมอง ----------
def _kill_with_me(proc: subprocess.Popen) -> None:
    """ผูกตัวรันสมองไว้กับเดแม็ก: ถ้าเดแม็กปิด (แม้แต่ถูกปิดแบบกะทันหัน) ตัวรันสมองก็ปิดตาม ไม่ค้างกินแรม"""
    try:
        k32 = ctypes.windll.kernel32
        k32.CreateJobObjectW.restype = ctypes.c_void_p
        job = k32.CreateJobObjectW(None, None)

        class LIMIT(ctypes.Structure):
            _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("flags", ctypes.c_uint32),
                        ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", ctypes.c_uint32),
                        ("f", ctypes.c_size_t), ("g", ctypes.c_uint32), ("h", ctypes.c_uint32)]

        class EXT(ctypes.Structure):
            _fields_ = [("basic", LIMIT), ("io", ctypes.c_uint64 * 6), ("p", ctypes.c_size_t * 4)]

        info = EXT()
        info.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        k32.SetInformationJobObject(ctypes.c_void_p(job), 9, ctypes.byref(info), ctypes.sizeof(info))
        k32.AssignProcessToJobObject(ctypes.c_void_p(job), ctypes.c_void_p(int(proc._handle)))
        _kill_with_me.job = job  # เก็บไว้ อย่าให้ถูกปิดก่อนเวลา
    except Exception:
        pass


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _alive() -> bool:
    if not _proc or _proc.poll() is not None:
        return False
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{_port}/health", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def ensure_server() -> int:
    """เปิดตัวรันสมอง (ถ้ายังไม่เปิด) แล้วรอจนสมองโหลดเข้าแรมเสร็จ คืน port"""
    global _proc, _port, _loaded, _gpu_ok
    if not ready():
        if _dl["running"] and _dl["total"]:
            raise EngineError(f"กำลังโหลดสมองอยู่ {_dl['done'] * 100 // _dl['total']}% รอสักครู่นะคะ")
        raise EngineError("ยังไม่ได้โหลดสมอง กดปุ่มโหลดสมองในหน้าแชทก่อนนะคะ")
    with _lock:
        if _alive() and _loaded == _want:
            return _port
        if _proc and _proc.poll() is None:
            _proc.kill()  # เปลี่ยนสมอง หรือตัวเดิมค้าง: ปิดแล้วเปิดตัวใหม่
            _proc.wait(10)
        m = MODELS[_want]
        for gpu in ([True, False] if _gpu_ok and GPU_EXE.is_file() else [False]):
            if _start(m, gpu):
                return _port
            if gpu:
                _gpu_ok = False
                print("[engine] เปิดแบบการ์ดจอไม่ขึ้น ใช้ซีพียูแทน")
        raise EngineError("เปิดตัวรันสมองไม่สำเร็จ (ลองปิด-เปิด DeskMate ใหม่)")


def _start(m: dict, gpu: bool) -> bool:
    """เปิดตัวรันสมอง 1 ครั้ง สำเร็จ = True"""
    global _proc, _port, _loaded
    _port = _free_port()
    threads = max(2, (os.cpu_count() or 4) - 2)  # เหลือแรงซีพียูไว้ให้เครื่องใช้งานอย่างอื่นด้วย
    _proc = subprocess.Popen(
        [str(GPU_EXE if gpu else SERVER_EXE), "-m", str(MODELS_DIR / m["model"]), "--mmproj", str(MODELS_DIR / m["mmproj"]),
         "--host", "127.0.0.1", "--port", str(_port), "-c", str(CTX), "-t", str(threads),
         "--jinja", "--no-webui"] + (["-ngl", "99"] if gpu else []),  # -ngl 99 = ย้ายสมองทั้งก้อนไปการ์ดจอ
        cwd=GPU_DIR if gpu else ENGINE_DIR, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    _kill_with_me(_proc)
    _loaded = _want
    for _ in range(240):  # รอโหลดสมองเข้าแรม (ปกติไม่กี่วินาที เครื่องช้าอาจนานกว่า)
        if _proc.poll() is not None:
            return False
        if _alive():
            return True
        time.sleep(0.5)
    _proc.kill()
    return False


_anchor: tuple = ()  # ข้อความแรกของประวัติที่ส่งไปครั้งก่อน (ส่งจากข้อความเดิมทุกครั้ง สมองจะจำของเก่าได้)
KEEP = 20  # ตัดประวัติใหม่: เหลือข้อความล่าสุดกี่อัน


def _stable_history(history: list[dict]) -> list[dict]:
    """เลือกประวัติแชทที่จะส่ง ให้ส่วนต้นเหมือนครั้งก่อนให้นานที่สุด
    สมองในตัวรันบนซีพียู อ่านข้อความใหม่ได้แค่ ~100 คำต่อวินาที แต่ส่วนต้นที่เหมือนครั้งก่อนมันจำไว้แล้ว ไม่ต้องอ่านซ้ำ
    (ถ้าตัดประวัติเลื่อนไปทีละนิดทุกครั้ง ต้องอ่านใหม่หมดทุกคำถาม ช้าเป็น 20 วินาที)"""
    global _anchor
    msgs = [m for m in history if m["role"] in ("user", "assistant")]
    for i, m in enumerate(msgs):
        if (m["role"], m["content"]) == _anchor:
            return msgs[i:]
    start = max(0, len(msgs) - KEEP)
    while start < len(msgs) - 1 and msgs[start]["role"] != "user":
        start += 1  # เริ่มที่คำถามของผู้ใช้เสมอ
    _anchor = (msgs[start]["role"], msgs[start]["content"]) if msgs else ()
    return msgs[start:]


def stream(system: str, history: list[dict], images: list[bytes] | None = None, context: str = "",
           extra: dict | None = None):
    """คุยกับสมองในตัว ส่งคำตอบออกมาทีละชิ้น
    system = ส่วนที่ไม่ค่อยเปลี่ยน (ตัวตน กฎ) ไว้หน้าสุด, context = โน้ต/ผลค้นเน็ตของคำถามนี้ ใส่ในข้อความล่าสุด"""
    port = ensure_server()
    msgs = [{"role": "system", "content": system}]
    msgs += [{"role": m["role"], "content": m["content"]} for m in _stable_history(history)]
    if context.strip() and len(msgs) > 1:
        msgs[-1]["content"] = f"(ข้อมูลประกอบสำหรับคำถามนี้ ผู้ใช้ไม่ได้พิมพ์เอง)\n{context.strip()}\n\n" \
            f"คำถามของผู้ใช้:\n{msgs[-1]['content']}"
    if images and len(msgs) > 1:
        msgs[-1]["content"] = [{"type": "image_url", "image_url": {"url": "data:image/png;base64,"
                                + base64.b64encode(img).decode()}} for img in images] \
            + [{"type": "text", "text": msgs[-1]["content"]}]
    body = json.dumps({
        "messages": msgs,
        "stream": True,
        "chat_template_kwargs": {"enable_thinking": False},  # ตอบเลย ไม่ต้องคิดยาว (เหมือน think=False ของ Ollama)
        **(extra or {}),  # เช่น temperature สูง ๆ ตอนให้เสนอหลายแบบ (train.py)
    }).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", body,
                                 {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            for line in r:
                line = line.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                delta = json.loads(data)["choices"][0].get("delta", {})
                if delta.get("content"):
                    yield delta["content"]
    except urllib.error.HTTPError as e:
        raise EngineError(f"สมองในตัวตอบไม่ได้ ({e.code})") from e
    except (urllib.error.URLError, ConnectionError) as e:
        raise EngineError("ติดต่อสมองในตัวไม่ได้ ลองใหม่อีกครั้ง") from e
