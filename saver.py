"""เลือกสมองฟรีเฉพาะข้อความคุยเล่น โดยไม่เปลี่ยนสมองหลักของผู้ใช้"""
import re

import brains
import engine


def enabled() -> bool:
    return brains._read(brains.SETTINGS_FILE).get("saver") is True


def set_enabled(on: bool) -> None:
    settings = brains._read(brains.SETTINGS_FILE)
    settings["saver"] = bool(on)
    brains._write(brains.SETTINGS_FILE, settings)


# ต้องตรงทั้งประโยค เช่น "สวัสดี ช่วยดูงานหน่อย" ยังต้องใช้สมองหลัก
_HARD = re.compile(
    r"อธิบาย|เขียน|โค้ด|แก้|วิเคราะห์|สรุป|แปล|คำนวณ|เปรียบเทียบ|ทำไม|ยังไง|อย่างไร|"
    r"ค้น|อ่านจอ|สอน|วางแผน|แนะนำ|ตรวจ|วิธี|code|python|godot|explain|write|translate|search"
)
_CHAT = re.compile(
    r"(?:แต้ม[ ,]*)?"
    r"(?:สวัสดี+|หวัดดี+|ดีจ้า+|ดีครับ|ดีค่ะ|ฮัลโหล|อรุณสวัสดิ์|ราตรีสวัสดิ์|ฝันดี|"
    r"บาย(?:ๆ|บาย)?|แล้วเจอกัน|ไปก่อน|ไปนอนแล้ว|มาแล้ว|กลับมาแล้ว|"
    r"ขอบคุณ(?:มากๆ?)?|ขอบใจ(?:มากๆ?)?|ขอบใจจ้า|ขอโทษ|ไม่เป็นไร|ยินดี|"
    r"สบายดี(?:ไหม|มั้ย|มั๊ย|ปะ)?|เป็นไง(?:บ้าง)?|ทำอะไรอยู่|ทำไรอยู่|อยู่ไหม|อยู่มั้ย|"
    r"กินข้าว(?:หรือ)?ยัง|คิดถึง(?:แต้ม)?|รัก(?:แต้ม)?|เก่งมาก|เก่งจัง|น่ารัก|เยี่ยม(?:มาก)?|"
    r"(?:วันนี้)?(?:เรา|ผม|ฉัน)?(?:เหนื่อย|ง่วง|หิว|เหงา|เบื่อ|เศร้า|ดีใจ|มีความสุข|ท้อ|เครียด|สนุก)"
    r"(?:จังเลย|จัง|มากๆ?|นิดหน่อย|แล้ว|เลย)?|"
    r"(?:ตอนนี้)?(?:กี่โมง(?:แล้ว)?|เวลาเท่าไหร่|เวลากี่โมง(?:แล้ว)?|กี่ทุ่มแล้ว)|"
    r"วันนี้วันอะไร|วันนี้วันที่เท่าไหร่|โอเค|โอเคเลย|ได้เลย|อืม+|อ๋อ|เข้าใจแล้ว|ครับ|ค่ะ|จ้า+|ฮ่า+|5{2,})"
    r"(?:[ ,]*แต้ม)?(?:นะ|น้า+)?(?:ครับผม|ครับ|ค้าบ+|ค่ะ|คะ|ค่า+|จ้า+|จ๊ะ|จ๋า|จ้ะ|ฮะ)?"
)
_EN_CHAT = re.compile(
    r"(?:hi+|hey+|hello+|good (?:morning|afternoon|evening|night)|goodnight|"
    r"how are you(?: doing)?|what['’]s up|how['’]s it going|are you there|"
    r"thanks(?: a lot)?|thank you(?: so much| very much)?|thx|you['’]re welcome|"
    r"bye(?: bye)?|goodbye|see you(?: later)?|ok(?:ay)?|great|nice|cool|lol|haha+|"
    r"(?:i(?: am|['’]m) )?(?:happy|sad|tired|sleepy|bored|hungry|lonely)|"
    r"what time is it(?: now)?|what['’]s the time|what day is it(?: today)?)"
    r"(?:,? (?:taem|แต้ม))?"
)


def is_easy(text: str) -> bool:
    if not isinstance(text, str) or not 0 < len(text) <= 60:
        return False
    text = text.casefold().strip(" \t!?！？.…~😊🙂😄😂🥰🙏❤️")
    if not text or _HARD.search(text):
        return False
    # ภาษาไทยมักเว้นวรรคก่อนคำลงท้าย เช่น "ขอบคุณ มาก ๆ ครับ"
    return bool(_CHAT.fullmatch(text.replace(" ", "")) or _EN_CHAT.fullmatch(text))


def _smallest() -> str:
    # ชื่อรุ่นลงท้ายด้วยขนาด เช่น qwen3.5-4b และ qwen3.5-9b
    def size(name):
        match = re.search(r"(\d+(?:\.\d+)?)b$", name, re.I)
        return float(match[1]) if match else float("inf")

    return min(engine.installed(), key=size, default="")


def pick(brain_id: str, history: list[dict], images=None, context: str = "") -> str:
    # ข้อมูลเสริมอาจเป็นผลค้นเว็บ ข้อความจากจอ โน้ต หรือไฟล์แนบ
    if (brain_id.startswith(("builtin:", "ollama:")) or images or
            (context and context.strip()) or not history or not enabled()):
        return brain_id
    last = history[-1]
    if last.get("role") != "user" or last.get("pics") or last.get("docs"):
        return brain_id
    text = last.get("content")
    if isinstance(text, list):
        # ยอมรับเฉพาะส่วนที่เป็นข้อความล้วน รูปหรือชนิดที่ไม่รู้จักใช้สมองหลัก
        if not all(isinstance(p, dict) and p.get("type") in ("text", "input_text")
                   and isinstance(p.get("text"), str) for p in text):
            return brain_id
        text = " ".join(p["text"] for p in text)
    if not is_easy(text):
        return brain_id
    name = _smallest()
    return f"builtin:{name}" if name else brain_id


def get_status() -> dict:
    name = _smallest()
    return {"on": enabled(), "free": name, "msg": "" if name else "ยังไม่ได้โหลดสมองในตัว"}


def post(data: dict) -> dict:
    if isinstance(data.get("on"), bool):
        set_enabled(data["on"])
    return get_status()
