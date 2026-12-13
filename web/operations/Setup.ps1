#Requires -RunAsAdministrator
[CmdletBinding()]
param([switch]$Update)
$ErrorActionPreference = 'Stop'
if (![Environment]::Is64BitProcess) { throw 'Use 64-bit Windows PowerShell.' }
$worker = 'C:\ProgramData\TradeHum\worker'
if ($Update) {
    $grant = [Console]::ReadLine()
    $python = "$worker\env\Scripts\python.exe"
    if (!$grant -or !(Test-Path -LiteralPath "$worker\state\host.dpapi") -or !(Test-Path -LiteralPath $python)) {
        throw 'This update requires an enrolled TradeHum worker. Use Worker pairing for a new server.'
    }
    $grant | & $python -I "$PSScriptRoot\worker_download.py" --update
} else {
    if (Test-Path -LiteralPath "$worker\state\host.dpapi") {
        throw 'This machine is already enrolled. Use Get update command on its server page.'
    }
    $key = 'HKLM:\SOFTWARE\Python\PythonCore\3.13\InstallPath'
    $python = (Get-ItemProperty -LiteralPath $key -ErrorAction SilentlyContinue).ExecutablePath
    if (!$python -or !(Test-Path -LiteralPath $python)) {
        Write-Host 'Installing Python 3.13 x64 for the Windows service. Your default Python will stay unchanged.'
        $installer = Join-Path $PSScriptRoot 'python-3.13.17-amd64.exe'
        curl.exe -q -fSs --max-time 300 --output $installer 'https://www.python.org/ftp/python/3.13.17/python-3.13.17-amd64.exe'
        if ($LASTEXITCODE -or (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash -ne '5da012101ba2e17113a9a1cd901e9ce1441086f2b7ecb5de06ec94163899a190') {
            throw 'Could not verify the Python installer.'
        }
        $sig = Get-AuthenticodeSignature -LiteralPath $installer
        if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch '^CN=Python Software Foundation,') {
            throw 'Python installer publisher verification failed.'
        }
        $result = Start-Process -FilePath $installer -WindowStyle Hidden -PassThru -Wait -ArgumentList '/quiet InstallAllUsers=1 PrependPath=0 Include_launcher=0 Include_test=0 AssociateFiles=0'
        if ($result.ExitCode -eq 3010) { throw 'Windows requires a restart. Restart this PC and run setup again.' }
        if ($result.ExitCode) { throw "Python setup failed ($($result.ExitCode))." }
        $python = (Get-ItemProperty -LiteralPath $key).ExecutablePath
    }
    & $python -I "$PSScriptRoot\worker_download.py"
}
if ($LASTEXITCODE) { exit 1 }
