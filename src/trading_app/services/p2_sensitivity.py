"""Bounded offline comparisons of declared assumptions; never choose a winner."""

import argparse
from itertools import product
import json
from pathlib import Path
import re

from trading_app.p2.shadow.inputs import number
from trading_app.p2.signals.parser import PROFILES
from trading_app.services.p2_historical_replay import run


def grid_choices(latencies, slippages, costs, spread_scenario):
    """Canonicalize duplicates before bounding the Cartesian experiment."""
    axes = []
    for values, allow_unknown in ((latencies,False),(slippages,False),(costs,True)):
        axis = []
        if not values or len(values.split(",")) > 24:
            raise ValueError("P2_SENSITIVITY_GRID_LIMIT")
        for value in values.split(","):
            value = value.strip()
            parsed = None if allow_unknown and value == "unknown" else str(number(value).normalize())
            if parsed not in axis:
                axis.append(parsed)
        axes.append(axis)
    if len(axes[0])*len(axes[1])*len(axes[2])*(2 if spread_scenario=="both" else 1)>24:
        raise ValueError("P2_SENSITIVITY_GRID_LIMIT")
    return list(product(*axes))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Offline P2 delay/slippage/cost sensitivity; all scenarios retained")
    parser.add_argument("--provider",required=True,choices=sorted(PROFILES))
    parser.add_argument("--run-id",default="latest")
    parser.add_argument("--spread-scenario",required=True,choices=("archive","reference","both"))
    parser.add_argument("--latencies",required=True,help="Comma-separated seconds, e.g. 1,5")
    parser.add_argument("--slippages",required=True,help="Adverse price units per fill, e.g. 0,0.1")
    parser.add_argument("--costs",required=True,help="Round-trip price units per unit exposure; unknown preserves missing fees")
    parser.add_argument("--entry-policy",choices=("strict-zone","touch-market","both"),default="strict-zone")
    args = parser.parse_args(argv)
    try:
        choices = grid_choices(args.latencies,args.slippages,args.costs,args.spread_scenario)
        print("P2_SENSITIVITY_STARTING: declared experiments, not measured execution costs; no orders.",flush=True)
        print(json.dumps(run(Path.cwd().resolve(),args.provider,args.run_id,args.spread_scenario,
                             *choices[0],grid=choices,entry_policy=args.entry_policy),indent=2))
        return 0
    except Exception as error:
        code = str(error).partition(":")[0]
        if not re.fullmatch(r"P2_[A-Z0-9_]{1,70}",code):
            code = "P2_SENSITIVITY_LOCAL_FAILURE"
        print(f"{code}: see docs/p2_sensitivity.md; private details suppressed")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
