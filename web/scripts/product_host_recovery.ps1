param(
    [Parameter(Mandatory)][ValidateSet('Install','Start','Disable','Status')][string]$Action,
    [Parameter(Mandatory)][guid]$Node,
    [Parameter(Mandatory)][ValidateRange(1,2147483647)][int]$OwnerId
)
$ErrorActionPreference = 'Stop'
$taskName = 'SignalDesk-ManagedHost-' + $Node.ToString()
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
if ($Action -in @('Install','Start')) {
    $pythonw = Join-Path $root 'web\.venv\Scripts\pythonw.exe'
    $runner = Join-Path $PSScriptRoot 'product_task_hidden.py'
    if (!(Test-Path -LiteralPath $pythonw) -or !(Test-Path -LiteralPath $runner)) { throw 'Product environment unavailable' }
    $arguments = '"' + $runner + '" host --host ' + $Node + ' --owner-id ' + $OwnerId
    $existing = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    $current = $existing -and $existing.Actions.Execute -eq $pythonw -and $existing.Actions.Arguments -eq $arguments -and $existing.Settings.ExecutionTimeLimit -eq 'PT0S' -and $existing.Settings.Priority -eq 4
    if ($Action -eq 'Install' -or -not $current) {
        $command = New-ScheduledTaskAction -Execute $pythonw -Argument $arguments -WorkingDirectory $root
        $identity = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
        $minute = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
        $logon = New-ScheduledTaskTrigger -AtLogOn -User $identity
        $principal = New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Limited
        # The task owns the long-lived host, not a short checker that spawns it.
        # No web-server parent/job and no two-minute lifetime limit.
        # The gateway, observers and per-account sessions inherit this task's scheduling class.
        $settings = New-ScheduledTaskSettingsSet -Priority 4 -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
        Register-ScheduledTask -TaskName $taskName -Action $command -Trigger @($minute,$logon) -Settings $settings -Principal $principal -Force | Out-Null
    }
    if ($Action -eq 'Start') {
        Enable-ScheduledTask -TaskName $taskName | Out-Null
        Start-ScheduledTask -TaskName $taskName
    }
} elseif ($Action -eq 'Disable') {
    Disable-ScheduledTask -TaskName $taskName | Out-Null
}
$task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($null -eq $task) { 'Automatic host recovery is not installed.' } else { 'Automatic host recovery: ' + $task.State }
