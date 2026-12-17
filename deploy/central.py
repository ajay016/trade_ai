"""Linux service entry points shared by systemd and the local Compose project."""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


CELERY_QUEUES = ("finance", "reporting", "communications", "capacity")
CELERY_ROLES = ("celery_beat", *("celery_" + q for q in CELERY_QUEUES))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared-publisher", action="store_true")
    parser.add_argument("service", choices=("web", "gateway", "billing", "interpreter", "migrate", "collector", *CELERY_ROLES))
    args = parser.parse_args()
    os.chdir(ROOT / "web")
    os.environ["PYTHONPATH"] = str(ROOT / "src")
    if args.service in {"web", "gateway"}:
        web = args.service == "web"
        command = ["-m", "uvicorn", "config.central_asgi:application" if web else "worker_gateway.api:private_app",
                   "--host", os.environ.get("TRADEHUM_BIND_HOST", "127.0.0.1"),
                   "--port", "8000" if web else "8001", "--forwarded-allow-ips", "127.0.0.1"]
        if not web:
            command.append("--factory")
        if web and os.environ.get("WEB_LOCAL_COMPOSE") == "1":
            # Nginx shares loopback with Uvicorn. Preserve Django's local-only
            # development checks without trusting browser-supplied proxy headers.
            # Docker Desktop file metadata checks cross the Windows/VM boundary.
            # Watch app packages only, keeping runtime data out of each scan.
            command += ["--no-proxy-headers", "--reload", "--reload-delay", "4"]
            for app in sorted((ROOT / "web").iterdir()):
                if (app / "__init__.py").is_file():
                    command += ["--reload-dir", str(app)]
        if not web and (os.environ.get("TRADEHUM_GATEWAY_CERT") or os.environ.get("TRADEHUM_GATEWAY_KEY")):
            command += ["--ssl-certfile", os.environ["TRADEHUM_GATEWAY_CERT"],
                        "--ssl-keyfile", os.environ["TRADEHUM_GATEWAY_KEY"]]
    elif args.service in CELERY_ROLES:
        command = ["-m", "celery", "-A", "config.celery_app:app"]
        if args.service == "celery_beat":
            command += ["beat", "--loglevel=INFO", "--schedule", str(ROOT / "data" / "celerybeat-schedule")]
        else:
            queue = args.service.removeprefix("celery_")
            command += ["worker", "--queues", queue, "--concurrency", "1", "--hostname", queue + "@%h",
                        "--without-gossip", "--without-mingle", "--loglevel=WARNING"]
    elif args.service == "collector" and args.prepared_publisher and not any(
            os.environ.get(k) for k in ("TRADEHUM_PUBLISHER_KEY_ID", "PRODUCT_PUBLISHER_HMAC_SECRET")):
        command = ["manage.py", "product_signal_collector"]
    elif args.service == "collector":
        command = ["-m", "trading_app.services.p2_product_collector", "run",
                   "--routes", os.environ["TRADEHUM_COLLECTOR_ROUTES"],
                   "--origin", os.environ["TRADEHUM_GATEWAY_ORIGIN"],
                   "--key-id", os.environ["TRADEHUM_PUBLISHER_KEY_ID"]]
    else:
        command = {"migrate": ["migrate", "--noinput"], "billing": ["billing_worker", "--interval", "60"],
                   "interpreter": ["product_signal_fallback"]}[args.service]
        command = ["manage.py", *command]
    os.execv(sys.executable, [sys.executable, *command])


if __name__ == "__main__":
    main()
