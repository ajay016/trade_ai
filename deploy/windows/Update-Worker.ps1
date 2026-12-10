#Requires -RunAsAdministrator
[CmdletBinding()]
param()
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
    if ((Test-Path -LiteralPath $marker) -and (Get-Content -LiteralPath $marker -Raw).Trim() -eq $release.digest) {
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
    Set-ScheduledTask -TaskPath '\' -TaskName $name -Action $next | Out-Null
    Write-Host 'Release staged. It takes effect on the next worker PC restart. Check its reported release in Windows hosting.'
} finally {
    if ($acquired) { $lock.ReleaseMutex() }
    $lock.Dispose()
}
