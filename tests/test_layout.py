"""ตรวจตำแหน่งข้อมูลและเปิดหน้าแอปในเครื่องด้วยข้อมูลจำลองเท่านั้น"""
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import package_release as release


class LayoutTest(unittest.TestCase):
    def test_sources(self):
        _, files = release.source_files()
        self.assertTrue(set(release.APP.glob("*.py")).issubset(files.values()))
        self.assertEqual(files["app/install.ps1"], ROOT / "installer/install.ps1")
        for path in ("build_app.ps1", "make_release.ps1", "make_installer.ps1"):
            self.assertTrue((ROOT / path).read_bytes().startswith(b"\xef\xbb\xbf"), path)

    def test_failed_package_keeps_previous_zips(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(release, "OUT", Path(tmp)):
            archives = [Path(tmp) / name for name in ("Demak.zip", "update.zip")]
            for path in archives:
                path.write_bytes(b"previous")
            with self.assertRaises(FileNotFoundError):
                release.build({}, {"Demak.exe": Path(tmp) / "missing"})
            for path in archives:
                self.assertEqual(path.read_bytes(), b"previous")

    @unittest.skipUnless(sys.platform == "win32", "แอปใช้ Windows")
    def test_runtime(self):
        _, files = release.source_files()
        for mode in ("source", "installed"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory(prefix="แต้ม ") as tmp:
                base = Path(tmp)
                if mode == "source":
                    shutil.copyfile(ROOT / "launcher.py", base / "launcher.py")
                for name, src in files.items():
                    if mode == "source" and name == "app/install.ps1":
                        continue
                    if mode == "source" and name.startswith("app/chatgpt_login/"):
                        name = name.removeprefix("app/")
                    dest = base / name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(src, dest)
                (base / "Demak.exe").touch()
                (base / "demak_settings.json").write_text('{"update_check":false}', encoding="utf-8")
                # แยกโปรเซสเพื่อไม่ให้โมดูลที่โหลดแล้วชี้กลับไปยังโฟลเดอร์จริง
                subprocess.run([sys.executable, "-B", "-c",
                                "from test_layout import probe; probe(" + repr(mode) + ")"],
                               env={**os.environ, "PYTHONPATH": str(ROOT / "tests")},
                               cwd=base, check=True, timeout=60)


def probe(mode):
    base = Path.cwd()
    os.environ.pop("DEMAK_UPDATE_DIR", None)
    if mode == "installed":
        sys.path.insert(0, str(ROOT))
        sys.frozen = True
        sys.executable = str(base / "Demak.exe")
    import launcher
    assert launcher.CODE_DIR == base / "app"
    # ตรวจตัวเปิดโดยไม่เรียกหน้าต่าง ปุ่มลัด หรือสมองจริง
    with patch.dict(sys.modules, {"demak_app": unittest.mock.Mock()}):
        launcher.main()
        sys.modules["demak_app"].main.assert_called_once()
    import demak_app
    assert Path(demak_app.__file__).parent == base / "app"
    import antigravity, chatgpt_account, chip, demak, demak_web, feedback, gemini_login, petctl, updater

    assert all(m.APP_DIR == base for m in (antigravity, chip, demak, feedback, petctl, updater))
    assert chip.CHIP_FILE.is_file() and not (base / "app/demak_chip.txt").exists()
    assert chatgpt_account.HELPER.is_file() and chatgpt_account.NODE == gemini_login.NODE
    assert bool(updater.can_update()) == (mode == "source")
    assert updater.newer("2.0", "1.3.10") and not updater.newer("1.3.9", "1.3.10")

    with ThreadingHTTPServer(("127.0.0.1", 0), demak_web.Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            def get(path):
                conn = http.client.HTTPConnection(*server.server_address, timeout=5)
                try:
                    conn.request("GET", path)
                    response = conn.getresponse()
                    assert response.status == 200, path
                    return response.read()
                finally:
                    conn.close()
            page = get("/")
            assert page == get("/?mini=1") and b"<!--#include" not in page and b"function showUpd" in page
            def post(path, data):
                conn = http.client.HTTPConnection(*server.server_address, timeout=5)
                try:
                    conn.request("POST", path, json.dumps(data),
                                 {"Origin": f"http://127.0.0.1:{server.server_port}", "Content-Type": "application/json"})
                    response = conn.getresponse()
                    assert response.status == 200, path
                    return json.loads(response.read())
                finally:
                    conn.close()
            with patch.object(demak_web.brains, "ready", return_value=False):
                assert b"usageButton" in page and b"quotaAsk" in page
                assert json.loads(get("/usage/pending")) == {}
                assert not post("/usage/decide", {"id": "stale", "allow": True})["ok"]
                for mode_auto in (True, False):
                    assert post("/usage/switch", {"automatic": mode_auto})["automatic"] is mode_auto
                    meter = json.loads(get("/usage"))
                    assert meter["automatic"] is mode_auto and len(meter["providers"]) == 4
            for closed in (True, False):
                assert post("/side", {"closed": closed})["ok"]
                assert demak.load_settings()["side_closed"] is closed
                assert (b'<body class="side-closed">' in get("/")) == closed
            assert get("/avatar.png").startswith(b"\x89PNG")
            assert json.loads(get("/update"))["version"] == (base / "app/VERSION").read_text().strip()
        finally:
            server.shutdown()


if __name__ == "__main__":
    unittest.main()
