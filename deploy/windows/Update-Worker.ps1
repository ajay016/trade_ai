#Requires -RunAsAdministrator
[CmdletBinding()]
param([switch]$ActivateIdle)
$ErrorActionPreference = 'Stop'
$env:PSModulePath = (Join-Path $PSHOME 'Modules') + [IO.Path]::PathSeparator + $env:PSModulePath
$root = 'C:\ProgramData\TradeHum\worker'
$versions = Join-Path $root 'versions'
$name = 'TradeHum Remote Worker'
$lock = [Threading.Mutex]::new($false, 'Global\TradeHumWorkerReleaseSetup')
try {
    try { $acquired = $lock.WaitOne(0) } catch [Threading.AbandonedMutexException] { $acquired = $true }
    if (!$acquired) { throw 'Another worker update is being staged.' }
    $task = Get-ScheduledTask -TaskPath '\' -TaskName $name
    $exe = "$root\env\Scripts\python.exe"
    $action = $task.Actions[0]
    $old = [IO.Path]::GetFullPath($action.WorkingDirectory)
    if ($task.Actions.Count -ne 1 -or $action.Execute -ne $exe -or
        $task.Principal.UserId -notin @('NT AUTHORITY\LOCAL SERVICE','LOCAL SERVICE','LocalService','S-1-5-19') -or
        !(Test-Path -LiteralPath "$root\state\host.dpapi")) { throw 'Expected an enrolled TradeHum worker.' }
    $previous = ''
    if ($old -eq $root) {
        if ($action.Arguments -ne '-E -s -m operations.remote_agent serve') { throw 'Unknown worker action.' }
    } else {
        $previous = Split-Path -Leaf $old
        if ((Split-Path -Parent $old) -ne $versions -or $previous -notmatch '^[a-f0-9]{32}$' -or
            $action.Arguments -ne '-E -s worker_boot.py') { throw 'Unknown installed worker generation.' }
    }
    foreach ($dir in @((Split-Path -Parent $root),$root,$versions,$old)) {
        if ((Test-Path -LiteralPath $dir) -and ((Get-Item -LiteralPath $dir).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Redirected worker directory.' }
    }
    $release = Get-Content -LiteralPath "$PSScriptRoot\update.json" -Raw | ConvertFrom-Json
    $payload = "$PSScriptRoot\windows-worker.zip"
    if ($release.digest -notmatch '^[a-f0-9]{64}$' -or $release.payload -ne (Get-FileHash -LiteralPath $payload -Algorithm SHA256).Hash) { throw 'Worker archive checksum mismatch.' }
    $marker = Join-Path $old 'worker-release.txt'
    if (!$ActivateIdle -and (Test-Path -LiteralPath $marker) -and (Get-Content -LiteralPath $marker -Raw).Trim() -eq $release.digest) {
        Write-Host 'This version is already selected for the next worker start.'
        return
    }
    if (!(Test-Path -LiteralPath $versions)) { New-Item -ItemType Directory -Path $versions | Out-Null }
    $folder = Join-Path $versions ([guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $folder | Out-Null
    Expand-Archive -LiteralPath $payload -DestinationPath $folder
    Copy-Item -LiteralPath "$PSScriptRoot\worker_boot.py" -Destination $folder
    Set-Content -LiteralPath "$folder\worker-release.txt" -Value $release.digest -Encoding Ascii
    @{host=([guid]$release.host).ToString(); previous=$previous} | ConvertTo-Json | Set-Content -LiteralPath "$folder\activation.json" -Encoding Ascii
    $next = New-ScheduledTaskAction -Execute $exe -Argument '-E -s worker_boot.py' -WorkingDirectory $folder
    if ($ActivateIdle) {
        $terminals = Join-Path (Split-Path -Parent $root) 'terminals'
        if ((Test-Path -LiteralPath $terminals) -and (((Get-Item -LiteralPath $terminals).Attributes -band [IO.FileAttributes]::ReparsePoint) -or (Get-ChildItem -LiteralPath $terminals -Force))) {
            throw 'A terminal directory still exists. Finish cleanup before updating.'
        }
        # The signed gateway grant permits downloading code only. Recheck the
        # machine identity and empty server under its own Windows identity.
        $id = ([guid]$release.host).ToString()
        $checkName = 'TradeHum verify update ' + [guid]::NewGuid()
        $probe = New-ScheduledTaskAction -Execute $exe -Argument "-E -s -m operations.remote_agent release-check --account $id --require-idle" -WorkingDirectory $folder
        $identity = New-ScheduledTaskPrincipal -UserId 'NT AUTHORITY\LOCAL SERVICE' -LogonType ServiceAccount -RunLevel Limited
        Register-ScheduledTask -TaskName $checkName -Action $probe -Principal $identity | Out-Null
        try {
            Start-ScheduledTask -TaskName $checkName
            $until = (Get-Date).AddSeconds(45)
            do {
                Start-Sleep -Milliseconds 400
                $info = Get-ScheduledTaskInfo -TaskName $checkName
                $state = (Get-ScheduledTask -TaskName $checkName).State
            } while (($info.LastRunTime.Year -lt 2000 -or $state -in @('Running','Queued')) -and (Get-Date) -lt $until)
            if ($info.LastRunTime.Year -lt 2000 -or $info.LastTaskResult -ne 0 -or $state -ne 'Ready') {
                throw 'Could not verify this machine, its release or its paused, empty status. The current worker was left in place.'
            }
        } finally { Unregister-ScheduledTask -TaskName $checkName -Confirm:$false }
        Stop-ScheduledTask -TaskPath '\' -TaskName $name
        $until = (Get-Date).AddSeconds(30)
        while ((Get-ScheduledTask -TaskPath '\' -TaskName $name).State -ne 'Ready') {
            if ((Get-Date) -ge $until) { throw 'Worker has not stopped. Check its task before retrying.' }
            Start-Sleep -Milliseconds 400
        }
        try {
            Set-ScheduledTask -TaskPath '\' -TaskName $name -Action $next | Out-Null
            Start-ScheduledTask -TaskPath '\' -TaskName $name
            Start-Sleep -Seconds 4
            if ((Get-ScheduledTask -TaskPath '\' -TaskName $name).State -ne 'Running') { throw 'Worker startup failed.' }
        } catch {
            Set-ScheduledTask -TaskPath '\' -TaskName $name -Action $action | Out-Null
            Start-ScheduledTask -TaskPath '\' -TaskName $name
            throw
        }
        Write-Host 'Worker task restarted. Confirm the running release in Windows hosting before resuming assignments.'
        return
    }
    Set-ScheduledTask -TaskPath '\' -TaskName $name -Action $next | Out-Null
    Write-Host 'Release staged for the next worker task start. Wait for the update command to finish, then check the running version in Windows hosting. No PC reboot is required.'
} finally {
    if ($acquired) { $lock.ReleaseMutex() }
    $lock.Dispose()
}
