"""เสียงของเดแม็ก — ใช้เสียงภาษาไทยที่มากับ Windows (Microsoft Pattara) ฟรี ไม่ต้องต่อเน็ต

speak_wav("ข้อความ") -> ไฟล์เสียง .wav (bytes) ให้หน้าแชท / ร่าง Godot / ตัวเดิน เอาไปเล่น
"""

import asyncio
import time
import re

from winrt.windows.media.speechsynthesis import SpeechSynthesizer
from winrt.windows.storage.streams import DataReader

THAI_HINTS = ("Thai", "th-TH")


def clean_for_speech(text: str) -> str:
    """ตัดสิ่งที่ไม่ควรอ่านออกเสียง: ลิงก์ แหล่งที่มา เลขอ้างอิง สัญลักษณ์ markdown"""
    text = text.split("**แหล่งที่มา**")[0]
    text = re.sub(r"\[(\d+)\]", "", text)  # [1] [2]
    text = re.sub(r"\[([^\]]+)\]\(https?://[^)]+\)", r"\1", text)  # [ชื่อ](ลิงก์) -> ชื่อ
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[*#`>_~|]", " ", text)
    text = re.sub(r"^\s*[-•]\s+", "", text, flags=re.M)
    text = re.sub(r"[\U0001F000-\U0001FAFF☀-➿]", "", text)  # อีโมจิ
    return re.sub(r"\s+", " ", text).strip()[:1500]


def split_for_speech(text: str, first: int = 70, rest: int = 160) -> list[str]:
    """แบ่งข้อความเป็นท่อน ๆ ให้เริ่มพูดได้เร็ว: ท่อนแรกสั้น (ทำเสียงเสร็จไว) ท่อนต่อ ๆ ไปยาวขึ้น
    ตัดตรงช่องว่าง (ภาษาไทยเว้นวรรคระหว่างประโยค) ไม่ตัดกลางคำ"""
    words = clean_for_speech(text).split(" ")
    parts, cur = [], ""
    for w in words:
        limit = first if not parts else rest
        if cur and len(cur) + 1 + len(w) > limit:
            parts.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        parts.append(cur)
    return parts


def voices() -> list[str]:
    return [v.display_name for v in SpeechSynthesizer.all_voices]


def _pick_voice(synth: SpeechSynthesizer) -> None:
    names = []
    for v in SpeechSynthesizer.all_voices:
        names.append(f"{v.display_name}/{v.language}")
        if any(h in v.display_name or h in v.language for h in THAI_HINTS):
            synth.voice = v
            return
    print(f"[voice] ไม่เจอเสียงภาษาไทยของ Windows: {names}", flush=True)


async def _speak(text: str, rate: float) -> bytes:
    synth = SpeechSynthesizer()
    _pick_voice(synth)
    synth.options.speaking_rate = rate
    stream = await synth.synthesize_text_to_stream_async(text)
    size = stream.size
    reader = DataReader(stream.get_input_stream_at(0))
    await reader.load_async(size)
    buf = bytearray(size)
    reader.read_bytes(buf)
    return bytes(buf)


def speak_wav(text: str, rate: float = 1.1) -> bytes:
    """แปลงข้อความเป็นเสียง (ไฟล์ WAV) ด้วยเสียง Pattara ของ Windows ถ้าไม่มีอะไรให้อ่าน คืน b"" """
    text = clean_for_speech(text)
    if not text:
        return b""
    return asyncio.run(_speak(text, rate))


# ---------- เสียง AI ของ Microsoft Edge (เป็นธรรมชาติกว่า ฟรี แต่ต้องต่อเน็ต) ----------
# หมายเหตุ: ใช้บริการอ่านออกเสียงของ Edge ผ่านแพ็กเกจ edge-tts (ไม่ใช่บริการที่ Microsoft เปิดให้ใช้แบบทางการ)
# บางครั้งบริการปิดการเชื่อมต่อ/เปลี่ยนแปลงได้ ถ้าใช้ไม่ได้ จะกลับไปใช้เสียง Pattara ให้เอง
VOICES = [
    ("elevenlabs", "ElevenLabs (เสียงที่ตั้งไว้ด้านล่าง ต้องมีรหัส ใช้เครดิต)"),
    ("th-TH-NiwatNeural", "นิวัฒน์ (ชาย เป็นธรรมชาติ ต้องต่อเน็ต)"),
    ("th-TH-PremwadeeNeural", "เปรมวดี (หญิง เป็นธรรมชาติ ต้องต่อเน็ต)"),
    ("th-TH-PremwadeeNeural+cute", "เปรมวดีน่ารัก (หญิง เสียงสูงขึ้นนิด ต้องต่อเน็ต)"),
    ("th-TH-PremwadeeNeural+cuter", "เปรมวดีน่ารักมาก (หญิง แนวการ์ตูน ต้องต่อเน็ต)"),
    ("en-US-AvaMultilingualNeural+high", "Ava แหลมขึ้น (หญิง โอมเลือก ต้องต่อเน็ต)"),
    ("en-US-EmmaMultilingualNeural+higher", "Emma แหลมมาก (หญิง โอมเลือก ต้องต่อเน็ต)"),
    ("en-US-AvaMultilingualNeural", "Ava (หญิง พูดไทยสำเนียงฝรั่งนิด ๆ ต้องต่อเน็ต)"),
    ("en-US-EmmaMultilingualNeural", "Emma (หญิง พูดไทยสำเนียงฝรั่งนิด ๆ ต้องต่อเน็ต)"),
    ("pattara", "ภัทร (ชาย เสียง Windows ไม่ต้องต่อเน็ต แต่แข็ง ๆ)"),
]
DEFAULT_VOICE = "en-US-AvaMultilingualNeural+high"  # โอมเลือก: Ava แหลมขึ้น (17 ธ.ค.) เปรมวดีล่มบ่อยเกิน
# ปรับเสียง: ชื่อเสียง+แบบ -> (ความเร็ว, ความสูงของเสียง)
STYLES = {"": ("+5%", "+0Hz"), "cute": ("+8%", "+20Hz"), "cuter": ("+12%", "+40Hz"),
          "high": ("+8%", "+25Hz"), "higher": ("+8%", "+50Hz")}
# ลองทำเสียงกี่รอบ ก่อนเปลี่ยนไปเสียงสำรอง
TRIES = {"th-TH-PremwadeeNeural": 1, "th-TH-NiwatNeural": 2}  # เปรมวดีล่มทีไรล่มยาว ลองครั้งเดียวพอ
# เปรมวดีล่มบ่อย และตอนล่มบริการจะค้างนาน 12-14 วินาทีกว่าจะตัด
# ถ้าเพิ่งล่ม: พักเสียงนั้นไว้ 5 นาที ใช้เสียงสำรองไปก่อน เหมาจะได้ไม่ต้องเงียบรอนาน
REST = 300.0
_down: dict[str, float] = {}

async def _edge(text: str, voice: str) -> bytes:
    import edge_tts

    base, _, style = voice.partition("+")
    rate, pitch = STYLES.get(style, STYLES[""])
    buf = bytearray()
    async for chunk in edge_tts.Communicate(text, base, rate=rate, pitch=pitch).stream():
        if chunk["type"] == "audio":
            buf += chunk["data"]
    return bytes(buf)


# ---------- ElevenLabs (เสียงจาก Voice Library ต้องใช้แพ็กเกจเสียเงิน) ----------
# ส่งข้อความไปที่ ElevenLabs แล้วได้ MP3 กลับมา คิดเครดิตตามจำนวนตัวอักษร
# รหัสเก็บใน demak_secrets.json (ไฟล์เดียวกับรหัส Claude ไม่อยู่ในไฟล์สำรองชิป และห้ามวางในแชท)
ELEVEN_MODELS = [
    ("eleven_v3", "Eleven v3 (รองรับไทย 1 เครดิตต่อตัวอักษร)"),
    ("eleven_v4", "Eleven v4 (ใหม่สุด รองรับไทย 1 เครดิตต่อตัวอักษร)"),
    ("eleven_v4_turbo", "Eleven v4 Turbo (เร็ว ถูกกว่า รองรับไทย)"),
]
ELEVEN_REST = 600.0  # รหัสผิด / เครดิตหมด / โดนจำกัด: พัก 10 นาที ใช้เสียงสำรองไปก่อน


def eleven_config() -> dict:
    import brains

    s = brains._read(brains.SETTINGS_FILE)
    return {
        "key": brains._read(brains.SECRETS_FILE).get("elevenlabs_api_key", ""),
        "voice_id": s.get("eleven_voice_id", ""),
        "model": s.get("eleven_model", ELEVEN_MODELS[0][0]),
    }


def set_eleven(key: str | None = None, voice_id: str | None = None, model: str | None = None) -> None:
    """key: None = ไม่แตะ, "" = ลบรหัสทิ้ง"""
    import brains

    if key is not None:
        sec = brains._read(brains.SECRETS_FILE)
        if key.strip():
            sec["elevenlabs_api_key"] = key.strip()
        else:
            sec.pop("elevenlabs_api_key", None)
        brains._write(brains.SECRETS_FILE, sec)
    st = brains._read(brains.SETTINGS_FILE)
    if voice_id is not None:
        st["eleven_voice_id"] = re.sub(r"[^A-Za-z0-9]", "", voice_id)[:64]
    if model is not None and model in {m for m, _ in ELEVEN_MODELS}:
        st["eleven_model"] = model
    brains._write(brains.SETTINGS_FILE, st)
    _down.pop("elevenlabs", None)  # ตั้งค่าใหม่แล้ว ลองได้ทันที


def _eleven(text: str, timeout: float) -> bytes:
    import json
    import urllib.error
    import urllib.request

    c = eleven_config()
    if not c["key"] or not c["voice_id"]:
        raise RuntimeError("ยังไม่ได้ใส่รหัส ElevenLabs หรือรหัสเสียง")
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{c['voice_id']}?output_format=mp3_44100_128",
        data=json.dumps({"text": text, "model_id": c["model"], "language_code": "th"}).encode(),
        headers={"xi-api-key": c["key"], "Content-Type": "application/json", "Accept": "audio/mpeg"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        detail = e.read()[:200].decode("utf-8", "replace")  # ข้อความจาก ElevenLabs (ไม่มีรหัสของเราอยู่ในนี้)
        raise RuntimeError(f"ElevenLabs ตอบ {e.code}: {detail}") from None


def eleven_status() -> str:
    """ไว้โชว์ในหน้าตั้งค่า: ElevenLabs ใช้ได้ไหม"""
    c = eleven_config()
    if not c["key"]:
        return "ยังไม่มีรหัส"
    if not c["voice_id"]:
        return "มีรหัสแล้ว ยังไม่ได้ใส่รหัสเสียง"
    if _down.get("elevenlabs", 0) > time.monotonic():
        return "ใช้ไม่ได้ชั่วคราว (ดูสาเหตุใน demak_log.txt) ใช้เสียงสำรองไปก่อน"
    return "พร้อมใช้"


FEMALE_BACKUP = ["en-US-AvaMultilingualNeural+high", "en-US-EmmaMultilingualNeural+higher"]


async def _edge_race(text: str, voice: str) -> bytes:
    """ขอเสียงจาก Edge ถ้า 2.5 วิ ยังไม่มา ขอซ้ำอีกทางแข่งกัน เอาอันที่มาก่อน
    (เสียง Ava/Emma ปกติ 1.5–4 วิ แต่บางครั้งค้างไป 15 วิ ขอซ้ำแล้วมักได้เร็วกว่า)"""
    tasks = {asyncio.create_task(_edge(text, voice))}
    done, _ = await asyncio.wait(tasks, timeout=2.5)
    if not done:
        tasks.add(asyncio.create_task(_edge(text, voice)))
    error = None
    try:
        while tasks:
            done, tasks = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for d in done:
                if d.exception():
                    error = d.exception()
                elif d.result():
                    return d.result()
        if error:
            raise error
        return b""
    finally:
        for x in tasks:
            x.cancel()


# ---------- ทำเสียงล่วงหน้า: คำตอบเสร็จปุ๊บ ทำเสียงทุกท่อนพร้อมกันเลย ไม่ต้องรอหน้าแชท/ร่างมาขอทีละท่อน ----------
_made: dict = {}
_made_order: list = []


def _pool():
    import concurrent.futures

    if not hasattr(_pool, "p"):
        _pool.p = concurrent.futures.ThreadPoolExecutor(6, thread_name_prefix="voice")
    return _pool.p


def _job(part: str, voice: str):
    import threading

    key = (clean_for_speech(part), voice)
    with _made_lock:
        job = _made.get(key)
        if job is None or (job.done() and (job.exception() or not job.result()[0])):
            job = _made[key] = _pool().submit(speak_ex, part, voice)
            _made_order.append(key)
            while len(_made_order) > 60:
                _made.pop(_made_order.pop(0), None)
    return job


import threading as _threading  # noqa: E402

_made_lock = _threading.Lock()


def prefetch(text: str, voice: str = DEFAULT_VOICE) -> None:
    """เริ่มทำเสียงทุกท่อนของคำตอบไว้ก่อน (ทำพร้อมกัน)"""
    for part in split_for_speech(text):
        _job(part, voice)


def speak_cached(text: str, voice: str = DEFAULT_VOICE) -> tuple[bytes, str, str]:
    """เหมือน speak_ex แต่ถ้าเคยเริ่มทำเสียงท่อนนี้ไว้แล้ว รอผลอันเดิม ไม่ทำใหม่"""
    return _job(text, voice).result(timeout=60)


def _fallbacks(voice: str) -> list[str]:
    """ลำดับเสียงที่จะลอง: เสียงที่เลือก -> เสียงเพศเดียวกันสำรอง -> ภัทร (ไม่ต้องต่อเน็ต)
    เสียงผู้หญิง (โอมเลือก): Ava แหลมขึ้น -> Emma แหลมมาก -> ภัทร (ภัทรเป็นเสียงผู้ชาย ใช้เป็นทางสุดท้ายเท่านั้น)"""
    if voice == "pattara":
        return ["pattara"]
    if voice == "elevenlabs":
        order = ["elevenlabs", "th-TH-PremwadeeNeural+cute"] + FEMALE_BACKUP
    elif voice.partition("+")[0] == "th-TH-NiwatNeural":
        order = [voice]
    else:
        order = [voice] + [v for v in FEMALE_BACKUP if v.partition("+")[0] != voice.partition("+")[0]]
    return order + ["pattara"]


def speak_ex(text: str, voice: str = DEFAULT_VOICE) -> tuple[bytes, str, str]:
    """เหมือน speak แต่บอกด้วยว่าใช้เสียงไหนจริง (เผื่อเสียงที่เลือกใช้ไม่ได้ แล้วต้องใช้เสียงสำรอง)"""
    text = clean_for_speech(text)
    if not text:
        return b"", "", voice
    # ตอนบริการปกติ 50 ตัวอักษรใช้ ~1 วินาที 300 ตัวอักษร ~9 วินาที เกินนี้ถือว่าค้าง
    wait = 4.0 + len(text) / 25
    for name in _fallbacks(voice):
        if name == "pattara":
            break
        base = name.partition("+")[0]
        if _down.get(base, 0) > time.monotonic():
            continue  # เพิ่งล่มไป ยังพักอยู่
        if name == "elevenlabs":
            try:
                mp3 = _eleven(text, timeout=10.0 + len(text) / 15)
                if mp3:
                    return mp3, "audio/mpeg", name
            except Exception as e:
                print(f"[voice] elevenlabs ใช้ไม่ได้: {type(e).__name__}: {str(e)[:200]}", flush=True)
                _down[name] = time.monotonic() + ELEVEN_REST
            continue
        for i in range(TRIES.get(base, 2)):
            try:
                mp3 = asyncio.run(asyncio.wait_for(_edge_race(text, name), timeout=wait + 4))
                if mp3:
                    _down.pop(base, None)
                    return mp3, "audio/mpeg", name
            except Exception as e:
                print(f"[voice] {name} ใช้ไม่ได้: {type(e).__name__}: {str(e)[:120]}", flush=True)
                time.sleep(0.3)  # บริการไม่ตอบหรือตัดการเชื่อมต่อ: ลองใหม่อีกที
        _down[base] = time.monotonic() + REST
    return asyncio.run(_speak(text, 1.1)), "audio/wav", "pattara"

def speak(text: str, voice: str = DEFAULT_VOICE) -> tuple[bytes, str]:
    """แปลงข้อความเป็นเสียงด้วยเสียงที่เลือก คืน (ไฟล์เสียง, ชนิดไฟล์)
    เสียง Edge ได้ไฟล์ MP3 / เสียง Pattara ได้ไฟล์ WAV
    ถ้าเสียงที่เลือกใช้ไม่ได้: ลองซ้ำ -> ใช้นิวัฒน์ -> สุดท้ายใช้ภัทร (ไม่ต้องต่อเน็ต)"""
    audio, mime, _ = speak_ex(text, voice)
    return audio, mime
