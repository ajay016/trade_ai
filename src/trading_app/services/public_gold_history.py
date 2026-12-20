"""Download pinned P1 raw files or inspect them offline. No terminal or account."""

import argparse
from collections import Counter
from pathlib import Path

from trading_app.decision_episodes import public_gold as gold


def inspect(root):
    totals = Counter()
    for month, _, _, stats in gold.months(root):
        totals.update({k: v for k, v in stats.items() if type(v) is int})
        if month.endswith("-12"):
            print(month[:4], "cumulative paired minutes", totals["paired"],
                  "retained", totals["kept"], flush=True)
    return dict(totals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("fetch", "inspect"))
    args = parser.parse_args()
    try:
        if args.action == "fetch":
            print(gold.fetch(Path.cwd(), lambda msg: print(msg, flush=True)))
        else:
            print(inspect(Path.cwd()))
    except (OSError, ValueError, KeyError, TypeError, EOFError) as exc:
        parser.exit(1, f"Public history stopped safely: {exc}\n")


if __name__ == "__main__":
    main()
