# ตัดตัวละคร "แต้ม" (SVG ของ Astra) เป็นรูปชิ้นส่วนขนาดเท่ากันทุกรูป ให้ร่าง Godot (rig.gd) ใช้
import subprocess, sys, pathlib, re
SRC = pathlib.Path(sys.argv[1]); OUT = pathlib.Path(sys.argv[2]); WORK = pathlib.Path(sys.argv[3])
OUT.mkdir(parents=True, exist_ok=True); WORK.mkdir(parents=True, exist_ok=True)
lines = SRC.read_text(encoding="utf-8").splitlines()
lib = "\n".join(lines[121:382])  # <svg class="library"> ... </svg>
# หัวเปล่า: เอาตา คิ้ว ปาก แว่น ออกจากกลุ่ม head (จะวาดแยกเป็นชิ้น)
m = re.search(r'<g id="head">.*?\n  </g>', lib, re.S)
head = m.group(0).replace('<g id="head">', '<g id="head-base">')
for u in ['<use href="#eyes-open"/><use href="#eyes-closed"/>', '<use href="#brows"/>',
          '<use href="#mouths"/><use href="#mouth-rest"/>', '<use href="#glasses"/>']:
    assert u in head, u
    head = head.replace(u, "")
lib = lib.replace("</svg>", head + "\n</svg>") if lib.rstrip().endswith("</svg>") else sys.exit("lib?")
MOOD = {"": "", "happy": "--normal:0;--happy:1", "thinking": "--normal:0;--think:1",
        "surprised": "--normal:0;--wow:1", "awkward": "--normal:0;--shy:1"}
TILT = 'transform="rotate(3 250 327)"'
def face(inner, mood=""):  # ของบนหน้า เอียงตามหัว
    return f'<g {TILT} style="{MOOD[mood]}">{inner}</g>'
def eyes(mood, closed=False):
    e = '<use href="#eyes-closed"/>' if closed else '<use href="#eyes-open"/>'
    # ตา คิ้ว แว่น ผมหน้า และแขนถือดินสอ (อยู่หน้าหัว) รวมเป็นชั้นเดียวกัน
    return face(e + '<use href="#brows"/><use href="#glasses"/><use href="#hair-front"/>', mood) + '<use href="#arm-left"/>'
PARTS = {
    "back": f'<use href="#hair-back" {TILT}/>',
    "body": '<use href="#body"/><use href="#arm-right"/>',
    "head": f'<use href="#head-base" {TILT}/>',
    "eyes": eyes(""), "eyes_blink": eyes("", True), "eyes_sleepy": eyes("", True),
    "eyes_happy": eyes("happy"), "eyes_thinking": eyes("thinking"),
    "eyes_surprised": eyes("surprised"), "eyes_awkward": eyes("awkward"), "eyes_angry": eyes("awkward"),
    "mouth": face('<use href="#mouth-rest"/>'),
    "mouth_half": face('<use href="#mouth-smile"/>'), "mouth_open": face('<use href="#mouth-laugh"/>', "happy"),
    "mouth_happy": face('<use href="#mouth-rest"/>', "happy"), "mouth_thinking": face('<use href="#mouth-rest"/>', "thinking"),
    "mouth_surprised": face('<use href="#mouth-rest"/>', "surprised"), "mouth_awkward": face('<use href="#mouth-rest"/>', "awkward"),
    "mouth_angry": face('<use href="#mouth-rest"/>', "awkward"),
}
CSS = """html,body{margin:0;background:transparent;overflow:hidden}
.library{position:absolute;width:0;height:0}
.normal{opacity:var(--normal,1)}.joy{opacity:var(--happy,0)}.ponder{opacity:var(--think,0)}
.surprise{opacity:var(--wow,0)}.pout{opacity:var(--shy,0)}"""
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
W, H = 1000, 1084
for name, inner in PARTS.items():
    page = WORK / f"{name}.html"
    page.write_text(f"""<!doctype html><meta charset="utf-8"><style>{CSS}</style>{lib}
<svg width="{W}" height="{H}" viewBox="0 0 500 542" style="display:block"><g stroke="#211620" stroke-width="6.5"
 stroke-linejoin="round" stroke-linecap="round" clip-path="url(#waist)">{inner}</g></svg>""", encoding="utf-8")
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--default-background-color=00000000",
                    f"--window-size={W},{H}", "--force-device-scale-factor=1", f"--screenshot={OUT / (name + '.png')}",
                    page.as_uri()], capture_output=True, timeout=60)
    print(name, (OUT / (name + ".png")).stat().st_size)
