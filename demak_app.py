"""เดแม็กแบบแอป — เปิดหน้าต่างแชท พร้อมเรียกเดแม็กตัวเดินออกมาเดินบนจอ

รันจากโค้ด:   python demak_app.py
หรือใช้ Demak.exe ที่สร้างจาก build_app.ps1
  Demak.exe          = หน้าต่างแชท (+ ตัวเดิน ถ้าเปิดไว้)
  Demak.exe --pet    = เฉพาะตัวเดิน (ปุ่ม 🤖 ในแอปใช้คำสั่งนี้)
  Demak.exe --scope  = 🎯 สโคปแปลเกม (Ctrl+Alt+S ในแอปใช้คำสั่งนี้)
"""

import ctypes
import sys
import threading
from http.server import ThreadingHTTPServer


def bring_to_front(title: str) -> None:
    u = ctypes.windll.user32
    hwnd = u.FindWindowW(None, title)
    if hwnd:
        u.ShowWindow(hwnd, 9)  # SW_RESTORE
        u.SetForegroundWindow(hwnd)


def hotkey_loop(keys: dict) -> None:
    """ปุ่มลัดที่ใช้ได้ทั้งเครื่อง (แม้กำลังเล่นเกม)  keys = {"T": ฟังก์ชัน, ...} กดพร้อม Ctrl+Alt"""
    from ctypes import wintypes

    u32 = ctypes.windll.user32
    MOD_ALT, MOD_CONTROL, MOD_NOREPEAT, WM_HOTKEY = 0x1, 0x2, 0x4000, 0x0312
    actions = {}
    for i, (key, fn) in enumerate(keys.items(), 1):
        if u32.RegisterHotKey(None, i, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord(key)):
            actions[i] = fn  # ถ้ามีโปรแกรมอื่นจองปุ่มนั้นไปแล้ว ก็ข้ามไป
    msg = wintypes.MSG()
    while actions and u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        if msg.message == WM_HOTKEY and msg.wParam in actions:
            threading.Thread(target=actions[msg.wParam], daemon=True).start()


def toggle_body() -> None:
    """Ctrl+Alt+D: เรียกร่างเดแม็กออกมา / เก็บกลับ (จำไว้สำหรับครั้งหน้าด้วย)"""
    import petctl
    from demak import save_setting

    if petctl.is_running():
        petctl.stop()
        save_setting("pet", False)
    else:
        petctl.start()
        save_setting("pet", True)


def chat_main() -> None:
    import webview

    import petctl
    from demak import APP_DIR, NAME, load_settings

    PORT_FILE = APP_DIR / "demak_port.txt"
    from demak_web import Handler

    # เปิดหน้าต่างแชทได้ทีละหน้าต่าง ถ้าเปิดอยู่แล้วก็แค่ดึงขึ้นมาข้างหน้า
    k32 = ctypes.windll.kernel32
    k32.CreateMutexW.restype = ctypes.c_void_p
    mutex = k32.CreateMutexW(None, False, "Local\\DemakChat")
    if k32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        bring_to_front(NAME)
        return

    # port 0 = ให้ Windows เลือก port ว่างให้เอง จะได้ไม่ชนกับโปรแกรมอื่น
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    # บอกร่างอื่น (เช่น เดแม็กใน Godot) ว่าคุยกับสมองได้ที่ port ไหน
    PORT_FILE.write_text(str(port), encoding="utf-8")

    if load_settings().get("pet", True):  # ค่าเริ่มต้น: ให้ตัวเดินออกมาด้วย
        petctl.start()
    threading.Thread(target=petctl.keep_godot_off_taskbar, daemon=True).start()
    import demak_web

    threading.Thread(target=hotkey_loop, args=({"T": demak_web.start_translation, "D": toggle_body, "S": demak_web.toggle_scope},), daemon=True).start()

    window = webview.create_window(
        NAME,
        f"http://127.0.0.1:{port}/",
        width=480,
        height=760,
        min_size=(360, 480),
        background_color="#0f1115",
    )
    # 💬 กล่องแชทแบบ Messenger ข้างร่าง: ซ่อนไว้ก่อน คลิกที่ร่างแล้วค่อยโผล่ข้างตัว
    mini = webview.create_window(
        f"{NAME} แชท",
        f"http://127.0.0.1:{port}/?mini=1",
        width=360,
        height=480,
        frameless=True,
        easy_drag=False,
        on_top=True,
        hidden=True,
        background_color="#1d1916",
    )
    demak_web.MINI["window"] = mini
    demak_web.MINI["main"] = window
    # ความสามารถ 👁️ อ่านจอ: ย่อหน้าต่างแชทลงก่อนถ่ายจอ แล้วค่อยเอากลับมา
    import skills

    skills.WINDOW_HOOKS["hide"] = window.minimize
    skills.WINDOW_HOOKS["show"] = window.restore
    window.events.closed += lambda: mini.destroy()  # ปิดแอปหลัก = ปิดกล่องแชทด้วย
    allow_mic()
    webview.start()  # รอจนกว่าจะปิดหน้าต่าง (ตัวเดินยังเดินต่อได้ เก็บจากเมนูคลิกขวาของมัน)
    # ปลดป้าย "เปิดอยู่" ทันทีที่หน้าต่างปิด ระหว่างที่โปรแกรมเก็บกวาดไฟล์ชั่วคราว
    # ผู้ใช้จะได้เปิดเดแม็กใหม่ได้เลย ไม่ต้องรอ
    k32.CloseHandle(ctypes.c_void_p(mutex))
    PORT_FILE.unlink(missing_ok=True)
    server.shutdown()


def allow_mic() -> None:
    """🎤 ให้หน้าแชทของเดแม็กเอง (127.0.0.1) ใช้ไมค์ได้เลย ไม่ต้องเด้งถามทุกครั้ง (ที่อื่นยังถามตามปกติ)"""
    try:
        from webview.platforms import edgechromium
        from Microsoft.Web.WebView2.Core import CoreWebView2PermissionKind, CoreWebView2PermissionState

        def on_permission(sender, args):
            if (args.PermissionKind == CoreWebView2PermissionKind.Microphone
                    and str(args.Uri).startswith("http://127.0.0.1:")):
                args.State = CoreWebView2PermissionState.Allow

        ready = edgechromium.EdgeChrome.on_webview_ready

        def on_ready(self, sender, args):
            ready(self, sender, args)
            if args.IsSuccess:
                sender.CoreWebView2.PermissionRequested += on_permission

        edgechromium.EdgeChrome.on_webview_ready = on_ready
    except Exception as e:  # ไม่ได้ก็แค่เด้งถามอนุญาตไมค์ตามปกติ
        print("allow_mic:", e)


def main() -> None:
    if "--pet" in sys.argv:
        import pet

        pet.main()
    elif "--scope" in sys.argv:
        import scope

        scope.main()
    else:
        chat_main()


if __name__ == "__main__":
    main()
