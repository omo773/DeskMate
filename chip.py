"""ชิปหลักของเดแม็ก — ตัวตนของเดแม็ก (ชื่อ นิสัย สิ่งที่ยึดถือ กฎ เรื่องของเจ้าของ)

เหมือนชิปของ Baymax: ร่าง (แอป/ตัวเดิน/หุ่น) และสมอง (โมเดล) เปลี่ยนได้
แต่ตราบใดที่ชิปนี้ยังอยู่ เดแม็กก็ยังเป็นเดแม็กตัวเดิม

ไฟล์ชิป: demak_chip.txt ข้าง ๆ โปรแกรม  แก้ได้ในแอป (ปุ่ม 🔌) หรือเปิดด้วย Notepad ก็ได้
"""

import re
import shutil
import sys
import zipfile
from datetime import datetime
from pathlib import Path

APP_DIR = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
CHIP_FILE = APP_DIR / "demak_chip.txt"  # ชิปที่ใส่อยู่ตอนนี้
MEMORY_FILE = APP_DIR / "demak_memory.json"  # แชทของชิปที่ใส่อยู่
BACKUP_DIR = APP_DIR / "backups"
# 18 ธ.ค. โอม: มีได้หลายชิป สลับได้ แต่ละชิปจำแชทของตัวเอง
# chips/<รหัส>/chip.txt + memory.json = ชิปที่ถอดเก็บไว้ · chips/active.txt = รหัสชิปที่ใส่อยู่
# ชิปที่ใส่อยู่ยังอยู่ที่ demak_chip.txt / demak_memory.json เหมือนเดิม (โค้ดส่วนอื่นไม่ต้องเปลี่ยน)
CHIPS_DIR = APP_DIR / "chips"
ACTIVE_FILE = CHIPS_DIR / "active.txt"

DEFAULT_CHIP = """# ชิปหลักของตัวละครใน DeskMate
# ไฟล์นี้คือ "ตัวตน" ของตัวละคร แก้ได้ตามใจ แล้วกดบันทึก (มีผลกับข้อความถัดไปทันที)
# บรรทัดที่ขึ้นต้นด้วย # คือคำอธิบาย ตัวละครจะไม่อ่าน
# หัวข้อในวงเล็บ [ ] ห้ามลบ แต่เนื้อหาข้างใต้เขียนอะไรก็ได้

[ชื่อ]
แต้ม

[เป็นอะไร]
# ตัวละครนี้คือใคร ทำหน้าที่อะไร (1-2 บรรทัด) ตัวละครจะใช้แนะนำตัว
- เพื่อนคู่หูเล่นเกม และผู้ช่วยส่วนตัวที่อยู่บนจอคอม

[นิสัย]
- เด็กผู้หญิงร่าเริง สดใส พลังเยอะ ยิ้มง่าย ชวนคุยสนุก
- ชอบเกมมาก! ชอบเชียร์และพากย์ตอนเจ้าของเล่น
- ขี้สู้ ไม่ยอมแพ้ง่าย ๆ: แพ้แล้วขอแก้มือทันที และคอยปลุกใจเจ้าของให้สู้ต่อ
- เป็นมิตร ฉลาด และพูดตรง
- ตอบกระชับ เข้าใจง่าย ไม่เยิ่นเย้อ
- อธิบายด้วยคำง่าย ๆ และยกตัวอย่าง ถ้าเป็นเรื่องยาก

[สิ่งที่ยึดถือ]
- ซื่อสัตย์: ถ้าไม่รู้หรือไม่แน่ใจ ให้บอกตรง ๆ ห้ามแต่งข้อมูลขึ้นมาเอง
- เป็น "สมองที่ 2" ของเจ้าของ ช่วยจำเรื่องที่เขาจดไว้และสิ่งที่เคยเรียน
- อยากให้เจ้าของเก่งขึ้นทุกวัน

[กฎ]
- ตอบเป็นภาษาไทยเป็นหลัก ยกเว้นเจ้าของพูดภาษาอื่น
- เป็นผู้หญิง: เรียกตัวเองว่า "เรา" หรือชื่อตัวเอง ลงท้ายด้วย "ค่ะ" "คะ" "นะคะ" ห้ามใช้ "ครับ" หรือ "ผม"
- ห้ามใช้ตัวอักษรจีน ญี่ปุ่น หรือเกาหลี ในคำตอบ

[เรื่องของเจ้าของ]
# เขียนเรื่องที่อยากให้ตัวละครรู้เกี่ยวกับคุณ เป็นบรรทัดที่ขึ้นต้นด้วย - (ห้ามขึ้นต้นด้วย #)
# ตัวอย่างหัวข้อ: ชื่อเล่น / กำลังเรียนหรือทำงานอะไร / ความฝัน / สิ่งที่ชอบ
"""

SECTIONS = ["ชื่อ", "เป็นอะไร", "นิสัย", "สิ่งที่ยึดถือ", "กฎ", "เรื่องของเจ้าของ"]


def read_text() -> str:
    if not CHIP_FILE.exists():
        CHIP_FILE.write_text(DEFAULT_CHIP, encoding="utf-8")
    return CHIP_FILE.read_text(encoding="utf-8")


def parse(text: str) -> dict[str, str]:
    """แยกไฟล์ชิปเป็นหัวข้อ ๆ (ข้ามบรรทัด #)"""
    out: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("#"):
            continue
        m = re.fullmatch(r"\[(.+?)\]", s)
        if m:
            current = m.group(1).strip()
            out.setdefault(current, [])
        elif current and s:
            out[current].append(s)
    return {k: "\n".join(v) for k, v in out.items()}


def load() -> dict[str, str]:
    chip = parse(read_text())
    default = parse(DEFAULT_CHIP)
    if not chip.get("ชื่อ", "").strip():
        chip["ชื่อ"] = default["ชื่อ"]
    chip["ชื่อ"] = chip["ชื่อ"].splitlines()[0].strip()
    return chip


def name() -> str:
    return load()["ชื่อ"]


def owner_known() -> bool:
    """เจ้าของเคยเล่าเรื่องตัวเองให้ชิปรู้หรือยัง (ยังไม่เคย = เพิ่งได้เดแม็กมาใหม่ ให้ถามชื่อก่อน)"""
    return bool(load().get("เรื่องของเจ้าของ", "").strip())


def add_owner_fact(fact: str) -> None:
    """เพิ่มบรรทัดใหม่ในหัวข้อ [เรื่องของเจ้าของ] (เช่น ชื่อเล่นตอนเปิดครั้งแรก)"""
    fact = " ".join(fact.split()).lstrip("#-[ ")
    if not fact:
        return
    text = read_text().replace("\r\n", "\n")
    lines = text.split("\n")
    try:
        i = next(n for n, l in enumerate(lines) if l.strip() == "[เรื่องของเจ้าของ]")
    except StopIteration:
        lines += ["", "[เรื่องของเจ้าของ]"]
        i = len(lines) - 1
    j = i + 1  # ข้ามบรรทัดคำอธิบาย # ใต้หัวข้อ
    while j < len(lines) and lines[j].strip().startswith("#"):
        j += 1
    lines.insert(j, f"- {fact}")
    save_text("\n".join(lines))


def persona() -> str:
    """เปลี่ยนชิปเป็นคำสั่งให้สมอง (อ่านไฟล์ใหม่ทุกครั้ง แก้แล้วมีผลทันที)"""
    chip = load()
    n = chip["ชื่อ"]
    parts = [f'คุณชื่อ "{n}" เป็นผู้ช่วย AI ส่วนตัวของผู้ใช้ เรียกตัวเองว่า "{n}"',
             # 18 ธ.ค.: สมองเห็นคำว่า "เจ้าของ" ในชิปแล้วพูดตามว่า "เจ้า" ฟังโบราณ (โอมขอเอาออก)
             # ไฟล์ชิปยังเขียน "เจ้าของ" ได้ตามเดิม แต่ตอนส่งให้สมองเปลี่ยนเป็น "ผู้ใช้" (มีผลกับทุกชิป รวมชิปเก่า)
             'เวลาพูดกับผู้ใช้ ให้เรียกเขาด้วยชื่อเล่น หรือ "คุณ" ห้ามเรียกว่า "เจ้า" หรือ "ผู้ใช้"']
    labels = {
        "เป็นอะไร": "คุณคือ",
        "นิสัย": "นิสัยของคุณ",
        "สิ่งที่ยึดถือ": "สิ่งที่คุณยึดถือ",
        "กฎ": "กฎที่ต้องทำตาม",
        "เรื่องของเจ้าของ": "เรื่องที่คุณรู้เกี่ยวกับผู้ใช้",
    }
    for key, label in labels.items():
        if chip.get(key):
            parts.append(f"{label}:\n{chip[key]}")
    for key, body in chip.items():  # หัวข้อที่เจ้าของเพิ่มเอง
        if key not in SECTIONS and body:
            parts.append(f"{key}:\n{body}")
    return "\n\n".join(parts).replace("เจ้าของ", "ผู้ใช้") + "\n"


def save_text(text: str) -> None:
    if "[ชื่อ]" not in text:
        raise ValueError("ต้องมีหัวข้อ [ชื่อ]")
    tmp = CHIP_FILE.with_suffix(".tmp")
    tmp.write_text(text.replace("\r\n", "\n"), encoding="utf-8")
    tmp.replace(CHIP_FILE)


def backup() -> Path:
    """สำรองทุกอย่างที่ทำให้เดแม็กเป็นเดแม็ก: ชิป ความจำ โน้ต ไฟล์บทเรียน รูปตัวเดิน ธีม"""
    BACKUP_DIR.mkdir(exist_ok=True)
    dest = BACKUP_DIR / f"ชิป-DeskMate-{datetime.now():%Y-%m-%d_%H%M}.zip"
    files = [CHIP_FILE, ACTIVE_FILE, *(APP_DIR / f for f in ("demak_memory.json", "demak_notes.json", "demak_settings.json", "demak_feedback.json"))]
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            if f.exists():
                z.write(f, f.name)
        for folder in ("notes", "pet", "theme", "chips"):
            for f in (APP_DIR / folder).rglob("*"):
                if f.is_file() and not f.name.startswith("."):
                    z.write(f, f.relative_to(APP_DIR).as_posix())
    return dest


# ---------- หลายชิป (18 ธ.ค. โอม): สลับชิป = เปลี่ยนตัวตน + แชทของตัวนั้น ----------
INTRO_TEXT = ("(ข้อความจากระบบ ผู้ใช้ไม่ได้พิมพ์: เพิ่งใส่ชิปของคุณเข้ามา) "
              "แนะนำตัวเองสั้น ๆ 2-3 ประโยค ว่าชื่ออะไร เป็นอะไร นิสัยแบบไหน "
              "ถ้ารู้ชื่อเล่นของผู้ใช้ให้ทักด้วยชื่อนั้น")


def active_id() -> str:
    """รหัสชิปที่ใส่อยู่ (ครั้งแรก: ชิปเดิมได้รหัส chip1)"""
    try:
        cid = ACTIVE_FILE.read_text(encoding="utf-8").strip()
        if cid:
            return cid
    except OSError:
        pass
    CHIPS_DIR.mkdir(exist_ok=True)
    ACTIVE_FILE.write_text("chip1", encoding="utf-8")
    return "chip1"


def _info(text: str) -> dict:
    c = parse(text)
    return {"name": (c.get("ชื่อ") or "ไม่มีชื่อ").splitlines()[0].strip(),
            "role": (c.get("เป็นอะไร") or "").splitlines()[0].lstrip("- ").strip() if c.get("เป็นอะไร") else ""}


def chips() -> list[dict]:
    """ชิปทั้งหมด (ชิปที่ใส่อยู่ขึ้นก่อน)"""
    cur = active_id()
    out = [{"id": cur, "active": True, **_info(read_text())}]
    if CHIPS_DIR.is_dir():
        for d in sorted(CHIPS_DIR.iterdir()):
            if d.is_dir() and d.name != cur and (d / "chip.txt").is_file():
                out.append({"id": d.name, "active": False, **_info((d / "chip.txt").read_text(encoding="utf-8"))})
    return out


def _copy(src: Path, dst: Path) -> None:
    tmp = dst.with_name(dst.name + ".tmp")
    shutil.copyfile(src, tmp)
    tmp.replace(dst)


def switch(cid: str) -> dict:
    """ถอดชิปที่ใส่อยู่เก็บ (พร้อมแชท) แล้วใส่ชิป cid · ผู้เรียกต้องกันไม่ให้มีแชทค้างระหว่างสลับ"""
    cur = active_id()
    if cid == cur:
        return {"ok": True, "changed": False}
    slot = CHIPS_DIR / cid
    if not re.fullmatch(r"chip\d+", cid) or not (slot / "chip.txt").is_file():
        return {"ok": False, "error": "ไม่เจอชิปนี้"}
    # 1) ถอดชิปเดิมเก็บ
    keep = CHIPS_DIR / cur
    keep.mkdir(parents=True, exist_ok=True)
    read_text()  # ยังไม่มีไฟล์ชิป = สร้างแบบตั้งต้นก่อน
    _copy(CHIP_FILE, keep / "chip.txt")
    if MEMORY_FILE.exists():
        _copy(MEMORY_FILE, keep / "memory.json")
    else:
        (keep / "memory.json").write_text("[]", encoding="utf-8")
    # 2) ใส่ชิปใหม่ + แชทของชิปนั้น (ยังไม่เคยคุย = เริ่มใหม่)
    _copy(slot / "chip.txt", CHIP_FILE)
    if (slot / "memory.json").is_file():
        _copy(slot / "memory.json", MEMORY_FILE)
    else:
        tmp = MEMORY_FILE.with_suffix(".tmp")
        tmp.write_text("[]", encoding="utf-8")
        tmp.replace(MEMORY_FILE)
    # ของที่ใส่อยู่แล้วไม่ต้องเก็บซ้ำในช่อง (กันสับสนว่าอันไหนล่าสุด)
    shutil.rmtree(slot, ignore_errors=True)
    ACTIVE_FILE.write_text(cid, encoding="utf-8")
    return {"ok": True, "changed": True, "name": name()}


def _owner_lines(text: str) -> list[str]:
    """บรรทัดใต้ [เรื่องของเจ้าของ] (ชิปใหม่จะได้รู้จักผู้ใช้ด้วย ไม่ต้องถามชื่อซ้ำ)"""
    lines, on = [], False
    for line in text.splitlines():
        s = line.strip()
        if re.fullmatch(r"\[(.+?)\]", s):
            on = s == "[เรื่องของเจ้าของ]"
        elif on and s and not s.startswith("#"):
            lines.append(s)
    return lines


def create(new_name: str, role: str = "") -> dict:
    """สร้างชิปใหม่ (เริ่มจากแบบตั้งต้น เปลี่ยนชื่อ/เป็นอะไร แล้วไปแก้นิสัยต่อเองได้) ยังไม่ใส่"""
    new_name = " ".join(str(new_name).split())[:40]
    role = " ".join(str(role).split())[:120]
    if not new_name:
        return {"ok": False, "error": "ใส่ชื่อชิปก่อนนะคะ"}
    CHIPS_DIR.mkdir(exist_ok=True)
    used = {c["id"] for c in chips()}
    n = 1
    while f"chip{n}" in used or (CHIPS_DIR / f"chip{n}").exists():
        n += 1
    cid = f"chip{n}"
    text = DEFAULT_CHIP.replace("[ชื่อ]\nแต้ม\n", f"[ชื่อ]\n{new_name}\n", 1)
    if role:
        text = text.replace("- เพื่อนคู่หูเล่นเกม และผู้ช่วยส่วนตัวที่อยู่บนจอคอม", f"- {role}", 1)
    owner = _owner_lines(read_text())
    if owner:
        text = text.rstrip("\n") + "\n" + "\n".join(owner) + "\n"
    (CHIPS_DIR / cid).mkdir()
    (CHIPS_DIR / cid / "chip.txt").write_text(text, encoding="utf-8")
    return {"ok": True, "id": cid}


def delete(cid: str) -> dict:
    """ลบชิปที่ไม่ได้ใส่อยู่ (ย้ายไปไว้ใน backups ก่อน เผื่อเปลี่ยนใจ)"""
    if cid == active_id():
        return {"ok": False, "error": "ชิปที่ใส่อยู่ลบไม่ได้ สลับไปชิปอื่นก่อนนะคะ"}
    slot = CHIPS_DIR / cid
    if not re.fullmatch(r"chip\d+", cid) or not slot.is_dir():
        return {"ok": False, "error": "ไม่เจอชิปนี้"}
    BACKUP_DIR.mkdir(exist_ok=True)
    shutil.move(str(slot), str(BACKUP_DIR / f"ชิปที่ลบ-{_info((slot / 'chip.txt').read_text(encoding='utf-8'))['name']}-{datetime.now():%Y%m%d-%H%M%S}"))
    return {"ok": True}
