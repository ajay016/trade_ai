"""Search the signed terminal's own company directory in a fresh portable profile."""
import ctypes
from ctypes import wintypes
from contextlib import contextmanager
from pathlib import Path
import time


@contextmanager
def attached_process(terminal):
    """Pin the exact portable executable before touching an already-running window."""
    user=ctypes.WinDLL('user32',use_last_error=True)
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    kernel.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
    kernel.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
    handles={}
    class Process:
        def __init__(self,pid,handle):self.pid,self.handle=pid,handle
        def poll(self):return None if kernel.WaitForSingleObject(self.handle,0)==258 else 0
    callback=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    def visit(hwnd,_):
        name=ctypes.create_unicode_buffer(128)
        user.GetClassNameW(hwnd,name,128)
        if name.value!='MetaQuotes::MetaTrader::5.00':return True
        pid=wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
        if pid.value in handles:return True
        handle=kernel.OpenProcess(0x1000|0x100000,False,pid.value)
        if handle:
            buf=ctypes.create_unicode_buffer(32768);size=wintypes.DWORD(len(buf))
            if kernel.QueryFullProcessImageNameW(handle,0,buf,ctypes.byref(size)) and Path(buf.value)==terminal:
                handles[pid.value]=Process(pid.value,handle)
            else:kernel.CloseHandle(handle)
        return True
    try:
        user.EnumWindows(callback(visit),0)
        if len(handles)!=1:raise ValueError('PORTABLE_DIRECTORY_UNAVAILABLE')
        yield next(iter(handles.values()))
    finally:
        for process in handles.values():kernel.CloseHandle(process.handle)


def discover(process, terminal, server):
    # Scope every action to our new child or an exact executable pinned by attached_process().
    user=ctypes.WinDLL('user32',use_last_error=True)
    callback=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    user.GetMenu.restype=user.GetSubMenu.restype=wintypes.HMENU
    user.GetParent.argtypes=[wintypes.HWND]
    user.GetParent.restype=wintypes.HWND
    user.GetMenu.argtypes=[wintypes.HWND]
    user.GetSubMenu.argtypes=[wintypes.HMENU,ctypes.c_int]
    user.GetDlgItem.restype=wintypes.HWND
    user.GetDlgItem.argtypes=[wintypes.HWND,ctypes.c_int]
    user.SendMessageTimeoutW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,ctypes.c_void_p,
                                     wintypes.UINT,wintypes.UINT,ctypes.c_void_p]
    def label(hwnd):
        buf=ctypes.create_unicode_buffer(256)
        user.GetWindowTextW(hwnd,buf,256)
        return buf.value
    def windows(parent=None):
        result=[]
        def collect(hwnd,_):
            pid=wintypes.DWORD()
            user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
            if process.pid==pid.value and user.IsWindowVisible(hwnd):
                result.append(hwnd)
            return True
        if parent:user.EnumChildWindows(parent,callback(collect),0)
        else:user.EnumWindows(callback(collect),0)
        return result
    def menu_command(window):
        menu=user.GetMenu(window)
        if not menu:return None
        for j in range(user.GetMenuItemCount(menu)):
            sub=user.GetSubMenu(menu,j)
            for i in range(user.GetMenuItemCount(sub)):
                name=ctypes.create_unicode_buffer(128)
                user.GetMenuStringW(sub,i,name,128,0x400)
                if name.value.replace('&','')=='Open an Account':
                    return user.GetMenuItemID(sub,i)
        return None
    deadline=time.monotonic()+12
    requested=False
    while time.monotonic()<deadline and process.poll() is None:
        visible=windows()
        dialog=next((w for w in visible if label(w)=='Open an Account'),None)
        if dialog:break
        if not requested:
            for w in visible:
                cmd=menu_command(w)
                if cmd is not None:
                    requested=bool(user.PostMessageW(w,0x111,cmd,0))
                    break
        time.sleep(.15)
    else:raise ValueError('PORTABLE_DIRECTORY_UNAVAILABLE')
    cancel=user.GetDlgItem(dialog,2)
    if not cancel or label(cancel)!='Cancel':raise ValueError('PORTABLE_DIRECTORY_UNAVAILABLE')
    try:
        children=windows(dialog)
        find=next((w for w in children if label(w)=='Find your company'),None)
        edit=user.GetDlgItem(user.GetParent(find),10814) if find else None
        if not edit or edit not in children:raise ValueError('PORTABLE_DIRECTORY_UNAVAILABLE')
        value=ctypes.create_unicode_buffer(server)
        if not user.SendMessageTimeoutW(edit,0x000c,0,ctypes.byref(value),2,1000,None):
            raise ValueError('PORTABLE_DIRECTORY_UNAVAILABLE')
        directory=Path(terminal).parent/'config'/'servers.dat'
        def stamp():
            return directory.stat().st_mtime_ns if directory.exists() else None
        before=stamp()
        if not user.PostMessageW(find,0x00f5,0,0):raise ValueError('PORTABLE_DIRECTORY_UNAVAILABLE')
        deadline=time.monotonic()+12
        while time.monotonic()<deadline and process.poll() is None:
            time.sleep(.25)
            if stamp()!=before and user.IsWindowEnabled(find):break
        # A search can return a cached list. Only the subsequent exact account login is proof.
    finally:
        user.PostMessageW(cancel,0x00f5,0,0)
    deadline=time.monotonic()+3
    while user.IsWindowVisible(dialog) and time.monotonic()<deadline:time.sleep(.1)
    if user.IsWindowVisible(dialog):raise ValueError('PORTABLE_DIRECTORY_UNAVAILABLE')
