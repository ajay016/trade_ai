"""Opt-in Windows scheduler test: isolated dummy processes, never product accounts.

Creates/removes one uniquely named test task; keeps its evidence under data/.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from uuid import uuid4


def main():
    if os.name!='nt':raise SystemExit('Windows is required.')
    project=Path(__file__).resolve().parents[2]
    root=project/'data/product_platform/reload-mechanism-test'/uuid4().hex
    scripts=root/'web/scripts';scripts.mkdir(parents=True)
    (root/'data/product_platform').mkdir(parents=True)
    subprocess.run([sys.executable,'-m','venv','--without-pip',str(root/'web/.venv')],check=True)
    shutil.copy(Path(__file__).with_name('product_host_reload.ps1'),scripts/'product_host_reload.ps1')
    (scripts/'product_task_hidden.py').write_text('''import subprocess,sys,json,os
from pathlib import Path
child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(120)'],creationflags=subprocess.CREATE_NO_WINDOW)
native=subprocess.Popen(['ping.exe','-n','120','127.0.0.1'],stdout=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
Path(__file__).with_name('pids.json').write_text(json.dumps({'parent':os.getpid(),'child':child.pid,'native':native.pid}))
child.wait()
''',encoding='utf8')
    fixture=root/'fixture.json'
    fixture.write_text(json.dumps({'root':str(root),'node':str(uuid4())}),encoding='utf8')
    result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-File',
        str(Path(__file__).with_name('verify_host_reload_windows.ps1')),'-FixtureFile',str(fixture)],check=False)
    return result.returncode


if __name__=='__main__':raise SystemExit(main())
