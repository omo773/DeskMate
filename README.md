# DeskMate — "แต้ม" ผู้ช่วย AI ส่วนตัวบนหน้าจอ

DeskMate คือแอปผู้ช่วย AI บน Windows มีตัวละคร **แต้ม** เดินอยู่บนหน้าจอ คุยได้ จำได้ ช่วยแปลเกมได้
แจกฟรี โอเพนซอร์ส (MIT)

DeskMate is a free, open-source desktop AI companion for Windows. A character called **Taem** lives on your screen, chats with you, remembers you, and translates games.

## ทำอะไรได้
- 💬 คุย + จำเรื่องของคุณ · หัวใจคือ **ชิป** (ตัวตนของแต้ม) สลับได้หลายชิป แต่ละชิปจำแชทของตัวเอง
- 🧠 สมองเลือกได้: สมองในตัว (Qwen3.5 ฟรี ออฟไลน์ ผ่าน llama.cpp) หรือ Claude / ChatGPT (ใช้แพ็กเกจรายเดือนของตัวเอง)
- 🎮 แปลเกม (อ่านข้อความบนจอแล้วแปลไทย) · 📒 สมุดโน้ต · 🌐 ค้นเน็ต · 🎓 โหมดครู · 👁️ อ่านจอ · 🖱️ ช่วยทำบนจอ
- 🔊 เสียงพูด · ร่างบนจอด้วย Godot

## ลงใช้
ดาวน์โหลดชุดแจกจาก Releases → แตก zip → ดับเบิลคลิก `ติดตั้ง.bat`
(หรือดับเบิลคลิก `Demak.exe` ในโฟลเดอร์ก็ใช้ได้เลย)

## สำหรับคนที่อยากแก้โค้ด
- อ่าน `สรุปเดแม็ก.md` ก่อน (ภาษาไทย อธิบายทุกส่วน)
- โค้ดเป็น Python (`demak.py`, `demak_web.py`, `brains.py`, `chip.py` ...) + หน้าแอป `demak_web.html` + ร่าง Godot ใน `godot/`
- สร้างตัวรัน: `build_app.ps1` · สร้างชุดแจก: `make_release.ps1`

## License
MIT — ยกเว้นโฟลเดอร์ `chatgpt_login/` (สัญญาอนุญาตของ OpenAI แบบไม่ใช้เชิงพาณิชย์) ดู `LICENSE`
Built with Qwen3.5 (Apache 2.0), llama.cpp (MIT), Godot Engine (MIT).
