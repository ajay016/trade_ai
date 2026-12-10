[CmdletBinding()]
param([string]$Python, [switch]$CheckOnly, [switch]$InvitationFromStdin)
$ErrorActionPreference = 'Stop'
# The parent console may be PowerShell 7. Use Windows PowerShell's inbox security and task modules.
$env:PSModulePath = Join-Path $PSHOME 'Modules'
$source = $PSScriptRoot
$origin = (Get-Content -LiteralPath "$source\origin.txt" -Raw).Trim()
$ca = "$source\gateway-ca.pem"
if (!(Test-Path -LiteralPath $ca)) { $ca = $null }
$invitation = $null
if ($InvitationFromStdin) {
    $ticket = [Console]::ReadLine()
    if (!$ticket) { throw 'Missing host invitation.' }
    $invitation = ConvertTo-SecureString $ticket -AsPlainText -Force
    Remove-Variable ticket
}
if (!$Python) {
    $installKey = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Python\PythonCore\3.13\InstallPath' -ErrorAction SilentlyContinue
    if ($installKey.ExecutablePath) { $Python = $installKey.ExecutablePath }
    if (!$Python -and (Get-Command py.exe -ErrorAction SilentlyContinue)) {
        $Python = & py.exe -3.13 -c 'import sys;print(sys.executable)'
    }
    if (!$Python) { $Python = (Get-Command python.exe -ErrorAction SilentlyContinue).Source }
}
if (!$Python) { throw 'Install Python 3.13 x64 for all users, then rerun this script.' }
$Python = (Resolve-Path -LiteralPath $Python).Path
& $Python -c "import struct,sys;sys.exit(0 if sys.version_info[:2]==(3,13) and struct.calcsize('P')==8 else 1)"
if ($LASTEXITCODE) { throw 'Install Python 3.13 x64 for all users.' }
# No invitation or account identifier is required for a TLS/reachability check.
$probe = @'
import http.client, json, ssl, sys
from urllib.parse import urlsplit
u = urlsplit(sys.argv[1])
c = http.client.HTTPSConnection(u.hostname, u.port, context=ssl.create_default_context(cafile=next(iter(sys.argv[2:]), None) or None), timeout=6)
c.request('POST', '/v1/hosts/00000000-0000-0000-0000-000000000000/enroll/', b'', {'Content-Type':'text/plain'})
r = c.getresponse()
sys.exit(0 if r.status == 415 and json.loads(r.read(1024)).get('error') == 'JSON_REQUIRED' else 1)
'@
$probe | & $Python - $origin $ca
if ($LASTEXITCODE) { throw "Cannot reach the verified TradeHum gateway at $origin. Check connectivity and certificate trust." }
Write-Host "Verified the TradeHum gateway at $origin."
$template = "$source\broker\terminal64.exe"
$sign = Get-AuthenticodeSignature -LiteralPath $template
$digest = (Get-FileHash -Algorithm SHA256 -LiteralPath $template).Hash
if ($sign.Status -ne 'Valid' -or $sign.SignerCertificate.Subject -notmatch 'CN=MetaQuotes Ltd\.' -or $digest -ne (Get-Content -LiteralPath "$source\terminal.sha256" -Raw).Trim()) {
    throw 'Broker terminal signature or digest did not match.'
}
if ($CheckOnly) { Write-Host 'PC prerequisites and broker template passed.'; return }
$principal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
if (!$principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run PowerShell as administrator.' }
if ($Python -match '\\Users\\[^\\]+\\') { throw 'The boot task needs a machine-wide Python 3.13 x64 installation. Use -Python with its python.exe path.' }
$root = 'C:\ProgramData\TradeHum\worker'
$pending = "$root\state\enrollment.json"
$taskName = 'TradeHum Remote Worker'
function Move-RetiredWorkerFolder([string]$SourcePath, [string]$BackupPath, [int]$TimeoutSeconds = 45) {
    # Task Scheduler can report a stop before Windows releases the working directory.
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while ($true) {
        if (Test-Path -LiteralPath $BackupPath) { throw 'The retired installation already has a backup.' }
        try {
            [IO.Directory]::Move($SourcePath, $BackupPath)
            return
        } catch [IO.IOException], [UnauthorizedAccessException] {
            $cause = $_.Exception.GetBaseException()
            if (($cause.HResult -band 0xffff) -notin @(5, 32, 33)) { throw }
            if ($timer.Elapsed.TotalSeconds -ge $TimeoutSeconds) {
                throw "Windows could not archive the retired worker: $($cause.Message) Close programs using $SourcePath and retry setup. If the lock persists, restart this worker PC and retry. The old worker files are still in place."
            }
            Start-Sleep -Milliseconds 500
        }
    }
}
$previous = Get-ScheduledTask -TaskPath '\' -TaskName $taskName -ErrorAction SilentlyContinue
$retired = Join-Path $source 'retired-host.txt'
if ($previous -and (Test-Path -LiteralPath "$root\state\host.dpapi") -and (Test-Path -LiteralPath $retired)) {
    # Only the original Local Service identity can read the protected old host ID.
    # The release names exactly one retired, empty source host. No secret leaves this PC.
    $oldId = [guid]::Parse((Get-Content -LiteralPath $retired -Raw).Trim()).ToString()
    $parent = Split-Path $root
    foreach ($dir in @($parent,$root,"$parent\terminals","$root\workspaces","$root\configs","$root\state")) {
        if ((Test-Path -LiteralPath $dir) -and ((Get-Item -LiteralPath $dir).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Redirected worker path.' }
    }
    if ((Resolve-Path -LiteralPath $root).Path -ne 'C:\ProgramData\TradeHum\worker' -or
        $previous.Actions.Execute -ne "$root\env\Scripts\python.exe" -or
        $previous.Principal.UserId -notin @('NT AUTHORITY\LOCAL SERVICE','LOCAL SERVICE','LocalService','S-1-5-19')) { throw 'Unknown existing worker task.' }
    foreach ($dir in @("$parent\terminals","$root\workspaces","$root\configs")) {
        if ((Test-Path -LiteralPath $dir) -and (Get-ChildItem -LiteralPath $dir -Force | Select-Object -First 1)) { throw 'This PC has account files. Transfer requires an empty worker.' }
    }
    $checkName = 'TradeHum verify transfer ' + [guid]::NewGuid()
    $check = "import json,sys;from pathlib import Path;from operations.windows_secrets import crypt;sys.exit(0 if json.loads(crypt(Path('state/host.dpapi').read_bytes(),'tradehum-host-v1',decrypt=True)).get('host')=='$oldId' else 1)"
    $action = New-ScheduledTaskAction -Execute "$root\env\Scripts\python.exe" -Argument ('-E -s -c "' + $check + '"') -WorkingDirectory $root
    $identity = New-ScheduledTaskPrincipal -UserId 'NT AUTHORITY\LOCAL SERVICE' -LogonType ServiceAccount -RunLevel Limited
    Register-ScheduledTask -TaskName $checkName -Action $action -Principal $identity | Out-Null
    try {
        Start-ScheduledTask -TaskName $checkName
        $until = (Get-Date).AddSeconds(30)
        do {
            Start-Sleep -Milliseconds 300
            $info = Get-ScheduledTaskInfo -TaskName $checkName
        } while (($info.LastRunTime.Year -lt 2000 -or (Get-ScheduledTask -TaskName $checkName).State -in @('Running','Queued')) -and (Get-Date) -lt $until)
        if ($info.LastRunTime.Year -lt 2000 -or $info.LastTaskResult -ne 0 -or (Get-ScheduledTask -TaskName $checkName).State -ne 'Ready') { throw 'The installed worker did not match the retired machine.' }
    } finally { Unregister-ScheduledTask -TaskName $checkName -Confirm:$false }
    $backup = 'worker-retired-' + $oldId
    if (Test-Path -LiteralPath (Join-Path $parent $backup)) { throw 'The retired installation already has a backup.' }
    Disable-ScheduledTask -TaskPath '\' -TaskName $taskName | Out-Null
    Stop-ScheduledTask -TaskPath '\' -TaskName $taskName
    Write-Host 'Waiting for Windows to release the retired worker folder...'
    Move-RetiredWorkerFolder $root (Join-Path $parent $backup)
    Unregister-ScheduledTask -TaskPath '\' -TaskName $taskName -Confirm:$false
    Write-Host 'Verified and archived the retired worker. Installing the main project worker.'
}
if ((Test-Path -LiteralPath $pending) -and !(Test-Path -LiteralPath "$root\state\host.dpapi")) {
    $request = Get-Content -LiteralPath $pending -Raw | ConvertFrom-Json
    $task = Get-ScheduledTask -TaskName $taskName -ErrorAction Stop
    if ($request.origin -ne $origin -or $request.template -ne "$root\broker\terminal64.exe" -or
        [bool]$request.ca -ne [bool]$ca -or
        ($ca -and ($request.ca -ne "$root\gateway-ca.pem" -or
          (Get-FileHash -LiteralPath $request.ca).Hash -ne (Get-FileHash -LiteralPath $ca).Hash)) -or
        $task.Actions.Execute -ne "$root\env\Scripts\python.exe") { throw 'Existing enrollment belongs to a different installation.' }
    $secret = if ($invitation) { $invitation } else { Read-Host 'Fresh one-time invitation for this PC' -AsSecureString }
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
    try {
        Stop-ScheduledTask -TaskName $taskName
        if ((Test-Path -LiteralPath "$root\state\host.dpapi") -or !(Test-Path -LiteralPath $pending)) {
            throw 'Enrollment state changed while waiting. Check status on the main PC.'
        }
        $request.invitation = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
        $request | ConvertTo-Json -Compress | Set-Content -LiteralPath $pending -Encoding UTF8
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
        Start-ScheduledTask -TaskName $taskName
    }
    Write-Host 'Enrollment restarted. Check the machine heartbeat on the main PC.'
    return
}
if ((Test-Path -LiteralPath $root) -or (Get-ScheduledTask -TaskName 'TradeHum Remote Worker' -ErrorAction SilentlyContinue)) {
    throw 'This PC already has a worker installation. Review its enrollment before replacing it.'
}
$parent = Split-Path $root
if (!(Test-Path -LiteralPath $parent)) { New-Item -ItemType Directory -Path $parent | Out-Null }
if ((Get-Item -LiteralPath $parent).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Redirected installation directory.' }
New-Item -ItemType Directory -Path $root | Out-Null
& icacls.exe $root /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-19:(OI)(CI)RX' | Out-Null
if ($LASTEXITCODE) { throw 'Could not protect the installation directory.' }
Expand-Archive -LiteralPath "$source\windows-worker.zip" -DestinationPath $root
if (Test-Path -LiteralPath "$source\worker-release.txt") { Copy-Item -LiteralPath "$source\worker-release.txt" -Destination $root }
Copy-Item -LiteralPath "$source\broker" -Destination $root -Recurse
& "$root\install.ps1" -Origin $origin -CaFile $ca -Terminal "$root\broker\terminal64.exe" -Python $Python -WheelDirectory "$source\wheels" -UseLocalService -Invitation $invitation
$deadline = (Get-Date).AddSeconds(60)
while ((Get-Date) -lt $deadline -and !(Test-Path -LiteralPath "$root\state\host.dpapi")) { Start-Sleep -Seconds 2 }
if (!(Test-Path -LiteralPath "$root\state\host.dpapi")) { throw 'Boot task installed, enrollment is unconfirmed. Check the invitation expiry and the task result on this PC.' }
Write-Host 'Worker enrolled. Check Windows hosting for its first heartbeat.'
