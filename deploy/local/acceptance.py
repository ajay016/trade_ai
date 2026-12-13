"""Exercise Compose on a disposable Windows database and loopback port."""
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
from tempfile import TemporaryDirectory
import time
from urllib.request import build_opener, ProxyHandler

from cryptography.fernet import Fernet
from dotenv import dotenv_values
import psycopg
from psycopg import sql


ROOT = Path(__file__).resolve().parents[2]


def check(condition, label, timeout=90):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            print("PASS", label, flush=True)
            return
        time.sleep(1)
    raise RuntimeError("Timed out waiting for " + label)


def main():
    admin = dotenv_values(ROOT / "web/.env")
    lab = dotenv_values(ROOT / "deploy/phase1/.env")
    if os.name != "nt" or admin.get("WEB_DB_HOST") not in {"localhost", "127.0.0.1", "::1"}:
        raise SystemExit("Windows with local development PostgreSQL is required.")
    project = "tradehum-local-check-" + secrets.token_hex(5)
    name = "test_" + project.replace("-", "_")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    if port == 8000:
        raise RuntimeError("Test must use a different port.")
    url = f"http://127.0.0.1:{port}"
    print(f"Testing {project} at {url}", flush=True)
    db = dict(host="127.0.0.1", port=lab["WEB_DB_PORT"], user="tradehum_phase1",
              password=lab["WEB_DB_PASSWORD"], dbname=name, autocommit=True)
    config = dict(WEB_DB_NAME=name, WEB_DB_PORT=db["port"], WEB_DB_USER=db["user"],
                  WEB_DB_PASSWORD=db["password"], WEB_LOCAL_COMPOSE="1", WEB_DEBUG="1",
                  WEB_SECRET_KEY=secrets.token_hex(40), WEB_ACCOUNT_FINGERPRINT_KEY=secrets.token_hex(32),
                  WEB_WORKER_ENCRYPTION_KEY=Fernet.generate_key().decode(), WEB_ALLOWED_HOSTS="127.0.0.1,localhost",
                  WEB_PUBLIC_URL=url, WEB_EMAIL_HOST="127.0.0.1", WEB_EMAIL_PASSWORD="", WEB_EMAIL_USER="",
                  WEB_IDENTITY_EMAIL_ENABLED="0", WEB_BILLING_EMAIL_ENABLED="0", WEB_NATIVE_GRANTS_ENABLED="0",
                  WEB_LIVE_SIGNALS_ENABLED="0", WEB_SIGNAL_FALLBACK_MODE="off", OPENAI_API_KEY="",
                  WEB_WORKER_GATEWAY_ENABLED="0", WEB_NOWPAYMENTS_ENABLED="0", WEB_CAPACITY_TELEGRAM_BOT_TOKEN="")
    services = {service: dict(environment=dict(config, WEB_DB_HOST="host.docker.internal"))
                for service in ("migrate", "celery-beat", "celery-capacity", "celery-finance",
                                "celery-reporting", "celery-communications")}
    opener = build_opener(ProxyHandler({}))

    def healthy(path):
        try:
            with opener.open(url + path, timeout=3) as response:
                return response.status == 200
        except OSError:
            return False

    def stopped():
        with socket.socket() as probe:
            return probe.connect_ex(("127.0.0.1", port)) != 0

    with TemporaryDirectory() as folder, psycopg.connect(
            host=db["host"], port=db["port"], dbname="postgres", user=admin["WEB_DB_USER"],
            password=admin["WEB_DB_PASSWORD"], autocommit=True) as manager:
        override = Path(folder) / "test.json"
        override.write_text(json.dumps({"services": services}), encoding="utf-8")
        files = [ROOT / "compose.yaml", ROOT / "compose.override.yaml", override]
        env = dict(os.environ, **config, WEB_DB_HOST="127.0.0.1", TRADEHUM_WEB_PORT=str(port),
                   COMPOSE_PROJECT_NAME=project, COMPOSE_FILE=os.pathsep.join(map(str, files)))

        def compose(*args):
            return subprocess.run(["docker", "compose", *args], cwd=ROOT / "web", env=env, check=True,
                                  timeout=300, stdout=subprocess.DEVNULL)

        manager.execute(sql.SQL("CREATE DATABASE {} OWNER tradehum_phase1 TEMPLATE template0").format(sql.Identifier(name)))
        try:
            try:
                compose("run", "--rm", "--no-deps", "-T", "migrate")
                with psycopg.connect(**db) as conn:
                    # Simulate upgrading a pre-existing development database.
                    conn.execute("UPDATE billing_backgroundjob SET backend='legacy'")
                    # Run the owner's exact foreground command in web/. Only
                    # the environment supplies the isolated ports, DB and project.
                    foreground = subprocess.Popen(["docker", "compose", "up"], cwd=ROOT / "web",
                                                   env=env, stdout=subprocess.DEVNULL)
                    try:
                        def ready():
                            if foreground.poll() is not None:
                                raise RuntimeError(f"Compose exited during startup ({foreground.returncode})")
                            return healthy("/api/v1/health/") and healthy("/login/") and healthy("/")

                        check(ready, "foreground Compose, Django health, login and home")
                        check(lambda: conn.execute(
                            "SELECT count(*) FROM billing_backgroundjob WHERE polled_at IS NOT NULL "
                            "AND succeeded_at IS NOT NULL AND failures=0 AND backend='legacy'"
                        ).fetchone()[0] == 7, "seven jobs executed by Beat, RabbitMQ and workers without rewriting settings")
                    finally:
                        compose("stop")
                        foreground.wait(timeout=30)
                    check(stopped, "Compose stop released the native web port", 20)
            finally:
                compose("down", "-v")
        finally:
            manager.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


if __name__ == "__main__":
    main()
