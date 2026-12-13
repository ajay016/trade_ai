"""Docker Compose provider for the main PC's native, auto-reloading Django site."""
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "web"
PYTHON = WEB / ".venv/Scripts/python.exe"
STATE = ROOT / "data/product_platform"


def report(message, kind="info"):
    print(json.dumps({"type": kind, "message": message}), flush=True)


def beat_container(project):
    # No host Docker socket is exposed to an application container.
    result = subprocess.run(
        ["docker", "ps", "-q", "--filter", f"label=com.docker.compose.project={project}",
         "--filter", "label=com.docker.compose.service=celery-beat"],
        capture_output=True, timeout=8, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return result.stdout.decode().strip() if result.returncode == 0 else ""


def serve(project, port, marker, token):
    def current():
        try:
            return marker.read_text(encoding="ascii") == token
        except OSError:
            return False

    # The provider's up callback can precede the migration and dependency
    # startup. Beat starts only after the migration and broker checks pass.
    deadline = time.monotonic() + 180
    while current() and not (container := beat_container(project)):
        if time.monotonic() > deadline:
            raise SystemExit("Compose did not start Beat. Check docker compose logs migrate rabbitmq.")
        time.sleep(1)
    if not current():
        return

    def follow_compose():
        # Block on Docker's stop event instead of launching a CLI process
        # every few seconds on the PC that also hosts trading terminals.
        nonlocal container
        while current():
            with subprocess.Popen(["docker", "wait", container], creationflags=subprocess.CREATE_NO_WINDOW,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as watcher:
                while current() and watcher.poll() is None:
                    time.sleep(1)
                if watcher.poll() is None:
                    watcher.terminate()
            if not current():
                break
            time.sleep(2)
            try:
                container = beat_container(project)
            except (OSError, subprocess.TimeoutExpired):
                break
            if not container:
                break
        # Both the Django reloader and the server child run this watchdog.
        # Exit only this provider's process, never kill a process by port or PID.
        os._exit(0)

    threading.Thread(target=follow_compose, daemon=True).start()
    os.chdir(WEB)
    sys.path.insert(0, str(WEB))
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
    from django.conf import settings
    from django.core.management import execute_from_command_line
    db = settings.DATABASES["default"]
    expected = "product_platform" if project == "tradehum-local" else "test_" + project.replace("-", "_")
    if not settings.DEBUG or db["HOST"] not in ("localhost", "127.0.0.1", "::1") or db["NAME"] != expected:
        raise SystemExit("Refusing to serve an unexpected database or production settings.")
    execute_from_command_line(["manage.py", "runserver", f"127.0.0.1:{port}"])


def main(args):
    if args == ["compose", "metadata"]:
        print("{}")
        return
    if len(args) != 4 or args[0] != "compose" or args[-1] != "web":
        raise SystemExit("Use docker compose up from the project.")
    project = args[1].removeprefix("--project-name=")
    if not re.fullmatch(r"tradehum-local(-check-[a-f0-9]{10})?", project):
        raise SystemExit("Unexpected project name.")
    port = int(os.environ.get("TRADEHUM_WEB_PORT", "8000"))
    if not 1024 <= port <= 65535 or (project != "tradehum-local" and port == 8000):
        raise SystemExit("Use an unprivileged port. Tests must not bind 8000.")
    STATE.mkdir(parents=True, exist_ok=True)
    marker = STATE / f"{project}-web.run"
    if args[2] == "down":
        marker.unlink(missing_ok=True)
        return
    if args[2] != "up":
        raise SystemExit("Unknown provider action.")
    url = f"http://127.0.0.1:{port}/"
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            if marker.exists() and beat_container(project):
                report(f"TradeHum already running at {url}")
                return
            report(f"Port {port} is occupied. Stop your previous runserver first.", "error")
            raise SystemExit(1)
    token = secrets.token_hex(24)
    marker.write_text(token, encoding="ascii")
    log = STATE / f"{project}-web.log"
    with log.open("ab") as stream:
        subprocess.Popen([str(PYTHON), str(Path(__file__).resolve()), "serve", project, str(port),
                          str(marker), token], cwd=WEB, stdin=subprocess.DEVNULL,
                         stdout=stream, stderr=subprocess.STDOUT, close_fds=True,
                         creationflags=subprocess.CREATE_NO_WINDOW,
                         env={**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"})
    report(f"TradeHum on Windows at {url} after broker startup. Log: {log}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["serve"]:
        serve(sys.argv[2], int(sys.argv[3]), Path(sys.argv[4]), sys.argv[5])
    else:
        main(sys.argv[1:])
