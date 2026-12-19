"""วาดไอคอนเดแม็ก: วงกลมไล่สีฟ้า-ม่วง กับตัว "ด" ตรงกลาง -> demak.ico / demak.png"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
S = 1024  # วาดใหญ่แล้วค่อยย่อ จะได้ขอบเนียน
C1, C2 = (124, 156, 255), (179, 140, 255)  # สีเดียวกับหน้าแชท

# ไล่สีแนวทแยง
grad = Image.new("RGB", (S, S))
px = grad.load()
for y in range(S):
    for x in range(S):
        t = (x + y) / (2 * (S - 1))
        px[x, y] = tuple(round(a + (b - a) * t) for a, b in zip(C1, C2))

mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).ellipse((24, 24, S - 24, S - 24), fill=255)

img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
img.paste(grad, (0, 0), mask)

font = ImageFont.truetype(r"C:\Windows\Fonts\leelawdb.ttf", 1000)
d = ImageDraw.Draw(img)
# จัดตัวอักษรให้อยู่กลางวงกลมพอดี โดยวัดจากขอบจริงของตัว "ด"
l, t, r, b = d.textbbox((0, 0), "ด", font=font)
d.text(((S - (r - l)) / 2 - l, (S - (b - t)) / 2 - t), "ด", font=font, fill=(15, 17, 21))

img.resize((256, 256), Image.LANCZOS).save(OUT / "demak.png")
img.save(OUT / "demak.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("saved demak.ico, demak.png")
