"""สร้างชิ้นส่วนร่างเดแม็กแบบชั่วคราว (pet/parts/*.png) ไว้ให้เห็นระบบร่างขยับได้ก่อน
เจ้าของจะวาดของจริงเองใน Aseprite แล้ววางทับไฟล์ชื่อเดิม  (รันซ้ำ = เขียนทับด้วยตัวชั่วคราว ระวัง!)
    python tools/make_parts.py          สร้างเฉพาะไฟล์ที่ยังไม่มี
    python tools/make_parts.py --force  เขียนทับทุกไฟล์
"""

import sys
from pathlib import Path

from PIL import Image

W, H = 40, 44
OUT = Path(__file__).resolve().parents[1] / "pet" / "parts"
DARK, OUTL, HEAD, HEAD_HI = (15, 17, 21, 255), (27, 30, 46, 255), (124, 156, 255, 255), (190, 205, 255, 255)
BODY, BODY_DK, BODY_HI = (160, 128, 255, 255), (128, 98, 222, 255), (196, 176, 255, 255)
CYAN, CYAN_DK, WHITE = (127, 240, 255, 255), (60, 150, 175, 255), (240, 252, 255, 255)
YELLOW, PINK, DROP, RED = (255, 207, 90, 255), (255, 140, 185, 255), (150, 215, 255, 255), (255, 90, 90, 255)


def canvas():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def rect(im, x0, y0, x1, y1, c):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            im.putpixel((x, y), c)


def dots(im, pts, c):
    for p in pts:
        im.putpixel(p, c)


def rounded(im, x0, y0, x1, y1, fill, outline, r=2):
    rect(im, x0 + r, y0, x1 - r, y1, outline)
    rect(im, x0, y0 + r, x1, y1 - r, outline)
    rect(im, x0 + 1, y0 + 1, x1 - 1, y1 - 1, outline)
    rect(im, x0 + r, y0 + 1, x1 - r, y1 - 1, fill)
    rect(im, x0 + 1, y0 + r, x1 - 1, y1 - r, fill)


EYES = [(12, 13), (24, 13)]  # มุมซ้ายบนของตาแต่ละข้าง (ตา 4x4)


def eyes(kind):
    im = canvas()
    for ex, ey in EYES:
        if kind == "open":
            rect(im, ex, ey, ex + 3, ey + 3, CYAN)
            dots(im, [(ex + 1, ey + 1)], WHITE)
        elif kind == "blink":
            rect(im, ex, ey + 2, ex + 3, ey + 2, CYAN)
        elif kind == "happy":  # ^ ^
            dots(im, [(ex, ey + 3), (ex + 1, ey + 2), (ex + 2, ey + 2), (ex + 3, ey + 3), (ex + 1, ey + 1), (ex + 2, ey + 1)], CYAN)
        elif kind == "sad":  # ตาตก
            rect(im, ex, ey + 2, ex + 3, ey + 3, CYAN)
            dots(im, [(ex + (0 if ex < 20 else 3), ey + 1)], CYAN)
        elif kind == "surprised":  # ตาโต
            rect(im, ex - 1, ey - 1, ex + 4, ey + 4, CYAN)
            rect(im, ex + 1, ey + 1, ex + 2, ey + 2, DARK)
        elif kind == "thinking":  # มองขึ้นข้างบน
            rect(im, ex + 1, ey - 1, ex + 3, ey + 1, CYAN)
        elif kind == "awkward":  # > <
            if ex < 20:
                dots(im, [(ex, ey), (ex + 1, ey + 1), (ex + 2, ey + 2), (ex + 1, ey + 3), (ex, ey + 4)], CYAN)
            else:
                dots(im, [(ex + 3, ey), (ex + 2, ey + 1), (ex + 1, ey + 2), (ex + 2, ey + 3), (ex + 3, ey + 4)], CYAN)
        elif kind == "angry":  # ตาเฉียง
            rect(im, ex, ey + 1, ex + 3, ey + 3, CYAN)
            dots(im, [(ex + 3, ey + 1)] if ex < 20 else [(ex, ey + 1)], DARK)
            dots(im, [(ex + 2, ey + 1)] if ex < 20 else [(ex + 1, ey + 1)], DARK)
        elif kind == "sleepy":  # ครึ่งหลับ
            rect(im, ex, ey + 2, ex + 3, ey + 3, CYAN_DK)
    return im


def mouth(kind):
    im = canvas()
    if kind == "closed":
        rect(im, 18, 19, 21, 19, CYAN)
    elif kind == "half":
        rect(im, 18, 19, 21, 20, CYAN)
        rect(im, 19, 19, 20, 19, DARK)
    elif kind == "open":
        rect(im, 17, 18, 22, 21, CYAN)
        rect(im, 18, 19, 21, 20, DARK)
    elif kind == "happy":
        dots(im, [(17, 19), (18, 20), (19, 20), (20, 20), (21, 20), (22, 19)], CYAN)
    elif kind == "sad":
        dots(im, [(17, 21), (18, 20), (19, 20), (20, 20), (21, 20), (22, 21)], CYAN)
    elif kind == "surprised":
        rect(im, 19, 19, 21, 21, CYAN)
        dots(im, [(20, 20)], DARK)
    elif kind == "thinking":
        rect(im, 19, 20, 21, 20, CYAN)
    elif kind == "awkward":
        dots(im, [(17, 20), (18, 19), (19, 20), (20, 19), (21, 20), (22, 19)], CYAN)
    elif kind == "angry":
        rect(im, 18, 20, 21, 20, CYAN)
        dots(im, [(17, 21), (22, 21)], CYAN)
    elif kind == "sleepy":
        rect(im, 19, 20, 20, 20, CYAN_DK)
    return im


def extra(kind):
    im = canvas()
    if kind == "happy":  # แก้มแดง
        rect(im, 9, 18, 10, 18, PINK)
        rect(im, 29, 18, 30, 18, PINK)
    elif kind == "awkward":  # เหงื่อตก
        dots(im, [(35, 6), (34, 7), (35, 7), (34, 8), (35, 8), (36, 8), (35, 9)], DROP)
    elif kind == "thinking":  # ...
        dots(im, [(28, 2), (31, 2), (34, 2)], WHITE)
    elif kind == "angry":  # เครื่องหมายโกรธ
        dots(im, [(32, 5), (34, 5), (33, 6), (32, 7), (34, 7)], RED)
    elif kind == "sleepy":  # z
        rect(im, 31, 0, 34, 0, WHITE)
        dots(im, [(33, 1), (32, 2)], WHITE)
        rect(im, 31, 3, 34, 3, WHITE)
    elif kind == "surprised":  # !
        rect(im, 35, 1, 35, 4, YELLOW)
        dots(im, [(35, 6)], YELLOW)
    elif kind == "sad":  # น้ำตา
        dots(im, [(13, 18), (13, 19), (26, 18), (26, 19)], DROP)
    return im


def parts():
    p = {}
    im = canvas()  # เสาอากาศ (อยู่หลังหัว)
    rect(im, 19, 2, 20, 5, OUTL)
    rect(im, 18, 0, 21, 1, YELLOW)
    p["back"] = im

    im = canvas()  # ตัว + ขา
    rounded(im, 10, 27, 29, 38, BODY, OUTL, 2)
    rect(im, 12, 29, 15, 29, BODY_HI)
    rect(im, 12, 37, 27, 37, BODY_DK)
    for lx in (13, 23):
        rect(im, lx, 39, lx + 3, 41, DARK)
        rect(im, lx - (1 if lx < 20 else 0), 42, lx + 3 + (0 if lx < 20 else 1), 43, DARK)
    p["body"] = im

    im = canvas()  # แขนข้างหลัง (ซ้ายของจอ)
    rect(im, 7, 28, 9, 35, OUTL)
    rect(im, 8, 29, 8, 34, BODY_DK)
    p["arm_back"] = im
    im = canvas()  # แขนข้างหน้า (ขวาของจอ)
    rect(im, 30, 28, 32, 35, OUTL)
    rect(im, 31, 29, 31, 34, BODY)
    p["arm_front"] = im

    im = canvas()  # หัว + จอหน้า
    rounded(im, 4, 5, 35, 26, HEAD, OUTL, 3)
    rect(im, 6, 7, 10, 7, HEAD_HI)
    rect(im, 6, 8, 6, 9, HEAD_HI)
    rounded(im, 8, 10, 31, 23, DARK, DARK, 2)
    p["head"] = im

    p["eyes"] = eyes("open")
    p["eyes_blink"] = eyes("blink")
    p["mouth"] = mouth("closed")
    p["mouth_half"] = mouth("half")
    p["mouth_open"] = mouth("open")
    for e in ("happy", "sad", "surprised", "thinking", "awkward", "angry", "sleepy"):
        p[f"eyes_{e}"] = eyes(e)
        p[f"mouth_{e}"] = mouth(e)
        p[f"extra_{e}"] = extra(e)
    return p


if __name__ == "__main__":
    force = "--force" in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    made = 0
    for name, im in parts().items():
        f = OUT / f"{name}.png"
        if force or not f.exists():
            im.save(f)
            made += 1
    print(f"สร้าง {made} ไฟล์ใน {OUT}")
