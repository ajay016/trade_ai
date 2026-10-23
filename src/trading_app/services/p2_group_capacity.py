"""Stage the owner-authorized removal of the group count limit; no broker calls."""
import json
from pathlib import Path
from trading_app.p2.demo.group_capacity import stage

if __name__=='__main__':
    print(json.dumps(stage(Path.cwd()),indent=2))
