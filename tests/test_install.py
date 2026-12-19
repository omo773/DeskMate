"""หลังทำชุดแจก รัน python tests/test_install.py บน Windows"""
import hashlib
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path


RELEASE = Path(__file__).resolve().parents[1] / "release"
FULL, UPDATE = RELEASE / "Demak.zip", RELEASE / "update.zip"
FULL_DIRS = {"engine", "engine_gpu", "godot_engine", "theme", "notes"}
FULL_FILES = {"Demak.exe", "game_dictionary.txt", "app/chatgpt_login/node.exe"}
PRIVATE = {"chips", "backups", "chat_images", "models", "gemini_cli", "antigravity",
           "live2d", "gd_cubism", "drafts", "tests", "__pycache__", ".git"}


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").digest()


@unittest.skipUnless(sys.platform == "win32", "ใช้ตัวติดตั้ง Windows")
@unittest.skipUnless(FULL.is_file() and UPDATE.is_file(), "ทำชุดแจกทั้งสองไฟล์ก่อน")
class InstallTest(unittest.TestCase):
    def unpack(self, archive, dest):
        names, seen = set(), set()
        with zipfile.ZipFile(archive) as package:
            for item in package.infolist():
                path = item.filename.replace("\\", "/").rstrip("/")
                parts = path.split("/")
                self.assertEqual(parts[0], "Demak", path)
                self.assertFalse(any(not p or p.endswith((".", " ")) or ":" in p for p in parts), path)
                self.assertNotIn(path.casefold(), seen)
                seen.add(path.casefold())
                self.assertFalse(PRIVATE.intersection(path.casefold().split("/")), path)
                if item.is_dir():
                    continue
                name = "/".join(parts[1:])
                lower = name.casefold()
                self.assertNotRegex(lower, r"(^|/)(demak_.*\.(json|txt)|taem_train\.jsonl|"
                                    r"place\.cfg|\.pid|\.env.*|oauth_creds\.json|google_accounts\.json|"
                                    r"agy\.exe|[^/]*cubism[^/]*|[^/]+\.(gguf|moc3|model3\.json|zip|part|tmp))$")
                if lower.startswith(("notes/", "theme/")):
                    self.assertEqual(lower, "theme/อ่านก่อน.txt")
                names.add(name)
            package.extractall(dest)
        return dest / "Demak", names

    def test_install_and_update(self):
        with tempfile.TemporaryDirectory(prefix="DeskMate ทดสอบ ") as tmp:
            base = Path(tmp)
            full, files = self.unpack(FULL, base / "ชุดเต็ม")
            update, changed = self.unpack(UPDATE, base / "ชุดเล็ก")
            required = FULL_FILES | {"app/VERSION", "app/install.ps1", "app/demak_app.py",
                                     "app/demak_web.html", "app/updater.py", "app/web/8-update.js",
                                     "engine/llama-server.exe", "godot_engine/Godot.exe",
                                     "pet/taem/normal_under.png", "ติดตั้ง.bat", "uninstall.ps1"}
            self.assertFalse(required - files, required - files)
            self.assertEqual(digest(full / "app/VERSION"), digest(RELEASE.parent / "app/VERSION"))
            self.assertEqual(changed, {p for p in files - FULL_FILES if p.split("/")[0] not in FULL_DIRS})
            for name in changed:
                self.assertEqual(digest(update / name), digest(full / name), name)

            target, links = base / "แอป", base / "ทางลัด"

            def install(src, *flags, success=True):
                result = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
                                "-File", src / "app/install.ps1", "-Dir", target, "-Links", links,
                                "-NoRegister", "-NoRun", "-Quiet", *flags],
                               cwd=base, check=success, timeout=180)
                if not success:
                    self.assertNotEqual(result.returncode, 0)

            install(full)
            self.assertTrue((links / "DeskMate.lnk").is_file())
            for name in files:
                self.assertEqual(digest(target / name), digest(full / name), name)

            # จำลองข้อมูลของผู้ใช้และรุ่นเก่า เพื่อจับกรณีอัปเดตแล้วไม่ได้เขียนไฟล์จริง
            saved = ("demak_chip.txt", "demak_settings.json", "notes/บทเรียน.txt",
                     "models/test.gguf", "game_dictionary.txt")
            for name in saved:
                file = target / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(b"personal-test-data")
            (target / "app/VERSION").write_bytes(b"0.0.0")
            (target / "app/demak_app.py").write_bytes(b"# old")
            install(update, "-Update")
            for name in saved:
                self.assertEqual((target / name).read_bytes(), b"personal-test-data", name)
            for name in files - set(saved):
                self.assertEqual(digest(target / name), digest(full / name), name)

            # ไม่ติดตั้งทับต้นฉบับ และไม่พาข้อมูลจากชุดที่เคยเปิดแบบพกพาไปทับปลายทาง
            (target / "launcher.py").touch()
            install(update, "-Update", success=False)
            (target / "launcher.py").unlink()
            (full / "demak_chip.txt").write_bytes(b"portable")
            install(full, success=False)
            self.assertEqual((target / "demak_chip.txt").read_bytes(), b"personal-test-data")


if __name__ == "__main__":
    unittest.main()
