"""List direct Python calls to selected trading and billing rules without importing the app."""
import argparse
import ast
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RULES = (
    "entitlement", "settle_verified_invoice", "payment_balance", "subscription_access",
    "require_dispatch_checks", "protect_runner", "close_attributed", "recoverable_exit",
    "recover_expired_update_launch",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rules", nargs="*", help="Function names. Defaults to the audited rules.")
    args = parser.parse_args()
    rules = dict.fromkeys(args.rules or DEFAULT_RULES)
    if any(not rule.isidentifier() for rule in rules):
        parser.error("Each rule must be a Python function name.")
    matches = {name: defaultdict(list) for name in rules}
    for directory in ("src", "web"):
        for parent, dirs, files in (ROOT / directory).walk():
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in {
                "__pycache__", "venv", "node_modules", "tests", "migrations", "staticfiles",
            })
            for filename in sorted(files):
                if not filename.endswith(".py") or filename.startswith("test_") or filename == "tests.py":
                    continue
                path = parent / filename
                tree = ast.parse(path.read_bytes(), filename=str(path))
                for node in ast.walk(tree):
                    if not isinstance(node, ast.Call):
                        continue
                    name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
                    if name in matches:
                        matches[name][path.relative_to(ROOT)].append(node.lineno)
    for name, files in matches.items():
        print(f"{name}: {len(files)} files, {sum(map(len, files.values()))} direct calls")
        for path, lines in sorted(files.items()):
            print(f"  {path.as_posix()}: {', '.join(str(line) for line in sorted(lines))}")


if __name__ == "__main__":
    main()
