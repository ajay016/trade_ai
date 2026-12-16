# Deployment Phase 1 · Linux central services

TradeHum has one central database. On this development PC, PostgreSQL 18 runs on Windows. Local Linux containers connect through `host.docker.internal`. The application database is `tradehum_phase1_local` and the Django regression database is `test_tradehum_phase1`. Both belong to the dedicated `tradehum_phase1` login. The bootstrap reads the administrative connection from the host's `web/.env` and generates separate credentials in ignored `deploy/phase1/.env`. Keep that file for subsequent runs.

## Run and verify locally

Open the `trade_ai` folder in VS Code, use the existing `web/.venv` interpreter and run the following in PowerShell with Docker Desktop in Linux-container mode.

```powershell
.\web\.venv\Scripts\python.exe deploy/phase1/bootstrap.py
docker compose -f deploy/compose.yaml build web
docker compose -f deploy/compose.yaml up -d --no-build
docker compose -f deploy/compose.yaml ps -a
.\web\.venv\Scripts\python.exe deploy/phase1/acceptance.py
docker compose -f deploy/compose.yaml --profile checks run --rm --build tests
```

Open [the isolated login page](http://127.0.0.1:18080/login/). Existing customer logins belong to the operational database. The migration job exits with code zero. Web becomes healthy, and gateway, billing and interpreter stay running. The acceptance script follows an unauthenticated billing request to login, fetches its stylesheet, checks the gateway rejects a worker request, then recreates the four containers. It compares migration history and checks a uniquely named file survived. The billing and signal regressions run in a separate browser-capable image. Their fixtures supply simulated provider receipts, accounts, leases and signals.

To see the most recent billing tick and web startup, use `docker compose -f deploy/compose.yaml logs --tail 10 billing web`. To stop the local stack and preserve its data, use `docker compose -f deploy/compose.yaml down`. Both databases remain on the Windows host. If migration cannot connect, verify the Windows PostgreSQL service, port and host authentication for the dedicated role. A missing credentials file with existing role/database names requires recovering the existing credentials. An occupied port 18080 prevents the local website starting. Port 8000 belongs to the existing development website.

## Native Linux deployment contract

The reference userland is Debian 12, CPython 3.13 and PostgreSQL 18. On native Linux install the app under `/opt/tradehum`, create a Python 3.13 virtual environment at `/opt/tradehum/.venv`, and install `web/requirements.txt` and `Telethon==1.44.0`. The central server uses Linux PostgreSQL at cutover. Moving the operational database and its encryption keys belongs to staging and deployment.

| Responsibility | Native process | Configuration and storage |
| --- | --- | --- |
| Website, customer/owner panel, invoices, verification and payment callbacks | `tradehum_web` runs Django ASGI through Uvicorn on loopback 8000 | The same Django settings, PostgreSQL models and collected static assets serve all pages. Provision MFA and other applicable encryption keys before using real accounts. |
| Worker and publisher HTTPS API | `tradehum_worker_gateway` runs the existing FastAPI app on loopback 8001 | Retains the existing host allowlist, request authentication, replay protection, account bindings and trading gates. |
| Background jobs | Celery Beat, four dedicated workers and private RabbitMQ | [Setup, job ownership, routine releases and rollback](celery_operations.md). |
| Legacy billing | `tradehum_billing` runs `billing_worker --interval 60` | Run one scheduler per operational database. It reads subscription state and records results in PostgreSQL. |
| Signal interpretation | `tradehum_signal_interpreter` runs `product_signal_fallback` | Enable on one host. The local stack uses observation with an empty queue and no provider key. Supply any provider key through interpreter configuration. |
| Telegram ingestion | `tradehum_signal_collector` runs the existing product collector | One publisher per feed. Give it a separate authorized Telegram session, route map and publish-only gateway credential. Session, writer lock and outbox live in `data/product_platform/telegram_collector`. The local stack tests allowlist validation offline. Its optional `collector` profile uses separate storage and `deploy/phase1/collector.env`. |
| MT5 installation, account process, broker connection and history collection | Existing native Windows host and per-account worker | These use Windows executables, DPAPI, terminal folders, resource probes and scheduled tasks. Live host enrollment, credential delivery and migration are later phases. |

Keep release files and the virtual environment administrator-owned. Create a non-login `tradehum` service user and give it write access to `/opt/tradehum/data` and `/opt/tradehum/web/data`. Keep both directories across releases. Keep database backups, restore instructions, encryption keys, publisher sessions and deployment secrets outside the release tree. Start from `deploy/linux/central.env.example` and the relevant settings in `web/.env.example`.

The named collector unit reads Django settings through `web/.env`. Both that file and the approved five-field `/etc/tradehum/collector.env` must be readable by the service user (root:tradehum 0640, directory 0710). Use `P2_API_ID`, `P2_API_HASH`, `P2_CHANNELS`, `P2_RETENTION_DAYS` and `P2_TERMS_REVIEWED_ON`. Never copy another collector's signed-in session. Existing deployments with explicit publisher keys retain the static path. With no static key the service waits for the separate owner login, approved routes and the owner-prepared publisher, then supplies a temporary mapping and a private child environment. No manual publisher secret or route file is needed. See [prerequisite checks](project_commands.md).

If a co-located gateway only accepts loopback and approved Windows hosts, use a service-private `/etc/tradehum/collector-hosts` copy of the host table with the gateway hostname mapped to 127.0.0.1. Check that there is no conflicting entry first. Only the collector mounts this file. Keep the HTTPS hostname and certificate checks intact. Recheck the copy after host table changes.

From the repository root, install the named units once (repeat when a release changes a unit file):

```bash
cd /opt/tradehum
install -m 0644 deploy/linux/tradehum_*.service /etc/systemd/system/
systemctl daemon-reload
```

If updating a host with the previous template installed, inspect `systemctl list-units --all 'tradehum@*.service'` and `systemctl list-unit-files 'tradehum@*.service'`. An unused template needs no service cutover. For each enabled instance, disable the old name so it cannot return at boot. For each running instance, stop it during the maintenance window, then start its named replacement. Enable that replacement if the old instance was enabled. For example, an enabled and running website uses `systemctl disable --now tradehum@web` followed by `systemctl enable --now tradehum_web`. The same role-to-service mapping is shown in the table above. Inspect and port any host-specific systemd overrides before switching. Each new unit conflicts with its old instance to prevent duplicate schedulers or collectors.

For a fresh launch follow the [Celery startup and ownership instructions](celery_operations.md#fresh-ubuntu-2404-central-server). Set the broker URL before the initial migration. Uvicorn and all Celery processes share the root-owned `/etc/tradehum/web.env`. For direct Django commands as root, link `web/.env` to it. A root-only file works for systemd. If the service account needs direct file access for a storage check, restrict the directory to root:tradehum 0710 and the file to root:tradehum 0640. Complete migrations and static collection before startup. Add gateway, interpreter and collector only when their corresponding features and credentials are ready.

For a root-owned checkout use the existing root login and its read-only repository key. The application runs as `tradehum`. Verify PostgreSQL maintenance access once. Before a routine release, back up the database and review the incoming changes. Stop services first for migrations incompatible with the previous version.

```bash
cd /opt/tradehum
source .venv/bin/activate
git pull --ff-only origin main
python -m pip install -r web/requirements.txt Telethon==1.44.0
cd web
python manage.py migrate
python manage.py collectstatic --noinput
systemctl restart tradehum_web tradehum_celery_finance tradehum_celery_reporting tradehum_celery_capacity tradehum_celery_communications tradehum_celery_beat
systemctl is-active tradehum_web tradehum_celery_finance tradehum_celery_reporting tradehum_celery_capacity tradehum_celery_communications tradehum_celery_beat
```

When requirements change, update the venv as its owner before migrations. Reinstall changed unit files and reload systemd before restarting. Each Celery unit reads the shared `/etc/tradehum/web.env`. The named legacy billing service is available for group rollback.

Terminate HTTPS at a reverse proxy on the Linux server. Redirect public HTTP to HTTPS, use the configured public web hostname for 8000 and the private worker hostname for 8001. Forward the validated Host and overwrite X-Forwarded-Proto with the scheme seen by the proxy. Only loopback is trusted for proxy headers. Configure `WEB_DEBUG=0`, `WEB_ALLOWED_HOSTS`, `WEB_PUBLIC_URL`, `WEB_WORKER_ALLOWED_HOSTS` and the applicable HTTPS callback origins. The native default bind is 127.0.0.1. Local Compose binds inside its network and publishes only website port 18080 on the PC's loopback interface.

## December 3 local acceptance

The Linux image ran Debian 12 and Python 3.13.18 as an unprivileged user. Django applied 113 migrations to `tradehum_phase1_local` on the Windows PostgreSQL 18.3 instance. A second bootstrap reused both databases. The test login had zero role memberships and SELECT access to zero tables in the operational database's public schema. The final image contained zero `.env` files. The web, gateway, billing and interpreter containers passed the replacement check, including preservation of filesystem and database state.

All **209 Phase 1 regression tests passed in one run** in the Linux browser-test image. Coverage included signed payment handling, subscription access, gateway claims, concurrent delivery, native grant decisions, offline collector validation, and desktop/mobile checkout. The browser run caught an early Pay now click bypassing the Exness prompt. The customer panel now binds the prompt before rendering payment controls. Service restart and offline collector tests did not contact a broker, send money or connect to Telegram. The existing Windows managed-host task was running and its billing task was ready at inspection.

## Next acceptance

Deployment Phase 2 connects an independently enrolled Windows worker through authenticated TLS and verifies both demo order legs. Phase 3 exercises two independent Windows hosts, including migration and recovery. Phase 4 verifies native systemd startup after reboot, public HTTPS and callback delivery, private worker connectivity, backup and restore on staging. Phase 5 measures the safe terminal count under simultaneous load. Production payment/email checks remain separate. Local service replacement exercises persistence without certifying a VPS reboot or broker execution.
