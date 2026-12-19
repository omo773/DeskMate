# ตัวติดตั้ง DeskMate แบบสคริปต์ (19 ธ.ค. พี่ของโอมลงด้วยตัวติดตั้ง .exe ไม่ได้ ขอเป็นสคริปต์)
# ในชุดแจก ไฟล์นี้อยู่ app\install.ps1 · ผู้ใช้ดับเบิลคลิก ติดตั้ง.bat (ข้าง Demak.exe) ซึ่งเรียกไฟล์นี้
# ตัวติดตั้ง .exe (installer.py) และ .bat เรียกไฟล์นี้เหมือนกัน: ก๊อปไป %LOCALAPPDATA%\Programs\Demak · ทางลัด · ลงทะเบียนถอนได้ · ติดตั้งทับ = อัปเดต ข้อมูลผู้ใช้ไม่หาย
# ทดสอบ:  powershell -ExecutionPolicy Bypass -File app\install.ps1 -Dir <โฟลเดอร์> -Links <โฟลเดอร์ทางลัด> -NoRegister -NoRun -Quiet
# ไฟล์นี้ต้องเป็น UTF-8 มี BOM (PowerShell 5.1 อ่านภาษาไทยไม่ออกถ้าไม่มี)
# -Update = แอปอัปเดตตัวเอง (updater.py): ชุดเล็กไม่มี Demak.exe ได้ · ไม่ทำทางลัดใหม่ · ลงทะเบียนเฉพาะถ้าเคยลงไว้ที่โฟลเดอร์นี้
param([string]$Dir, [string]$Links, [switch]$NoRegister, [switch]$NoRun, [switch]$Quiet, [switch]$Update)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
# ทำทางลัดด้วย IShellLinkW (WScript.Shell ทำไม่ได้ถ้าที่อยู่มีภาษาไทย เช่นชื่อผู้ใช้ Windows เป็นภาษาไทย)
Add-Type -TypeDefinition @'
using System; using System.Text; using System.Runtime.InteropServices; using System.Runtime.InteropServices.ComTypes;
public static class DeskMateLnk {
  [ComImport, Guid("00021401-0000-0000-C000-000000000046")] class ShellLink {}
  [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("000214F9-0000-0000-C000-000000000046")]
  interface IShellLinkW {
    void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder f, int c, IntPtr fd, int fl);
    void GetIDList(out IntPtr p); void SetIDList(IntPtr p);
    void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int c);
    void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string s);
    void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int c);
    void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string s);
    void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int c);
    void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string s);
    void GetHotkey(out short h); void SetHotkey(short h);
    void GetShowCmd(out int i); void SetShowCmd(int i);
    void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder s, int c, out int i);
    void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string s, int i);
    void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string s, int r);
    void Resolve(IntPtr h, int f);
    void SetPath([MarshalAs(UnmanagedType.LPWStr)] string s);
  }
  public static void Make(string lnk, string target, string dir, string desc) {
    var l = (IShellLinkW)new ShellLink();
    l.SetPath(target); l.SetWorkingDirectory(dir); l.SetIconLocation(target, 0); l.SetDescription(desc);
    ((IPersistFile)l).Save(lnk, true);
  }
}
'@
function Show-Box($text, $icon = 'Information') {
  Write-Host $text
  if (-not $Quiet) { [System.Windows.Forms.MessageBox]::Show($text, 'ติดตั้ง DeskMate', 'OK', $icon) | Out-Null }
}

$src = Split-Path $PSScriptRoot -Parent   # โฟลเดอร์ที่แตก zip ไว้ (มี Demak.exe)
if (-not $Dir) { $Dir = Join-Path $env:LOCALAPPDATA 'Programs\Demak' }
# สำรองเฉพาะไฟล์ที่จะทับไว้ข้างไฟล์จริง จึงย้ายคืนได้แม้ดิสก์เต็ม
function Get-DeskMateDigest($path) {
  $hash = [Security.Cryptography.SHA256]::Create()
  $stream = [IO.File]::OpenRead($path)
  try { return [BitConverter]::ToString($hash.ComputeHash($stream)) }
  finally { $stream.Dispose(); $hash.Dispose() }
}
$changes = [System.Collections.Generic.List[object]]::new()
$suffix = '.' + [guid]::NewGuid().ToString('N')
$stopped = $false
$oldVersion = $null
try {
  if ((Split-Path $PSScriptRoot -Leaf) -ne 'app' -or (Test-Path -LiteralPath "$src\.git") -or
      (Test-Path -LiteralPath "$src\launcher.py") -or -not (Test-Path -LiteralPath "$PSScriptRoot\demak_app.py" -PathType Leaf)) {
    throw "กรุณาติดตั้งจากชุดแจกที่แตกไฟล์แล้ว"
  }
  $version = (Get-Content -LiteralPath "$PSScriptRoot\VERSION" -Raw -Encoding ASCII).Trim()
  if ($version -notmatch '^[0-9]+(\.[0-9]+){1,3}$') { throw "เลขรุ่นของชุดติดตั้งไม่ถูกต้อง" }
  if (-not $Update -and -not (Test-Path "$src\Demak.exe")) { throw "ไม่เจอ Demak.exe ข้าง ๆ ไฟล์ติดตั้ง ลองแตกไฟล์ zip ใหม่ทั้งหมดก่อน" }
  Write-Host "กำลังติดตั้ง DeskMate ไปที่ $Dir"
  Write-Host "รอสักครู่ (ประมาณ 1 นาที) อย่าเพิ่งปิดหน้าต่างนี้..."
  New-Item -ItemType Directory -Force $Dir | Out-Null
  $Dir = (Resolve-Path -LiteralPath $Dir).Path
  if ((Test-Path -LiteralPath "$Dir\.git") -or (Test-Path -LiteralPath "$Dir\launcher.py")) {
    throw "เลือกโฟลเดอร์ติดตั้งอื่น เพื่อไม่ให้ทับต้นฉบับที่ใช้พัฒนา"
  }
  if ($Update -and -not (Test-Path -LiteralPath "$src\Demak.exe") -and -not (Test-Path -LiteralPath "$Dir\Demak.exe")) {
    throw "ชุดอัปเดตเล็กใช้กับแอปที่ติดตั้งอยู่แล้ว กรุณาใช้ Demak.zip เพื่อติดตั้งครั้งแรก"
  }
  # หากเปิดแบบพกพาแล้ว ห้ามนำข้อมูลจากชุดนั้นไปทับผู้ใช้ในเครื่องปลายทาง
  if ($src -ne $Dir) {
    $extra = Get-ChildItem -LiteralPath $src -Force | Where-Object {
      $_.Name -like 'demak_*' -or $_.Name -in 'chips','chat_images','backups','models','gemini_cli','antigravity','taem_train.jsonl'
    }
    if ($extra) { throw "พบข้อมูลผู้ใช้ในชุดติดตั้ง กรุณาแตก ZIP ในโฟลเดอร์ว่างแล้วติดตั้งจากที่นั่น" }
  }
  foreach ($required in 'app\demak_web.py','app\demak_web.html','app\demak_paths.py','app\updater.py','app\chip.py','app\brains.py','app\demak.py','godot\main.gd','pet\taem\normal_under.png') {
    if (-not (Test-Path -LiteralPath "$src\$required" -PathType Leaf)) { throw "ชุดติดตั้งไม่ครบ ขาด $required" }
  }
  $page = Get-Content -LiteralPath "$src\app\demak_web.html" -Raw -Encoding UTF8
  foreach ($include in [regex]::Matches($page, '<!--#include web/([\w.-]+)-->')) {
    if (-not (Test-Path -LiteralPath "$src\app\web\$($include.Groups[1].Value)" -PathType Leaf)) { throw "ไฟล์หน้าแอปไม่ครบ" }
  }
  $existing = Test-Path -LiteralPath "$Dir\Demak.exe" -PathType Leaf
  if ($src -ne $Dir) {
    $files = Get-ChildItem -LiteralPath $src -Recurse -File | Sort-Object { $_.Name -eq 'VERSION' }, FullName
    if ($Dir.StartsWith("$src\", [StringComparison]::OrdinalIgnoreCase)) { throw "เลือกปลายทางนอกโฟลเดอร์ชุดติดตั้ง" }
  }
  # ปิดตัวเก่าที่เปิดอยู่ในโฟลเดอร์นั้นก่อน ไม่งั้นทับไฟล์ไม่ได้
  Get-Process Demak, Godot*, llama-server -ErrorAction SilentlyContinue |
    Where-Object { $_.Path -and $_.Path.StartsWith("$Dir\", [StringComparison]::OrdinalIgnoreCase) } | Stop-Process -Force
  $stopped = $existing
  Start-Sleep 1

  foreach ($file in $files) {
    $rel = $file.FullName.Substring($src.Length + 1)
    $dest = Join-Path $Dir $rel
    $present = [IO.File]::Exists($dest)
    if ($present -and ($rel -like 'notes\*' -or $rel -eq 'game_dictionary.txt')) { continue }
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest)) | Out-Null
    $part = $dest + $suffix + '.tmp'
    $backup = $dest + $suffix + '.bak'
    try {
      [IO.File]::Copy($file.FullName, $part)
      if ((Get-DeskMateDigest $file.FullName) -ne (Get-DeskMateDigest $part)) {
        throw "ไฟล์ไม่ตรงกับต้นฉบับ $rel"
      }
      Unblock-File -LiteralPath $part -ErrorAction SilentlyContinue
      if ($present) { [IO.File]::Replace($part, $dest, $backup) }
      else { [IO.File]::Move($part, $dest) }
      $changes.Add(@{dest=$dest; old=$present; backup=$backup})
    } finally {
      if ([IO.File]::Exists($part)) { Remove-Item -LiteralPath $part -Force -ErrorAction SilentlyContinue }
    }
  }
  if (-not $Update) { [IO.Directory]::CreateDirectory("$Dir\notes") | Out-Null }

  # ทางลัดบนเดสก์ท็อป + เมนู Start
  $exe = Join-Path $Dir 'Demak.exe'
  if ($Links) { $places = @($Links) }
  elseif ($Update) { $places = @() }   # อัปเดต: ทางลัดเดิมยังใช้ได้ (ผู้ใช้อาจลบ/ย้ายไว้ ไม่ไปสร้างคืน)
  else { $places = @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs')) }
  foreach ($p in $places) {
    New-Item -ItemType Directory -Force $p | Out-Null
    Remove-Item (Join-Path $p 'เดแม็ก.lnk') -ErrorAction SilentlyContinue   # ทางลัดชื่อเก่า
    [DeskMateLnk]::Make((Join-Path $p 'DeskMate.lnk'), $exe, $Dir, 'DeskMate เพื่อนบนจอ ผู้ช่วย AI ส่วนตัว')
  }

  # ลงทะเบียนใน "แอปที่ติดตั้ง" ให้ถอนได้ (คีย์เดียวกับตัวติดตั้ง .exe)
  $key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Demak'
  if ($Update -and -not $NoRegister -and ((Get-ItemProperty $key -ErrorAction SilentlyContinue).InstallLocation -ne $Dir)) { $NoRegister = $true }
  if (-not $NoRegister) {
    $oldVersion = (Get-ItemProperty $key -ErrorAction SilentlyContinue).DisplayVersion
    New-Item $key -Force | Out-Null
    $kb = [int]((Get-ChildItem $Dir -Recurse -File | Measure-Object Length -Sum).Sum / 1KB)
    $vals = @{ DisplayName = 'DeskMate'; DisplayVersion = $version; Publisher = 'DeskMate'
               DisplayIcon = $exe; InstallLocation = $Dir
               UninstallString = "powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$Dir\uninstall.ps1`"" }
    foreach ($k in $vals.Keys) { Set-ItemProperty $key $k $vals[$k] }
    New-ItemProperty $key EstimatedSize -Value $kb -PropertyType DWord -Force | Out-Null
    New-ItemProperty $key NoModify -Value 1 -PropertyType DWord -Force | Out-Null
    New-ItemProperty $key NoRepair -Value 1 -PropertyType DWord -Force | Out-Null
  }

  if (-not $NoRun) { Start-Process $exe -WorkingDirectory $Dir }
  foreach ($item in $changes) {
    if ($item.old) { Remove-Item -LiteralPath $item.backup -Force -ErrorAction SilentlyContinue }
  }
  if ($Update) { Write-Host "อัปเดตเสร็จแล้ว"; exit 0 }
  if ($Quiet) { Write-Host "ติดตั้งเสร็จแล้ว"; exit 0 }
  Show-Box "ติดตั้งเสร็จแล้ว!`n`nมีทางลัด `"DeskMate`" บนเดสก์ท็อปและเมนู Start`nโฟลเดอร์ที่แตก zip ไว้ ลบทิ้งได้เลย"
}
catch {
  $reason = $_.Exception.Message
  $restored = $true
  for ($i = $changes.Count - 1; $i -ge 0; $i--) {
    $item = $changes[$i]
    try {
      if ($item.old) {
        $failed = $item.backup + '.failed'
        [IO.File]::Replace($item.backup, $item.dest, $failed)
        [IO.File]::Delete($failed)
      }
      else { [IO.File]::Delete($item.dest) }
    } catch { $restored = $false }
  }
  if ($oldVersion) { Set-ItemProperty $key DisplayVersion $oldVersion -ErrorAction SilentlyContinue }
  $msg = "ติดตั้งไม่สำเร็จ เวอร์ชันเดิมยังอยู่"
  if (-not $existing) { $msg = "ติดตั้งไม่สำเร็จ" }
  if (-not $restored) { $msg = "คืนไฟล์ไม่ครบ เก็บไฟล์ .bak ไว้และติดตั้งทับด้วยชุดเต็ม" }
  if ($Update -and -not $NoRun -and $stopped) {
    if ($restored) { Start-Process -FilePath "$Dir\Demak.exe" -WorkingDirectory $Dir -ErrorAction SilentlyContinue }
    $Quiet = $false
  }
  Show-Box "$msg`n$reason" 'Error'
  exit 1
}
