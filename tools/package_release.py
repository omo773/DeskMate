"""รายการไฟล์ชุดแจก DeskMate ใช้ร่วมกันทั้ง Demak.zip และ update.zip"""

import argparse
import hashlib
import re
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
OUT = ROOT / "release"
NODE_URL = "https://nodejs.org/dist/v24.13.1/win-x64/node.exe"
NODE_SHA256 = "e3be0545990c90995d7bf3a7af5d64af1f2e0fc1bbd9b79c27f7abc1e9676e50"

# ระบุเฉพาะไฟล์โปรแกรม ไม่หยิบสคริปต์ทดลองหรือโฟลเดอร์ข้อมูลของผู้ใช้
MODULES = """
antigravity brain brains chatgpt_account chip demak demak_app demak_paths demak_web
driver engine feedback gametrans gemini_login ocr pet petctl saver scope skills theme
train updater usage voice websearch
""".split()
GODOT = "main.gd main.gd.uid main.tscn project.godot rig.gd live2d_body.gd pose_rig.gd".split()
LOGIN = "LICENSE-OpenAI.txt THIRD_PARTY_NOTICES.md README.md bridge.mjs runtime.mjs windows_secret.ps1".split()
LICENSES = "Node graceful-fs jose openai openai-partial-json openai-qs openai-zod-schema proper-lockfile retry signal-exit".split()


def pet_files():
    """รูปที่ร่างใช้จริง ไม่กวาดรูปส่วนตัวหรือ Live2D จากโฟลเดอร์เดียวกัน"""
    yield from ("blink", "stand", "talk", "walk1", "walk2")
    for part in ("arm_back", "arm_front", "back", "body", "eyes", "eyes_blink", "head", "mouth", "mouth_half", "mouth_open"):
        yield f"parts/{part}"
    for mood in ("angry", "awkward", "happy", "sad", "sleepy", "surprised", "thinking"):
        for part in ("extra", "eyes", "mouth"):
            yield f"parts/{part}_{mood}"
    yield "taem/avatar"
    for pose in ("normal", "happy", "think", "wow", "pout", "shy", "sad", "sleep"):
        for layer in ("under", "over", "mouth", "mouth_half", "mouth_open"):
            yield f"taem/{pose}_{layer}"
        if pose not in ("happy", "sleep"):
            yield f"taem/{pose}_under_blink"
            yield f"taem/{pose}_over_blink"
            for x in (-1, 0, 1):
                for y in (-1, 0, 1):
                    yield f"taem/{pose}_pupils_{x}_{y}"


def source_files():
    """ไฟล์ที่ต้องถึงผู้ใช้ทั้งรายเก่าและรายใหม่ โดยชื่อปลายทางยังเหมือนรุ่น 1.3"""
    version = (APP / "VERSION").read_text(encoding="ascii").strip()
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", version):  # 1.3.10.1 = ปรับปรุงนิดหน่อย (โอม 19 ธ.ค.)
        raise ValueError("ตรวจเลขรุ่นใน app/VERSION")
    extra = {p.stem for p in APP.glob("*.py")} - set(MODULES)
    if extra:
        raise ValueError(f"พบไฟล์ใหม่ใน app ตรวจแล้วเพิ่มใน MODULES หรือย้ายไป tools/tests: {sorted(extra)}")
    files = {f"app/{m}.py": APP / f"{m}.py" for m in MODULES}
    files["app/VERSION"] = APP / "VERSION"
    files["app/demak_web.html"] = page = APP / "demak_web.html"
    includes = re.findall(r"<!--#include web/([\w.-]+\.(?:css|js))-->", page.read_text(encoding="utf-8"))
    if not includes or len(set(includes)) != len(includes) or set(includes) != {
        f.name for f in (APP / "web").iterdir() if f.suffix in {".js", ".css"}
    }:
        raise ValueError("รายชื่อไฟล์ใน app/web กับ #include ใน demak_web.html ไม่ตรงกันหรือซ้ำ")
    for name in includes:
        files[f"app/web/{name}"] = APP / "web" / name
    files["LICENSE"] = ROOT / "LICENSE"
    for name in ("ติดตั้ง.bat", "uninstall.ps1", "อ่านก่อน.txt", "install.ps1"):
        files["app/install.ps1" if name == "install.ps1" else name] = ROOT / "installer" / name
    for name in GODOT:
        files[f"godot/{name}"] = ROOT / "godot" / name
    login = ROOT / "chatgpt_login"
    for name in LOGIN:
        files[f"app/chatgpt_login/{name}"] = login / name
    for name in LICENSES:
        files[f"app/chatgpt_login/licenses/{name}.txt"] = login / "licenses" / f"{name}.txt"
    for name in pet_files():
        files[f"pet/{name}.png"] = ROOT / "pet" / f"{name}.png"
    for name, path in files.items():
        if path.resolve() != path or not path.is_file() or not path.stat().st_size:
            raise ValueError(f"ไฟล์หาย ว่าง หรือเชื่อมไปที่อื่น: {name}")
        if name.endswith(".py"):
            compile(path.read_bytes(), name, "exec")
        if name in ("app/install.ps1", "uninstall.ps1") and not path.read_bytes().startswith(b"\xef\xbb\xbf"):
            raise ValueError(f"{name} ต้องใช้ UTF-8 มี BOM")
    return version, files


def node_exe():
    path = ROOT / "chatgpt_login" / "node.exe"
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        src = path
        if not path.exists():
            print("กำลังดาวน์โหลดตัวรัน Node.js สำหรับเชื่อมบัญชี")
            src = Path(tmp) / "node.exe"
            with urllib.request.urlopen(NODE_URL, timeout=90) as response, src.open("wb") as stream:
                shutil.copyfileobj(response, stream)
        with src.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != NODE_SHA256:
                raise ValueError("ตัวรัน Node.js ไม่ตรงกับรุ่นที่กำหนด")
        if src != path:
            src.replace(path)
    return path


def full_only():
    """ตัวเปิดและตัวรันขนาดใหญ่ ไม่อยู่ในชุดอัปเดตเล็ก"""
    files = {"Demak.exe": ROOT / "dist/Demak.exe", "game_dictionary.txt": ROOT / "installer/dictionary.txt"}
    for folder in ("engine", "engine_gpu"):
        directory = ROOT / folder
        if folder == "engine_gpu" and not directory.exists():
            continue
        files[f"{folder}/llama-server.exe"] = directory / "llama-server.exe"
        for path in directory.iterdir():
            if re.fullmatch(r"(?:ggml|llama|libomp|mtmd)[\w.-]*\.(?:dll|exe)|LICENSE-(?:llama\.cpp\.txt|LLVM-OpenMP)", path.name):
                files[f"{folder}/{path.name}"] = path
    downloads = Path.home() / "Downloads"
    candidates = [p for pattern in ("Godot_v4*_win64.exe", "Godot_v4*/Godot_v4*_win64.exe")
                  for p in downloads.glob(pattern) if p.is_file() and "console" not in p.name]
    godot = ROOT / "godot_engine/Godot.exe"
    if not godot.is_file() and candidates:
        godot = max(candidates, key=lambda p: p.name)
    files["godot_engine/Godot.exe"] = godot
    for name, path in files.items():
        if not path.is_file() or path.resolve() != path or not path.stat().st_size:
            raise ValueError(f"ไม่พบไฟล์สำหรับชุดเต็ม: {name} ตรวจ dist, engine และ Godot 4 ใน Downloads")
    files["app/chatgpt_login/node.exe"] = node_exe()
    return files


def build(shared, full):
    # คำอธิบายธีมมาจากค่าเริ่มต้นในโค้ด ไม่อ่าน theme ของเจ้าของเครื่อง
    sys.path.insert(0, str(APP))
    from theme import README

    OUT.mkdir(exist_ok=True)
    names = ("Demak.zip", "update.zip")
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        stage = Path(tmp)
        with zipfile.ZipFile(stage / names[0], "w", zipfile.ZIP_DEFLATED) as package, \
             zipfile.ZipFile(stage / names[1], "w", zipfile.ZIP_DEFLATED) as update:
            for name, path in sorted(shared.items()):
                data = path.read_bytes()
                package.writestr("Demak/" + name, data)
                update.writestr("Demak/" + name, data)
            package.mkdir("Demak/notes/")
            package.writestr("Demak/theme/อ่านก่อน.txt", README.encode("utf-8"))
            for name, path in sorted(full.items()):
                package.write(path, "Demak/" + name)
        for name in names:
            with zipfile.ZipFile(stage / name) as archive:
                if broken := archive.testzip():
                    raise ValueError(f"ไฟล์เสียใน {name}: {broken}")
        # เก็บชุดเดิมไว้จนตรวจครบทั้งคู่ ไม่ล้าง release และคืน ZIP เดิมหากเปลี่ยนได้แค่ไฟล์เดียว
        replaced = []
        try:
            for name in names:
                if (OUT / name).exists():
                    (OUT / name).rename(stage / (name + ".old"))
                replaced.append(name)
                (stage / name).replace(OUT / name)
        except OSError:
            for name in reversed(replaced):
                old = stage / (name + ".old")
                if old.exists():
                    old.replace(OUT / name)
                else:
                    (OUT / name).unlink(missing_ok=True)
            raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    version, files = source_files()
    print(f"DeskMate {version} ตรวจต้นฉบับผ่าน {len(files)} ไฟล์")
    if not args.check:
        build(files, full_only())
        print("สร้าง release/Demak.zip และ release/update.zip แล้ว")
        print("ถ้าเปลี่ยนตัวเปิดหรือตัวรัน ให้เผยแพร่เฉพาะ Demak.zip")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, SyntaxError, zipfile.BadZipFile) as error:
        sys.exit(f"ทำชุดแจกไม่สำเร็จ: {error}")
