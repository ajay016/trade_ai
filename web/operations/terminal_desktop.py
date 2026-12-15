"""Give each managed MT5 its own non-interactive desktop in the existing service station."""
import ctypes as c
from ctypes import wintypes as w
import os
from pathlib import Path
import subprocess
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


def join(path, *, create=False):
    """Called only in a short-lived child, never from the agent's polling thread."""
    name = name_for(path)
    if not name:
        return None
    user = c.WinDLL('user32', use_last_error=True)
    user.OpenDesktopW.restype = user.CreateDesktopExW.restype = w.HANDLE
    user.SetThreadDesktop.argtypes = user.CloseDesktop.argtypes = [w.HANDLE]
    # 4 MiB per desktop avoids competing for the small service desktop heap.
    # No registry edit, interactive desktop switch or change to the service user.
    desk = user.OpenDesktopW(name, 0, False, 0x01ff)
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


def _launch(path, args, name):
    kernel = c.WinDLL('kernel32', use_last_error=True)
    kernel.CreateProcessW.argtypes = [w.LPCWSTR, w.LPWSTR, c.c_void_p, c.c_void_p, w.BOOL,
        w.DWORD, c.c_void_p, w.LPCWSTR, c.POINTER(Startup), c.POINTER(ProcessInfo)]
    kernel.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
    kernel.WaitForSingleObject.restype = w.DWORD
    kernel.CloseHandle.argtypes = [w.HANDLE]
    startup = Startup(cb=c.sizeof(Startup), desktop=name, flags=1, show=0)
    command = c.create_unicode_buffer(subprocess.list2cmdline(args))
    info = ProcessInfo()
    if not kernel.CreateProcessW(str(path), command, None, None, False, subprocess.CREATE_NO_WINDOW,
                                 None, str(path.parent), c.byref(startup), c.byref(info)):
        raise c.WinError(c.get_last_error())
    return Child(kernel, info)
