"""ลองตัวติดตั้งจริงในโฟลเดอร์จำลอง ใช้ไฟล์ที่ถูกล็อกแทนการทำดิสก์เต็ม"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(sys.platform == "win32", "Windows installer")
class RollbackTest(unittest.TestCase):
    def test_locked_file_then_retry(self):
        with tempfile.TemporaryDirectory(prefix="ทดสอบคืนรุ่น ") as folder:
            src, dest = Path(folder)/"src", Path(folder)/"dst"
            for name in ("app/demak_app.py", "app/demak_web.py", "app/demak_web.html", "app/demak_paths.py",
                         "app/updater.py", "app/chip.py", "app/brains.py", "app/demak.py", "godot/main.gd",
                         "pet/taem/normal_under.png", "app/VERSION", "Demak.exe"):
                for path, data in ((src, b"new"), (dest, b"old")):
                    (path/name).parent.mkdir(parents=True, exist_ok=True)
                    (path/name).write_bytes(data)
            (src/"app/VERSION").write_bytes(b"1.4")
            (src/"app/added.py").touch()
            (dest/"demak_notes.json").write_bytes(b"private")
            script = src/"app/install.ps1"
            shutil.copyfile(ROOT/"installer/install.ps1", script)
            cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script,
                   "-Dir", dest, "-NoRun", "-NoRegister", "-Update", "-Quiet"]
            def snapshot():
                return {p.relative_to(dest):p.read_bytes() for p in dest.rglob("*") if p.is_file()}
            before = snapshot()
            # VERSION มาเป็นไฟล์สุดท้าย ล็อกไว้เพื่อบังคับให้ย้อนทุกไฟล์ที่เพิ่งแทน
            with (dest/"app/VERSION").open("rb"):
                result = subprocess.run(cmd, capture_output=True, timeout=60)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(snapshot(), before, result.stdout)
            subprocess.run(cmd, check=True, timeout=60)
            self.assertEqual((dest/"app/VERSION").read_bytes(), b"1.4")
            self.assertTrue((dest/"app/added.py").exists())
            self.assertFalse(list(dest.rglob("*.bak")))
            self.assertEqual((dest/"demak_notes.json").read_bytes(), b"private")
