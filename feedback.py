"""👍👎 คะแนนคำตอบ — เดแม็กเรียนรู้ว่าเจ้าของชอบคำตอบแบบไหน

ทุกครั้งที่กด 👍 หรือ 👎 ใต้คำตอบ จะจดไว้ใน demak_feedback.json
แล้วตอนตอบครั้งต่อไป เดแม็กจะได้อ่านตัวอย่างที่ชอบ/ไม่ชอบล่าสุด (lessons) เพื่อปรับวิธีตอบ
"""

import json
import sys
import time
from datetime import datetime
from pathlib import Path

APP_DIR = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
FILE = APP_DIR / "demak_feedback.json"
KEEP = 200  # เก็บคะแนนล่าสุดกี่อัน
SHOW_BAD = 6  # ให้เดแม็กอ่านตัวอย่างที่ไม่ชอบกี่อัน
SHOW_GOOD = 4  # ให้เดแม็กอ่านตัวอย่างที่ชอบกี่อัน


def load() -> list[dict]:
    if not FILE.exists():
        return []
    for _ in range(3):
        try:
            return json.loads(FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            time.sleep(0.2)
    return []


def _save(items: list[dict]) -> None:
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(items[-KEEP:], ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(FILE)


def rate(question: str, answer: str, good: bool | None, why: str = "") -> None:
    """ให้คะแนนคำตอบ (กดซ้ำที่คำตอบเดิม = เปลี่ยนคะแนน, good=None = ยกเลิกคะแนน)"""
    items = [f for f in load() if f.get("answer") != answer]
    if good is not None:
        items.append({
            "time": f"{datetime.now():%Y-%m-%d %H:%M}",
            "question": question.strip(),
            "answer": answer.strip(),
            "good": bool(good),
            "why": why.strip(),
        })
    _save(items)


def remove(answer: str) -> None:
    rate("", answer, None)


def _short(text: str, n: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n] + "…"


def lessons() -> str:
    """สรุปคะแนนล่าสุดเป็นคำสั่งให้สมอง (ว่างถ้ายังไม่มีใครให้คะแนน)"""
    items = load()
    bad = [f for f in items if not f["good"]][-SHOW_BAD:]
    good = [f for f in items if f["good"]][-SHOW_GOOD:]
    if not bad and not good:
        return ""
    out = ["\nเจ้าของเคยให้คะแนนคำตอบของคุณไว้แบบนี้ ให้ปรับวิธีตอบตาม (ไม่ต้องพูดถึงเรื่องคะแนนในคำตอบ):"]
    if bad:
        out.append("คำตอบที่เจ้าของไม่ชอบ (อย่าตอบแบบนี้อีก):")
        for f in bad:
            why = f" | เหตุผล: {f['why']}" if f.get("why") else ""
            out.append(f"- ถาม: {_short(f['question'], 80)} | ตอบ: {_short(f['answer'], 160)}{why}")
    if good:
        out.append("คำตอบที่เจ้าของชอบ (ตอบสไตล์นี้):")
        for f in good:
            out.append(f"- ถาม: {_short(f['question'], 80)} | ตอบ: {_short(f['answer'], 160)}")
    return "\n".join(out) + "\n"
