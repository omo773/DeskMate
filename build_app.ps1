# สร้างแอปเดแม็ก (Python + ไลบรารี) แล้ววางไว้ข้างไฟล์ความจำ
# แก้โค้ด .py หรือ demak_web.html: ไม่ต้องรันไฟล์นี้ แค่ปิด-เปิดแอปใหม่ (launcher.py อ่านโค้ดจากไฟล์ข้างนอก)
# รันไฟล์นี้เฉพาะตอนเพิ่มไลบรารีใหม่ เปลี่ยนไอคอน หรือแก้ launcher.py:
#   powershell -ExecutionPolicy Bypass -File .\build_app.ps1
# หมายเหตุ: ไฟล์นี้ต้องบันทึกแบบ UTF-8 with BOM ไม่งั้น PowerShell อ่านภาษาไทยไม่ออก
Set-Location $PSScriptRoot
python -m PyInstaller --noconfirm --onefile --windowed --name Demak --icon demak.ico `
  --add-data "demak_web.html;." `
  --add-data "web;web" `
  --collect-submodules ddgs `
  --hidden-import pet `
  --collect-all winrt `
  --hidden-import pypdf `
  --collect-all edge_tts `
  launcher.py
if ($LASTEXITCODE -ne 0) { exit 1 }

# ปิดเดแม็กที่เปิดอยู่ (ถ้ามี) รอให้ปิดสนิท แล้วเอาไฟล์ใหม่ไปแทน
# ร่าง Godot จะเปิดเดแม็กให้ใหม่เองถ้าเห็นว่าแอปปิด จึงต้องปิดซ้ำแล้วลองก๊อปหลายรอบ
$ok = $false
for ($i = 0; $i -lt 10 -and -not $ok; $i++) {
  Get-Process -Name Demak -ErrorAction SilentlyContinue | Stop-Process -Force
  Get-Process -Name Demak -ErrorAction SilentlyContinue | Wait-Process -Timeout 40 -ErrorAction SilentlyContinue
  Start-Sleep -Milliseconds 300
  try { Copy-Item dist\Demak.exe . -Force -ErrorAction Stop; $ok = $true } catch { Start-Sleep 1 }
}
if (-not $ok -or (Get-FileHash dist\Demak.exe).Hash -ne (Get-FileHash Demak.exe).Hash) {
  Write-Host "ไม่สำเร็จ: ก๊อป Demak.exe ตัวใหม่ไปแทนตัวเก่าไม่ได้ (ยังมีโปรแกรมเปิดไฟล์อยู่)"
  exit 1
}
Write-Host "เสร็จแล้ว: Demak.exe อัปเดตแล้ว"
