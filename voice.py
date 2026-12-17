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
    for v in SpeechSynthesizer.all_voices:
        if any(h in v.display_name or h in v.language for h in THAI_HINTS):
            synth.voice = v
            return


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
    ("th-TH-NiwatNeural", "นิวัฒน์ (ชาย เป็นธรรมชาติ ต้องต่อเน็ต)"),
    ("th-TH-PremwadeeNeural", "เปรมวดี (หญิง เป็นธรรมชาติ ต้องต่อเน็ต)"),
    ("th-TH-PremwadeeNeural+cute", "เปรมวดีน่ารัก (หญิง เสียงสูงขึ้นนิด ต้องต่อเน็ต)"),
    ("th-TH-PremwadeeNeural+cuter", "เปรมวดีน่ารักมาก (หญิง แนวการ์ตูน ต้องต่อเน็ต)"),
    ("pattara", "ภัทร (เสียง Windows ไม่ต้องต่อเน็ต แต่แข็ง ๆ)"),
]
DEFAULT_VOICE = "th-TH-NiwatNeural"
# ปรับเสียง: ชื่อเสียง+แบบ -> (ความเร็ว, ความสูงของเสียง)
STYLES = {"": ("+5%", "+0Hz"), "cute": ("+8%", "+20Hz"), "cuter": ("+12%", "+40Hz")}
# ลองทำเสียงกี่รอบ ก่อนเปลี่ยนไปเสียงสำรอง
TRIES = {"th-TH-PremwadeeNeural": 2, "th-TH-NiwatNeural": 2}
# เปรมวดีล่มบ่อย และตอนล่มบริการจะค้างนาน 12-14 วินาทีกว่าจะตัด
# ถ้าเพิ่งล่ม: พักเสียงนั้นไว้ 2 นาที ใช้เสียงสำรองไปก่อน เหมาจะได้ไม่ต้องเงียบรอนาน
REST = 120.0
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


def _fallbacks(voice: str) -> list[str]:
    """ลำดับเสียงที่จะลอง: เสียงที่เลือก -> นิวัฒน์ (ถ้ายังไม่ได้ลอง) -> ภัทร (ไม่ต้องต่อเน็ต)"""
    order = [voice] if voice != "pattara" else []
    if voice.partition("+")[0] != "th-TH-NiwatNeural" and voice != "pattara":
        order.append("th-TH-NiwatNeural")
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
        for i in range(TRIES.get(base, 2)):
            try:
                mp3 = asyncio.run(asyncio.wait_for(_edge(text, name), timeout=wait))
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
