"""Profile a worker without cProfile CLI swallowing its failure exit status."""
import argparse
import cProfile
from pathlib import Path
from trading_app.services.p2_account_worker import main as worker_main


def main(argv=None):
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('--profile-output',type=Path,required=True)
    options,worker_args=parser.parse_known_args(argv)
    profile=cProfile.Profile()
    try:
        return profile.runcall(worker_main,worker_args)
    finally:
        profile.dump_stats(str(options.profile_output))


if __name__=='__main__':raise SystemExit(main())
