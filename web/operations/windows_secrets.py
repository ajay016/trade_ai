"""Current-Windows-user DPAPI. No application encryption key or plaintext file."""
import ctypes
from ctypes import wintypes
import json
import os


class SecretUnavailable(Exception):
    pass


class Blob(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('data', ctypes.POINTER(ctypes.c_ubyte))]


def crypt(value, context, *, decrypt=False):
    if os.name != 'nt' or not isinstance(value, bytes) or not 1 <= len(value) <= 16384:
        raise SecretUnavailable('WINDOWS_SECRET_UNAVAILABLE')
    data = ctypes.create_string_buffer(value)
    extra = ctypes.create_string_buffer(context.encode('utf-8'))
    source = Blob(len(value), ctypes.cast(data, ctypes.POINTER(ctypes.c_ubyte)))
    entropy = Blob(len(context.encode('utf-8')), ctypes.cast(extra, ctypes.POINTER(ctypes.c_ubyte)))
    output = Blob()
    crypt32 = ctypes.WinDLL('crypt32', use_last_error=True)
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    function = crypt32.CryptUnprotectData if decrypt else crypt32.CryptProtectData
    function.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.POINTER(Blob),
                         ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    function.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    try:
        # UI_FORBIDDEN only: never LOCAL_MACHINE, which permits other local users
        # to decrypt. Account/host/version entropy prevents ciphertext transplant.
        if not function(ctypes.byref(source), None, ctypes.byref(entropy), None, None, 1, ctypes.byref(output)):
            raise SecretUnavailable('WINDOWS_SECRET_UNAVAILABLE')
        return ctypes.string_at(output.data, output.size)
    finally:
        ctypes.memset(data, 0, len(data))
        if output.data:
            ctypes.memset(output.data, 0, output.size)
            kernel32.LocalFree(output.data)


def context(account, host, version):
    return f'signaldesk-broker-v1:{account}:{host}:{version}'


def seal(payload, account, host, version):
    return crypt(json.dumps(payload).encode('utf-8'), context(account, host, version))


def unseal(value, account, host, version):
    try:
        result = json.loads(crypt(bytes(value), context(account, host, version), decrypt=True))
        if set(result) != {'login', 'password'}:
            raise ValueError
        return result
    except (ValueError, TypeError, UnicodeError):
        raise SecretUnavailable('WINDOWS_SECRET_UNAVAILABLE') from None
