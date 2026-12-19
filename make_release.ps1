# สร้าง ZIP ทั้งชุดติดตั้งและชุดอัปเดตใน release โดยใช้รายการไฟล์เดียวกัน
# -CheckOnly ตรวจต้นฉบับได้โดยไม่ต้องสร้าง Demak.exe และไม่ดาวน์โหลดอะไร
param([switch]$CheckOnly, [string]$Python = "python")
$ErrorActionPreference = "Stop"
$options = @()
if ($CheckOnly) { $options += "--check" }
& $Python -B "$PSScriptRoot\tools\package_release.py" @options
exit $LASTEXITCODE
