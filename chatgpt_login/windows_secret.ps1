Add-Type -AssemblyName System.Security
[Console]::InputEncoding = New-Object System.Text.UTF8Encoding $false
$operation = $args[0]
$data = [Console]::In.ReadToEnd()
try {
    if ($operation -eq 'encrypt') {
        $bytes = [Text.Encoding]::UTF8.GetBytes($data)
        $protected = [Security.Cryptography.ProtectedData]::Protect($bytes, $null, [Security.Cryptography.DataProtectionScope]::CurrentUser)
        [Console]::Out.Write([Convert]::ToBase64String($protected))
    } elseif ($operation -eq 'decrypt') {
        $bytes = [Convert]::FromBase64String($data)
        $plain = [Security.Cryptography.ProtectedData]::Unprotect($bytes, $null, [Security.Cryptography.DataProtectionScope]::CurrentUser)
        [Console]::Out.Write([Convert]::ToBase64String($plain))
    } else {
        exit 1
    }
} catch {
    exit 1
}
