"""One recovery of a managed terminal restarted with an expired login file."""
from datetime import datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


def expired_update_marker(path, *, now=None):
    now=now or datetime.now()
    files=sorted((path.parent/'logs').glob('????????.log'),reverse=True)
    if not files:return None
    file=files[0]
    try:
        day=datetime.strptime(file.stem,'%Y%m%d')
        with file.open('rb') as stream:
            stream.seek(max(0,file.stat().st_size-65536)//2*2)
            rows=stream.read().decode('utf-16-le',errors='replace').splitlines()
    except (OSError,ValueError):return None
    for index in range(len(rows)-1,-1,-1):
        row=rows[index]
        match=re.search(r'cannot load config "([^"]+)" at start',row,re.I)
        if not match:continue
        cfg=Path(match[1])
        if (cfg.parent!=path.parent or not re.fullmatch(r'signaldesk-[a-f0-9]{32}\.ini',cfg.name)
                or cfg.exists()):return None
        stamp=re.search(r'\b(\d{2}:\d{2}:\d{2}\.\d+)\b',row)
        if not stamp:return None
        at=datetime.combine(day.date(),datetime.strptime(stamp[1],'%H:%M:%S.%f').time())
        if not timedelta(0)<=now-at<=timedelta(hours=1):return None
        # A later authenticated session is not an abandoned updater launch.
        if any('authorized on ' in item.lower() or 'trading has been enabled' in item.lower()
               for item in rows[index+1:]):return None
        if not any('liveupdate' in item.lower() and '/update' in item.lower()
                   and cfg.name.lower() in item.lower() and str(path.parent).lower() in item.lower()
                   for item in rows[:index]):return None
        return hashlib.sha256((str(path).casefold()+file.name+row).encode()).hexdigest()
    return None


RECYCLE = r'''
$ErrorActionPreference='Stop'
$target=[IO.Path]::GetFullPath($env:SIGNALDESK_TERMINAL)
$matches=@(Get-Process -Name terminal64 -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $target })
if ($matches.Count -gt 3) { exit 2 }
foreach($process in $matches) {
    if ($process.HasExited) { continue }
    if ($process.Path -ne $target) { exit 2 }
    $null=$process.CloseMainWindow()
    if (-not $process.WaitForExit(2000)) {
        # Dedicated managed terminal, IPC unavailable after a proved failed
        # updater restart. Broker positions are not closed by ending the app.
        $process.Kill()
        if (-not $process.WaitForExit(5000)) { exit 3 }
    }
}
if (@(Get-Process -Name terminal64 -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $target }).Count) { exit 4 }
'''


def recycle_terminal(path):
    result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',RECYCLE],
        env={**os.environ,'SIGNALDESK_TERMINAL':str(path)},capture_output=True,timeout=30,
        creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:raise ValueError('ACCOUNT_TERMINAL_UPDATE_RECOVERY_UNCONFIRMED')


def recover_expired_update_launch(path, workspace, *, now=None, recycle=recycle_terminal):
    marker=expired_update_marker(path,now=now)
    if marker is None:return False
    folder=Path(workspace)/'.terminal-update-recovery'
    for part in (folder,*folder.parents):
        if part.is_symlink() or part.is_junction():raise ValueError('ACCOUNT_RECOVERY_STORAGE_REDIRECTED')
    folder.mkdir(parents=True,exist_ok=True)
    # Write before acting: uncertain termination must not cause an endless
    # close/relaunch loop on this same update event. Never delete this marker.
    try:
        with (folder/(marker+'.json')).open('x',encoding='utf8') as stream:
            json.dump({'event':marker,'attempted_at':datetime.now().isoformat()},stream)
    except FileExistsError:return False
    recycle(path)
    return True
