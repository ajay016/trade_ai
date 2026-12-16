"""Windows-only entry point for the paired worker's account-specific subprocess."""
import argparse
from pathlib import Path
from uuid import UUID

from .remote_agent import ROOT, TERMINALS, assigned_path
from .terminal_desktop import join, start_probe


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('prepare','reconcile','run','close-all'))
    parser.add_argument('--account', type=UUID, required=True)
    parser.add_argument('--close-command', type=UUID)
    parser.add_argument('--transfer', type=UUID)
    parser.add_argument('--desktop-child', action='store_true')
    args = parser.parse_args(argv)
    if (args.action == 'close-all') != bool(args.close_command):
        raise ValueError('PRODUCT_CLOSE_COMMAND_REQUIRED')
    account = str(args.account)
    target = assigned_path(account, TERMINALS/args.account.hex/'terminal64.exe')
    path = ROOT/'configs'/(account+'.json')
    if args.transfer:
        if args.action != 'reconcile':
            raise ValueError('ACCOUNT_TERMINAL_PATH_MISMATCH')
        path = ROOT/'transfers'/str(args.transfer)/'manifest.json'
    if path.resolve() != path:
        raise ValueError('ACCOUNT_TERMINAL_PATH_MISMATCH')
    try:
        # Relay finite checks on the dedicated desktop. Leave a long-running
        # process directly owned by the agent so cleanup still holds its handle.
        if args.action in ('prepare','reconcile'):
            start_probe(target, args.action, child=args.desktop_child, transfer=args.transfer)
        join(target)
    except OSError:
        raise ValueError('ACCOUNT_DESKTOP_UNAVAILABLE') from None
    from trading_app.services import p2_account_worker
    config = p2_account_worker.load_config(path)
    if (config.binding.account_id != account or Path(config.binding.terminal_path) != target
            or config.workspace != ROOT/'workspaces'):
        raise ValueError('ACCOUNT_TERMINAL_PATH_MISMATCH')
    command = [args.action, '--config', str(path), '--secrets-stdin']
    if args.close_command:
        command.extend(['--close-command', str(args.close_command)])
    return p2_account_worker.main(command)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except Exception as exc:
        from .worker_diagnostics import CHECK_FAILURES
        code = str(exc)
        print(code if code in CHECK_FAILURES else 'ACCOUNT_REMOTE_CHECK_FAILED')
        raise SystemExit(1)
