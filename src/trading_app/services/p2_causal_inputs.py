"""Build/inspect broker-only causal inputs offline. Never trains or sends orders."""
import argparse
import json
from pathlib import Path
import re

from trading_app.p2.causal_inputs import build, inspect
from trading_app.p2.storage.diagnostics import record_error


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['build', 'inspect'])
    args = parser.parse_args(argv)
    try:
        report = build(Path.cwd()) if args.command == 'build' else inspect(Path.cwd())['report']
        print(json.dumps(report, indent=2))
        return 0
    except Exception as error:
        record_error(Path.cwd()/'data/p2/logs', 'causal_inputs', error)
        code = str(error)
        print(code if re.fullmatch(r'P2_[A-Z0-9_]+', code) else 'P2_INPUT_BUILD_FAILED')
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
