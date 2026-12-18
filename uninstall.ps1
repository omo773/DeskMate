# ถอนการติดตั้ง DeskMate (ตัวติดตั้งสร้างไฟล์นี้ให้)
Add-Type -AssemblyName System.Windows.Forms
$dir = $PSScriptRoot
$ans = [System.Windows.Forms.MessageBox]::Show(
  "ถอนการติดตั้ง DeskMate ไหม?`n`nความจำ โน้ต และสมองที่โหลดไว้ จะถูกลบด้วย (กู้คืนไม่ได้)`nถ้าอยากเก็บไว้ ให้กด 📦 สำรองชิป ในแอปก่อน",
  "ถอนการติดตั้ง DeskMate", "YesNo", "Warning")
if ($ans -ne "Yes") { exit 0 }
Get-Process Demak, Godot*, llama-server -ErrorAction SilentlyContinue |
  Where-Object { $_.Path -like "$dir\*" } | Stop-Process -Force
Start-Sleep 1
$d = [Environment]::GetFolderPath('Desktop'); $p = [Environment]::GetFolderPath('Programs')
foreach ($l in "$d\DeskMate.lnk", "$p\DeskMate.lnk", "$d\เดแม็ก.lnk", "$p\เดแม็ก.lnk") {
  Remove-Item $l -ErrorAction SilentlyContinue }
Remove-Item "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Demak" -Recurse -ErrorAction SilentlyContinue
Set-Location $env:TEMP
cmd /c start "" /min cmd /c "timeout /t 2 >nul & rmdir /s /q `"$dir`""
[System.Windows.Forms.MessageBox]::Show("ถอนการติดตั้ง DeskMate เรียบร้อยแล้ว", "DeskMate") | Out-Null
