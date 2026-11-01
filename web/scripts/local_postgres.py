"""Manage only this project's isolated development PostgreSQL cluster."""
import argparse
import os
from pathlib import Path
import secrets
import subprocess
import psycopg
from cryptography.fernet import Fernet
from psycopg import sql

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "data" / "product_platform"
CLUSTER = STATE / "postgres"
ENV = ROOT / "web" / ".env"
PORT = 55438


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["init", "start", "stop", "status"])
    parser.add_argument("--bin", required=True, type=Path, help="PostgreSQL bin directory")
    args = parser.parse_args()
    def run(name, *items, check=True):
        exe = args.bin / (name + (".exe" if os.name == "nt" else ""))
        return subprocess.run([str(exe), *map(str, items)], check=check,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if args.action == "init":
        if CLUSTER.exists() or ENV.exists():
            parser.error("Existing cluster or web/.env: refusing to overwrite. Use start/status instead.")
        STATE.mkdir(parents=True, exist_ok=True)
        password_file = STATE / "bootstrap-password"
        bootstrap_password = secrets.token_urlsafe(40)
        app_password = secrets.token_urlsafe(40)
        password_file.write_text(bootstrap_password, encoding="utf-8")
        run("initdb", "-D", CLUSTER, "-U", "platform_bootstrap", "--pwfile", password_file,
            "--auth-host=scram-sha-256", "--auth-local=scram-sha-256", "--encoding=UTF8", "--locale=C")
        with (CLUSTER / "postgresql.conf").open("a", encoding="utf-8") as f:
            f.write(f"\nlisten_addresses = '127.0.0.1'\nport = {PORT}\n")
        run("pg_ctl", "-D", CLUSTER, "-l", STATE / "postgres.log", "-w", "start")
        with psycopg.connect(host="127.0.0.1", port=PORT, user="platform_bootstrap",
                             password=bootstrap_password, dbname="postgres", autocommit=True) as conn:
            # Development-only CREATEDB allows Django to create a separate disposable test DB.
            conn.execute(sql.SQL("CREATE ROLE product_app LOGIN CREATEDB PASSWORD {}" ).format(sql.Literal(app_password)))
            conn.execute("CREATE DATABASE product_platform OWNER product_app")
        ENV.write_text("\n".join([
            "WEB_SECRET_KEY=" + secrets.token_urlsafe(64), "WEB_DEBUG=1",
            "WEB_ACCOUNT_FINGERPRINT_KEY=" + secrets.token_urlsafe(64),
            "WEB_MFA_ENCRYPTION_KEY=" + Fernet.generate_key().decode(), "WEB_REQUIRE_ROOT_MFA=1",
            "WEB_ALLOWED_HOSTS=127.0.0.1,localhost", "WEB_DB_NAME=product_platform",
            "WEB_DB_USER=product_app", "WEB_DB_PASSWORD=" + app_password,
            "WEB_DB_HOST=127.0.0.1", f"WEB_DB_PORT={PORT}",
            "WEB_CSRF_TRUSTED_ORIGINS=http://127.0.0.1:5178,http://localhost:5178",
            "WEB_TEST_DB_NAME=test_product_platform", ""]), encoding="utf-8")
        print("Isolated PostgreSQL initialized; random local credentials saved only in ignored files.")
    else:
        if not (CLUSTER / "PG_VERSION").exists():
            parser.error("No project-local cluster exists; init it first.")
        if args.action == "start":
            run("pg_ctl", "-D", CLUSTER, "-l", STATE / "postgres.log", "-w", "start")
        elif args.action == "stop":
            run("pg_ctl", "-D", CLUSTER, "-m", "fast", "-w", "stop")
        else:
            run("pg_ctl", "-D", CLUSTER, "status", check=False)

if __name__ == "__main__":
    main()
