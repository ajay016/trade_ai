"""Bounded logical backup/restore drills for the isolated local product database."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import uuid
from datetime import datetime, timezone
import psycopg
from psycopg import sql
from django.conf import settings
from django.core import signing
from django.core.management.base import CommandError

BACKUPS = settings.BASE_DIR.parent / "data" / "product_platform" / "backups"


def local_config():
    db = settings.DATABASES["default"]
    if not settings.DEBUG or db["HOST"] != "127.0.0.1" or str(db["PORT"]) not in ("5432", "55438") or db["NAME"] not in ("product_platform", "test_product_platform", "test_product_templates"):
        raise CommandError("This drill is restricted to the named local product database on port 5432 or isolated test port 55438")
    return {"host":db["HOST"], "port":db["PORT"], "user":db["USER"], "password":db["PASSWORD"], "dbname":db["NAME"], "connect_timeout":5}


def archive_path(value):
    path = Path(value).resolve()
    if path.parent != BACKUPS.resolve() or not re.fullmatch(r"product_\d{8}T\d{6}_[0-9a-f]{32}\.dump", path.name):
        raise CommandError("Archive must be a generated file directly inside the product backup directory")
    return path


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda:stream.read(1024*1024), b""):
            result.update(block)
    return result.hexdigest()


def inventory(conn):
    tables = [r[0] for r in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename")]
    counts = {table:conn.execute(sql.SQL("SELECT count(*) FROM public.{}").format(sql.Identifier(table))).fetchone()[0] for table in tables}
    migrations = list(conn.execute("SELECT app, name FROM django_migrations ORDER BY app, name").fetchall())
    return {"tables":counts, "migrations":[list(row) for row in migrations]}


def pg_tool(bin_dir, tool, config, *args):
    executable = Path(bin_dir).resolve() / (tool + (".exe" if os.name == "nt" else ""))
    if not executable.is_file():
        raise CommandError(f"Missing PostgreSQL executable: {tool}")
    # Password is passed only in the child environment, never command text/output.
    env = dict(os.environ, PGPASSWORD=config["password"])
    command = [str(executable), "--host", config["host"], "--port", str(config["port"]), "--username", config["user"], "--no-password", *map(str,args)]
    try:
        completed = subprocess.run(command, env=env, capture_output=True, timeout=120,
                                   creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except (OSError, subprocess.TimeoutExpired):
        raise CommandError(f"{tool} could not complete within the local drill limit") from None
    if completed.returncode:
        # Raw stderr can include database/user/server details; callers get a code.
        raise CommandError(f"{tool} failed (exit {completed.returncode}); no restore acceptance recorded")


def create_backup(bin_dir):
    config = local_config()
    BACKUPS.mkdir(parents=True, exist_ok=True)
    name = "product_"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")+"_"+uuid.uuid4().hex+".dump"
    path = archive_path(BACKUPS/name)
    with psycopg.connect(**config) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        conn.execute("SET LOCAL statement_timeout = '30s'")
        snapshot = conn.execute("SELECT pg_export_snapshot()").fetchone()[0]
        expected = inventory(conn)
        # Inventory and pg_dump share a snapshot, so concurrent web writes cannot
        # produce false count mismatches. No trading database is involved.
        pg_tool(bin_dir, "pg_dump", config, "--format=custom", "--no-owner", "--no-acl", "--lock-wait-timeout=5s",
                "--snapshot", snapshot, "--file", path, config["dbname"])
    manifest = {"archive":path.name, "sha256":digest(path), "database":config["dbname"], "inventory":expected,
                "created_at":datetime.now(timezone.utc).isoformat()}
    path.with_suffix(".manifest").write_text(signing.Signer(salt="product-local-backup-v1").sign_object(manifest), encoding="utf-8")
    return {"status":"BACKUP_CREATED", "archive":str(path), "table_count":len(expected["tables"]), "sha256":manifest["sha256"]}


def read_manifest(path):
    path = archive_path(path)
    try:
        manifest_path = path.with_suffix(".manifest")
        if manifest_path.stat().st_size > 1024*1024:
            raise ValueError
        manifest = signing.Signer(salt="product-local-backup-v1").unsign_object(manifest_path.read_text(encoding="utf-8"))
        if manifest["archive"] != path.name or manifest["sha256"] != digest(path):
            raise ValueError
    except (OSError, ValueError, KeyError, signing.BadSignature):
        raise CommandError("Backup integrity/provenance check failed; restore was not attempted") from None
    return path, manifest


def verify_backup(bin_dir, path):
    config = local_config()
    path, manifest = read_manifest(path)
    if manifest["database"] != config["dbname"]:
        raise CommandError("Backup belongs to a different isolated database")
    # Destination is always a new random database; no caller can select a live DB.
    restore_name = "restore_check_product_" + uuid.uuid4().hex
    admin = dict(config, dbname="postgres")
    created = False
    with psycopg.connect(**admin, autocommit=True) as conn:
        try:
            conn.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(restore_name)))
            created = True
            target = dict(config, dbname=restore_name)
            pg_tool(bin_dir, "pg_restore", target, "--single-transaction", "--exit-on-error", "--no-owner", "--no-acl", "--dbname", restore_name, path)
            with psycopg.connect(**target) as restored:
                actual = inventory(restored)
            if actual != manifest["inventory"]:
                raise CommandError("Restored table counts or migration history differ from the signed snapshot")
        finally:
            # Only the random database created in this invocation can be dropped.
            if created:
                if not re.fullmatch(r"restore_check_product_[0-9a-f]{32}", restore_name) or restore_name == config["dbname"]:
                    raise CommandError("Unexpected restore destination; cleanup refused")
                conn.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(restore_name)))
    return {"status":"RESTORE_CHECK_PASSED", "archive":str(path), "table_count":len(actual["tables"]),
            "migration_count":len(actual["migrations"]), "temporary_database_removed":True}
