"""Windowless billing entry point with real stdout/stderr for Django commands."""
from pathlib import Path
import os
import subprocess


def main():
    root=Path(__file__).resolve().parents[2]
    folder=root/'data/product_platform'
    folder.mkdir(parents=True,exist_ok=True)
    log=folder/'billing-task.log'
    if log.exists() and log.stat().st_size>1_048_576:
        os.replace(log,log.with_suffix('.previous.log'))
    with log.open('a',encoding='utf-8',buffering=1) as stream:
        result=subprocess.run([str(root/'web/.venv/Scripts/python.exe'),str(root/'web/manage.py'),'billing_tick'],
            cwd=root,stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT,
            env={**os.environ,'PYTHONUTF8':'1'},creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),check=False)
    return result.returncode


if __name__=='__main__':raise SystemExit(main())
