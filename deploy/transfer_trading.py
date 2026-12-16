"""Private local Compose to Linux deployment. Use --help for the operator interface."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ('P2_API_ID', 'P2_API_HASH', 'P2_CHANNELS', 'P2_RETENTION_DAYS', 'P2_TERMS_REVIEWED_ON')


class Failure(Exception):
    pass


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def run(command, data=b''):
    result = subprocess.run(command, cwd=ROOT, input=data, capture_output=True, timeout=60)
    if result.returncode:
        # Do not echo either subprocess's private output on malformed input or failure.
        for line in result.stderr.decode('utf-8', 'replace').splitlines():
            if re.fullmatch(r'CommandError: [A-Za-z0-9 .,()_-]{1,160}', line):
                raise Failure(line)
        raise Failure('Check Docker Compose, the installed revision, and the pinned PuTTY connection.')
    return json.loads(result.stdout)


def package(broker, root=ROOT):
    from trading_app.p2.config import load_recorder_settings, read_p2_values
    source = run(['docker', 'compose', 'exec', '-T', '-e', 'PGOPTIONS=-c default_transaction_read_only=on',
                  'web', 'python', '-B', 'web/manage.py', 'product_trading_transfer', 'export', '--broker', broker])
    # The Docker web container cannot read the host's Telegram credentials.
    local = read_p2_values(root, environ={})
    values = {k: local[k] for k in FIELDS}
    checked = load_recorder_settings(root, environ=values)
    if source['broker'] != broker.casefold() or not source['records']:
        raise Failure('No matching reviewed broker settings.')
    for item in source['records']:
        if not all(checked.providers.get(int(k)) == v for k, v in item['policy']['providers'].items()):
            raise Failure('The local Telegram channels and policy differ.')
    data = {'source': source, 'telegram': values}
    payload = canonical({'data': data, 'digest': hashlib.sha256(canonical(data)).hexdigest()})
    if len(payload) > 32768:
        raise Failure('The private transfer is too large.')
    return payload


def remote(args, action, payload):
    dest = 'root@' + args.target
    if subprocess.run(['plink.exe', '-shareexists', '-ssh', '-P', '22', dest],
                      capture_output=True, timeout=10).returncode:
        raise Failure('Open the verified PuTTY connection with sharing enabled first.')
    command = shlex.join(['/opt/tradehum/.venv/bin/python', '-B', 'manage.py',
                          'product_trading_transfer', action, '--broker', args.broker,
                          '--owner', args.owner, '--worker', args.worker])
    prefix = ('set -eu; test "$(hostname -s)" = ' + shlex.quote(args.machine) +
              '; cd /opt/tradehum/web; umask 077; export PYTHONPATH=/opt/tradehum/src; ')
    if action == 'check':
        prefix += "export PGOPTIONS='-c default_transaction_read_only=on'; "
    result = run(['plink.exe', '-batch', '-ssh', '-T', '-share', '-P', '22', '-hostkey', args.host_key,
                  dest, prefix + 'exec ' + command], payload)
    if result['status'] != ('checked' if action == 'check' else 'applied') or result['payment'] != 'sandbox':
        raise Failure('Unexpected response. Check deployment status.')
    print(f"{result['status']} | policies {result['policies']} | new policies {result['new_policies']} | "
          f"new Telegram file {result['new_telegram_file']} | payments sandbox | "
          f"runtime differences {', '.join(result['runtime_differences']) or 'none'}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('local', 'check', 'apply'),
                        help='local validates locally. check submits to the pinned server read-only. apply checks before and after.')
    parser.add_argument('--broker', default='Exness')
    for name in ('target', 'host-key', 'worker', 'machine', 'owner'):
        parser.add_argument('--' + name)
    args = parser.parse_args()
    if args.action != 'local':
        if not all(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.@-]{0,149}', v or '')
                   for v in (args.machine, args.owner, args.worker, args.target)) or '@' in args.target:
            parser.error('Supply target, machine, owner and worker.')
        if not re.fullmatch(r'SHA256:[a-zA-Z0-9+/]{43}=?', args.host_key or ''):
            parser.error('Supply the verified SSH host-key fingerprint.')
    sys.path.insert(0, str(ROOT / 'src'))
    try:
        payload = package(args.broker)
        print('Source policy and Telegram mapping validated locally.')
        if args.action == 'local':
            return 0
        state = remote(args, 'check', payload)
        if args.action == 'apply' and (state['new_policies'] or state['new_telegram_file']):
            remote(args, 'apply', payload)
            state = remote(args, 'check', payload)
            if state['new_policies'] or state['new_telegram_file']:
                raise Failure('Post-import comparison failed.')
        return 0
    except Failure as exc:
        print(str(exc), file=sys.stderr)
    except Exception as exc:
        print(f'Cannot verify transfer ({type(exc).__name__}). No private output displayed.', file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main())
