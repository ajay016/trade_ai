"""Bounded recovery of private MT5 terminals after an interrupted LiveUpdate."""
from datetime import datetime, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess


def journal_time(day, row):
    stamp=re.search(r'\b(\d{2}:\d{2}:\d{2}\.\d+)\b',row)
    if not stamp:return None
    try:
        return datetime.combine(day.date(),datetime.strptime(stamp[1],'%H:%M:%S.%f').time())
    except ValueError:
        # A partially written/corrupt journal is not permission to recycle MT5.
        return None


def _journal(path, now):
    rows=[]
    # The update and failed restart can straddle midnight. Read only bounded
    # tails of these two local-date journals, preserving chronology and later
    # successful logins across the date boundary.
    for day in (now-timedelta(days=1),now):
        file=path.parent/'logs'/day.strftime('%Y%m%d.log')
        try:
            with file.open('rb') as stream:
                stream.seek(0,2)
                offset=max(0,stream.tell()-65536)//2*2
                stream.seek(offset)
                lines=stream.read(65536).decode('utf-16-le',errors='replace').splitlines()
                if offset:lines=lines[1:]  # Never interpret a truncated first row.
            rows.extend((file.name,row,journal_time(day,row)) for row in lines)
        except FileNotFoundError:continue
        except OSError:return []
    return rows


def expired_update_marker(path, *, now=None):
    now=now or datetime.now()
    rows=_journal(path, now)
    for index in range(len(rows)-1,-1,-1):
        filename,row,at=rows[index]
        match=re.search(r'cannot load config "([^"]+)" at start',row,re.I)
        if not match:continue
        cfg=Path(match[1])
        if (cfg.parent!=path.parent or not re.fullmatch(r'signaldesk-[a-f0-9]{32}\.ini',cfg.name)
                or cfg.exists()):return None
        if at is None:return None
        if not timedelta(0)<=now-at<=timedelta(hours=1):return None
        # A later authenticated session is not an abandoned updater launch.
        if any('authorized on ' in item.lower() or 'trading has been enabled' in item.lower()
               for _,item,_ in rows[index+1:]):return None
        if not any('liveupdate' in item.lower() and '/update' in item.lower()
                   and cfg.name.lower() in item.lower() and str(path.parent).lower() in item.lower()
                   and update_at is not None and timedelta(0)<=at-update_at<=timedelta(hours=1)
                   for _,item,update_at in rows[:index]):return None
        return hashlib.sha256((str(path).casefold()+filename+row).encode()).hexdigest()
    return None


def _stalled_single_update(rows, index, path, launch, suffix, now):
    """A first stalled update has no sharing violation. Require the complete exit journal."""
    if not suffix.startswith('/config:"signaldesk-') or index == 0 or index + 4 != len(rows):
        return False
    _, _, at = rows[index]
    if now - at < timedelta(minutes=5):
        return False
    config = path.parent / suffix.split('"')[1]
    expected = f'successfully initialized from start config "{config}"'

    def matches(row, source, message):
        _, line, stamp = row
        fields = line.casefold().split('\t')
        return (stamp is not None and len(fields) == 5 and fields[1] == '0'
                and fields[3] == source and fields[4].strip() == message.casefold())

    before = rows[index - 1]
    if not matches(before, 'startup', expected) or not timedelta(0) <= at-before[2] <= timedelta(seconds=30):
        return False
    if not matches(rows[index], 'liveupdate', launch + ' ' + suffix):
        return False
    last = at
    for row, text in zip(rows[index+1:], ('exit with code 0', 'stopped with 0', 'shutdown with 0')):
        if not matches(row, 'terminal', text) or not last <= row[2] <= at + timedelta(seconds=30):
            return False
        last = row[2]
    return True


def _abandoned_handoff(path, updater, now):
    """Return False for no proof, True for a copy collision, or the single updater's start time."""
    launch = f'start "{updater}" /update /path:"{path.parent}" /portable'.casefold()
    failed = f'failed to create copy {path} -> {updater} [32]'.casefold()
    rows = _journal(path, now)
    for index in range(len(rows)-1, -1, -1):
        _, line, at = rows[index]
        text = line.casefold()
        if any(word in text for word in ('authorized on ', 'trading has been enabled', 'launched with')):
            return False
        if 'liveupdate' in text and '/update' in text:
            if not at or not timedelta(minutes=3) <= now-at <= timedelta(days=1) or launch not in text:
                return False
            suffix = text.split(launch, 1)[1].strip()
            if suffix and not re.fullmatch(r'/config:"(?:signaldesk-[a-f0-9]{32}|observer-start)\.ini"', suffix):
                return False
            if suffix:
                try:
                    (path.parent / suffix.split('"')[1]).lstat()
                except FileNotFoundError:
                    pass
                else:
                    return False
            if any('liveupdate' in row.casefold() and failed in row.casefold() and stamp
                   and timedelta(0) <= at-stamp <= timedelta(seconds=30)
                   for _, row, stamp in rows[max(0,index-8):index]):
                return True
            if _stalled_single_update(rows, index, path, launch, suffix, now):
                return at
            return False
    return False


# Hold handles through the second image check. Never stop a terminal from
# the installation itself or a young updater which may still be installing.
_STOP_STALE_UPDATERS = r"""
$ErrorActionPreference = 'Stop'
$cutoff = [DateTime]::UtcNow.AddMinutes(-3)
$stale = @(foreach ($p in [Diagnostics.Process]::GetProcessesByName('terminal64')) {
    if ($p.HasExited) { continue }
    if (!$p.Path -or $p.Path -eq $env:TRADEHUM_INSTALL_IMAGE) { exit 2 }
    if ($p.Path -ne $env:TRADEHUM_UPDATE_IMAGE) { continue }
    $null = $p.Handle
    if ($p.Path -ne $env:TRADEHUM_UPDATE_IMAGE -or $p.StartTime.ToUniversalTime() -gt $cutoff) { exit 3 }
    $p
})
if (!$stale.Count) { exit 4 }
if ($env:TRADEHUM_UPDATE_STARTED) {
    # A clean handoff can be repaired only for the original, idle updater.
    # A later process at the same path could be a legitimate new update.
    if ($stale.Count -ne 1) { exit 6 }
    $expected = [DateTimeOffset]::FromUnixTimeSeconds([long]$env:TRADEHUM_UPDATE_STARTED).UtcDateTime
    $p = $stale[0]
    if ([math]::Abs(($p.StartTime.ToUniversalTime() - $expected).TotalSeconds) -gt 10) { exit 6 }
    $cpu = $p.TotalProcessorTime.Ticks
    Start-Sleep -Seconds 2
    $p.Refresh()
    if ($p.HasExited -or $p.TotalProcessorTime.Ticks -ne $cpu -or $p.Path -ne $env:TRADEHUM_UPDATE_IMAGE) { exit 6 }
    foreach ($other in [Diagnostics.Process]::GetProcessesByName('terminal64')) {
        if ($other.HasExited -or $other.Id -eq $p.Id) { continue }
        if (!$other.Path -or $other.Path -in @($env:TRADEHUM_INSTALL_IMAGE, $env:TRADEHUM_UPDATE_IMAGE)) { exit 6 }
    }
}
foreach ($p in $stale) {
    if (!$p.HasExited) { $p.Kill() }
}
foreach ($p in $stale) {
    if (!$p.WaitForExit(3000)) { exit 5 }
}
"""


def _stop_stale_updaters(path, updater, *, started=None):
    subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', _STOP_STALE_UPDATERS],
                   env={**os.environ, 'TRADEHUM_INSTALL_IMAGE':str(path), 'TRADEHUM_UPDATE_IMAGE':str(updater),
                        'TRADEHUM_UPDATE_STARTED':str(int(started.timestamp())) if started else ''},
                   check=True, capture_output=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)


def _support_download(path, cache, at, build, now):
    """Only permit a second quarantine after a *known* companion-only download."""
    wanted = {'mt5clwide64', 'mt5clwtst64'}
    found = set()
    for _, row, stamp in reversed(_journal(path, now)):
        if stamp is None or stamp >= at:
            continue
        if at-stamp > timedelta(hours=1) or 'launched with' in row.casefold():
            break
        fields = row.casefold().split('\t')
        if len(fields) != 5 or fields[3] != 'liveupdate':
            continue
        text = fields[4].strip()
        if not text.endswith("' saved"):
            continue
        match = re.fullmatch(re.escape(f"'{cache}{os.sep}".casefold()) + r"([a-z0-9]+)\.([0-9]{1,6})' saved", text)
        if (not match or fields[1] != '0' or match[1] not in wanted
                or not 0 < int(match[2]) <= build):
            return False
        found.add(match[1])
    return found == wanted


def _full_download(path, cache, before, now):
    """Bind a terminal + editor update to the last running installation and one build."""
    prefix = re.escape(f"'{cache}{os.sep}".casefold())
    saved = {}
    for _, row, stamp in reversed(_journal(path, now)):
        if stamp is None or stamp >= before:
            continue
        fields = row.casefold().split('\t')
        if len(fields) != 5:
            continue
        source, text = fields[3], fields[4].strip()
        if source == 'terminal' and 'launched with' in text:
            break
        if source != 'liveupdate':
            continue
        if text == 'downloaded successfully':
            if fields[1] == '0' and set(saved) == {'mt5clw64', 'mt5clwide64'} and len(set(saved.values())) == 1:
                return saved['mt5clw64']
            return None
        if text.endswith("' saved"):
            match = re.fullmatch(prefix + r"(mt5clw64|mt5clwide64)\.([1-9][0-9]{0,5})' saved", text)
            if fields[1] != '0' or not match or match[1] in saved:
                return None
            saved[match[1]] = match[2]
    return None


def _verify_cache(profile, path):
    from operations.terminal_profile import _verify_origin, _check_entry
    if not profile.is_absolute() or '..' in profile.parts or profile.drive.startswith('\\'):
        raise ValueError('Invalid roaming folder')
    cache = profile / 'liveupdate'
    for folder in (*reversed(cache.parents), cache):
        _check_entry(folder.lstat(), directory=True)
    if not _verify_origin(profile, path.parent):
        raise ValueError('Unconfirmed updater ownership')


def _defer_permission_update(path, profile, build, images):
    """Keep an unattended updater out of the encrypted permission restart."""
    from operations.terminal_profile import _check_entry
    _verify_cache(profile, path)
    cache = profile / 'liveupdate'
    for program in ('mt5clw64', 'mt5clwide64'):
        item = (cache / f'{program}.{build}').lstat()
        _check_entry(item, directory=False)
        if item.st_nlink != 1 or not 0 < item.st_size <= 256 * 1024 * 1024:
            raise ValueError('Invalid update payload')
    # Never overwrite evidence, unpack a vendor payload or edit update settings.
    target = profile / f'liveupdate.deferred.{build}'
    if os.path.lexists(target) or images().intersection({path, cache/'terminal64.exe'}):
        raise ValueError('Pending update requires review')
    cache.rename(target)


def guard_managed_start(path, *, now=None, permission_restart=False):
    """Avoid stacking another updater on a stopped account's locked cache."""
    from operations.terminal_desktop import name_for
    from operations.mt5_components import plan_for
    from operations.terminal_profile import profile_path, _check_entry
    from reporting.mt5_source import terminal_paths, CaptureError

    def images():
        names, complete = terminal_paths()
        if not complete:
            raise ValueError('PORTABLE_START_NOT_CONFIRMED')
        return {Path(name) for name in names}

    if not name_for(path) or not os.environ.get('APPDATA'):
        raise ValueError('PORTABLE_START_NOT_CONFIRMED')
    profile = profile_path(os.environ['APPDATA'], path.parent)
    cache = profile / 'liveupdate'
    updater = cache / 'terminal64.exe'
    try:
        running = images()
        if path in running:
            raise ValueError('PORTABLE_START_NOT_CONFIRMED')
        now = now or datetime.now()
        if updater not in running:
            plan = plan_for(path)
            if permission_restart and plan.build and os.path.lexists(cache):
                build = _full_download(path, cache, now, now)
                if build:
                    _defer_permission_update(path, profile, build, images)
            plan.install(path)
            return
        _verify_cache(profile, path)
        _check_entry(updater.lstat(), directory=False)
        if updater.stat().st_nlink != 1:
            raise ValueError('Unconfirmed updater ownership')
        evidence = _abandoned_handoff(path, updater, now)
        if not evidence:
            raise ValueError('Unconfirmed updater handoff')
        plan = plan_for(path)
        # A complete vendor update is distinct from a missing companion pair.
        # Allow one stalled handoff per build, with the original time-bound
        # process proof and both installed companion files already verified.
        build = (_full_download(path, cache, evidence, now)
                 if isinstance(evidence, datetime) and plan.build and not plan.missing else None)
        saved = profile / 'liveupdate.interrupted'
        if build:
            saved = profile / f'liveupdate.stalled.{build}'
            if os.path.lexists(saved):
                raise ValueError('Repeated stalled update')
        elif os.path.lexists(saved):
            _check_entry(saved.lstat(), directory=True)
            saved = profile / 'liveupdate.reviewed'
            if (os.path.lexists(saved) or not isinstance(evidence, datetime) or len(plan.missing) != 2
                    or not _support_download(path, cache, evidence, plan.build, now)):
                raise ValueError('Previous repair needs review')
        if isinstance(evidence, datetime):
            _stop_stale_updaters(path, updater, started=evidence)
        else:
            _stop_stale_updaters(path, updater)
        if images().intersection({path, updater}):
            raise ValueError('Handoff still running')
        cache.rename(saved)
        plan.install(path)
    except (OSError, ValueError, CaptureError, subprocess.SubprocessError):
        raise ValueError('PORTABLE_START_NOT_CONFIRMED') from None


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
