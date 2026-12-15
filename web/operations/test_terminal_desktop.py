"""Real desktop selection without credentials, trading or a broker."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from uuid import uuid4


@skipUnless(os.name == 'nt', 'Windows desktop API')
class DesktopTests(TestCase):
    def test_two_children_receive_distinct_desktops_and_probe_can_rejoin(self):
        # SetThreadDesktop is scoped to this short-lived probe, never the test runner.
        code = r"""
import ctypes as c
from pathlib import Path
import sys, time
from uuid import uuid4
from operations import terminal_desktop as desktop
desktop.ROOT = Path(sys.argv[1]).resolve()
assert desktop.name_for(desktop.ROOT.parent/'terminal64.exe') is None
children = []
for name in sys.argv[2:]:
    path = desktop.ROOT/name/'terminal64.exe'
    path.parent.mkdir()
    assert desktop.join(path) is None
    screen = desktop.join(path, create=True)
    assert screen == 'TradeHum-' + name
    dest = path.with_name('observed.txt')
    exe = Path(sys._base_executable)
    read = '''import ctypes as c,sys,time
user=c.windll.user32
user.GetThreadDesktop.restype=c.c_void_p
handle=c.c_void_p(user.GetThreadDesktop(c.windll.kernel32.GetCurrentThreadId()))
result=c.create_unicode_buffer(256)
size=c.c_ulong()
assert user.GetUserObjectInformationW(handle,2,result,c.sizeof(result),c.byref(size))
with open(sys.argv[1],"w") as out:out.write(result.value)
time.sleep(1)
'''
    child=desktop._launch(exe,[str(exe),'-I','-S','-c',read,str(dest)],screen)
    children.append((path,child,dest,screen))
assert desktop.join(children[0][0]) == children[0][3]
for path,child,dest,screen in children:
    until=time.monotonic()+7
    while child.poll() is None and time.monotonic()<until:time.sleep(.05)
    assert child.poll()==0 and dest.read_text()==screen
"""
        with TemporaryDirectory() as folder:
            subprocess.run([sys.executable, '-B', '-c', code, folder, uuid4().hex, uuid4().hex],
                           cwd=Path(__file__).resolve().parents[1], timeout=20, check=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)
