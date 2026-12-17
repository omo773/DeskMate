"""ความสามารถเสริมของเดแม็ก

แต่ละความสามารถ = "ผู้เชี่ยวชาญ" ที่ไปหาข้อมูลมาให้ แล้วสมองเดแม็กเป็นคนสรุปตอบ
เรียกได้ 2 แบบ: พิมพ์คำนำหน้า (เช่น "อ่านจอ ...") หรือกดปุ่มในแอป/เมนูของร่าง Godot

อยากเพิ่มความสามารถใหม่: เขียนฟังก์ชันแบบ screen() แล้วเพิ่มลงใน SKILLS ข้างล่าง
"""

import io
import time
from dataclasses import dataclass, field
from typing import Callable

# แอปแชทใส่ฟังก์ชันซ่อน/โชว์หน้าต่างของตัวเองไว้ที่นี่ (ตอนถ่ายจอจะได้ไม่ติดหน้าต่างแชท)
WINDOW_HOOKS: dict[str, Callable | None] = {"hide": None, "show": None}


@dataclass
class Result:
    images: list[bytes] = field(default_factory=list)  # รูปที่ให้สมองดู
    context: str = ""  # ข้อมูล/คำสั่งเพิ่มเติมให้สมอง
    question: str = ""  # คำถามที่ใช้จริง


@dataclass
class Skill:
    key: str
    name: str
    prefixes: tuple[str, ...]
    default_question: str
    run: Callable[[str], Result]


# ---------- 👁️ อ่านจอ ----------
def capture_screen(max_width: int = 1280) -> bytes:
    """ถ่ายภาพจอหลัก (ซ่อนหน้าต่างแชทไว้ก่อน) แล้วย่อให้สมองอ่านไหว"""
    from PIL import ImageGrab

    hide, show = WINDOW_HOOKS["hide"], WINDOW_HOOKS["show"]
    if hide:
        try:
            hide()
            time.sleep(0.5)  # รอหน้าต่างย่อลงให้เสร็จ
        except Exception:
            pass
    try:
        img = ImageGrab.grab()
    finally:
        if show:
            try:
                show()
            except Exception:
                pass
    if img.width > max_width:
        img = img.resize((max_width, round(img.height * max_width / img.width)))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "PNG", optimize=True)
    return buf.getvalue()


def screen(question: str) -> Result:
    return Result(
        images=[capture_screen()],
        context=(
            "\nภาพที่แนบมาคือหน้าจอคอมของเจ้าของตอนนี้ (หุ่นตัวเล็กที่เดินอยู่ขอบล่างคือร่างของคุณเอง ไม่ต้องพูดถึง) "
            "ตอบคำถามโดยดูจากภาพ ถ้าเจ้าของขอให้อ่าน ให้อ่านข้อความสำคัญบนจอ "
            "ถ้าเป็นภาษาอื่นให้แปลเป็นไทย ถ้าอ่านไม่ชัดให้บอกตรง ๆ ห้ามเดา"
        ),
        question=question,
    )


SKILLS = [
    Skill("screen", "👁️ อ่านจอ", ("อ่านจอ", "ดูจอ", "ดูหน้าจอ", "อ่านหน้าจอ", "/จอ"),
          "ช่วยดูหน้าจอนี้หน่อย แล้วบอกว่ามีอะไร อ่านข้อความสำคัญให้ฟัง", screen),
]


def find(text: str, force: str | None = None) -> tuple[Skill | None, str]:
    """หาว่าข้อความนี้เรียกความสามารถไหน คืน (ความสามารถ, คำถามที่เหลือ)"""
    t = text.strip()
    for s in SKILLS:
        if force == s.key:
            return s, t or s.default_question
        for p in sorted(s.prefixes, key=len, reverse=True):
            if t.startswith(p):
                rest = t[len(p) :].strip(" :：,-")
                return s, rest or s.default_question
    return None, t
