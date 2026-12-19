"""📊 มิเตอร์โทเคน (รุ่น 1.3): นับว่าแต่ละวันใช้สมองไหนไปกี่ข้อความ กี่โทเคน

ทุกงานที่ใช้สมอง (แชท แปลเกม ทำบนจอ) ผ่าน brains.stream ที่เดียว เลยนับตรงนั้นที่เดียวครบทุกค่าย
- สมองบอกจำนวนจริงมาได้ (Claude API, Claude แพ็กเกจ, Gemini) → ใช้เลขจริง
- สมองที่ไม่บอก (สมองในตัว, Ollama, ChatGPT) → ประมาณจากจำนวนตัวอักษร
เก็บใน demak_usage.json (ข้อมูลส่วนตัว ไม่เข้า git ไม่เข้าชุดแจก) ย้อนหลัง 31 วัน
"""

import datetime
import json
import threading

from chip import APP_DIR

USAGE_FILE = APP_DIR / "demak_usage.json"
KEEP_DAYS = 31
IMAGE_TOKENS = 1500  # รูปหนึ่งรูปกินประมาณนี้ (แล้วแต่ขนาดรูปและค่าย)
_lock = threading.Lock()


def estimate(text: str) -> int:
    """ประมาณโทเคนจากตัวอักษร: ภาษาไทยกินโทเคนเยอะกว่าอังกฤษราว 2-3 เท่า"""
    thai = sum(1 for c in text if "\u0e00" <= c <= "\u0e7f")
    return int(thai / 1.6 + (len(text) - thai) / 4) + (1 if text else 0)


def _read() -> dict:
    try:
        return json.loads(USAGE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def record(brain_id: str, tokens_in: int, tokens_out: int, exact: bool) -> None:
    today = datetime.date.today().isoformat()
    with _lock:
        data = _read()
        days = data.setdefault("days", {})
        row = days.setdefault(today, {}).setdefault(brain_id, {"n": 0, "in": 0, "out": 0, "exact": 0})
        row["n"] += 1
        row["in"] += int(tokens_in)
        row["out"] += int(tokens_out)
        row["exact"] += 1 if exact else 0
        for old in sorted(days)[:-KEEP_DAYS]:
            days.pop(old, None)
        tmp = USAGE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(USAGE_FILE)


def summary(label=lambda b: b) -> dict:
    """วันนี้ + 7 วันล่าสุด แยกตามสมอง สำหรับหน้า ⚙️"""
    days = _read().get("days", {})
    today = datetime.date.today()
    week = {(today - datetime.timedelta(days=i)).isoformat() for i in range(7)}

    def rows(keys):
        total: dict[str, dict] = {}
        for d in keys:
            for b, r in days.get(d, {}).items():
                t = total.setdefault(b, {"n": 0, "in": 0, "out": 0, "exact": 0})
                for k in t:
                    t[k] += r.get(k, 0)
        out = [{"id": b, "label": label(b), "free": b.partition(":")[0] in ("builtin", "ollama"),
                "estimated": r["exact"] < r["n"], **r} for b, r in total.items()]
        return sorted(out, key=lambda r: -(r["in"] + r["out"]))

    return {"today": rows([today.isoformat()]), "week": rows(week)}
