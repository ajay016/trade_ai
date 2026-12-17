"""Give each managed MT5 its own non-interactive desktop in the existing service station."""
import ctypes as c
from ctypes import wintypes as w
import os
from pathlib import Path
import subprocess
import sys
from uuid import UUID
import weakref

ROOT = Path(r'C:\ProgramData\TradeHum\terminals')


def name_for(path):
    path = Path(path)
    if os.name != 'nt' or path.parent.parent != ROOT or path.name.lower() != 'terminal64.exe':
        return None
    key = UUID(path.parent.name)
    if key.hex != path.parent.name.lower() or path.resolve() != path:
        raise ValueError('REDIRECTED_TERMINAL_PATH')
    return 'TradeHum-' + key.hex


def _user():
    user = c.WinDLL('user32', use_last_error=True)
    user.OpenDesktopW.restype = user.CreateDesktopExW.restype = user.GetThreadDesktop.restype = w.HANDLE
    user.SetThreadDesktop.argtypes = user.CloseDesktop.argtypes = [w.HANDLE]
    user.GetUserObjectInformationW.argtypes = [w.HANDLE, w.INT, w.LPVOID, w.DWORD, c.POINTER(w.DWORD)]
    return user


def current_name():
    user = _user()
    desk = user.GetThreadDesktop(c.windll.kernel32.GetCurrentThreadId())
    name, size = c.create_unicode_buffer(256), w.DWORD()
    if not desk or not user.GetUserObjectInformationW(desk, 2, name, c.sizeof(name), c.byref(size)):
        raise c.WinError(c.get_last_error())
    return name.value


# A read-only helper needs window access on its own desktop. Reopening it
# should not require switching the visible desktop or installing hooks.
ACCESS = 0x0001 | 0x0002 | 0x0004 | 0x0040 | 0x0080


def join(path, *, create=False):
    """Called only in a short-lived child, never from the agent's polling thread."""
    name = name_for(path)
    if not name:
        return None
    if current_name() == name:
        return name
    user = _user()
    # 4 MiB per desktop avoids competing for the small service desktop heap.
    # No registry edit, interactive desktop switch or change to the service user.
    desk = user.OpenDesktopW(name, 0, False, ACCESS)
    if not desk:
        if c.get_last_error() != 2:
            raise c.WinError(c.get_last_error())
        if not create:
            return None  # Older workers may already have this terminal running.
        desk = user.CreateDesktopExW(name, None, None, 0, 0x01ff, None, 4096, None)
    if not desk:
        raise c.WinError(c.get_last_error())
    if not user.SetThreadDesktop(desk):
        error = c.get_last_error()
        user.CloseDesktop(desk)
        raise c.WinError(error)
    # Win32 releases the assigned desktop with this process and its terminal.
    return name


class Startup(c.Structure):
    _fields_ = [('cb', w.DWORD), ('reserved', w.LPWSTR), ('desktop', w.LPWSTR), ('title', w.LPWSTR),
                ('geometry', w.DWORD * 7), ('flags', w.DWORD), ('show', w.WORD), ('cbReserved', w.WORD),
                ('reserved2', c.c_void_p), ('stdin', w.HANDLE), ('stdout', w.HANDLE), ('stderr', w.HANDLE)]


class ProcessInfo(c.Structure):
    _fields_ = [('process', w.HANDLE), ('thread', w.HANDLE), ('pid', w.DWORD), ('tid', w.DWORD)]


class Child:
    def __init__(self, kernel, info):
        self.pid, self.handle, self.kernel = info.pid, info.process, kernel
        kernel.CloseHandle(info.thread)
        weakref.finalize(self, kernel.CloseHandle, self.handle)

    def poll(self):
        result = self.kernel.WaitForSingleObject(self.handle, 0)
        if result == 0xffffffff:
            raise c.WinError(c.get_last_error())
        return None if result == 258 else 0


def start(args):
    """Explicit lpDesktop is necessary because Popen cannot set it on Windows."""
    path = Path(args[0])
    if name_for(path):
        from operations.terminal_update_recovery import guard_managed_start
        guard_managed_start(path, permission_restart=any(
            str(arg).startswith('/profile:SignalDesk-Execution-') for arg in args[1:]))
    name = join(path, create=True)
    if not name:
        startup = subprocess.STARTUPINFO()
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startup.wShowWindow = 0
        return subprocess.Popen(args, cwd=path.parent, startupinfo=startup, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    child = _launch(path, args, name)
    child.desktop = path
    return child


def _launch(path, args, name, *, pipes=None, cwd=None):
    kernel = c.WinDLL('kernel32', use_last_error=True)
    kernel.CreateProcessW.argtypes = [w.LPCWSTR, w.LPWSTR, c.c_void_p, c.c_void_p, w.BOOL,
        w.DWORD, c.c_void_p, w.LPCWSTR, c.POINTER(Startup), c.POINTER(ProcessInfo)]
    kernel.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
    kernel.WaitForSingleObject.restype = w.DWORD
    kernel.CloseHandle.argtypes = [w.HANDLE]
    startup = Startup(cb=c.sizeof(Startup), desktop=name, flags=1, show=0)
    if pipes:
        startup.flags |= 0x100  # STARTF_USESTDHANDLES
        startup.stdin, startup.stdout, startup.stderr = pipes
    command = c.create_unicode_buffer(subprocess.list2cmdline(args))
    info = ProcessInfo()
    if not kernel.CreateProcessW(str(path), command, None, None, bool(pipes), subprocess.CREATE_NO_WINDOW,
                                 None, str(cwd or path.parent), c.byref(startup), c.byref(info)):
        raise c.WinError(c.get_last_error())
    return Child(kernel, info)


def start_probe(path, action, *, child=False, transfer=None):
    """Select the terminal desktop before MT5 or any of its IPC threads load.

    Only called inside the dedicated, single-use helper before reading stdin.
    Keep its existing private pipe, never put job contents in a command line.
    """
    name = name_for(path)
    if not name:
        return
    limits = {'verify':106, 'observe':17, 'report':23, 'activate':90, 'prepare':40, 'reconcile':40}
    if action not in limits:
        raise ValueError('Invalid probe')
    if current_name() == name:
        return
    if child:
        # A Python venv launcher may have started its interpreter on the
        # original desktop. Do not recurse or attach to a different terminal.
        if join(path) != name:
            raise OSError('Desktop unavailable')
        return
    user = _user()
    desk = user.OpenDesktopW(name, 0, False, 1)
    if not desk and c.get_last_error() == 2:
        # A pre-upgrade process is still on the service default desktop, or
        # the first login has not yet created a dedicated desktop.
        return
    if not desk:
        raise c.WinError(c.get_last_error())
    try:
        import msvcrt
        base = [sys.executable, '-E', '-s', '-m']
        if action in ('prepare', 'reconcile'):
            args = base + ['operations.terminal_worker', action, '--account', Path(path).parent.name, '--desktop-child']
            if transfer:
                args.extend(['--transfer',str(transfer)])
        else:
            module = {'verify':'operations.enrollment_probe', 'activate':'operations.trading_terminal_probe'}.get(action)
            args = base + ([module] if module else ['operations.remote_agent', action])
            args += ['--account', Path(path).parent.name, '--desktop-child']
        pipes = [msvcrt.get_osfhandle(s.fileno()) for s in (sys.stdin, sys.stdout, sys.stderr)]
        original = [os.get_handle_inheritable(h) for h in pipes]
        try:
            for h in pipes:
                os.set_handle_inheritable(h, True)
            proc = _launch(Path(sys.executable), args, name, pipes=pipes, cwd=Path(__file__).resolve().parents[1])
        finally:
            for h, flag in zip(pipes, original):
                os.set_handle_inheritable(h, flag)
        kernel = proc.kernel
        limit = limits[action]
        if kernel.WaitForSingleObject(proc.handle, limit * 1000) != 0:
            kernel.TerminateProcess.argtypes = [w.HANDLE, w.UINT]
            kernel.TerminateProcess(proc.handle, 54)
            raise SystemExit(54)
        result = w.DWORD()
        kernel.GetExitCodeProcess.argtypes = [w.HANDLE, c.POINTER(w.DWORD)]
        if not kernel.GetExitCodeProcess(proc.handle, c.byref(result)):
            raise c.WinError(c.get_last_error())
        raise SystemExit(result.value)
    finally:
        if desk:
            user.CloseDesktop(desk)
