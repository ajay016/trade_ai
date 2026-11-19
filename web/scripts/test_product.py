"""Run product tests only against the disposable, project-local PostgreSQL cluster."""
import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[2]
password_file = root / "data/product_platform/bootstrap-password"
if not password_file.is_file():
    raise SystemExit("Initialize the isolated product test cluster first; see product_platform_commands.md")
env = os.environ.copy()
# Explicit isolation overrides the owner's web/.env without rewriting it. The
# bootstrap role exists only in this local development cluster, never production.
env.update(WEB_DB_HOST="127.0.0.1", WEB_DB_PORT="55438", WEB_DB_USER="platform_bootstrap",
           WEB_DB_PASSWORD=password_file.read_text(encoding="utf-8").strip(),
           WEB_DB_NAME="product_platform", WEB_TEST_DB_NAME="test_product_templates",
           WEB_DEBUG="1", PYTHONUTF8="1", WEB_WORKER_GATEWAY_ENABLED="0",
           WEB_NATIVE_GRANTS_ENABLED="0", WEB_LIVE_SIGNALS_ENABLED="0")
env.update(WEB_CRYPTO_PROVIDER='nowpayments', WEB_NOWPAYMENTS_ENABLED='0', WEB_BILLING_EMAIL_ENABLED='0',
           EXN_API_BASE_URL='', EXN_API_KEY='', EXN_PRIVATE_KEY='')
args = sys.argv[1:] or ["accounts", "billing", "trading", "reporting", "operations", "portal", "worker_gateway", "tests"]
raise SystemExit(subprocess.call([sys.executable, str(root/"web/manage.py"), "test", *args, "--noinput"], cwd=root, env=env))
