"""ที่อยู่ร่วมกันของโค้ดและข้อมูล ทั้งตอนพัฒนาและหลังติดตั้ง"""

import sys
from pathlib import Path

CODE_DIR = Path(__file__).resolve().parent
# ข้อมูลอยู่ข้าง Demak.exe เสมอ แม้เปิดจากโฟลเดอร์อื่นหรือใช้โค้ดสำรองใน exe
APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else CODE_DIR.parent

# ตัวเชื่อมแยกใบอนุญาตไว้ที่รากต้นฉบับ ชุดแจกเดิมและใหม่เก็บไว้ใต้ app
LOGIN_DIR = APP_DIR / "app" / "chatgpt_login"
if not (LOGIN_DIR / "runtime.mjs").is_file():
    LOGIN_DIR = APP_DIR / "chatgpt_login"
