from django.conf import settings
from django.db import connection, DatabaseError
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone


def readiness_report():
    checks = []
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        executor = MigrationExecutor(connection)
        pending = len(executor.migration_plan(executor.loader.graph.leaf_nodes()))
        checks.append({"name":"PostgreSQL and schema", "status":"pass" if pending == 0 else "blocked", "detail":f"{pending} pending migrations"})
    except DatabaseError:
        checks.append({"name":"PostgreSQL and schema", "status":"blocked", "detail":"Database unavailable; connection details omitted"})
    checks.extend([
        {"name":"Deployment mode", "status":"blocked" if settings.DEBUG else "configured", "detail":"Development mode; no release approval" if settings.DEBUG else "Production settings still require deployment acceptance"},
        {"name":"Root MFA and verified customer identity", "status":"blocked", "detail":"MFA, email verification and account recovery are not implemented"},
        {"name":"Payment provider", "status":"blocked", "detail":"Provider/country/currency and signed webhook integration pending"},
        {"name":"Execution workers", "status":"blocked", "detail":"Only in-memory simulation contracts; no authenticated broker bridge"},
        {"name":"Production recovery and alerts", "status":"blocked", "detail":"Local logical restore drill only; encrypted off-site backups, retention, secrets recovery and alerts pending"},
        {"name":"Native acceptance", "status":"blocked", "detail":"Android/iOS device and native authentication checks pending"},
        {"name":"Operational trading acceptance", "status":"blocked", "detail":"Existing demo evidence is separate and has not been certified by these product tests"},
    ])
    return {"checked_at":timezone.now().isoformat(), "release_ready":False, "execution_connected":False, "checks":checks}
