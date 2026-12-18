# ทำ "ชุดแจก" เดแม็ก: เดแม็กตัวใหม่เอี่ยม ไม่มีชิป ความจำ โน้ต หรือการตั้งค่าของเจ้าของเครื่องนี้
# รัน:  powershell -ExecutionPolicy Bypass -File .\make_release.ps1
# ได้ไฟล์ release\Demak.zip เอาไปแจกได้เลย (ต้องสร้างแอปด้วย build_app.ps1 ก่อน)
# หมายเหตุ: ไฟล์นี้ต้องบันทึกแบบ UTF-8 with BOM ไม่งั้น PowerShell อ่านภาษาไทยไม่ออก
Set-Location $PSScriptRoot
$ErrorActionPreference = "Stop"

$out = Join-Path $PSScriptRoot "release\Demak"
if (Test-Path "release") { cmd /c rmdir /s /q "release" }
New-Item -ItemType Directory -Force $out, "$out\godot", "$out\pet", "$out\notes", "$out\theme" | Out-Null

# 1) ตัวโปรแกรม + ตัวรันสมอง (ไฟล์สมองไม่ใส่ เพราะใหญ่ 3.4 GB เดแม็กจะโหลดเองตอนเปิดครั้งแรก)
Copy-Item dist\Demak.exe $out
if (-not (Test-Path "engine\llama-server.exe")) { Write-Host "หยุด: ไม่มีโฟลเดอร์ engine (ตัวรันสมอง)"; exit 1 }
Copy-Item engine "$out\engine" -Recurse
# 1.5) โค้ดเดแม็ก (Demak.exe อ่านโค้ดจากโฟลเดอร์ app ทุกครั้งที่เปิด คนที่ได้ไปแก้เองได้ ไม่ต้องสร้างแอปใหม่)
New-Item -ItemType Directory -Force "$out\app" | Out-Null
Get-ChildItem *.py -Exclude "make_*.py", "launcher.py" | Copy-Item -Destination "$out\app"
Copy-Item demak_web.html "$out\app"
$node = "chatgpt_login\node.exe"
$nodeHash = "E3BE0545990C90995D7BF3A7AF5D64AF1F2E0FC1BBD9B79C27F7ABC1E9676E50"
if (-not (Test-Path $node)) {
    Write-Host "กำลังโหลดตัวรันสำหรับล็อกอิน ChatGPT จาก Node.js"
    Invoke-WebRequest -Uri "https://nodejs.org/dist/v24.13.1/win-x64/node.exe" -OutFile "$node.download"
    if ((Get-FileHash "$node.download" -Algorithm SHA256).Hash -ne $nodeHash) {
        Remove-Item -LiteralPath "$node.download"
        throw "ตัวรันที่ดาวน์โหลดมาไม่ตรงกับต้นฉบับ"
    }
    Move-Item -LiteralPath "$node.download" -Destination $node
}
if ((Get-FileHash $node -Algorithm SHA256).Hash -ne $nodeHash) { throw "ตัวรันล็อกอินไม่ตรงกับรุ่นที่ตรวจสอบ" }
Copy-Item chatgpt_login "$out\app\chatgpt_login" -Recurse
if (-not (Test-Path "$out\app\demak_app.py")) { Write-Host "หยุด: ก๊อปโค้ดไม่ครบ"; exit 1 }
# 2) ร่าง Godot (ไม่เอาตำแหน่งที่วางไว้ของเครื่องนี้)
foreach ($f in "main.gd", "main.gd.uid", "main.tscn", "project.godot", "rig.gd", "live2d_body.gd") { Copy-Item "godot\$f" "$out\godot" }
foreach ($f in "rig.gd.uid", "live2d_body.gd.uid") { if (Test-Path "godot\$f") { Copy-Item "godot\$f" "$out\godot" } }
# 3) รูปตัวเดิน + ชิ้นส่วนร่างขยับได้
Copy-Item pet\*.png, pet\อ่านก่อน.txt "$out\pet"
New-Item -ItemType Directory -Force "$out\pet\parts" | Out-Null
Copy-Item pet\parts\*.png, pet\parts\อ่านก่อน.txt "$out\pet\parts"
# แต้มเป็นชิ้นส่วนที่แจกได้ แยกจากไฟล์ Live2D
if (Test-Path "pet\taem") {
    New-Item -ItemType Directory -Force "$out\pet\taem" | Out-Null
    Get-ChildItem "pet\taem\*.png" -File | Where-Object { $_.Name -ne "avatar.png" } | Copy-Item -Destination "$out\pet\taem"
}
# 4) ธีม: แค่คำอธิบาย (สีเริ่มต้นแอปสร้างให้เอง ไม่เอารูป/สีที่เจ้าของแต่งไว้)
Copy-Item theme\อ่านก่อน.txt "$out\theme"
# 5) พจนานุกรมเกมแบบตัวอย่าง
@"
# พจนานุกรมเกมของเดแม็ก — บรรทัดละคำ:  คำอังกฤษ = คำไทยที่อยากให้แปล
# บรรทัดที่ขึ้นต้นด้วย # คือคำอธิบาย เดแม็กไม่อ่าน
Health Potion = ยาเพิ่มเลือด
Mana Potion = ยาเพิ่มมานา
Quest = เควสต์
"@ | Out-File "$out\game_dictionary.txt" -Encoding utf8
# 6) คำแนะนำสำหรับคนที่ได้รับ
@"
เดแม็ก — ผู้ช่วย AI ส่วนตัว (แจกฟรี)
=====================================

วิธีเริ่ม
1) แตกไฟล์ zip ไว้ที่ไหนก็ได้ (เช่น เอกสาร\Demak) อย่าเปิดจากในไฟล์ zip ตรง ๆ
2) ดับเบิลคลิก Demak.exe
3) เดแม็กจะถามชื่อเล่นของคุณ แล้วเริ่มคุยได้เลย

ความจำ โน้ต และตัวตนของเดแม็ก เก็บอยู่ในโฟลเดอร์นี้ทั้งหมด ไม่ส่งไปไหน
อยากย้ายเครื่อง: กดปุ่ม 🔌 แล้วกด 📦 สำรองชิป

สมอง (ตัวคิด)
- เปิดครั้งแรก เดแม็กจะโหลดสมองเอง ประมาณ 3.4 GB (ต้องต่อเน็ตครั้งนี้ครั้งเดียว)
  ปิดแอประหว่างโหลดได้ เปิดใหม่จะโหลดต่อจากเดิม
- โหลดเสร็จแล้ว ใช้ได้เลยโดยไม่ต้องต่อเน็ต ไม่ต้องติดตั้งอะไรเพิ่ม
- เครื่องควรมีแรม 8 GB ขึ้นไป (สมองใช้แรมประมาณ 4 GB)
- มีบัญชี Claude ของตัวเอง ก็เลือกใช้ Claude ได้ในหน้า 🧩

ของที่ใช้ทำเดแม็ก (แจกต่อได้ฟรี)
- สมอง: Qwen3.5 4B ของ Qwen (สัญญาอนุญาต Apache 2.0)
- ตัวรันสมอง: llama.cpp (สัญญาอนุญาต MIT ดูไฟล์ใน engine)

อยากแก้หรือเพิ่มความสามารถเอง: โค้ดของเดแม็กอยู่ในโฟลเดอร์ app แก้แล้วปิด-เปิดเดแม็กใหม่ได้เลย

ร่างเดินบนจอ: ถ้ามีโปรแกรม Godot 4 ในเครื่อง จะได้ร่าง Godot ถ้าไม่มี จะใช้ตัวเดินแบบธรรมดาแทน
"@ | Out-File "$out\อ่านก่อน.txt" -Encoding utf8

# ตรวจซ้ำ: ห้ามมีไฟล์ส่วนตัวหลุดไป
$personal = "demak_chip*", "demak_memory*", "demak_notes*", "demak_settings*", "demak_feedback*",
            "demak_secrets*", "demak_port*", "place.cfg", ".pid", "*.zip", "avatar.*", "background.*", "สี.txt", "สรุป*", "*.gguf", "*.part",
            "*Cubism*", "*.moc3", "*.model3.json", "demak_log*"  # Live2D: ปลั๊กอิน/ตัวเครื่องยนต์/โมเดลตัวอย่าง ห้ามแจกต่อ
$leak = Get-ChildItem $out -Recurse -Force -Include $personal
if ($leak) { Write-Host "หยุด: มีไฟล์ส่วนตัวหลุดเข้าไป:"; $leak.FullName; exit 1 }
if ((Get-FileHash dist\Demak.exe).Hash -ne (Get-FileHash "$out\Demak.exe").Hash) { Write-Host "หยุด: ก๊อป Demak.exe ไม่ครบ"; exit 1 }

Compress-Archive -Path $out -DestinationPath "release\Demak.zip" -Force
$mb = [math]::Round((Get-Item "release\Demak.zip").Length / 1MB, 1)
Write-Host "เสร็จแล้ว: release\Demak.zip ($mb MB) ไม่มีไฟล์ส่วนตัว"
