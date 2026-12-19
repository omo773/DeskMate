"""ตัดแต้ม 8 ท่า (drafts/taem-poses.html ของ Codex) เป็นรูปชั้น ๆ ให้ร่าง Godot (godot/pose_rig.gd) ใช้

ใช้: python tools/make_taem_poses.py            (ผลลัพธ์อยู่ใน pet/taem)
วาดทุกชั้นลงหน้าเดียวเป็นตาราง แล้วให้ Edge ถ่ายรูปครั้งเดียว แล้วตัดเป็นชิ้น
ชั้นของแต่ละท่า: under (ตัว หัว ตาขาว) · pupils_X_Y (ตาดำ มองไปทาง X,Y = -1/0/1) · over (เปลือกตา คิ้ว แว่น ผมหน้า แขน)
under_blink / over_blink (ตอนกะพริบ) · mouth / mouth_half / mouth_open (ปากปกติ / พูดเบา / พูดดัง)
"""
import json, pathlib, re, subprocess, sys, tempfile
from PIL import Image

APP = pathlib.Path(__file__).resolve().parents[1]
SRC = APP / "drafts" / "taem-poses.html"
OUT = APP / "pet" / "taem"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
CW, CH, COLS = 600, 604, 10          # ขนาดแต่ละรูป (viewBox -24 -10 548 552)
GAZE = (9, 6)                         # มองไปข้าง ๆ ได้กี่หน่วย (แนวนอน, แนวตั้ง)
NO_HANDS = ["normal"]                 # ท่าที่ไม่โชว์มือ (โอมขอ 18 ธ.ค.: ยืนเฉย ๆ ไม่ต้องมีมือ)

lines = SRC.read_text(encoding="utf-8").splitlines()
lib = "\n".join(lines[85:389])        # <svg class="library"> ... </svg>
script = "\n".join(lines[471:543])    # arm() poses wrist() sleeve() eyes() draw()
assert "function draw" in script and lib.lstrip().startswith("<svg"), "ไฟล์ของ Codex เปลี่ยนไป ต้องแก้เลขบรรทัด"

page = f"""<!doctype html><meta charset="utf-8"><style>
html,body{{margin:0;background:transparent;overflow:hidden}} svg{{display:block}}
.library{{position:absolute;width:1px;height:1px;overflow:hidden}}
.cell{{position:absolute;width:{CW}px;height:{CH}px;visibility:hidden}}</style>
{lib}<div id="grid"></div><script>{script}
const G = {json.dumps(GAZE)}, NO_HANDS = {json.dumps(NO_HANDS)}, cells = [];
for (const key of Object.keys(poses)) {{
  const looks = !!poses[key].look;
  const layers = ["under", "over", "mouth", "mouth_half", "mouth_open"];
  if (looks) {{
    layers.push("under_blink", "over_blink");
    for (const y of [-1, 0, 1]) for (const x of [-1, 0, 1]) layers.push(`pupils_${{x}}_${{y}}`);
  }}
  for (const layer of layers) cells.push([key, layer]);
}}
const grid = document.getElementById("grid");
cells.forEach(([key, layer], i) => {{
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "cell"); svg.setAttribute("viewBox", "-24 -10 548 552");
  svg.style.left = (i % {COLS}) * {CW} + "px"; svg.style.top = Math.floor(i / {COLS}) * {CH} + "px";
  svg.innerHTML = draw(key);
  grid.appendChild(svg);
  const face = svg.querySelector(".face"), q = s => [...svg.querySelectorAll(s)];
  const href = h => q(`use[href="${{h}}"]`);
  const open = svg.querySelector(".open");
  const whites = open ? [open.firstElementChild] : [], lid = open ? [open.lastElementChild] : [];
  const flatEyes = [...face.children].filter(e => ["#grin", "#closed"].includes(e.getAttribute("href")) && !e.classList.contains("blink"));
  const under = [...q(".back"), ...href("#body"), ...href("#shoulders"), ...href("#head"), ...href("#blush")];
  const hands = NO_HANDS.includes(key) ? [] : [...q(".left"), ...q(".right")];
  const over = [...q(".brows"), ...href("#glasses"), ...href("#hair-front"), ...href("#tears"), ...flatEyes, ...hands, ...q(".accent")];
  let show = [];
  if (layer === "under") show = [...under, ...whites];
  else if (layer === "under_blink") show = under;
  else if (layer === "over") show = [...over, ...lid];
  else if (layer === "over_blink") {{ show = [...over, ...q(".blink")]; q(".blink").forEach(b => b.setAttribute("opacity", 1)); }}
  else if (layer.startsWith("mouth")) {{
    const m = svg.querySelector(".mouth");
    if (layer === "mouth_half") m.setAttribute("href", "#mouth-wow");
    if (layer === "mouth_open") m.setAttribute("href", "#mouth-happy");
    show = [m];
  }} else if (layer.startsWith("pupils")) {{
    const [, x, y] = layer.split("_").map(Number), look = poses[key].look;
    const g = svg.querySelector(".gaze");
    g.setAttribute("transform", `translate(${{look[0] + x * G[0]}} ${{look[1] + y * G[1]}})`);
    show = [g];
  }}
  show.forEach(e => e.style.visibility = "visible");
}});
document.title = JSON.stringify(cells);
</script>"""

work = pathlib.Path(tempfile.mkdtemp(prefix="taem_"))
(work / "grid.html").write_text(page, encoding="utf-8")
# จำนวนช่อง: รันสคริปต์เดียวกันใน Python ไม่ได้ เลยนับจากรายชื่อท่าในไฟล์
keys = re.findall(r"^\s{4}(\w+): \{ name:", script, re.M)
looks = {k for k in keys if re.search(rf"^\s{{4}}{k}: \{{[^\n]*look:", script, re.M)}
cells = []
for k in keys:
    layers = ["under", "over", "mouth", "mouth_half", "mouth_open"]
    if k in looks:
        layers += ["under_blink", "over_blink"] + [f"pupils_{x}_{y}" for y in (-1, 0, 1) for x in (-1, 0, 1)]
    cells += [(k, l) for l in layers]
rows = (len(cells) + COLS - 1) // COLS
shot = work / "grid.png"
subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--default-background-color=00000000",
                f"--window-size={COLS * CW},{rows * CH}", "--force-device-scale-factor=1",
                "--virtual-time-budget=3000", f"--screenshot={shot}", (work / "grid.html").as_uri()],
               capture_output=True, timeout=180)
grid = Image.open(shot).convert("RGBA")
OUT.mkdir(parents=True, exist_ok=True)
for old in OUT.glob("*.png"):
    old.unlink()
for i, (k, l) in enumerate(cells):
    x, y = (i % COLS) * CW, (i // COLS) * CH
    grid.crop((x, y, x + CW, y + CH)).save(OUT / f"{k}_{l}.png", optimize=True)
# รูปหน้าไว้โชว์ในแอป
face = Image.new("RGBA", (CW, CH))
for l in ("under", "pupils_0_0", "over", "mouth"):
    face.alpha_composite(Image.open(OUT / f"normal_{l}.png"))
face.crop((80, 0, 520, 440)).resize((192, 192), Image.LANCZOS).save(OUT / "avatar.png")
print(len(cells), "ชิ้น ท่า:", keys, "มองตามได้:", sorted(looks))
