param(
    [Parameter(Mandatory)][guid]$Node,
    [Parameter(Mandatory)][ValidateRange(1,2147483647)][int]$OwnerId
)
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$taskName = 'SignalDesk-ManagedHost-' + $Node.ToString()
$runner = Join-Path $PSScriptRoot 'product_task_hidden.py'
$pythonw = Join-Path $root 'web\.venv\Scripts\pythonw.exe'
$expectedArgs = '"' + $runner + '" host --host ' + $Node + ' --owner-id ' + $OwnerId
$mutex = New-Object System.Threading.Mutex($false, ('Local\SignalDeskReload-' + $Node))
$acquired = $false
try {
    $acquired = $mutex.WaitOne(0)
    if (!$acquired) { throw 'RELOAD_ALREADY_RUNNING' }
    $task = Get-ScheduledTask -TaskName $taskName -ErrorAction Stop
    # Never stop an arbitrary task or silently replace another owner's action.
    if (@($task.Actions).Count -ne 1 -or $task.Actions[0].Execute -ne $pythonw -or
        $task.Actions[0].Arguments -ne $expectedArgs -or $task.State -eq 'Disabled') {
        throw 'RELOAD_TASK_IDENTITY_MISMATCH'
    }
    $folder = Join-Path $root 'data\product_platform'
    $history = Join-Path $folder ('host-reload-' + $Node + '.jsonl')
    if (Test-Path -LiteralPath $history) {
        $last = Get-Content -LiteralPath $history -Tail 1 | ConvertFrom-Json
        if (([DateTimeOffset]::UtcNow - [DateTimeOffset]::Parse($last.at)).TotalSeconds -lt 60) {
            throw 'RELOAD_RECENTLY_REQUESTED'
        }
    }
    function Write-ReloadEvent([string]$Stage) {
        @{at=[DateTimeOffset]::UtcNow.ToString('o');host=$Node.ToString();owner=$OwnerId;stage=$Stage} |
            ConvertTo-Json -Compress | Add-Content -LiteralPath $history -Encoding UTF8
    }
    # Capture handles to the task's Python tree; only observe children, never kill by saved PID.
    $all = @(Get-CimInstance Win32_Process)
    $roots = @($all | Where-Object { $_.ExecutablePath -eq $pythonw -and $_.CommandLine.Contains($expectedArgs) })
    if ($task.State -eq 'Running' -and $roots.Count -ne 1) { throw 'RELOAD_PROCESS_IDENTITY_UNCONFIRMED' }
    $ids = [System.Collections.Generic.HashSet[int]]::new()
    foreach ($item in $roots) { [void]$ids.Add([int]$item.ProcessId) }
    do {
        $before = $ids.Count
        foreach ($item in $all) { if ($ids.Contains([int]$item.ParentProcessId)) { [void]$ids.Add([int]$item.ProcessId) } }
    } while ($ids.Count -ne $before)
    $allowedPython = @($pythonw, (Join-Path $root 'web\.venv\Scripts\python.exe'),
        (Join-Path $root 'venv\Scripts\python.exe'), (Join-Path $root 'venv\Scripts\pythonw.exe'))
    foreach ($config in @((Join-Path $root 'web\.venv\pyvenv.cfg'),(Join-Path $root 'venv\pyvenv.cfg'))) {
        if (Test-Path -LiteralPath $config) {
            $homeLine = Get-Content -LiteralPath $config | Where-Object { $_ -match '^home\s*=\s*' } | Select-Object -First 1
            if ($homeLine) {
                $pythonHome = ($homeLine -split '=',2)[1].Trim()
                $allowedPython += (Join-Path $pythonHome 'python.exe'), (Join-Path $pythonHome 'pythonw.exe')
            }
        }
    }
    $handles = @()
    foreach ($idValue in $ids) {
        $item = $all | Where-Object { $_.ProcessId -eq $idValue } | Select-Object -First 1
        # MT5 and other native processes stay open. Only the verified task's Python tree is reloaded.
        if ($item.Name -notin @('python.exe','pythonw.exe')) { continue }
        if ($item.ExecutablePath -notin $allowedPython) { throw 'RELOAD_CHILD_IDENTITY_UNCONFIRMED' }
        try {
            $handle = [System.Diagnostics.Process]::GetProcessById($idValue); $null=$handle.Handle
            if ([Math]::Abs(($handle.StartTime.ToUniversalTime() - $item.CreationDate.ToUniversalTime()).TotalMilliseconds) -gt 1) {
                $handle.Dispose(); throw 'RELOAD_PROCESS_CHANGED'
            }
            $handles += $handle
        }
        catch [System.ArgumentException] { }
    }
    Write-ReloadEvent 'REQUESTED'
    $collectorFolder = Join-Path $folder 'telegram_collector'
    $collectorLock = Join-Path $collectorFolder 'collector.lock'
    $collectorStop = Join-Path $collectorFolder 'collector.stop'
    $ownedStop = $null
    try {
        # A collector launched outside the scheduled task can own the same session.
        # Let it finish its current publish while the gateway is still available.
        if ([IO.File]::Exists($collectorLock) -and -not [IO.File]::Exists($collectorStop)) {
            $ownedStop = [IO.File]::Open($collectorStop, 'CreateNew', 'Write', 'Read')
            $releaseBy = [DateTimeOffset]::UtcNow.AddSeconds(8)
            do {
                try {
                    $lockProbe = [IO.File]::Open($collectorLock, 'Open', 'Read', 'None')
                    $lockProbe.Dispose()
                    break
                } catch [IO.IOException] {
                    if ([DateTimeOffset]::UtcNow -ge $releaseBy) { throw 'RELOAD_COLLECTOR_BUSY' }
                    Start-Sleep -Milliseconds 100
                }
            } while ($true)
        }
        Stop-ScheduledTask -TaskName $taskName
        # Task Scheduler may stop only its launcher. Retained handles prevent PID reuse
        # from turning this into a kill of another application. No image-name-wide kill.
        foreach ($handle in $handles) { if (!$handle.HasExited) { $handle.Kill() } }
        $deadline = [DateTimeOffset]::UtcNow.AddSeconds(20)
        do {
            $state = (Get-ScheduledTask -TaskName $taskName).State
            $alive = @($handles | Where-Object { !$_.HasExited })
            if ($state -notin @('Running','Queued') -and $alive.Count -eq 0) { break }
            Start-Sleep -Milliseconds 250
        } while ([DateTimeOffset]::UtcNow -lt $deadline)
        if ($state -in @('Running','Queued') -or $alive.Count -gt 0) { throw 'RELOAD_STOP_UNCONFIRMED' }
        Write-ReloadEvent 'OLD_TASK_STOPPED'
        if ($null -ne $ownedStop) {
            $ownedStop.Dispose()
            Remove-Item -LiteralPath $collectorStop
            $ownedStop = $null
        }
        Start-ScheduledTask -TaskName $taskName
        Write-ReloadEvent 'START_REQUESTED'
        'RELOAD_START_REQUESTED'
    } catch {
        Write-ReloadEvent 'FAILED_CHECK_STATUS'
        throw
    } finally {
        if ($null -ne $ownedStop) {
            $ownedStop.Dispose()
            Remove-Item -LiteralPath $collectorStop
        }
        foreach ($handle in $handles) { $handle.Dispose() }
    }
} finally {
    if ($acquired) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
