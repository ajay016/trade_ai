param([Parameter(Mandatory)][string]$FixtureFile)
$ErrorActionPreference='Stop'
$fixture=Get-Content -LiteralPath $FixtureFile -Raw | ConvertFrom-Json
$testRoot=$fixture.root
$node=$fixture.node
$name='SignalDesk-ManagedHost-'+$node
$pythonw=Join-Path $testRoot 'web\.venv\Scripts\pythonw.exe'
$runner=Join-Path $testRoot 'web\scripts\product_task_hidden.py'
$pidFile=Join-Path $testRoot 'web\scripts\pids.json'
$action=New-ScheduledTaskAction -Execute $pythonw -Argument ('"'+$runner+'" host --host '+$node+' --owner-id 1') -WorkingDirectory $testRoot
$identity=[System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal=New-ScheduledTaskPrincipal -UserId $identity -LogonType Interactive -RunLevel Limited
$settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
try {
 Register-ScheduledTask -TaskName $name -Action $action -Principal $principal -Settings $settings | Out-Null
 Start-ScheduledTask -TaskName $name
 $deadline=(Get-Date).AddSeconds(15)
 while(!(Test-Path -LiteralPath $pidFile) -and (Get-Date) -lt $deadline){Start-Sleep -Milliseconds 200}
 $before=Get-Content -LiteralPath $pidFile -Raw | ConvertFrom-Json
 $parent=[System.Diagnostics.Process]::GetProcessById($before.parent);$null=$parent.Handle
 $child=[System.Diagnostics.Process]::GetProcessById($before.child);$null=$child.Handle
 $native=[System.Diagnostics.Process]::GetProcessById($before.native);$null=$native.Handle
 $ErrorActionPreference='Continue'
 $wrongOwner=& powershell.exe -NoProfile -NonInteractive -File (Join-Path $testRoot 'web/scripts/product_host_reload.ps1') -Node $node -OwnerId 2 2>&1
 $ErrorActionPreference='Stop'
 if($LASTEXITCODE -eq 0 -or ($wrongOwner -join ' ') -notmatch 'RELOAD_TASK_IDENTITY_MISMATCH' -or $parent.HasExited){throw 'Wrong-owner task guard failed'}
 $result=& powershell.exe -NoProfile -NonInteractive -File (Join-Path $testRoot 'web\scripts\product_host_reload.ps1') -Node $node -OwnerId 1 2>&1
 if($LASTEXITCODE -ne 0){throw ('Dummy reload failed: '+($result -join ' '))}
 $deadline=(Get-Date).AddSeconds(15)
 do {
  Start-Sleep -Milliseconds 200
  $after=Get-Content -LiteralPath $pidFile -Raw | ConvertFrom-Json
 } while($after.parent -eq $before.parent -and (Get-Date) -lt $deadline)
 if(!$parent.HasExited -or !$child.HasExited -or $after.parent -eq $before.parent){throw 'Dummy process tree did not reload'}
 $newParent=[System.Diagnostics.Process]::GetProcessById($after.parent);$null=$newParent.Handle
 $newChild=[System.Diagnostics.Process]::GetProcessById($after.child);$null=$newChild.Handle
 $newNative=[System.Diagnostics.Process]::GetProcessById($after.native);$null=$newNative.Handle
 if($native.HasExited){throw 'Native child was interrupted'}
 $ErrorActionPreference='Continue'
 $repeat=& powershell.exe -NoProfile -NonInteractive -File (Join-Path $testRoot 'web\scripts\product_host_reload.ps1') -Node $node -OwnerId 1 2>&1
 $ErrorActionPreference='Stop'
 if($LASTEXITCODE -eq 0 -or ($repeat -join ' ') -notmatch 'RELOAD_RECENTLY_REQUESTED'){throw 'Repeat protection failed'}
 'PASS: wrong owner refused; old Python tree exited; native process preserved; new tree started; repeated reload refused.'
} finally {
 Stop-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
 Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
 foreach($handle in @($parent,$child,$native,$newParent,$newChild,$newNative)) {if($handle){if(!$handle.HasExited){$handle.Kill()};$handle.Dispose()}}
}
