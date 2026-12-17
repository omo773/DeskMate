"""🎤 หูของเดแม็ก: ฟังเสียงโอมแล้วเปลี่ยนเป็นข้อความ (ทำงานในเครื่อง ไม่ต้องต่อเน็ต)

ear\\     ตัวฟังเสียง whisper-server.exe (โครงการ whisper.cpp, MIT)
models\\  ggml-large-v3-turbo-q5_0.bin (สมองฟังเสียง 574 MB ฟังภาษาไทยได้)

เปิดตัวฟังเสียงตอนกด 🎤 ครั้งแรก (โหลดเข้าแรม ~1 วิ) แล้วเปิดค้างไว้
ไม่ได้ใช้ 10 นาทีก็ปิดเอง คืนแรมให้เกม
"""

import re
import subprocess
import threading
import time
import urllib.request
import uuid

import engine
from chip import APP_DIR

EAR_DIR = APP_DIR / "ear"
SERVER_EXE = EAR_DIR / "whisper-server.exe"
MODEL = APP_DIR / "models" / "ggml-large-v3-turbo-q5_0.bin"
IDLE = 600
# บอกตัวฟังเสียงล่วงหน้าว่าคุยเรื่องอะไร คำพวกนี้จะฟังถูกบ่อยขึ้น
PROMPT = "คุยกับเดแม็ก เรื่องเกม Godot เหมา"
# ชื่อเดแม็กที่ตัวฟังเสียงชอบได้ยินผิด
NAME_FIX = re.compile(r"\b(?:D[\s.\-]?Ma[cxk]s?|Damex|Demac|Demak|Dmax)\b|เดม(?:และ|แม็ค|แมค|แม็ก)", re.I)


class EarError(Exception):
    pass


_proc: subprocess.Popen | None = None
_port = 0
_used = 0.0
_lock = threading.Lock()


def ready() -> bool:
    return SERVER_EXE.is_file() and MODEL.is_file()


def _alive() -> bool:
    if not _proc or _proc.poll() is not None:
        return False
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{_port}/", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def ensure() -> int:
    """เปิดตัวฟังเสียง (ถ้ายังไม่เปิด) รอจนพร้อม คืน port"""
    global _proc, _port, _used
    if not ready():
        raise EarError("ยังไม่มีตัวฟังเสียงในเครื่อง (โฟลเดอร์ ear หรือไฟล์ในโฟลเดอร์ models หายไป)")
    with _lock:
        _used = time.time()
        if _alive():
            return _port
        stop()
        _port = engine._free_port()
        _proc = subprocess.Popen(
            [str(SERVER_EXE), "-m", str(MODEL), "-l", "th", "-t", "16", "-bs", "1", "-bo", "1",
             "--host", "127.0.0.1", "--port", str(_port)],
            cwd=EAR_DIR, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW)
        engine._kill_with_me(_proc)
        for _ in range(120):
            if _proc.poll() is not None:
                raise EarError("เปิดตัวฟังเสียงไม่สำเร็จ")
            if _alive():
                threading.Thread(target=_idle_watch, args=(_proc,), daemon=True).start()
                return _port
            time.sleep(0.25)
        raise EarError("ตัวฟังเสียงเปิดช้าเกินไป ลองใหม่อีกครั้ง")


def _idle_watch(proc: subprocess.Popen) -> None:
    while proc.poll() is None:
        time.sleep(30)
        if time.time() - _used > IDLE and proc is _proc:
            with _lock:
                stop()
            return


def stop() -> None:
    global _proc
    proc, _proc = _proc, None
    if proc and proc.poll() is None:
        proc.kill()


def warm() -> None:
    """กด 🎤 ปุ่มแรก: เปิดตัวฟังเสียงรอไว้ระหว่างที่โอมพูด"""
    threading.Thread(target=lambda: _safe(ensure), daemon=True).start()


def _safe(fn):
    try:
        fn()
    except Exception:
        pass


def hear(wav: bytes) -> str:
    """เสียง (WAV 16 kHz โมโน 16 บิต) → ข้อความภาษาไทย"""
    global _used
    port = ensure()
    seconds = max(0.0, (len(wav) - 44) / 32000)
    if seconds < 0.3:
        return ""
    # ฟังเฉพาะช่วงที่มีเสียงจริง (ปกติตัวฟังเสียงฟังทีละ 30 วิ เสมอ ช้ามาก): 50 ช่องต่อวินาที + เผื่อ
    audio_ctx = min(1500, int(seconds * 50) + 100)
    boundary = uuid.uuid4().hex
    fields = {"response_format": "json", "language": "th", "audio_ctx": str(audio_ctx), "prompt": PROMPT}
    body = b"".join(
        f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8")
        for k, v in fields.items())
    body += (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\n'
             f"Content-Type: audio/wav\r\n\r\n").encode() + wav + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(f"http://127.0.0.1:{port}/inference", body,
                                 {"Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            import json

            text = json.loads(r.read()).get("text", "")
    except Exception as e:
        raise EarError(f"ฟังไม่สำเร็จ: {type(e).__name__}") from e
    _used = time.time()
    return clean(text)


def clean(text: str) -> str:
    text = " ".join(text.split())
    # ตัวฟังเสียงชอบแต่งประโยคขึ้นมาเองตอนเงียบ (ได้ยินแต่เสียงลม)
    if re.fullmatch(r"[\s.…,!?]*|(?:ขอบคุณ(?:ที่รับชม|ครับ|ค่ะ)?[\s.!]*)+|(?:\[.*?\]|\(.*?\))\s*", text):
        return ""
    return NAME_FIX.sub("เดแม็ก", text)
