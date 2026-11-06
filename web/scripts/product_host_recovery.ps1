param(
    [Parameter(Mandatory)][ValidateSet('Install','Disable','Status')][string]$Action,
    [Parameter(Mandatory)][guid]$Node,
    [Parameter(Mandatory)][ValidateRange(1,2147483647)][int]$OwnerId
)
$ErrorActionPreference = 'Stop'
$taskName = 'SignalDesk-ManagedHost-' + $Node.ToString()
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
if ($Action -eq 'Install') {
    $pythonw = Join-Path $root 'web\.venv\Scripts\pythonw.exe'
    $runner = Join-Path $PSScriptRoot 'product_task_hidden.py'
    if (!(Test-Path -LiteralPath $pythonw) -or !(Test-Path -LiteralPath $runner)) { throw 'Product environment unavailable' }
    $arguments = '"' + $runner + '" recovery --host ' + $Node + ' --owner-id ' + $OwnerId
    $command = New-ScheduledTaskAction -Execute $pythonw -Argument $arguments -WorkingDirectory $root
    $identity = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    $minute = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
    $logon = New-ScheduledTaskTrigger -AtLogOn -User $identity
    $principal = New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 2) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName $taskName -Action $command -Trigger @($minute,$logon) -Settings $settings -Principal $principal -Force | Out-Null
} elseif ($Action -eq 'Disable') {
    Disable-ScheduledTask -TaskName $taskName | Out-Null
}
$task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($null -eq $task) { 'Automatic host recovery is not installed.' } else { 'Automatic host recovery: ' + $task.State }
