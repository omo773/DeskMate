# ทำ "ตัวติดตั้ง" DeskMate ไฟล์เดียว: ดับเบิลคลิกแล้วได้ทุกอย่าง (แอป ตัวรันสมอง Godot ร่างแต้ม ทางลัด ถอนการติดตั้งได้)
# รัน:  powershell -ExecutionPolicy Bypass -File .\make_installer.ps1
# ได้ไฟล์ release\ติดตั้ง-DeskMate.exe (ต้องสร้างแอปด้วย build_app.ps1 ก่อน · ไฟล์นี้เรียก make_release.ps1 ให้เอง)
# หมายเหตุ: ไฟล์นี้ต้องบันทึกแบบ UTF-8 with BOM ไม่งั้น PowerShell อ่านภาษาไทยไม่ออก
param([string]$Python = "python")
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
powershell -ExecutionPolicy Bypass -File .\make_release.ps1 -Python $Python
if ($LASTEXITCODE -ne 0) { Write-Host "หยุด: ทำชุดแจกไม่สำเร็จ"; exit 1 }
& $Python -m PyInstaller --noconfirm --onefile --windowed --name DemakSetup --icon "$PSScriptRoot\tools\demak.ico" `
  --add-data "$PSScriptRoot\release\Demak.zip;." --add-data "$PSScriptRoot\tools\demak.ico;." `
  --distpath build\setup_dist --workpath build\setup_work --specpath build `
  installer\installer.py
if ($LASTEXITCODE -ne 0) { Write-Host "หยุด: สร้างตัวติดตั้งไม่สำเร็จ"; exit 1 }
Copy-Item build\setup_dist\DemakSetup.exe "release\ติดตั้ง-DeskMate.exe" -Force
$mb = [math]::Round((Get-Item "release\ติดตั้ง-DeskMate.exe").Length / 1MB, 1)
Write-Host "เสร็จแล้ว: release\ติดตั้ง-DeskMate.exe ($mb MB)"
