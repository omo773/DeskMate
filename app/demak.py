"""เดแม็ก — ผู้ช่วย AI ส่วนตัว รันบนเครื่องด้วย Ollama (ฟรี ไม่ต้องใช้อินเทอร์เน็ต)

วิธีใช้:  python app/demak.py
สมองที่ 2:
  พิมพ์ "จำไว้ว่า ..." เพื่อจดโน้ต  แล้วถามทีหลังได้เลย เดแม็กจะค้นให้เอง
  วางไฟล์ .txt / .md (เช่น สรุปบทเรียน) ไว้ในโฟลเดอร์ notes ข้าง ๆ โปรแกรม
ค้นอินเทอร์เน็ต:
  พิมพ์ "ค้นเน็ต ..." เช่น "ค้นเน็ต หูฟังไร้สายไม่เกิน 1000 บาท" (หรือกดปุ่ม 🌐 ในแอป)
คำสั่งพิเศษระหว่างคุย:
  /ลืม  หรือ /reset  ล้างความจำทั้งหมด
  /ออก  หรือ /exit   ออกจากโปรแกรม
"""

import json
import re
import sys
import time
from datetime import datetime

import ollama

import brains
import saver
import chip
import feedback
import skills
import websearch
from brain import Brain
from demak_paths import APP_DIR

MODEL = "qwen3.5:4b"
NAME = chip.name()  # ชื่อมาจากชิปหลัก (demak_chip.txt)
MEMORY_FILE = APP_DIR / "demak_memory.json"
MAX_TURNS = 20  # จำข้อความล่าสุดกี่คู่ (กันเครื่องช้าเมื่อคุยยาว)
OPTIONS = {"num_ctx": 8192}  # ขนาด "หน้าต่างความจำ" ของโมเดล พอให้อ่านผลค้นเน็ตได้ครบ

# ร่างเล็กที่เดินบนจอ (ตัวเดิน Python / Godot) ขอให้ตอบสั้น เพราะแสดงในกรอบคำพูดเล็ก ๆ
PET_STYLE = (
    "\nตอนนี้คุณกำลังเดินเล่นอยู่บนหน้าจอของผู้ใช้ในร่างหุ่นจิ๋ว คำตอบจะแสดงในกรอบคำพูดเล็ก ๆ "
    "จึงต้องตอบสั้นมาก 1-3 ประโยค เป็นกันเอง ไม่ใช้หัวข้อหรือรายการ"
)

# 🎓 โหมดครูทำเกม: เจ้าของอยากเขียนเกมเอง ให้เดแม็กเป็นครู ไม่ใช่คนทำแทน
TEACH_STYLE = (
    "\n\nตอนนี้เปิดโหมดครูสอนทำเกมอยู่ ผู้ใช้กำลังหัดทำเกมและอยากเขียนโค้ดเองเพื่อให้เก่งขึ้น "
    "คุณคือครูใจดี ไม่ใช่คนทำการบ้านแทน:\n"
    "- ห้ามเขียนโค้ดที่เป็นคำตอบของงานเขาทั้งก้อน\n"
    "- อธิบายแนวคิดด้วยภาษาง่าย ๆ เปรียบเทียบกับของใกล้ตัว แล้วใบ้ทีละขั้น\n"
    "- ตั้งคำถามชวนคิด 1 ข้อ ให้เขาลองตอบหรือลองทำเองก่อน\n"
    "- ยกตัวอย่างโค้ดสั้น ๆ ได้ไม่เกิน 5 บรรทัด เพื่อแสดงแนวคิดเท่านั้น (ไม่ใช่โค้ดของงานเขา)\n"
    "- ถ้าเขาส่งโค้ดมา ให้ชี้ว่าผิดตรงไหนและทำไม แล้วให้เขาแก้เอง\n"
    "- ถ้าเขาลองแล้วยังติดจริง ๆ และขอเฉลยตรง ๆ ค่อยเฉลย พร้อมอธิบายทีละบรรทัด\n"
    "- ถ้าไม่รู้ว่าเขาใช้โปรแกรมทำเกมตัวไหน ให้ถามก่อน\n"
    "- ชมเมื่อเขาทำได้ ให้กำลังใจเมื่อเขาติด"
)

# อักษรจีน ญี่ปุ่น เกาหลี (ไว้ตรวจว่าสมองเผลอพิมพ์ปนมาไหม)
FOREIGN = re.compile(r"[぀-ヿ㐀-鿿豈-﫿가-힯]+")
# ถ้าข้อความที่ส่งออกไปขึ้นต้นด้วยตัวนี้ = "ลบข้อความที่แสดงอยู่ แล้วใช้ข้อความหลังตัวนี้แทน"
REPLACE = "REPLACE"

# วางไว้ท้ายสุดของคำสั่งเสมอ: สมอง qwen ชอบเผลอใส่อักษรจีน (เช่น ชื่อดาว) ถ้าไม่ย้ำตอนท้าย
LANG_GUARD = (  # สมองในตัว (ตัวเล็ก ชอบหลุดเป็นภาษาจีน) → คุมเข้ม
    "\n\nสำคัญมาก: เขียนคำตอบด้วยภาษาไทย (ใช้คำภาษาอังกฤษได้ถ้าจำเป็น) "
    "ห้ามมีตัวอักษรจีน ญี่ปุ่น หรือเกาหลีแม้แต่ตัวเดียว ชื่อเฉพาะทุกอย่างให้เขียนเป็นภาษาไทย"
)
# สมองฉลาด (Claude Code / Codex / Antigravity / กุญแจ API): พูดไทยปนอังกฤษแบบที่คนไทยแชทกัน เหมือน ChatGPT/Claude
# (โอม 19 ธ.ค.: อยากให้ผสมอังกฤษกับไทยเหมือนแชท GPT / Claude)
LANG_MIX = (
    "\n\nภาษา: ตอบเป็นภาษาไทยเป็นหลัก ปนคำภาษาอังกฤษได้ตามธรรมชาติแบบที่คนไทยคุยกัน "
    "เช่น ศัพท์เทคนิค ศัพท์เกม ชื่อโปรแกรม ชื่อเกม ชื่อตัวละคร ชื่อเฉพาะ ให้เขียนตามต้นฉบับภาษาอังกฤษ "
    "รวมถึงคำในโปรแกรมทำเกมอย่าง Godot เช่น Node, Scene, Signal, script, CharacterBody2D, _physics_process, velocity "
    "(เช่น \"สร้าง Node ใหม่แล้วแนบ script\", \"ต่อ Signal body_entered\", \"บอสตัวนี้ต้องใช้ fire damage\") "
    "ไม่ต้องฝืนแปลเป็นไทย เพราะผู้ใช้ต้องเอาคำพวกนี้ไปหาในโปรแกรมจริง "
    "ห้ามมีตัวอักษรจีน ญี่ปุ่น หรือเกาหลี"
)

# นิสัย/ตัวตนของเดแม็กอยู่ในชิปหลัก (chip.py -> demak_chip.txt) ไม่ได้อยู่ในโค้ดแล้ว

BRAIN = Brain(APP_DIR)

# ขึ้นต้นข้อความด้วยคำเหล่านี้ = ให้ค้นเน็ตก่อนตอบ
WEB_PREFIXES = ("ค้นเน็ต", "ค้นในเน็ต", "หาในเน็ต", "ค้นเว็บ", "ช่วยค้นหา", "ช่วยค้นเน็ต", "ช่วยค้น", "/ค้น", "/web")


def build_system(text: str) -> tuple[str, list[dict], str]:
    """สร้างคำสั่งระบบ (ส่วนที่ไม่ค่อยเปลี่ยน) กับโน้ตที่เกี่ยวกับคำถาม (เปลี่ยนทุกคำถาม) แยกกัน
    แยกไว้เพราะสมองในตัวจำของที่อ่านแล้วได้ ถ้าส่วนต้นเหมือนเดิมจะตอบเร็วมาก (ดู engine.stream)"""
    hits = BRAIN.search(text)
    system = chip.persona() + f"\nวันนี้คือ {datetime.now():%Y-%m-%d}\n"
    notes = ""
    if hits:
        found = "\n\n".join(f"[{i}] ({h['source']})\n{h['text']}" for i, h in enumerate(hits, 1))
        notes = (
            "\nข้อมูลจากสมองที่ 2 ของผู้ใช้ (โน้ตและไฟล์ที่เขาเคยจด/เรียน) ที่อาจเกี่ยวกับคำถาม:\n"
            f"{found}\n\n"
            "ถ้าข้อมูลข้างบนตอบคำถามได้ ให้ใช้มันเป็นหลัก และบอกสั้น ๆ ว่ามาจากโน้ตหรือไฟล์ไหน "
            "ถ้าไม่เกี่ยวก็ไม่ต้องพูดถึง"
        )
    return system, hits, notes


SETTINGS_FILE = APP_DIR / "demak_settings.json"


def load_settings() -> dict:
    try:
        return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_setting(key: str, value) -> None:
    s = load_settings()
    s[key] = value
    SETTINGS_FILE.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")


def load_history() -> list[dict]:
    if not MEMORY_FILE.exists():
        return []
    for _ in range(3):  # ถ้าอีกโปรแกรมกำลังเขียนไฟล์อยู่ รอแป๊บแล้วลองใหม่
        try:
            return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            time.sleep(0.2)
    # อ่านไม่ได้จริง ๆ: เก็บสำรองไว้ก่อน จะได้ไม่ถูกเขียนทับจนหาย
    backup = MEMORY_FILE.with_name(f"demak_memory.broken-{datetime.now():%Y%m%d-%H%M%S}.json")
    try:
        MEMORY_FILE.replace(backup)
    except OSError:
        pass
    return []


def save_history(history: list[dict]) -> None:
    # เขียนลงไฟล์ชั่วคราวก่อนแล้วค่อยสลับ จะได้ไม่มีใครอ่านเจอไฟล์ที่เขียนไม่เสร็จ
    tmp = MEMORY_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(MEMORY_FILE)


def web_command(text: str) -> str | None:
    """ถ้าข้อความขึ้นต้นด้วยคำสั่งค้นเน็ต คืนสิ่งที่ต้องค้น ไม่งั้นคืน None"""
    m = text.strip()
    for p in sorted(WEB_PREFIXES, key=len, reverse=True):  # ลองคำยาวก่อน เช่น "ช่วยค้นหา" ก่อน "ช่วยค้น"
        if m.lower().startswith(p):
            q = m[len(p) :].strip(" :：,-")
            return q.removeprefix("ว่า").strip() or None
    return None


def web_block(results: list[dict]) -> str:
    found = "\n\n".join(
        f"[{i}] {r['title']} ({r['site']})\n{r['content']}" for i, r in enumerate(results, 1)
    )
    return (
        "\nผลค้นหาจากอินเทอร์เน็ตล่าสุด:\n"
        f"{found}\n\n"
        "ตอบโดยอิงผลค้นหาข้างบนเป็นหลัก ใส่เลขอ้างอิงแบบ [1] [2] หลังข้อมูลที่มาจากแหล่งนั้น "
        "ถ้าผู้ใช้ขอคำแนะนำ ให้แนะนำตัวเลือกที่ชัดเจนพร้อมเหตุผลสั้น ๆ "
        "ถ้าผลค้นหาไม่พอจะตอบ ให้บอกตรง ๆ ห้ามแต่งเพิ่ม ไม่ต้องเขียนรายการลิงก์เอง ระบบจะแนบให้"
    )


def chat_stream(history: list[dict], text: str, web: bool = False, extra: str = "", skill: str | None = None,
                pics: list[bytes] | None = None, pic_names: list[str] | None = None, doc_names: list[str] | None = None):
    """ส่งข้อความให้เดแม็ก แล้วส่งคำตอบออกมาทีละชิ้น (ใช้ได้ทั้ง terminal และหน้าเว็บ)
    web=True หรือขึ้นต้นด้วย "ค้นเน็ต ..." = ค้นอินเทอร์เน็ตก่อนตอบ
    pics = รูปที่ผู้ใช้แนบมา (PNG) · pic_names = ชื่อไฟล์ใน chat_images ไว้โชว์ในแชทย้อนหลัง
    พอตอบจบ จะบันทึกลงความจำให้เอง"""
    history.append({"role": "user", "content": text, **({"pics": pic_names} if pic_names else {}),
                    **({"docs": doc_names} if doc_names else {})})
    history[:] = history[-MAX_TURNS * 2 :]

    # "จำไว้ว่า ..." -> จดลงสมองที่ 2 ทันที ไม่ต้องรอโมเดล
    body = None if pics or doc_names else Brain.note_command(text)
    if body:
        BRAIN.add(body)
        reply = f"📝 จดลงสมองที่ 2 แล้วค่ะ: {body}"
        history.append({"role": "assistant", "content": reply})
        save_history(history)
        yield reply
        return

    # ความสามารถเสริม (เช่น "อ่านจอ ...") : ผู้เชี่ยวชาญไปหาข้อมูล/รูปมาก่อน แล้วสมองค่อยตอบ
    sk, sk_question = (None, text) if pics or doc_names else skills.find(text, force=skill)  # แนบรูปมา = ดูรูปนั้นเลย
    if sk and sk.key == "screen":
        # 👁️ อ่านจอ: ต้องเปิดสวิตช์ไว้ และใช้สมองที่ดูจอได้เร็ว (18 ธ.ค. โอม: สมองในตัวช้าเกินไป)
        why = ("ตอนนี้ปิด 👁️ อ่านจอ ไว้ในหน้า ⚙️ ค่ะ" if not load_settings().get("features", {}).get("eye", True)
               else None if brains.fast_eyes() else "อ่านจอ" + brains.EYES_NEED + " นะคะ")
        if why:
            history.append({"role": "assistant", "content": why})
            save_history(history)
            yield why
            return
    images: list[bytes] = list(pics or [])
    model_history = [_with_attach_note(m) for m in history if not m.get("scope")]  # 🎯 คำแปลจากสโคปไม่ต้องให้สมองอ่าน
    model_history[-1] = {"role": "user", "content": text}  # ข้อความล่าสุด: รูป/ไฟล์ส่งไปจริงแล้ว ไม่ต้องมีหมายเหตุ
    prefix = ""
    if sk:
        yield (prefix := f"{sk.name}…\n\n")
        try:
            res = sk.run(sk_question)
        except Exception as e:
            yield f"[ใช้ความสามารถ {sk.name} ไม่สำเร็จ: {type(e).__name__}]"
            history.pop()
            save_history(history)
            return
        images += res.images
        extra += res.context
        model_history = model_history[:-1] + [{"role": "user", "content": res.question}]

    query = None if sk else (web_command(text) or (text if web else None))
    if query and not brains.smart():  # 🌐 ค้นเน็ตใช้ได้กับ Claude/ChatGPT เท่านั้น (18 ธ.ค. โอม: สมองในตัวช้าเกินไป)
        query = None
    system, _, context = build_system(query or sk_question)
    # context = ของที่เปลี่ยนทุกคำถาม (โน้ต, ผลค้นเน็ต, คำสั่งเฉพาะครั้ง) แยกจาก system ที่ไม่ค่อยเปลี่ยน
    context += extra  # คำสั่งเพิ่มเติม เช่น เดแม็กตัวเดินขอให้ตอบสั้น / ข้อมูลจากความสามารถเสริม
    if load_settings().get("teach") and brains.smart():
        system += TEACH_STYLE  # 🎓 โหมดครูทำเกม (ใช้กับทุกร่าง)
    if load_settings().get("features", {}).get("rate", True):
        system += feedback.lessons()  # 👍👎 สิ่งที่เรียนรู้จากคะแนนที่เจ้าของให้ (ปิดได้ใน ⚙️)
    system += LANG_MIX if brains.smart() else LANG_GUARD
    results: list[dict] = []
    if query:
        yield (prefix := f"🔎 ค้นเน็ต: “{query}”\n\n")
        results = websearch.research(query)
        if results:
            context += web_block(results)
        else:
            yield (msg := "(ค้นเน็ตไม่สำเร็จ ตอนนี้อาจไม่มีอินเทอร์เน็ต — ตอบจากที่รู้ไปก่อนนะคะ)\n\n")
            prefix += msg
    answer = ""
    try:
        try:
            # คิดด้วยสมองที่เลือกไว้ (ในเครื่อง / คลาวด์ Ollama / Claude) — ตัวตนมาจากชิปเหมือนเดิม
            # 💰 ประหยัดสุด (1.3.5, saver.py): คุยเล่นสั้น ๆ ให้สมองในตัวตอบ · ค้นเน็ต/รูป/ความสามารถเสริม = สมองหลักเสมอ
            # (ส่ง context="" ให้ saver เพราะแชททุกข้อความมีโน้ต/เวลาแนบอยู่แล้ว ไม่ได้แปลว่ายาก)
            use = None if (sk or query or images or doc_names) else saver.pick(brains.current(), model_history)
            for piece in brains.stream(system, model_history, use, images=images or None, context=context):
                answer += piece
                yield piece
        except brains.BrainError as e:
            yield f"\n[{e}]"
            answer = ""  # ไม่จำคำตอบที่พัง
            return
        if FOREIGN.search(answer):
            # สมองเผลอพิมพ์อักษรจีนปนมา: แปลคำนั้นเป็นไทยแล้วส่งข้อความที่แก้แล้วไปแทนของเดิม
            answer = fix_foreign(answer)
            yield REPLACE + prefix + answer
        if answer and results:
            links = "\n".join(f"{i}. [{r['title'] or r['site']}]({r['url']})" for i, r in enumerate(results, 1))
            yield (src := f"\n\n**แหล่งที่มา**\n{links}")
            answer += src
    finally:
        reply = prefix + answer if answer else ""
        if reply:
            history.append({"role": "assistant", "content": reply})
        else:
            history.pop()  # ตอบไม่สำเร็จ ไม่ต้องจำคำถามค้างไว้
        save_history(history)


def _with_attach_note(m: dict) -> dict:
    """ข้อความเก่าที่เคยแนบรูป/ไฟล์: บอกสมองว่าตอนนั้นแนบอะไร (ตัวรูป/เนื้อไฟล์ไม่ส่งซ้ำ) จะได้ไม่งงว่าคำตอบเก่ามาจากไหน"""
    if m.get("role") != "user" or not (m.get("pics") or m.get("docs")):
        return m
    what = [f"รูป {len(m['pics'])} รูป"] if m.get("pics") else []
    what += [f"ไฟล์ {n}" for n in m.get("docs") or []]
    return {"role": "user", "content": m["content"] + f"\n(ข้อความนี้แนบ {', '.join(what)} มาด้วย ตอนนั้นได้ดู/อ่านแล้ว ตอนนี้ไม่มีให้ดูซ้ำ)"}


def fix_foreign(text: str) -> str:
    """แปลคำที่เป็นอักษรจีน/ญี่ปุ่น/เกาหลีในคำตอบเป็น *ภาษาอังกฤษ* ทีละคำ
    (ทดสอบแล้ว: qwen แปลจีน->ไทยผิดบ่อย เช่น 水星 กลายเป็นคำมั่ว แต่แปลจีน->อังกฤษถูก เช่น Mercury)"""
    for span in dict.fromkeys(FOREIGN.findall(text)):  # ไม่ซ้ำ เรียงตามที่เจอ
        try:
            # ใช้สมองเดียวกับที่เพิ่งตอบ (คำจีนหลุดมาจาก qwen) ถ้าเป็นสมองอื่นก็ใช้สมองฟรีในเครื่อง
            brain = brains.current()
            if not brain.startswith(("builtin:", "ollama:")):
                brain = brains.local_brain()
            out = "".join(brains.stream(
                "Translate the given Chinese/Japanese/Korean text to English. "
                "Reply with the English translation only, no explanation.",
                [{"role": "user", "content": span}], brain_id=brain,
            )).strip().strip('"“”\'')
        except Exception:
            out = ""
        if FOREIGN.search(out) or len(out) > len(span) * 12 + 20:
            out = ""  # แปลไม่สำเร็จ ตัดทิ้งดีกว่าปล่อยภาษาจีนไว้
        text = text.replace(span, out)
    return text


def ask(history: list[dict], text: str, stream_to=sys.stdout) -> str:
    """ส่งข้อความให้เดแม็ก แล้วพิมพ์คำตอบทีละคำ คืนค่าคำตอบเต็ม"""
    reply = ""
    for piece in chat_stream(history, text):
        if piece.startswith(REPLACE):
            piece = "\n\n(แก้คำที่หลุดเป็นภาษาต่างประเทศแล้ว)\n" + piece[len(REPLACE) :]
        reply += piece
        stream_to.write(piece)
        stream_to.flush()
    stream_to.write("\n")
    return reply


def main() -> None:
    # ให้ terminal ของ Windows แสดงภาษาไทยได้
    for s in (sys.stdin, sys.stdout):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")

    history = load_history()
    print(f"สวัสดีค่ะ เรา{NAME} 🤖  (พิมพ์ /ออก เพื่อจบ, /ลืม เพื่อล้างความจำ)")
    if history:
        print(f"(จำบทสนทนาเก่าได้ {len(history) // 2} ข้อความ)")

    while True:
        try:
            text = input("\nคุณ: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nบ๊ายบายค่ะ")
            break
        if not text:
            continue
        if text in ("/ออก", "/exit", "/quit"):
            print("บ๊ายบายค่ะ")
            break
        if text in ("/ลืม", "/reset"):
            history.clear()
            save_history(history)
            print("ล้างความจำเรียบร้อยค่ะ")
            continue

        print(f"{NAME}: ", end="", flush=True)
        try:
            ask(history, text)
        except ollama.ResponseError as e:
            print(f"\n[ผิดพลาดจาก Ollama: {e.error}]")
        except ConnectionError:
            print("\n[เชื่อมต่อ Ollama ไม่ได้ — เปิดโปรแกรม Ollama ก่อนนะคะ]")


if __name__ == "__main__":
    main()
