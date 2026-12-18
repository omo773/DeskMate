"""🎓 สมุดฝึกแต้ม — รวบรวมบทคุย "เจ้าของพูด → แต้มตอบ" ไว้ฝึกสมองเล็กของแต้มเองทีหลัง (LoRA บน Google Colab)

กฎสำคัญ (เช็กแล้ว 18 ธ.ค.): ห้ามเอาคำตอบของ Claude หรือ ChatGPT มาฝึก AI ตัวอื่น
(Claude Usage Policy: ห้าม "use outputs to train an AI model" ถ้าไม่ได้รับอนุญาต)
ดังนั้นบทของแต้มในไฟล์นี้มาได้แค่ 2 ทาง:
  1) โอมเขียน/แก้เอง
  2) สมองในตัว (Qwen ในเครื่อง) เสนอร่างมา แล้วโอมเลือก/แก้
ห้ามดึงคำตอบเก่าในแชท (ที่ Claude/ChatGPT ตอบ) มาใส่ไฟล์นี้เด็ดขาด

ไฟล์ taem_train.jsonl = บรรทัดละคู่ {"user": ..., "taem": ..., "from": "owner"|"local", "at": ...}
เป็นไฟล์ส่วนตัว ไม่เข้า git ไม่ใส่ในชุดแจก
"""
import json
import threading
from datetime import datetime

import chip
import engine
APP_DIR = chip.APP_DIR

FILE = APP_DIR / "taem_train.jsonl"
_lock = threading.Lock()

# หัวข้อชวนคิด เวลาโอมนึกไม่ออกว่าจะพิมพ์อะไรให้แต้มตอบ
IDEAS = [
    "แพ้บอสอีกแล้ว", "วันนี้เหนื่อยจัง", "เกมนี้ยากเกิน เลิกเล่นดีกว่า", "ชนะแล้ว!!", "แต้มชอบเกมอะไร",
    "ช่วยเชียร์หน่อย กำลังจะสู้บอส", "วันนี้ทำเกมไม่คืบเลย", "ฝันร้ายเมื่อคืน", "แต้มเป็นใคร",
    "เบื่อจัง ไม่รู้จะทำอะไร", "สอบได้คะแนนไม่ดี", "อยากเป็นนักทำเกม จะไหวไหม", "ราตรีสวัสดิ์",
    "อรุณสวัสดิ์ แต้ม", "แต้มโกรธเป็นไหม", "พากย์ให้หน่อย ตอนนี้เลือดเหลือนิดเดียว", "ขอบคุณนะแต้ม",
]


def load() -> list[dict]:
    if not FILE.exists():
        return []
    out = []
    for line in FILE.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return out


def _save(items: list[dict]) -> None:
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(i, ensure_ascii=False) + "\n" for i in items), encoding="utf-8")
    tmp.replace(FILE)


def add(user: str, taem: str, source: str) -> int:
    user, taem = user.strip(), taem.strip()
    if not user or not taem:
        raise ValueError("ต้องมีทั้งคำพูดของเจ้าของและคำตอบของแต้ม")
    with _lock:
        items = load()
        items.append({"user": user, "taem": taem, "from": "local" if source == "local" else "owner",
                      "at": f"{datetime.now():%Y-%m-%d %H:%M}"})
        _save(items)
        return len(items)


def delete(index: int) -> int:
    with _lock:
        items = load()
        if 0 <= index < len(items):
            items.pop(index)
            _save(items)
        return len(items)


def drafts(user: str, n: int = 3) -> list[str]:
    """ให้สมองในตัว (ในเครื่องเท่านั้น ห้ามใช้ Claude/ChatGPT) เสนอคำตอบแบบแต้มหลาย ๆ แบบ"""
    if not engine.ready():
        raise RuntimeError("ต้องโหลดสมองในตัวก่อน (หน้า 🧩 สมอง)")
    system = chip.persona() + "\nตอบสั้น ๆ 1-3 ประโยค แบบคุยกันจริง ๆ เป็นนิสัยของตัวเองชัด ๆ\n"
    out = []
    for i in range(n):
        text = "".join(engine.stream(system, [{"role": "user", "content": user.strip()}],
                                     extra={"temperature": 0.8 + 0.2 * i, "seed": -1}))
        text = text.strip()
        if text and text not in out:
            out.append(text)
    return out
