param(
    [ValidateSet('Install','Run','Status','Disable')][string]$Action='Status',
    [ValidatePattern('^[a-z0-9-]{1,50}$')][string]$HostName='local-pc'
)
$ErrorActionPreference='Stop'
$projectRoot=Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$pythonPath=Join-Path $projectRoot 'web\.venv\Scripts\python.exe'
$managePath=Join-Path $projectRoot 'web\manage.py'
$taskName='TradeAI-ReadOnly-Fleet-'+$HostName
$stateDir=Join-Path $projectRoot 'data\product_platform'
if ($Action -eq 'Install') {
    if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'Product Python environment is missing.' }
    $runner=Join-Path $PSScriptRoot 'product_task_hidden.py'
    $pythonwPath=Join-Path $projectRoot 'web\.venv\Scripts\pythonw.exe'
    if (-not (Test-Path -LiteralPath $pythonwPath)) { throw 'Windowless product Python is missing.' }
    $taskAction=New-ScheduledTaskAction -Execute $pythonwPath -Argument ('"'+$runner+'" fleet --host '+$HostName) -WorkingDirectory $projectRoot
    $trigger=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
    $identity=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    $logon=New-ScheduledTaskTrigger -AtLogOn -User $identity
    $principal=New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Limited
    $settings=New-ScheduledTaskSettingsSet -Priority 4 -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 2) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName $taskName -Action $taskAction -Trigger @($trigger,$logon) -Principal $principal -Settings $settings -Force | Out-Null
    Write-Output 'READ_ONLY_FLEET_TASK_INSTALLED: bounded observer tick every minute while signed in; no trading.'
} elseif ($Action -eq 'Run') {
    New-Item -ItemType Directory -Force -Path $stateDir | Out-Null
    $log=Join-Path $stateDir ('fleet-'+$HostName+'.log')
    if ((Test-Path -LiteralPath $log) -and (Get-Item -LiteralPath $log).Length -gt 1048576) {
        Move-Item -LiteralPath $log -Destination ($log+'.previous') -Force
    }
    $env:PYTHONUTF8='1'
    & $pythonPath $managePath product_fleet tick --host $HostName >> $log 2>&1
    exit $LASTEXITCODE
} elseif ($Action -eq 'Disable') {
    Disable-ScheduledTask -TaskName $taskName | Out-Null
    Write-Output 'READ_ONLY_FLEET_TASK_DISABLED: any in-progress read finishes; MT5 and trading unchanged.'
} else {
    Get-ScheduledTask -TaskName $taskName | Select-Object TaskName,State | Format-List
    Get-ScheduledTaskInfo -TaskName $taskName | Select-Object LastRunTime,LastTaskResult,NextRunTime | Format-List
}
