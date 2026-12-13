param(
    [ValidateSet('Install','Run','Status','Disable','Remove')][string]$Action='Status',
    [string]$Account,
    [string]$Owner,
    [ValidatePattern('^[a-z0-9-]{1,50}$')][string]$HostName,
    [string]$TerminalPath='C:\Program Files\MetaTrader 5\terminal64.exe'
)
$ErrorActionPreference='Stop'
$projectRoot=Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$stateDir=Join-Path $projectRoot 'data\product_platform'
$configFile=Join-Path $stateDir 'reporting-task.json'
$taskName='TradeAI-Product-Reporting'
$pythonPath=Join-Path $projectRoot 'web\.venv\Scripts\python.exe'
$managePath=Join-Path $projectRoot 'web\manage.py'
if ($Action -eq 'Install') {
    if (-not $Owner -or -not (Test-Path -LiteralPath $pythonPath) -or (-not $HostName -and (-not $Account -or -not (Test-Path -LiteralPath $TerminalPath)))) {
        throw 'Provide the existing owner username, product account UUID and installed MT5 path.'
    }
    New-Item -ItemType Directory -Force -Path $stateDir | Out-Null
    # No passwords or broker login are stored. The tick validates exact account
    # identity independently; scheduled execution cannot switch MT5 accounts.
    if ($HostName) {
        $taskConfig=@{mode='fleet';owner=$Owner;host=$HostName}
    } else {
        $parsedAccount=[guid]::Parse($Account)
        $taskConfig=@{account=$parsedAccount.ToString();owner=$Owner;terminal=$TerminalPath}
    }
    # Atomic replacement prevents a scheduled reader seeing half-written JSON.
    $stagedConfig=$configFile+'.new'
    $taskConfig | ConvertTo-Json | Set-Content -LiteralPath $stagedConfig -Encoding UTF8
    if (Test-Path -LiteralPath $configFile) { [System.IO.File]::Replace($stagedConfig,$configFile,($configFile+'.previous')) }
    else { [System.IO.File]::Move($stagedConfig,$configFile) }
    $runner=Join-Path $PSScriptRoot 'product_task_hidden.py'
    $pythonwPath=Join-Path $projectRoot 'web\.venv\Scripts\pythonw.exe'
    if (-not (Test-Path -LiteralPath $pythonwPath)) { throw 'Windowless product Python is missing.' }
    $taskAction=New-ScheduledTaskAction -Execute $pythonwPath -Argument ('"'+$runner+'" reporting') -WorkingDirectory $projectRoot
    $trigger=New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
    $logon=New-ScheduledTaskTrigger -AtLogOn -User ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name)
    $principal=New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
    $settings=New-ScheduledTaskSettingsSet -Priority 4 -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 3) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskName $taskName -Action $taskAction -Trigger @($trigger,$logon) -Principal $principal -Settings $settings -Force | Out-Null
    Write-Output 'REPORTING_TASK_INSTALLED: every minute while signed in; no trading lifecycle actions.'
} elseif ($Action -eq 'Run') {
    $config=Get-Content -LiteralPath $configFile -Raw | ConvertFrom-Json
    $log=Join-Path $stateDir 'reporting-task.log'
    if ((Test-Path -LiteralPath $log) -and (Get-Item -LiteralPath $log).Length -gt 1048576) {
        Move-Item -LiteralPath $log -Destination ($log+'.previous') -Force
    }
    $env:PYTHONUTF8='1'
    if ($config.mode -eq 'fleet') {
        & $pythonPath $managePath product_fleet_reports tick --host $config.host --owner $config.owner >> $log 2>&1
    } else {
        & $pythonPath $managePath product_reporting_tick --account $config.account --owner $config.owner --terminal-path $config.terminal --interval 60 >> $log 2>&1
    }
    exit $LASTEXITCODE
} elseif ($Action -eq 'Disable') {
    Disable-ScheduledTask -TaskName $taskName | Out-Null
    Write-Output 'REPORTING_TASK_DISABLED: trading unchanged.'
} elseif ($Action -eq 'Remove') {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
    Write-Output 'REPORTING_TASK_REMOVED: reports and checkpoints retained; trading unchanged.'
} else {
    Get-ScheduledTask -TaskName $taskName | Select-Object TaskName,State | Format-List
    Get-ScheduledTaskInfo -TaskName $taskName | Select-Object LastRunTime,LastTaskResult,NextRunTime | Format-List
}
