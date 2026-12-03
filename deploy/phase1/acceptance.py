"""Exercise ONLY the local Phase 1 stack, including service replacement and storage."""
import hashlib
import json
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
ORIGIN = "http://127.0.0.1:18080/"
SERVICES = ("web", "gateway", "billing", "interpreter")


def compose(*args, capture=False):
    result = subprocess.run(["docker", "compose", "-f", "deploy/compose.yaml", *args],
                            cwd=ROOT, text=True, check=True, capture_output=capture, timeout=180)
    return result.stdout.strip() if capture else None


def request(path):
    with urlopen(urljoin(ORIGIN, path), timeout=5) as response:
        return response.geturl(), response.read()


def http_checks():
    for attempt in range(35):
        try:
            if json.loads(request("api/v1/health/")[1])["status"] == "ok":
                break
        except OSError:
            pass
        time.sleep(1)
    else:
        raise RuntimeError("Local Phase 1 website did not become ready.")
    url, page = request("billing/")
    if urlsplit(url).path != "/login/":
        raise RuntimeError("Anonymous billing request did not reach the login page.")
    styles = re.findall(r'href=["\'](/static/[^"\']+\.css[^"\']*)', page.decode())
    if not styles or not request(styles[0])[1].strip():
        raise RuntimeError("Login stylesheet unavailable.")
    # Exercise the private gateway from inside its own container.
    probe = """import httpx
r = httpx.get('http://localhost:8001/v1/accounts/00000000-0000-4000-8000-000000000001/commands/')
assert (r.status_code, r.json()) == (503, {'error':'GATEWAY_DISABLED'})
"""
    compose("exec", "-T", "gateway", "python", "-c", probe)
    running = set(compose("ps", "--services", "--status", "running", capture=True).splitlines())
    if running - {"tests"} != set(SERVICES):
        raise RuntimeError(f"Unexpected running services: {sorted(running)}")


def snapshot():
    # Primary keys and migration timestamps distinguish a persisting DB from a freshly migrated one.
    query = """from django.db import connection
with connection.cursor() as c:
    c.execute("select current_database(),current_user,current_setting('server_version_num')")
    name,user,version = c.fetchone()
    assert (name,user)==('tradehum_phase1_local','tradehum_phase1')
    c.execute('select app,name,applied from django_migrations order by id')
    rows=c.fetchall()
    assert rows
    print(name,user,version,rows)
"""
    result = compose("exec", "-T", "web", "python", "web/manage.py", "shell",
                     "--verbosity", "0", "-c", query, capture=True)
    return hashlib.sha256(result.encode()).hexdigest()


def main():
    http_checks()
    before = snapshot()
    token = uuid4().hex
    marker = f"from pathlib import Path; p=Path('/opt/tradehum/data/phase1-{token}')"
    compose("exec", "-T", "web", "python", "-c", marker + f"; p.write_text('{token}')")
    try:
        compose("up", "-d", "--no-build", "--no-deps", "--force-recreate", *SERVICES)
        http_checks()
        if snapshot() != before:
            raise RuntimeError("Database or migration history changed during service replacement.")
        compose("exec", "-T", "web", "python", "-c", marker + f"; assert p.read_text()=='{token}'")
    finally:
        compose("exec", "-T", "web", "python", "-c", marker + "; p.unlink(missing_ok=True)")
    print("PASS: web, login protection, static CSS, private gateway, four services, PostgreSQL and volume persistence.")


if __name__ == "__main__":
    main()
