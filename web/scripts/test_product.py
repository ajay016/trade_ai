"""Run product tests only against the disposable, project-local PostgreSQL cluster."""
import os
from pathlib import Path
import subprocess
import sys
import uuid

root = Path(__file__).resolve().parents[2]
password_file = root / "data/product_platform/bootstrap-password"
if not password_file.is_file():
    raise SystemExit("Initialize the isolated product test cluster first; see product_platform_commands.md")
env = os.environ.copy()
# Explicit isolation overrides the owner's web/.env without rewriting it. The
# bootstrap role exists only in this local development cluster, never production.
env.update(DJANGO_SETTINGS_MODULE="config.test_settings", WEB_DB_HOST="127.0.0.1",
           WEB_DB_PORT=os.environ.get("TRADEHUM_TEST_CLUSTER_PORT", "55438"), WEB_DB_USER="platform_bootstrap",
           WEB_DB_PASSWORD=password_file.read_text(encoding="utf-8").strip(),
           WEB_DB_NAME="product_platform", WEB_TEST_DB_NAME="test_product_templates",
           WEB_DEBUG="1", PYTHONUTF8="1", WEB_WORKER_GATEWAY_ENABLED="0",
           WEB_NATIVE_GRANTS_ENABLED="0", WEB_LIVE_SIGNALS_ENABLED="0")
env.update(WEB_CRYPTO_PROVIDER='nowpayments', WEB_NOWPAYMENTS_ENABLED='0', WEB_NOWPAYMENTS_PUBLIC_URL='',
           WEB_NOWPAYMENTS_API_KEY='', WEB_NOWPAYMENTS_IPN_SECRET='', WEB_BILLING_EMAIL_ENABLED='0',
           WEB_IDENTITY_PUBLIC_URL='', EXN_API_BASE_URL='', EXN_API_KEY='', EXN_PRIVATE_KEY='')
args = sys.argv[1:] or ["accounts", "billing", "trading", "reporting", "operations", "portal", "worker_gateway", "team", "marketing", "tests"]
env.update(OPENAI_API_KEY='', WEB_SIGNAL_FALLBACK_MODE='off')
# Parallel workers clone the primary test database. A fresh release run must
# never reuse or destroy the clones retained by a developer's --keepdb run.
if '--parallel' in args and '--keepdb' not in args:
    env['WEB_TEST_DB_NAME'] = 'test_tradehum_' + uuid.uuid4().hex
# Keep local regression work below the normal-priority Windows account services.
flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS if os.name == 'nt' else 0
raise SystemExit(subprocess.call([sys.executable, str(root/"web/manage.py"), "test", *args, "--noinput"],
                                  cwd=root, env=env, creationflags=flags))
