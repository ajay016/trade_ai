#Requires -RunAsAdministrator
[CmdletBinding()]
param([Parameter(Mandatory)][ipaddress]$Address,[Parameter(Mandatory)][ValidateRange(1024,65535)][int]$Port,[ipaddress]$WorkerAddress)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$exe = Join-Path $repo 'web\.venv\Scripts\python.exe'
$interface = Get-NetIPAddress -AddressFamily IPv4 -IPAddress $Address.IPAddressToString
if ($interface.PrefixLength -ne 24) { throw 'Provide an explicit firewall scope for this LAN subnet.' }
$subnet = $Address.IPAddressToString -replace '\.\d+$','.0/24'
$clients = @($subnet)
if ($WorkerAddress) {
    if ($WorkerAddress.IPAddressToString -notmatch '^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.)') {
        throw 'Select a private routed worker address.'
    }
    $clients += $WorkerAddress.IPAddressToString
}
$name = 'TradeHum Main LAN Worker Gateway'
$action = New-ScheduledTaskAction -Execute $exe -Argument 'web/manage.py main_worker_gateway' -WorkingDirectory $repo
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType S4U -RunLevel Limited
$taskSettings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 10 -RestartInterval (New-TimeSpan -Minutes 1)
$old = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
if ($old -and ($old.Actions.Execute -ne $exe -or $old.Actions.Arguments -ne $action.Arguments)) { throw 'The existing task belongs to another installation.' }
if (!$old) { Register-ScheduledTask -TaskName $name -Action $action -Principal $principal -Settings $taskSettings -Trigger (New-ScheduledTaskTrigger -AtStartup) | Out-Null }
$rule = @{Name='TradeHum-Main-LAN-Worker';Direction='Inbound';Action='Allow';Protocol='TCP';LocalPort=$Port;LocalAddress=$Address.IPAddressToString;RemoteAddress=$clients;InterfaceAlias=$interface.InterfaceAlias;Profile='Any';Enabled='True'}
if (Get-NetFirewallRule -Name $rule.Name -ErrorAction SilentlyContinue) { Set-NetFirewallRule @rule | Out-Null }
else { New-NetFirewallRule @rule -DisplayName $name | Out-Null }
$listener = Get-NetTCPConnection -State Listen -LocalAddress $Address.IPAddressToString -LocalPort $Port -ErrorAction SilentlyContinue
if ($listener) {
    if ((Get-ScheduledTask -TaskName $name).State -eq 'Running') { return }
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
    $parentProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$($process.ParentProcessId)"
    if ($parentProcess.ExecutablePath -ne $exe -or $process.CommandLine -notmatch 'web/manage\.py main_worker_gateway\s*$') {
        throw 'The listener belongs to a different process. Review it before starting the task.'
    }
    Stop-Process -Id $process.ProcessId -ErrorAction Stop
}
Start-ScheduledTask -TaskName $name
