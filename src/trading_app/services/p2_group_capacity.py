"""Stage the owner-selected group count for the next session; no broker calls."""
import argparse
import json
from pathlib import Path
from trading_app.p2.demo.group_capacity import stage

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--max-groups',type=int,default=3)
    args=parser.parse_args()
    print(json.dumps(stage(Path.cwd(),args.max_groups),indent=2))
