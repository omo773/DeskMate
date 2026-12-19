# DeskMate — "แต้ม" ผู้ช่วย AI ส่วนตัวบนหน้าจอ

DeskMate คือแอปผู้ช่วย AI บน Windows มีตัวละคร **แต้ม** เดินอยู่บนหน้าจอ คุยได้ จำได้ ช่วยแปลเกมได้
แจกฟรี โอเพนซอร์ส (MIT)

DeskMate is a free, open-source desktop AI companion for Windows. A character called **Taem** lives on your screen, chats with you, remembers you, and translates games.

## ทำอะไรได้
- 💬 คุย + จำเรื่องของคุณ · หัวใจคือ **ชิป** (ตัวตนของแต้ม) สลับได้หลายชิป แต่ละชิปจำแชทของตัวเอง
- 🧠 เลือกใช้สมองในตัว (Qwen3.5 ผ่าน llama.cpp) หรือเชื่อม Claude Code, Codex และ Antigravity ด้วยบัญชีของตัวเอง
- 🎮 แปลเกม (อ่านข้อความบนจอแล้วแปลไทย) · 📒 สมุดโน้ต · 🌐 ค้นเน็ต · 🎓 โหมดครู · 👁️ อ่านจอ · 🖱️ ช่วยทำบนจอ
- 🔊 เสียงพูด · ร่างบนจอด้วย Godot

## ลงใช้
ดาวน์โหลด `Demak.zip` จาก [รุ่นล่าสุด](https://github.com/omo773/DeskMate/releases/latest) → แตก ZIP ทั้งหมด → ดับเบิลคลิก `ติดตั้ง.bat`
(หรือดับเบิลคลิก `Demak.exe` ในโฟลเดอร์ก็ใช้ได้เลย)

## อยากแก้ส่วนไหน

เริ่มจาก [สรุปเดแม็ก](สรุปเดแม็ก.md) แล้วเปิดเฉพาะส่วนที่จะเปลี่ยน

| งาน | เริ่มที่ |
| --- | --- |
| จัดหน้าแชท เปลี่ยนสีหรือปุ่ม | [โครงหน้า](app/demak_web.html) และ [ไฟล์หน้าจอ](app/web/) |
| แก้การคุย เลือกสมองหรือชิป | [การคุย](app/demak.py) · [สมอง](app/brains.py) · [ชิป](app/chip.py) |
| แปลเกมและอ่านจอ | [แปลเกม](app/gametrans.py) · [สโคป](app/scope.py) · [อ่านตัวหนังสือ](app/ocr.py) |
| แก้ท่าของแต้ม | [แบบร่าง](drafts/taem-poses.html) · [เครื่องมือ](tools/) · [ร่างบนจอ](godot/) · [รูป](pet/taem/) |
| ติดตั้งและอัปเดต | [ตัวติดตั้ง](installer/) · [ตัวอัปเดต](app/updater.py) · [เลขรุ่น](app/VERSION) |
| ตรวจงานก่อนแจก | [วิธีทดสอบและสร้างชุดแจก](docs/การอัปเดต.md) · [ประวัติรุ่น](เวอร์ชัน.md) |

แก้ไฟล์ใน `app/` แล้วเปิด `Demak.exe` ในโฟลเดอร์งานใหม่ได้เลย ถ้ามี Python และไลบรารีครบให้ใช้ `python launcher.py` ได้เช่นกัน ทางลัดบนเดสก์ท็อปเปิดตัวที่ติดตั้งไว้แยกต่างหาก

## License
MIT — ยกเว้นโฟลเดอร์ `chatgpt_login/` (สัญญาอนุญาตของ OpenAI แบบไม่ใช้เชิงพาณิชย์) ดู `LICENSE`
Built with Qwen3.5 (Apache 2.0), llama.cpp (MIT), Godot Engine (MIT).
