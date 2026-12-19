# ทำ "ชุดแจก" DeskMate: DeskMate ตัวใหม่เอี่ยม ไม่มีชิป ความจำ โน้ต หรือการตั้งค่าของเจ้าของเครื่องนี้
# รัน:  powershell -ExecutionPolicy Bypass -File .\make_release.ps1
# ได้ไฟล์ release\Demak.zip เอาไปแจกได้เลย (ต้องสร้างแอปด้วย build_app.ps1 ก่อน)
# หมายเหตุ: ไฟล์นี้ต้องบันทึกแบบ UTF-8 with BOM ไม่งั้น PowerShell อ่านภาษาไทยไม่ออก
Set-Location $PSScriptRoot
$ErrorActionPreference = "Stop"

$out = Join-Path $PSScriptRoot "release\Demak"
if (Test-Path "release") { cmd /c rmdir /s /q "release" }
New-Item -ItemType Directory -Force $out, "$out\godot", "$out\pet", "$out\notes", "$out\theme" | Out-Null

# 1) ตัวโปรแกรม + ตัวรันสมอง (ไฟล์สมองไม่ใส่ เพราะใหญ่ 3.4 GB DeskMate จะโหลดเองตอนเปิดครั้งแรก)
Copy-Item dist\Demak.exe $out
if (-not (Test-Path "engine\llama-server.exe")) { Write-Host "หยุด: ไม่มีโฟลเดอร์ engine (ตัวรันสมอง)"; exit 1 }
Copy-Item engine "$out\engine" -Recurse
if (Test-Path "engine_gpu\llama-server.exe") { Copy-Item engine_gpu "$out\engine_gpu" -Recurse }  # ตัวรันแบบใช้การ์ดจอ (Vulkan) พังแล้วแอปถอยไปใช้ engine เอง
# 1.5) โค้ด DeskMate (Demak.exe อ่านโค้ดจากโฟลเดอร์ app ทุกครั้งที่เปิด คนที่ได้ไปแก้เองได้ ไม่ต้องสร้างแอปใหม่)
New-Item -ItemType Directory -Force "$out\app" | Out-Null
Get-ChildItem *.py -Exclude "make_*.py", "launcher.py", "installer.py" | Copy-Item -Destination "$out\app"
Copy-Item demak_web.html "$out\app"
Copy-Item web "$out\app" -Recurse  # ชิ้นส่วนหน้าแอป (19 ธ.ค. แยกจาก demak_web.html)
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
# ตัวติดตั้งแบบสคริปต์ (19 ธ.ค. พี่โอมลงด้วย .exe ไม่ได้): แตก zip → ดับเบิลคลิก ติดตั้ง.bat
Copy-Item install.ps1 "$out\app"
Copy-Item uninstall.ps1, "ติดตั้ง.bat" $out
# 2) ร่าง Godot (ไม่เอาตำแหน่งที่วางไว้ของเครื่องนี้)
foreach ($f in "main.gd", "main.gd.uid", "main.tscn", "project.godot", "rig.gd", "live2d_body.gd", "pose_rig.gd") { Copy-Item "godot\$f" "$out\godot" }
foreach ($f in "rig.gd.uid", "live2d_body.gd.uid", "pose_rig.gd.uid") { if (Test-Path "godot\$f") { Copy-Item "godot\$f" "$out\godot" } }
# 2.5) โปรแกรม Godot (MIT แจกต่อได้) มากับ DeskMate เลย คนที่ได้ไปไม่ต้องลงเอง จะได้ร่างแต้มทันที
$godot = Get-ChildItem "$env:USERPROFILE\Downloads\Godot_v4*_win64.exe", "$env:USERPROFILE\Downloads\Godot_v4*\Godot_v4*_win64.exe" -ErrorAction SilentlyContinue |
  Where-Object { -not $_.PSIsContainer -and $_.Name -notlike "*console*" } | Sort-Object Name -Descending | Select-Object -First 1
if (-not $godot) { Write-Host "หยุด: ไม่เจอโปรแกรม Godot 4 ในโฟลเดอร์ Downloads"; exit 1 }
New-Item -ItemType Directory -Force "$out\godot_engine" | Out-Null
Copy-Item $godot.FullName "$out\godot_engine\Godot.exe"
# 3) รูปตัวเดิน + ชิ้นส่วนร่างขยับได้
Copy-Item pet\*.png "$out\pet"  # รูปสำรอง (คำอธิบายตัวเดินแบบเดิมไม่แจกแล้ว)
New-Item -ItemType Directory -Force "$out\pet\parts" | Out-Null
Copy-Item pet\parts\*.png "$out\pet\parts"
# 3.5) ตัวละคร "แต้ม" (วาดเอง แจกได้) = ร่างเริ่มต้นของชุดแจก เพราะเหมา (Live2D) แจกต่อไม่ได้
New-Item -ItemType Directory -Force "$out\pet\taem" | Out-Null
Copy-Item pet\taem\*.png "$out\pet\taem"
if (-not (Test-Path "$out\pet\taem\normal_under.png")) { Write-Host "หยุด: ก๊อปร่างแต้มไม่ครบ"; exit 1 }
# 4) ธีม: แค่คำอธิบาย (สีเริ่มต้นแอปสร้างให้เอง ไม่เอารูป/สีที่เจ้าของแต่งไว้)
Copy-Item theme\อ่านก่อน.txt "$out\theme"
# 5) พจนานุกรมเกมแบบตัวอย่าง
@"
# พจนานุกรมเกมของ DeskMate — บรรทัดละคำ:  คำอังกฤษ = คำไทยที่อยากให้แปล
# บรรทัดที่ขึ้นต้นด้วย # คือคำอธิบาย DeskMate ไม่อ่าน
Health Potion = ยาเพิ่มเลือด
Mana Potion = ยาเพิ่มมานา
Quest = เควสต์
"@ | Out-File "$out\game_dictionary.txt" -Encoding utf8
# 6) คำแนะนำสำหรับคนที่ได้รับ (18 ธ.ค.: เขียนใหม่ตามแอปตอนนี้ + บอกว่าโฟลเดอร์ไหนทำอะไร)
@"
DeskMate — ผู้ช่วย AI ส่วนตัว "แต้ม" (แจกฟรี)
==========================================

วิธีติดตั้ง (ถ้าได้มาเป็นไฟล์ Demak.zip)
- คลิกขวาที่ Demak.zip → "แตกไฟล์ทั้งหมด" (Extract All) → เปิดโฟลเดอร์ที่ได้
- ดับเบิลคลิก ติดตั้ง.bat → รอประมาณ 1 นาที → ได้ทางลัด DeskMate บนหน้าจอ
  (ถ้า Windows ขึ้นจอฟ้าเตือน กด "ข้อมูลเพิ่มเติม" / More info → "เรียกใช้" / Run anyway)
- เสร็จแล้วลบโฟลเดอร์ที่แตกไว้ได้ · ไม่อยากติดตั้ง ก็ดับเบิลคลิก Demak.exe ในโฟลเดอร์นี้ใช้ได้เลย

วิธีเริ่ม
1) ดับเบิลคลิก DeskMate บนหน้าจอ (หรือ Demak.exe ในโฟลเดอร์นี้)
2) แต้มจะถามชื่อเล่นของคุณ แล้วเริ่มคุยได้เลย
3) เปิดครั้งแรกแอปจะโหลดสมองในตัวให้เอง ประมาณ 3.4 GB (ต้องต่อเน็ตครั้งนี้ครั้งเดียว)
   ปิดแอประหว่างโหลดได้ เปิดใหม่จะโหลดต่อจากเดิม · เครื่องควรมีแรม 8 GB ขึ้นไป

สมอง (ตัวคิดของแต้ม) เลือกได้ที่ปุ่ม 🧩
- สมองในตัว: ฟรี ไม่ต้องต่อเน็ต แต่ช้า ใช้คุยได้ + 🎮 แปลเกม
- Claude หรือ ChatGPT (ต้องมีแพ็กเกจรายเดือนของตัวเอง): เร็วและฉลาดกว่า
  ได้สกิลครบ 🌐 ค้นเน็ต 🎓 โหมดครู 👁️ อ่านจอ 🖱️ ให้ช่วยทำบนจอ
  วิธีเชื่อมทีละขั้น อยู่ในหน้า 🧩 (กด "วิธีทำทีละขั้น")

หัวใจของแต้ม = ชิป 🔌
- ชิปคือสิ่งที่ทำให้แต้มรู้ว่าแต้มคือใคร: ชื่อ นิสัย กฎ และเรื่องที่แต้มรู้เกี่ยวกับคุณ
- สมอง (ตัวคิด) กับร่างบนจอ เปลี่ยนได้ แต่ชิปไม่เปลี่ยน
  จะสลับไปใช้สมองไหน แต้มก็ยังเป็นแต้มคนเดิม จำคุณได้เหมือนเดิม
- แก้ชิปเองได้ที่ ⚙️ → 🔌 ชิปตัวตน (เช่น เล่าเรื่องของคุณให้แต้มรู้ เปลี่ยนนิสัย เพิ่มกฎ)
- มีได้หลายชิป: กดปุ่ม 🔌 บนหัวแอป เลือกชิปเพื่อสลับ แล้วตัวละครจะแนะนำตัว
  สร้างชิปใหม่ (เช่น ครูสอนทำเกม): ปุ่ม 🔌 → ＋ สร้าง / แก้ชิป
  แต่ละชิปจำแชทของตัวเอง สลับกลับมาแชทเดิมก็ยังอยู่
- ชิป ความจำ และโน้ต เก็บในเครื่องนี้เท่านั้น ไม่ส่งไปไหน
- สำรองชิปไว้ได้: ⚙️ → 🔌 → 📦 สำรองชิป (ได้ไฟล์ .zip เอาไปเก็บใน OneDrive หรือแฟลชไดรฟ์)

โฟลเดอร์ไหนทำอะไร (ไม่ต้องแตะก็ได้)
- Demak.exe        ตัวเปิดแอป
- app              โค้ดของแอป (แก้แล้วปิด-เปิดแอปใหม่ก็มีผล)
- engine, engine_gpu   ตัวรันสมองในตัว (llama.cpp)
- models           ไฟล์สมองในตัว (โหลดมาเองตอนเปิดครั้งแรก)
- godot, godot_engine  ร่างของแต้มบนจอ (โปรแกรม Godot)
- pet              รูปตัวแต้ม
- theme            แต่งสี/รูปหน้าแชทเองได้ (ดู อ่านก่อน.txt ข้างใน)
- notes            โน้ตที่จดไว้
- chat_images      รูปที่แนบในแชท
- game_dictionary.txt  คำแปลเกมที่อยากกำหนดเอง (คำอังกฤษ = คำไทย)
- ไฟล์ demak_....  ความจำ นิสัยแต้ม การตั้งค่า (แอปสร้างเอง อย่าลบ ไม่งั้นแต้มลืม)
- ติดตั้ง.bat       ตัวติดตั้ง (ก๊อปแอปลงเครื่อง + ทำทางลัด)
- uninstall.ps1    ตัวลบแอป (ลบจาก "แอป" ในการตั้งค่า Windows ก็ได้)

ของที่ใช้ทำ DeskMate (แจกต่อได้ฟรี)
- สมองในตัว: Qwen3.5 ของ Qwen (สัญญาอนุญาต Apache 2.0)
- ตัวรันสมอง: llama.cpp (สัญญาอนุญาต MIT ดูไฟล์ใน engine)
- ร่างบนจอ: Godot Engine (สัญญาอนุญาต MIT) อยู่ในโฟลเดอร์ godot_engine
"@ | Out-File "$out\อ่านก่อน.txt" -Encoding utf8

# ตรวจซ้ำ: ห้ามมีไฟล์ส่วนตัวหลุดไป
$personal = "demak_chip*", "chips", "demak_memory*", "demak_notes*", "demak_settings*", "demak_feedback*",
            "demak_secrets*", "chat_images", "taem_train*", "demak_port*", "place.cfg", ".pid", "*.zip", "avatar.*", "background.*", "สี.txt", "สรุป*", "*.gguf", "*.part",
            "*Cubism*", "*.moc3", "*.model3.json", "demak_log*",
            "demak_*.json", "demak_*.tmp", "oauth_creds.json", "google_accounts.json", "gemini-credentials*", "agy.exe"  # ข้อมูลผู้ใช้ทุกอย่างของแอปชื่อ demak_*.json (สโคป มิเตอร์โทเคน คำแปลที่จำไว้ ฯลฯ) — ชุดแจกไม่มีสักไฟล์  # Live2D: ปลั๊กอิน/ตัวเครื่องยนต์/โมเดลตัวอย่าง ห้ามแจกต่อ
$leak = Get-ChildItem $out -Recurse -Force -Include $personal |
  Where-Object { $_.FullName -notlike "*\pet\taem\avatar.png" }  # รูปหน้าแต้ม ไม่ใช่รูปส่วนตัว
if ($leak) { Write-Host "หยุด: มีไฟล์ส่วนตัวหลุดเข้าไป:"; $leak.FullName; exit 1 }
if ((Get-FileHash dist\Demak.exe).Hash -ne (Get-FileHash "$out\Demak.exe").Hash) { Write-Host "หยุด: ก๊อป Demak.exe ไม่ครบ"; exit 1 }

Compress-Archive -Path $out -DestinationPath "release\Demak.zip" -Force
$mb = [math]::Round((Get-Item "release\Demak.zip").Length / 1MB, 1)
Write-Host "เสร็จแล้ว: release\Demak.zip ($mb MB) ไม่มีไฟล์ส่วนตัว"

# 🔔 ชุดอัปเดตเล็ก (รุ่น 1.3): เฉพาะโค้ดและรูป ไม่มี Demak.exe / ตัวรันสมอง / Godot / node.exe (ไม่กี่ MB)
# แอปที่ติดตั้งแล้วโหลดไฟล์นี้ไปอัปเดตตัวเอง (updater.py) · แนบ update.zip เข้า GitHub Release เฉพาะรุ่นที่
# Demak.exe, engine, godot_engine, node.exe ไม่เปลี่ยน — ถ้าเปลี่ยน อย่าแนบ แอปจะโหลด Demak.zip ชุดเต็มแทน
$up = Join-Path $PSScriptRoot "release\update\Demak"
New-Item -ItemType Directory -Force $up | Out-Null
robocopy $out $up /E /XD "$out\engine" "$out\engine_gpu" "$out\godot_engine" "$out\notes" "$out\theme" `
  /XF "$out\Demak.exe" "$out\game_dictionary.txt" "node.exe" /NFL /NDL /NJH /NJS /NP | Out-Null
if (-not (Test-Path "$up\app\install.ps1") -or (Test-Path "$up\Demak.exe")) { Write-Host "หยุด: ชุดอัปเดตเล็กผิด"; exit 1 }
Compress-Archive -Path $up -DestinationPath "release\update.zip" -Force
$mb2 = [math]::Round((Get-Item "release\update.zip").Length / 1MB, 1)
Write-Host "ชุดอัปเดตเล็ก: release\update.zip ($mb2 MB)"
exit 0  # robocopy ตอบเลข 1 = ก๊อปสำเร็จ ไม่ใช่พัง
