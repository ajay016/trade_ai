"""Web platform entry point; deliberately independent of trading_app imports."""
import os
import sys
from pathlib import Path

if __name__ == "__main__":
    # Django discovery must stay inside web/, even when invoked from repo root.
    # The separate trading/research test tree uses a different environment.
    sys.argv[0]=str(Path(__file__).resolve())
    os.chdir(Path(__file__).resolve().parent)
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)
