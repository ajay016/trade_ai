param([string]$RequestFile, [string]$CleanupRule)
$ErrorActionPreference = 'Stop'
function Restore-TestRule([string]$Name) {
    if ($Name -notmatch '^SignalDeskDemoNetwork-[0-9a-f-]{36}$') { throw 'Invalid test rule name' }
    Get-NetFirewallRule -Name $Name -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    if (Get-NetFirewallRule -Name $Name -ErrorAction SilentlyContinue) { throw 'Test firewall rule still exists' }
    Unregister-ScheduledTask -TaskName $Name -Confirm:$false -ErrorAction SilentlyContinue
}
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
if (-not ([Security.Principal.WindowsPrincipal]::new($identity)).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Windows administrator approval required for the scoped network test'
}
if ($CleanupRule) { Restore-TestRule $CleanupRule; exit 0 }
$requestPath = [IO.Path]::GetFullPath($RequestFile)
$workspace = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..\data\product_platform\acceptance'))
if (-not $requestPath.StartsWith($workspace + '\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Acceptance request required' }
$r = Get-Content -LiteralPath $requestPath -Raw | ConvertFrom-Json
$guid = [Guid]::Parse($r.id).ToString()
$name = 'SignalDeskDemoNetwork-' + $guid
$terminal = [IO.Path]::GetFullPath($r.terminal)
$root = [IO.Path]::GetFullPath($r.install_root).TrimEnd('\')
if ($r.seconds -ne 240 -or $r.environment -ne 'demo' -or [IO.Path]::GetFileName($terminal) -ne 'terminal64.exe' -or
    -not $terminal.StartsWith($root + '\',[StringComparison]::OrdinalIgnoreCase) -or -not (Test-Path -LiteralPath $terminal -PathType Leaf)) {
    throw 'Exact installed demo terminal and 240-second duration required'
}
$folder = Split-Path $requestPath
$resultPath = Join-Path $folder 'network-result.json'
function Write-State([string]$State,[string]$Message='') {
    $v=@{state=$State; rule=$name; terminal=$terminal; at=[DateTime]::UtcNow.ToString('o'); message=$Message}
    ($v | ConvertTo-Json -Compress) | Add-Content -LiteralPath (Join-Path $folder 'network-events.jsonl') -Encoding UTF8
    $temp=$resultPath+'.tmp'; $v | ConvertTo-Json | Set-Content -LiteralPath $temp -Encoding UTF8
    Move-Item -LiteralPath $temp -Destination $resultPath -Force
}
$created=$false
try {
    if (@(Get-NetFirewallProfile | Where-Object { -not $_.Enabled }).Count) { throw 'Firewall profiles must already be enabled; test will not alter them' }
    Write-State 'ARMED'
    $deadline=[DateTime]::UtcNow.AddMinutes(4)
    while (-not (Test-Path -LiteralPath (Join-Path $folder 'network-go'))) {
        if ((Test-Path -LiteralPath (Join-Path $folder 'network-abort')) -or [DateTime]::UtcNow -ge $deadline) { throw 'Test not started before deadline' }
        Start-Sleep -Seconds 1
    }
    # Independent cleanup runs even if this helper is killed, and also at boot.
    # It can remove only this GUID-named test rule, never change general firewall policy.
    $script=$PSCommandPath.Replace("'","''")
    $cleanup="& '$script' -CleanupRule '$name'"
    $encoded=[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($cleanup))
    $action=New-ScheduledTaskAction -Execute "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand $encoded"
    $triggers=@((New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(7)),(New-ScheduledTaskTrigger -AtStartup))
    $principal=New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
    $settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 2)
    Register-ScheduledTask -TaskName $name -Action $action -Trigger $triggers -Principal $principal -Settings $settings | Out-Null
    $created=$true
    New-NetFirewallRule -Name $name -DisplayName $name -Direction Outbound -Action Block -Program $terminal -Profile Any -Enabled True | Out-Null
    $filter=Get-NetFirewallRule -Name $name | Get-NetFirewallApplicationFilter
    if ($filter.Program -ne $terminal) { throw 'Firewall program scope differs from requested terminal' }
    Write-State 'BLOCKING'
    $end=[DateTime]::UtcNow.AddSeconds(240)
    while ([DateTime]::UtcNow -lt $end -and -not (Test-Path -LiteralPath (Join-Path $folder 'network-abort'))) { Start-Sleep -Seconds 1 }
} catch {
    Write-State 'ERROR' $_.Exception.Message
} finally {
    if ($created) {
        try { Restore-TestRule $name; Write-State 'RESTORED' }
        catch { Write-State 'CLEANUP_REQUIRED' $_.Exception.Message; exit 2 }
    } else {
        Write-State 'RESTORED'
    }
}
