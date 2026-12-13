#Requires -RunAsAdministrator
[CmdletBinding()]
param([Parameter(Mandatory)][uri]$Origin,[Parameter(Mandatory)][string]$Terminal,
      [string]$CaFile,[string]$Python='python',[string]$WheelDirectory,[switch]$UseLocalService,
      [Security.SecureString]$Invitation)
$ErrorActionPreference = 'Stop'
if ($Origin.Scheme -ne 'https') { throw 'A private HTTPS gateway is required.' }
$root = 'C:\ProgramData\TradeHum\worker'
if ((Resolve-Path -LiteralPath $PSScriptRoot).Path -ne $root) {
    throw "Extract the reviewed worker zip into $root first."
}
$currentTask=Get-ScheduledTask -TaskName 'TradeHum Remote Worker' -ErrorAction SilentlyContinue
if ($currentTask -and $currentTask.State -eq 'Running') {
    throw 'Stop this remote agent in a maintenance window before replacing its installation.'
}
$installer = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
if ($UseLocalService) {
    $serviceSid = '*S-1-5-19'
} else {
    $cred = Get-Credential -Message 'Choose the dedicated Windows identity for the worker startup task.'
    $serviceSid = '*' + ([System.Security.Principal.NTAccount]$cred.UserName).Translate([System.Security.Principal.SecurityIdentifier]).Value
}
foreach ($dir in @('C:\ProgramData\TradeHum',$root,'C:\ProgramData\TradeHum\terminals',"$root\state","$root\workspaces","$root\configs")) {
    if (!(Test-Path -LiteralPath $dir)) { New-Item -Type Directory -Path $dir | Out-Null }
    if ((Get-Item -LiteralPath $dir).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Redirected directory.' }
    $access = if ($dir -in @($root,'C:\ProgramData\TradeHum')) {'RX'} else {'M'}
    & icacls.exe $dir /inheritance:r /grant:r "$($installer):(OI)(CI)F" '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' "$($serviceSid):(OI)(CI)$access" | Out-Null
    if ($LASTEXITCODE) { throw 'Unable to protect the worker directory.' }
}
Set-Location -LiteralPath $root
& $Python -m venv env
if ($LASTEXITCODE) { throw 'Python 3.13 x64 is required.' }
$exe = "$root\env\Scripts\python.exe"
$pipOptions = @()
if ($WheelDirectory) { $pipOptions = @('--no-index','--find-links',(Resolve-Path -LiteralPath $WheelDirectory).Path) }
& $exe -m pip install @pipOptions 'MetaTrader5==5.0.5735' 'numpy==2.5.0' 'Telethon==1.44.0'
if ($LASTEXITCODE) { throw 'Worker dependencies failed to install.' }
$template=(Resolve-Path -LiteralPath $Terminal).Path
if ((Split-Path -Leaf $template) -ne 'terminal64.exe') { throw 'Select a trusted terminal64.exe.' }
$ca=$null
if ($CaFile) {
    $ca="$root\gateway-ca.pem"
    Copy-Item -LiteralPath $CaFile -Destination $ca
}
$secret = if ($Invitation) { $Invitation } else { Read-Host 'One-time host invitation' -AsSecureString }
$ptr=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try {
    $ticket=[Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    $request=@{origin=$Origin.GetLeftPart([UriPartial]::Authority);template=$template;ca=$ca;invitation=$ticket}
    $request | ConvertTo-Json -Compress | Set-Content -LiteralPath "$root\state\enrollment.json" -Encoding UTF8
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
}
$action=New-ScheduledTaskAction -Execute $exe -Argument '-E -s -m operations.remote_agent serve' -WorkingDirectory $root
$settings=New-ScheduledTaskSettingsSet -Priority 4 -MultipleInstances IgnoreNew -StartWhenAvailable -RestartCount 10 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero)
$task=@{TaskName='TradeHum Remote Worker';Action=$action;Trigger=(New-ScheduledTaskTrigger -AtStartup);Settings=$settings}
if ($UseLocalService) {
    $principal=New-ScheduledTaskPrincipal -UserId 'NT AUTHORITY\LOCAL SERVICE' -LogonType ServiceAccount -RunLevel Limited
    Register-ScheduledTask @task -Principal $principal -Force | Out-Null
} else {
    Register-ScheduledTask @task -User $cred.UserName -Password $cred.GetNetworkCredential().Password -RunLevel Limited -Force | Out-Null
}
Start-ScheduledTask -TaskName 'TradeHum Remote Worker'
Write-Host 'Remote worker task registered and started. Check the machine heartbeat in Windows hosting.'
