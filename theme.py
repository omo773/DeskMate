"""ธีมหน้าแชทของเดแม็ก — แต่งเองได้ในโฟลเดอร์ theme ไม่ต้องแก้โค้ด ไม่ต้องสร้างแอปใหม่

theme/
  สี.txt          เปลี่ยนสีและฟอนต์
  avatar.png      รูปหน้าเดแม็กตรงหัวแชท (ใช้ .jpg/.gif ก็ได้)
  background.png  รูปพื้นหลังแชท (ใช้ .jpg/.gif ก็ได้)
  custom.css      (สำหรับคนเขียน CSS เป็น) ใส่ CSS เพิ่มได้ตามใจ
"""

import re

from chip import APP_DIR

THEME_DIR = APP_DIR / "theme"
COLORS_FILE = THEME_DIR / "สี.txt"
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}

# ชื่อในไฟล์ -> ตัวแปรสีในหน้าแชท
KEYS = {
    "สีหลัก": "--accent",
    "สีพื้นหลัง": "--bg",
    "สีแถบและกล่อง": "--panel",
    "สีเส้นขอบ": "--line",
    "สีตัวอักษร": "--text",
    "สีตัวอักษรจาง": "--muted",
    "สีข้อความของฉัน": "--me",
}

OLD_DEFAULT_COLORS = """# สีและฟอนต์ของหน้าแชทเดแม็ก
# แก้เลขสีหลังเครื่องหมาย = แล้วบันทึก จากนั้นปิด-เปิดหน้าต่างแชทใหม่ (หรือกด F5 ในหน้าแชท)
# หาเลขสีได้จาก Aseprite (ช่องเลือกสี จะมีเลขแบบ #f2a971) หรือค้นเว็บ "color picker"
# บรรทัดที่ขึ้นต้นด้วย # คือคำอธิบาย  ลบบรรทัดไหนทิ้ง = ใช้สีเดิมของแอป

สีหลัก = #7c9cff
สีพื้นหลัง = #0f1115
สีแถบและกล่อง = #171a21
สีเส้นขอบ = #262b36
สีตัวอักษร = #e8eaf0
สีตัวอักษรจาง = #8b93a7
สีข้อความของฉัน = #2a3350

# ฟอนต์ (ต้องเป็นฟอนต์ที่มีในเครื่อง)  ขนาดตัวอักษรเป็นพิกเซล
ฟอนต์ = Leelawadee UI
ขนาดตัวอักษร = 16
"""

DEFAULT_COLORS = """# สีและฟอนต์ของหน้าแชทเดแม็ก
# แก้เลขสีหลังเครื่องหมาย = แล้วบันทึก จากนั้นปิด-เปิดหน้าต่างแชทใหม่ (หรือกด F5 ในหน้าแชท)
# หาเลขสีได้จาก Aseprite (ช่องเลือกสี จะมีเลขแบบ #f2a971) หรือค้นเว็บ "color picker"
# บรรทัดที่ขึ้นต้นด้วย # คือคำอธิบาย  ลบบรรทัดไหนทิ้ง = ใช้สีเดิมของแอป

สีหลัก = #f2a971
สีพื้นหลัง = #1d1916
สีแถบและกล่อง = #26211d
สีเส้นขอบ = #3a322b
สีตัวอักษร = #f4ebe0
สีตัวอักษรจาง = #a8998b
สีข้อความของฉัน = #4a3a2d

# ฟอนต์ (ต้องเป็นฟอนต์ที่มีในเครื่อง)  ขนาดตัวอักษรเป็นพิกเซล
ฟอนต์ = Leelawadee UI
ขนาดตัวอักษร = 16
"""

README = """วิธีแต่งหน้าแชทเดแม็ก
=====================

1) เปลี่ยนสี / ฟอนต์
   เปิดไฟล์ "สี.txt" ด้วย Notepad แก้เลขสี แล้วบันทึก

2) รูปหน้าเดแม็ก (วงกลมมุมซ้ายบน)
   วางรูปชื่อ avatar.png ไว้ในโฟลเดอร์นี้ (หรือ avatar.jpg / avatar.gif)
   รูปสี่เหลี่ยมจัตุรัสสวยที่สุด จะถูกตัดเป็นวงกลมให้เอง

3) รูปพื้นหลังแชท
   วางรูปชื่อ background.png ไว้ในโฟลเดอร์นี้ (หรือ .jpg / .gif)
   ถ้ารูปสว่าง ตัวหนังสืออาจอ่านยาก ลองทำรูปให้มืดลงใน Aseprite ก่อน

4) สำหรับคนเขียน CSS เป็น
   ไฟล์ custom.css ในโฟลเดอร์นี้จะถูกใส่ต่อท้ายหน้าแชท แก้อะไรก็ได้

แก้เสร็จแล้ว: ปิด-เปิดหน้าต่างแชทใหม่ หรือคลิกในหน้าแชทแล้วกด F5
อยากกลับไปหน้าตาเดิม: ลบไฟล์ที่ใส่ไว้ทิ้ง (ลบ "สี.txt" แล้วแอปจะสร้างอันเดิมให้ใหม่)

* รูปเดแม็กตัวเดิน อยู่คนละโฟลเดอร์ คือโฟลเดอร์ pet
"""

COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,8}|[a-zA-Z]{3,20}|rgba?\([\d\s.,%]+\)")
FONT_RE = re.compile(r"[\w\s\-'\",]+")


def _settings(text: str) -> list:
    """เฉพาะบรรทัดตั้งค่า (ไม่นับคำอธิบาย ช่องว่าง หรือการขึ้นบรรทัดแบบ Windows)"""
    return [ln.replace(" ", "") for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]


def ensure() -> None:
    THEME_DIR.mkdir(exist_ok=True)
    # ไม่มีไฟล์ หรือยังเป็นสีชุดเดิม (โทนน้ำเงิน) ที่ไม่เคยแก้: ใช้สีชุดใหม่ (โทนอุ่น cozy)
    if not COLORS_FILE.exists() or _settings(COLORS_FILE.read_text(encoding="utf-8")) == _settings(OLD_DEFAULT_COLORS):
        COLORS_FILE.write_text(DEFAULT_COLORS, encoding="utf-8")
    readme = THEME_DIR / "อ่านก่อน.txt"
    if not readme.exists():
        readme.write_text(README, encoding="utf-8")


def find_image(stem: str):
    for ext in IMAGE_TYPES:
        p = THEME_DIR / f"{stem}{ext}"
        if p.is_file():
            return p
    return None


def image_file(name: str):
    """ไฟล์รูปในโฟลเดอร์ theme ที่ขอได้ (กันไม่ให้ขอไฟล์นอกโฟลเดอร์)"""
    p = THEME_DIR / name
    if "/" in name or "\\" in name or ".." in name or p.suffix.lower() not in IMAGE_TYPES or not p.is_file():
        return None, None
    return p, IMAGE_TYPES[p.suffix.lower()]


def css() -> str:
    """สร้าง CSS จากโฟลเดอร์ theme (แอปเรียกใหม่ทุกครั้งที่เปิดหน้าแชท)"""
    ensure()
    vars_, rules = [], []
    text = COLORS_FILE.read_text(encoding="utf-8")
    # ยังเป็นสีตั้งต้นที่แอปสร้างให้ (ไม่เคยแก้เอง) = ไม่ใส่สีทับ ให้สีธีมที่เลือกในแอป (⚙️ สีของแอป) ทำงาน (19 ธ.ค.)
    untouched = _settings(text) == _settings(DEFAULT_COLORS)
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = (s.strip() for s in line.partition("="))
        if key in KEYS and COLOR_RE.fullmatch(value) and not untouched:
            vars_.append(f"{KEYS[key]}: {value};")
        elif key == "ฟอนต์" and FONT_RE.fullmatch(value):
            rules.append(f'body, textarea, input, button {{ font-family: "{value.strip(chr(34))}", "Leelawadee UI", sans-serif; }}')
        elif key == "ขนาดตัวอักษร" and value.isdigit() and 10 <= int(value) <= 32:
            rules.append(f"body {{ font-size: {value}px; }}")

    out = [f":root {{ {' '.join(vars_)} }}"] if vars_ else []
    out += rules
    if (av := find_image("avatar")):
        out.append(f'.avatar {{ background: url("/theme/{av.name}") center / cover no-repeat; color: transparent; }}')
    if (bg := find_image("background")):
        out.append(f'#log {{ background: url("/theme/{bg.name}") center / cover no-repeat fixed; }}')
    custom = THEME_DIR / "custom.css"
    if custom.is_file():
        out.append(custom.read_text(encoding="utf-8"))
    return "\n".join(out)
