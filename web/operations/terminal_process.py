import os
import subprocess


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
