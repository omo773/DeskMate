# ตัวเชื่อมบัญชี ChatGPT ของเดแม็ก

runtime.mjs รวม bridge.mjs กับ Sign in with ChatGPT DevKit ของ OpenAI รุ่น commit 0a36fef และไลบรารีที่ใช้ไว้ในไฟล์เดียว ต้องมี Node.js 22 ขึ้นไป และ windows_secret.ps1 อยู่ข้างกัน เดแม็กมองหา node.exe ในโฟลเดอร์นี้ก่อน แล้วจึงหา Node ใน PATH

ข้อมูลบัญชีเก็บด้วย Windows DPAPI ภายใต้บัญชี Windows ของผู้ใช้ ที่ %LOCALAPPDATA%\Demak\chatgpt หน้าต่างเดแม็กได้รับเฉพาะสถานะและชื่อบัญชี ไม่ได้รับรหัสผ่านหรือข้อมูลลับ การเชื่อมนี้รับข้อความ การดูภาพยังต้องเลือกสมองที่รองรับภาพ

สำหรับสร้าง runtime.mjs ใหม่ ให้เตรียม DevKit ที่ commit ข้างต้นใน .siwc-inspect ติดตั้ง dependencies ของ packages/local แล้วสร้าง dist ของแพ็กเกจ จากนั้นใช้ esbuild รวม bridge.mjs ด้วยรูปแบบ ESM สำหรับ Node โดยเพิ่ม createRequire จาก node:module ไว้ต้นไฟล์ ตัวรวมที่ทดสอบคือ esbuild 0.28.2 ส่วน dependencies ใน runtime ได้แก่ OpenAI 7.77.0, jose 6.3.1, proper-lockfile 4.1.2, graceful-fs 4.2.12, retry 0.12.0 และ signal-exit 3.0.7

ชุด DevKit ใช้สัญญาอนุญาตสำหรับงานไม่ใช่เชิงพาณิชย์ ดู LICENSE-OpenAI.txt และใบอนุญาตไลบรารีใน licenses ก่อนแจกจ่าย
