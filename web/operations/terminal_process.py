import os
import subprocess


def remove_private_files(root, account_id, terminal=None):
    """Remove only the UUID-scoped worker data and the verified private installation."""
    import hashlib
    import re
    import shutil
    from uuid import UUID
    from .transfer_files import checked

    account = str(UUID(str(account_id)))
    workspace = checked(root / 'workspaces' / account)
    folders = [workspace]
    if terminal is not None:
        if terminal.parent.name.lower() not in (account, UUID(account).hex) or terminal.name.lower() != 'terminal64.exe':
            raise ValueError('Invalid private terminal')
        checked(terminal)
        lock = hashlib.sha256(str(terminal.resolve()).casefold().encode()).hexdigest() + '.lock'
        checked(workspace.parent / '.terminal-locks' / lock).unlink(missing_ok=True)
        folders.append(checked(terminal.parent))
    configs = checked(root / 'configs')
    for path in configs.glob(account + '*.json'):
        if re.fullmatch(re.escape(account) + r'(?:\.[0-9a-f]{64})?\.json', path.name):
            checked(path).unlink(missing_ok=True)
    for folder in folders:
        try:
            folder.stat()
        except FileNotFoundError:
            continue
        shutil.rmtree(folder)
    if terminal is not None:
        # A retry must also check AppData when the installation is already gone.
        from .terminal_profile import remove_private_profile
        remove_private_profile(terminal.parent)


def imported_terminal_absent(terminal):
    """Observe an imported installation without attaching to MT5 or stopping it."""
    import json
    from pathlib import Path
    terminal = Path(terminal)
    if (os.name != 'nt' or not terminal.is_absolute() or terminal.name.lower() != 'terminal64.exe'
            or terminal.drive.startswith('\\\\') or '..' in terminal.parts):
        return False
    if any(part.is_symlink() or part.is_junction() for part in (terminal, *terminal.parents)):
        return False
    script = """
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$images = @(foreach ($process in [System.Diagnostics.Process]::GetProcessesByName('terminal64')) {
    if ($process.HasExited) { continue }
    if (-not $process.Path) { throw 'Cannot identify terminal process' }
    $process.Path
})
ConvertTo-Json -InputObject $images -Compress
"""
    result = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],
        capture_output=True, encoding='utf-8', errors='strict', timeout=10, check=True,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    try:
        images = json.loads(result.stdout)
    except (UnicodeError, ValueError):
        return False
    if not isinstance(images,list):
        return False
    for name in images:
        if not isinstance(name,str) or not Path(name).is_absolute():
            return False
        # Compare actual file identities too, including short paths and hard links.
        if Path(name) == terminal or (terminal.exists() and terminal.samefile(name)):
            return False
    return True


def stop_terminal(terminal):
    # Keep a process handle while checking its image and waiting for exit.
    # A PID alone can be recycled, and other accounts run the same binary name.
    subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', """
$ErrorActionPreference = 'Stop'
# No matching process is a successful, already-stopped terminal.
foreach ($process in [System.Diagnostics.Process]::GetProcessesByName('terminal64')) {
    if (-not $process.HasExited -and -not $process.Path) { throw 'Cannot identify terminal process' }
    if ($process.Path -ne $env:SIGNALDESK_TERMINAL) { continue }
    if ($process.HasExited) { continue }
    $null = $process.Handle
    if ($process.Path -ne $env:SIGNALDESK_TERMINAL) { throw 'Terminal image changed' }
    if ($process.CloseMainWindow() -and $process.WaitForExit(10000)) { continue }
    if (-not $process.HasExited) { $process.Kill() }
    if (-not $process.WaitForExit(5000)) { throw 'Terminal still running' }
}
"""], env={**os.environ, 'SIGNALDESK_TERMINAL': str(terminal)}, check=True,
        capture_output=True, timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
