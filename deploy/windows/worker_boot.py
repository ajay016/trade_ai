"""Start the selected release as the existing Windows task and service identity."""
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys

ROOT = Path(r'C:\ProgramData\TradeHum\worker')


def choose(folder, root, probe):
    # Every link points to an older, administrator-created generation. A power
    # loss before the scheduler switch leaves the old generation selected.
    seen = set()
    active = folder
    while active != root:
        if active.parent != root / 'versions' or active in seen or active.resolve() != active:
            raise ValueError('Invalid worker generation')
        seen.add(active)
        try:
            plan = json.loads((active / 'activation.json').read_text('ascii'))
            if not isinstance(plan, dict) or not isinstance(plan.get('host'), str) or not isinstance(plan.get('previous'), str):
                return root
        except (ValueError, OSError):
            return root
        if probe(active, plan):
            break
        previous = plan['previous']
        if previous and not re.fullmatch('[0-9a-f]{32}', previous):
            raise ValueError('Invalid rollback generation')
        active = root / 'versions' / previous if previous else root
    return active


def run():
    folder = Path(__file__).resolve().parent
    def probe(cwd, plan):
        try:
            check = subprocess.run([sys.executable, '-E', '-s', '-m', 'operations.remote_agent',
                'release-check', '--account', plan['host']], cwd=cwd, timeout=30, check=False)
            return check.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False
    selected = choose(folder, ROOT, probe)
    try:
        target = (folder / 'worker-release.txt').read_text('ascii').strip()
    except (OSError, UnicodeError):
        target = ''
    if re.fullmatch('[0-9a-f]{64}', target):
        os.environ['TRADEHUM_BOOT_TARGET'] = target
    else:
        selected = ROOT
    os.chdir(selected)
    sys.path[0] = str(selected)
    if selected != folder:
        # The previous agent may predate update reporting. Use its established
        # authenticated host client and keep serving even if reporting is offline.
        try:
            from operations.remote_agent import grant_client, crypt
            data = json.loads(crypt((ROOT / 'state/host.dpapi').read_bytes(),'tradehum-host-v1',decrypt=True))
            if data.get('ca'):
                os.environ['PRODUCT_WORKER_CA_FILE'] = data['ca']
            marker = selected / 'worker-release.txt'
            grant_client(data).post('/v1/hosts/'+data['host']+'/sync/', dict(action='release_status',
                target=target, active=marker.read_text('ascii').strip() if marker.exists() else '', outcome='rollback'))
        except Exception as exc:
            print('Rollback report unavailable:', type(exc).__name__, file=sys.stderr)
    sys.argv = ['operations.remote_agent','serve']
    runpy.run_module('operations.remote_agent', run_name='__main__')


if __name__ == '__main__':
    run()
