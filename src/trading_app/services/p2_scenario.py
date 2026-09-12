"""Create/check a local pre-capture scenario. Never connects or places orders."""

import argparse
from decimal import Decimal
import json
from pathlib import Path
import re

from trading_app.p2.config import local_path
from trading_app.p2.shadow.inputs import fingerprint
from trading_app.p2.shadow.quote_capture import read_log
from trading_app.p2.shadow.scenario import draft, validate
from trading_app.p2.signals.parser import PROFILES
from trading_app.p2.storage.journal import WriterLock
from trading_app.services.p2_capture import selected_run
from trading_app.services.p2_signal_report import atomic_text
from trading_app.services.p2_shadow_replay import market_path


def run(root, command, scenario_file, provider=None, run_id='latest'):
    if not (root / 'pyproject.toml').is_file():
        raise ValueError('P2_RUN_FROM_REPOSITORY_ROOT')
    path = market_path(root, scenario_file)
    with WriterLock(local_path(root, '.secrets/p2/quotes.lock')):
        if command == 'draft':
            if path.exists():
                raise ValueError('P2_SCENARIO_EXISTS_NO_OVERWRITE')
            rows, _, _ = read_log(selected_run(root, run_id))
            if rows[0]['payload']['provenance'] != 'LIVE_CAPTURE':
                raise ValueError('P2_SCENARIO_REAL_SYMBOL_FACTS_REQUIRED')
            plan = draft(provider, rows[0]['payload']['specification'])
            local_path(root, str(path.relative_to(root)) + '.tmp')
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_text(path, json.dumps(plan, indent=2, sort_keys=True) + '\n')
        elif command != 'check':
            raise ValueError('P2_SCENARIO_COMMAND_INVALID')
        if path.stat().st_size > 16000:
            raise ValueError('P2_SCENARIO_FILE_LIMIT')
        saved = json.loads(path.read_text(encoding='utf-8-sig'))
        missing = validate(saved, complete=False)
        lots = saved['parameters']['lots_per_allocation']
        return {'status': 'P2_SCENARIO_INCOMPLETE' if missing else 'P2_SCENARIO_READY',
                'missing_fields': missing, 'provider': saved['provider'],
                'scenario_digest': fingerprint(saved) if not missing else None,
                'lots_per_allocation': lots,
                'lots_total_per_signal': str(2 * Decimal(str(lots))) if not missing else None,
                'scope': saved['scope'], 'saved_file_verified': True,
                'scenario_precommitted': False, 'orders_enabled': False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('draft', 'check'))
    parser.add_argument('--file', dest='scenario_file', default='data/p2/market/shadow_scenario.json')
    parser.add_argument('--provider', choices=sorted(PROFILES))
    parser.add_argument('--run-id', default='latest')
    args = parser.parse_args(argv)
    try:
        report = run(Path.cwd().resolve(), **vars(args))
        print(json.dumps(report, indent=2))
        return 0 if args.command == 'draft' or not report['missing_fields'] else 2
    except Exception as error:
        code = str(error).partition(':')[0]
        if not re.fullmatch(r'P2_[A-Z0-9_]{1,70}', code):
            code = 'P2_SCENARIO_LOCAL_FAILURE'
        print(code + ': see docs/p2_scenario.md; private details suppressed')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
