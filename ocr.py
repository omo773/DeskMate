"""ตัวอ่านตัวหนังสือบนจอ (OCR) — ใช้ของที่มากับ Windows ฟรี ไม่ต้องต่อเน็ต เร็วมาก

ตอนนี้เครื่องนี้มีชุดอ่านภาษาอังกฤษ (en-US)
อยากอ่านภาษาอื่น (ญี่ปุ่น/จีน/เกาหลี): ติดตั้งภาษานั้นใน Settings > Time & language > Language
"""

import asyncio
import io
import re

from winrt.windows.globalization import Language
from winrt.windows.graphics.imaging import BitmapDecoder
from winrt.windows.media.ocr import OcrEngine
from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream


def languages() -> list[str]:
    return [l.language_tag for l in OcrEngine.available_recognizer_languages]


async def _recognize(png: bytes, lang: str) -> list[dict]:
    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream)
    writer.write_bytes(png)
    await writer.store_async()
    writer.detach_stream()
    stream.seek(0)
    decoder = await BitmapDecoder.create_async(stream)
    bitmap = await decoder.get_software_bitmap_async()
    engine = OcrEngine.try_create_from_language(Language(lang))
    if engine is None:
        raise RuntimeError(f"เครื่องนี้ยังอ่านภาษา {lang} ไม่ได้")
    result = await engine.recognize_async(bitmap)
    lines = []
    for line in result.lines:
        rects = [w.bounding_rect for w in line.words]
        if not rects:
            continue
        x0 = min(r.x for r in rects)
        y0 = min(r.y for r in rects)
        x1 = max(r.x + r.width for r in rects)
        y1 = max(r.y + r.height for r in rects)
        lines.append({"text": line.text, "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0})
    return lines


def read_lines(png: bytes, lang: str = "en-US") -> list[dict]:
    """อ่านทุกบรรทัดในภาพ คืน [{text, x, y, w, h}] เรียงจากบนลงล่าง"""
    lines = asyncio.run(_recognize(png, lang))
    return sorted(lines, key=lambda l: (round(l["y"] / 12), l["x"]))


def screenshot_png(exclude: list[tuple[int, int, int, int]] | None = None) -> bytes:
    """ถ่ายจอหลักแบบความละเอียดเต็ม (ไว้ให้ OCR อ่าน) ระบายดำทับส่วนที่ไม่อยากให้อ่าน เช่น ตัวเดแม็กเอง"""
    from PIL import ImageDraw, ImageGrab

    img = ImageGrab.grab()
    if exclude:
        d = ImageDraw.Draw(img)
        for (x0, y0, x1, y1) in exclude:
            d.rectangle((x0, y0, x1, y1), fill=(0, 0, 0))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def looks_like_text(s: str) -> bool:
    """ตัดเศษที่อ่านผิด ๆ ทิ้ง (เช่น ตัวอักษรไทยที่ตัวอ่านภาษาอังกฤษอ่านเพี้ยนเป็น 'uonunlhaun#u')"""
    if re.search(r"[^\x00-\x7F’‘“”–—…]", s):  # มีตัวแปลก ๆ อย่าง å ü = อ่านเพี้ยน
        return False
    words = re.findall(r"[A-Za-z']+", s)
    if sum(len(w) for w in words) < 3:
        return False
    # คำภาษาอังกฤษจริงเกือบทุกคำมีสระ และไม่ยาวเป็นพรืดโดยไม่มีสระ
    good = [w for w in words if re.search(r"[aeiouyAEIOUY]", w) and not re.search(r"[bcdfghjklmnpqrstvwxz]{5,}", w, re.I)]
    return len(good) / len(words) >= 0.6
