param([ValidateSet('Install','Status','Disable')][string]$Action='Status')
$ErrorActionPreference='Stop'
$projectRoot=Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$taskName='SignalDesk-Product-Billing'
$pythonPath=Join-Path $projectRoot 'web\.venv\Scripts\pythonw.exe'
$managePath=Join-Path $projectRoot 'web\manage.py'
$runnerPath=Join-Path $PSScriptRoot 'product_billing_hidden.py'
$task=Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if ($task -and ($task.Description -ne ('SignalDesk billing only: '+$projectRoot))) {
    throw 'A different task already uses the billing task name. It was not changed.'
}
if ($Action -eq 'Install') {
    if (-not (Test-Path -LiteralPath $pythonPath) -or -not (Test-Path -LiteralPath $managePath)) { throw 'Project Python or Django entry point is missing.' }
    $identity=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    $command=New-ScheduledTaskAction -Execute $pythonPath -Argument ('"'+$runnerPath+'"') -WorkingDirectory $projectRoot
    $minute=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
    $logon=New-ScheduledTaskTrigger -AtLogOn -User $identity
    $principal=New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Limited
    $settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName $taskName -Description ('SignalDesk billing only: '+$projectRoot) -Action $command -Trigger @($minute,$logon) -Principal $principal -Settings $settings -Force | Out-Null
} elseif ($Action -eq 'Disable' -and $task) {
    Disable-ScheduledTask -TaskName $taskName | Out-Null
}
$task=Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
if (-not $task) { @{installed=$false;enabled=$false;state='Not installed'} | ConvertTo-Json -Compress; exit 0 }
$info=Get-ScheduledTaskInfo -TaskName $taskName
@{installed=$true;enabled=($task.State -ne 'Disabled');state=[string]$task.State;last_result=$info.LastTaskResult;next_run=[string]$info.NextRunTime} | ConvertTo-Json -Compress
