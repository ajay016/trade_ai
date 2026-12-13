"""Exercise Compose on a disposable Windows database and loopback port."""
import http.client
from io import BytesIO
import json
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
import subprocess
from tempfile import TemporaryDirectory
import time
from urllib.request import build_opener, ProxyHandler
from zipfile import ZipFile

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
    with socket.socket() as probe, socket.socket() as gateway:
        probe.bind(("127.0.0.1", 0))
        gateway.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
        gateway_port = gateway.getsockname()[1]
    if {port, gateway_port} & {8000, 8443, 18445}:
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
                  WEB_WORKER_GATEWAY_ENABLED="1", WEB_NOWPAYMENTS_ENABLED="0", WEB_CAPACITY_TELEGRAM_BOT_TOKEN="",
                  WEB_REMOTE_WORKER_ORIGIN=f"https://192.168.254.201:{gateway_port}",
                  WEB_WORKER_ALLOWED_HOSTS="192.168.254.201", WEB_WORKER_REFERENCE_HOST="")
    services = {service: dict(environment=dict(config, WEB_DB_HOST="host.docker.internal"))
                for service in ("web", "gateway", "migrate", "celery-beat", "celery-capacity", "celery-finance",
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

    with TemporaryDirectory(dir=ROOT / "data/product_platform") as folder, psycopg.connect(
            host=db["host"], port=db["port"], dbname="postgres", user=admin["WEB_DB_USER"],
            password=admin["WEB_DB_PASSWORD"], autocommit=True) as manager:
        override = Path(folder) / "test.json"
        tls = Path(folder) / "tls"
        tls.mkdir()
        services["gateway"]["volumes"] = [dict(type="bind", source=tls.as_posix(), target="/run/tradehum-lan")]
        services["web"]["volumes"] = [dict(type="bind", source=(tls/"ca.pem").as_posix(),
                                           target="/run/tradehum-lan/ca.pem", read_only=True)]
        override.write_text(json.dumps({"services": services}), encoding="utf-8")
        files = [ROOT / "compose.yaml", override]
        env = dict(os.environ, **config, WEB_DB_HOST="127.0.0.1", TRADEHUM_WEB_PORT=str(port),
                   TRADEHUM_GATEWAY_PORT=str(gateway_port),
                   COMPOSE_PROJECT_NAME=project, COMPOSE_FILE=os.pathsep.join(map(str, files)))

        def compose(*args):
            return subprocess.run(["docker", "compose", *args], cwd=ROOT / "web", env=env, check=True,
                                  timeout=300, stdout=subprocess.DEVNULL)

        effective = json.loads(subprocess.check_output(["docker", "compose", "config", "--format", "json"],
                                                       cwd=ROOT / "web", env=env))
        if (effective["name"] != project or any(effective["services"][s]["environment"]["WEB_DB_NAME"] != name
                                                for s in services)):
            raise RuntimeError("Test project or PostgreSQL isolation failed")
        for target, expected in (("web", port), ("gateway", gateway_port)):
            published, = effective["services"][target]["ports"]
            if published["host_ip"] != "127.0.0.1" or int(published["published"]) != expected:
                raise RuntimeError("Unexpected test port")
        manager.execute(sql.SQL("CREATE DATABASE {} OWNER tradehum_phase1 TEMPLATE template0").format(sql.Identifier(name)))
        try:
            try:
                compose("run", "--rm", "--no-deps", "-T", "gateway", "python", "web/manage.py",
                        "main_worker_gateway", "--prepare")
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

                        check(ready, "foreground Compose, Django health, login and home", 160)
                        compose("exec", "-T", "web", "python", "-c",
                                "import platform,pathlib; assert platform.system()=='Linux'; "
                                "assert any(b'config.central_asgi:application' in f.read_bytes() and "
                                "b'uvicorn' in f.read_bytes() and b'-c\\x00' not in f.read_bytes() "
                                "for f in pathlib.Path('/proc').glob('[0-9]*/cmdline'))")
                        with opener.open(url + "/login/", timeout=5) as r:
                            css = re.search(r'href="(/static/[^"]+\.css[^"]*)"', r.read().decode())
                        if not css or not healthy(css[1]):
                            raise RuntimeError("Login stylesheet missing")
                        print("PASS Linux Uvicorn and static assets", flush=True)
                        compose("exec", "-T", "gateway", "python", "deploy/check_gateway.py")
                        ctx = ssl.create_default_context(cafile=str(tls / "ca.pem"))
                        with socket.create_connection(("127.0.0.1", gateway_port), timeout=8) as sock:
                            with ctx.wrap_socket(sock, server_hostname="192.168.254.201") as channel:
                                channel.sendall(b"GET /setup/windows/ HTTP/1.1\r\nHost: 192.168.254.201\r\nConnection: close\r\n\r\n")
                                response = http.client.HTTPResponse(channel)
                                response.begin()
                                with ZipFile(BytesIO(response.read())) as kit:
                                    if json.loads(kit.read("deployment.json"))[0] != config["WEB_REMOTE_WORKER_ORIGIN"]:
                                        raise RuntimeError("Unexpected installer endpoint")
                        print("PASS TLS gateway and installer", flush=True)
                        check(lambda: conn.execute(
                            "SELECT count(*) FROM billing_backgroundjob WHERE polled_at IS NOT NULL "
                            "AND succeeded_at IS NOT NULL AND failures=0 AND backend='legacy'"
                        ).fetchone()[0] == 7, "seven jobs executed by Beat, RabbitMQ and workers without rewriting settings")
                    finally:
                        compose("stop")
                        foreground.wait(timeout=30)
                    check(stopped, "Compose stop released the web port", 20)
            finally:
                compose("down", "-v")
        finally:
            manager.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


if __name__ == "__main__":
    main()
