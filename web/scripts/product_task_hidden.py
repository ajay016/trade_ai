"""Windowless entry point for reporting, fleet observation and opt-in local host recovery."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess


def command(task, host, owner_id=None):
    root = Path(__file__).resolve().parents[2]
    args = [str(root / 'web/.venv/Scripts/python.exe'), str(root / 'web/manage.py')]
    if task in ('recovery','host'):
        from uuid import UUID
        if str(UUID(host))!=host or type(owner_id) is not int or owner_id<=0:
            raise ValueError('Invalid recovery identity')
        args += ['product_managed_host', '--host', host, '--owner-id', str(owner_id),
                 '--scheduled' if task=='host' else '--check']
    elif task == 'fleet':
        if not re.fullmatch(r'[a-z0-9-]{1,50}', host):
            raise ValueError('Invalid host name')
        args += ['product_fleet', 'tick', '--host', host]
    else:
        config = json.loads((root / 'data/product_platform/reporting-task.json').read_text(encoding='utf-8-sig'))
        if config.get('mode')=='fleet':
            if not re.fullmatch(r'[a-z0-9-]{1,50}',config.get('host','')):
                raise ValueError('Invalid reporting host name')
            args += ['product_fleet_reports','tick','--host',config['host'],'--owner',config['owner']]
        else:
            args += ['product_reporting_tick', '--account', config['account'], '--owner', config['owner'],
                     '--terminal-path', config['terminal'], '--interval', '60']
    return args


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('task', choices=('fleet', 'reporting', 'recovery','host'))
    parser.add_argument('--host', default='local-pc')
    parser.add_argument('--owner-id', type=int)
    args = parser.parse_args(argv)
    # pythonw has no console. CREATE_NO_WINDOW also prevents the Python
    # child from allocating one; hiding an already-created console is too late.
    child_command = command(args.task, args.host,args.owner_id)
    root = Path(__file__).resolve().parents[2]
    folder = root / 'data/product_platform'
    folder.mkdir(parents=True, exist_ok=True)
    # Existing PowerShell logs may be UTF-16. Keep new UTF-8 output separate
    # instead of corrupting the old evidence by appending a different encoding.
    log = folder / (f'fleet-{args.host}-hidden.log' if args.task == 'fleet' else 'reporting-task-hidden.log')
    if args.task in ('recovery','host'):log=folder/('host-recovery-'+args.host+'.log')
    if log.exists() and log.stat().st_size > 1048576:
        log.replace(str(log)+'.previous')
    with log.open('ab') as stream:
        result = subprocess.run(child_command, cwd=root,
            stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
            env={**os.environ, 'PYTHONUTF8': '1'},
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), check=False)
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
