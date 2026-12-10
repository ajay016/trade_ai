"""Provision only the two local Phase 1 databases on the existing Windows instance."""
import os
import secrets
from pathlib import Path

import psycopg
from cryptography.fernet import Fernet
from dotenv import dotenv_values
from psycopg import sql

HERE = Path(__file__).resolve().parent
ROLE = "tradehum_phase1"
DATABASES = ("tradehum_phase1_local", "test_tradehum_phase1")


def main():
    admin = dotenv_values(HERE.parents[1] / "web" / ".env")
    host = admin.get("WEB_DB_HOST", "127.0.0.1")
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit("The local bootstrap requires PostgreSQL on this Windows host.")
    port = int(admin.get("WEB_DB_PORT", 5432))
    server = dict(host=host, port=port, connect_timeout=5)
    with psycopg.connect(**server, user=admin["WEB_DB_USER"], password=admin["WEB_DB_PASSWORD"],
                         dbname="postgres", autocommit=True) as conn:
        conn.execute("SELECT pg_advisory_lock(hashtext('tradehum_phase1_bootstrap'))")
        role = conn.execute("SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolbypassrls "
                            "FROM pg_roles WHERE rolname=%s", (ROLE,)).fetchone()
        env_path = HERE / ".env"
        if not env_path.exists():
            if role or conn.execute("SELECT 1 FROM pg_database WHERE datname=ANY(%s)",
                                    (list(DATABASES),)).fetchone():
                raise SystemExit("Phase 1 names are already in use. Restore the original Phase 1 .env.")
            with open(os.open(env_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as env:
                env.write(f"WEB_DB_PORT={port}\nWEB_DB_PASSWORD={secrets.token_hex(32)}\n"
                          f"WEB_SECRET_KEY={secrets.token_hex(48)}\n")
        config = dotenv_values(env_path)
        password = config.get("WEB_DB_PASSWORD")
        if not password or len(config.get("WEB_SECRET_KEY") or "") < 32 or config.get("WEB_DB_PORT") != str(port):
            raise SystemExit("Incomplete Phase 1 local configuration or PostgreSQL port mismatch.")
        if role is None:
            conn.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD {}")
                         .format(sql.Identifier(ROLE), sql.Literal(password)))
        elif any(role):
            raise SystemExit("Phase 1 login has unexpected administrative privileges.")
        # Authenticate the existing role before adopting or creating any database on a rerun.
        with psycopg.connect(**server, user=ROLE, password=password, dbname="postgres"):
            pass
        for name in DATABASES:
            owner = conn.execute("SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname=%s",
                                 (name,)).fetchone()
            if owner and owner != (ROLE,):
                raise SystemExit(f"{name} belongs to a different role.")
            if not owner:
                conn.execute(sql.SQL("CREATE DATABASE {} OWNER {} TEMPLATE template0")
                             .format(sql.Identifier(name), sql.Identifier(ROLE)))
            conn.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(name)))
        # Repair older lab configs only when no existing authenticator needs the original key.
        if "WEB_MFA_ENCRYPTION_KEY" in config:
            try:
                Fernet((config["WEB_MFA_ENCRYPTION_KEY"] or "").encode())
            except (ValueError, TypeError):
                raise SystemExit("Invalid lab MFA key. Restore the original key before signing in.") from None
        else:
            with psycopg.connect(**server, user=ROLE, password=password, dbname=DATABASES[0]) as lab:
                if lab.execute("SELECT to_regclass('accounts_rootauthenticator')").fetchone()[0] and lab.execute(
                    "SELECT EXISTS (SELECT FROM accounts_rootauthenticator)"
                ).fetchone()[0]:
                    raise SystemExit("Existing lab authenticators require the original WEB_MFA_ENCRYPTION_KEY.")
            with env_path.open("a", encoding="utf-8") as env:
                env.write("\nWEB_MFA_ENCRYPTION_KEY=" + Fernet.generate_key().decode("ascii") + "\n")
    print("Phase 1 login and isolated application/test databases ready on the existing PostgreSQL instance.")


if __name__ == "__main__":
    main()
