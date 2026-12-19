# สร้างแอปเดแม็ก (Python + ไลบรารี) แล้ววางไว้ข้างไฟล์ความจำ
# แก้โค้ด .py หรือ demak_web.html: ไม่ต้องรันไฟล์นี้ แค่ปิด-เปิดแอปใหม่ (launcher.py อ่านโค้ดจากไฟล์ข้างนอก)
# รันไฟล์นี้เฉพาะตอนเพิ่มไลบรารีใหม่ เปลี่ยนไอคอน หรือแก้ launcher.py:
#   powershell -ExecutionPolicy Bypass -File .\build_app.ps1
# หมายเหตุ: ไฟล์นี้ต้องบันทึกแบบ UTF-8 with BOM ไม่งั้น PowerShell อ่านภาษาไทยไม่ออก
param([string]$Python = "python")
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
& $Python -B tools\package_release.py --check
if ($LASTEXITCODE -ne 0) { exit 1 }
& $Python -m PyInstaller --noconfirm --onefile --windowed --name Demak --icon "$PSScriptRoot\tools\demak.ico" `
  --specpath build --paths "$PSScriptRoot\app" `
  --add-data "$PSScriptRoot/app/VERSION;." `
  --add-data "$PSScriptRoot/app/demak_web.html;." `
  --add-data "$PSScriptRoot/app/web/*.js;web" `
  --add-data "$PSScriptRoot/app/web/*.css;web" `
  --collect-submodules ddgs `
  --hidden-import pet `
  --collect-all winrt `
  --hidden-import pypdf `
  --collect-all edge_tts `
  launcher.py
if ($LASTEXITCODE -ne 0) { exit 1 }

# อย่าปิด DeskMate ที่ผู้ใช้เปิดอยู่ หากไฟล์ในโฟลเดอร์งานถูกล็อก ให้ปิดเฉพาะชุดพัฒนาแล้วลองอีกครั้ง
try {
  Copy-Item -LiteralPath dist\Demak.exe -Destination . -Force -ErrorAction Stop
} catch {
  Write-Host "สร้าง dist\Demak.exe แล้ว แต่แทนตัวเปิดในโฟลเดอร์งานไม่ได้ ปิดตัวที่เปิดจากโฟลเดอร์นี้ก่อน"
  exit 1
}
if ((Get-FileHash dist\Demak.exe).Hash -ne (Get-FileHash Demak.exe).Hash) {
  Write-Host "ไฟล์ที่คัดลอกไม่ตรงกับตัวที่สร้าง"
  exit 1
}
Write-Host "เสร็จแล้ว: Demak.exe อัปเดตแล้ว"
