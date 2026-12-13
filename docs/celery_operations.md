# TradeHum central background processing

The website runs under Uvicorn. One Celery Beat process schedules seven jobs across four dedicated Linux workers. Each worker runs one job at a time. PostgreSQL records who owns each job, when it is due and the result. RabbitMQ carries the job name. A broker restart can delay a pass. The next poll checks the committed database state again.

| Worker | Responsibilities |
| --- | --- |
| Finance | Monthly renewal invoices and package changes due to take effect |
| Capacity | Expire trials, reconcile Windows seats, then dispatch waiting MT5 registrations |
| Communications | Invoice emails, trial decisions, capacity email and Telegram alerts, account setup results |
| Reporting | Daily profit-share statements, late corrections and remote Exness partner checks |

Payment callbacks validate receipts in the web process. Login and verification emails still respond to the customer's request. Telegram signal collection, OpenAI interpretation, broker logins, position management and order submission retain their dedicated services. They do not wait in a Celery maintenance queue.

## Local PC

The main project now starts Django under Linux Uvicorn behind Nginx, alongside the Linux HTTPS worker gateway, RabbitMQ, Beat and the four queue workers. Windows PostgreSQL holds the same job records. The native Windows task prepares local terminals, protects credentials and runs queued read-only login checks. Its separate supervisor processes explicit activation requests. Leave the MT5 processes running when restarting the website. See [main startup and rollback](project_commands.md#13-december--start-the-main-site-or-the-docker-lab).

For the **main Windows project**, follow [Start the main site](project_commands.md#13-december--start-the-main-site-or-the-docker-lab). Plain `docker compose up` runs RabbitMQ, Beat and all four workers by default. The existing Windows scheduled task still handles pending native MT5 setup. On this development setup, a worker poll within the last 55 seconds gives Celery responsibility for that job unless an owner explicitly selected the legacy scheduler. When polling stops, the Windows task can run those previously unconfigured jobs again. A job explicitly configured for Celery stays on Celery. The shared database locks remain in force.

### Separate Phase 1 lab

Open the repository folder containing `deploy` and `web` in VS Code. Use a PowerShell terminal, Docker Desktop in Linux-container mode and the existing Windows PostgreSQL instance. With the [Phase 1 database bootstrap](linux_central_phase1.md#run-and-verify-locally) complete, run:

```powershell
.\web\.venv\Scripts\python.exe deploy/phase1/broker.py
docker compose -f deploy/compose.yaml -f deploy/compose.celery.yaml --profile celery up -d --build web celery-beat celery-finance celery-capacity celery-reporting celery-communications
docker compose -f deploy/compose.yaml -f deploy/compose.celery.yaml --profile celery ps
```

Expect a healthy RabbitMQ container and five running Celery services. Keep the generated, Git-ignored `deploy/phase1/broker.env` for the life of the broker volume. The Celery overlay gives the first migration the broker configuration. For Phase 2 include `-f deploy/compose.worker.yaml` in the same invocation. Open **Plans & billing → Billing processing → Background jobs**. On a clean broker-configured database migration 0039 assigns all seven groups to Celery. Confirm both **Last Celery check-in** and **Last success** advance. Existing users, billing history or job rows prevent automatic cutover. Standalone installations without a configured broker keep the legacy scheduler.

For disposable broker, crash, receipt-replay and load acceptance, run the following from the same terminal. It creates and removes its own PostgreSQL database, containers and volumes. It prints a PASS line for each scenario and exits with an error on failure.

```powershell
.\web\.venv\Scripts\python.exe -u deploy/phase1/celery_acceptance.py
```

To repeat the release suites, select the product interpreter `web\.venv\Scripts\python.exe` in VS Code. The commands below specify their interpreters explicitly. The first uses the project's disposable PostgreSQL cluster for the Django apps and browser tests. The second checks the installed Linux service definitions. The last uses the separate native-worker environment. Its import path includes the native source, test fixtures and demo script modules.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py accounts billing trading reporting operations portal worker_gateway tests --parallel 4
.\web\.venv\Scripts\python.exe -m unittest discover -s deploy/linux -p test_service_units.py
$env:PYTHONPATH = 'src;tests;web/scripts'
.\venv\Scripts\python.exe -m unittest discover -s tests
```

Each suite prints a test count and `OK` on success. The product runner creates a fresh database for the parallel run. If you need to diagnose a failed browser assertion, pass the failing Django test's dotted name in place of the app list and use `--parallel 1`.

## Fresh Ubuntu 24.04 central server

Use the root PuTTY session for native package and systemd installation. The examples below assume the existing repository at `/opt/tradehum`, venv at `/opt/tradehum/.venv`, a working local PostgreSQL database, and application environment at `/etc/tradehum/web.env` linked to `/opt/tradehum/web/.env`. The service user is `tradehum`. Use the same application database and encryption keys for the web and background services. Store the keys privately and back them up with the database.

1. On the fresh single-node VPS, keep the firewall active with only the intended public web and administration ports allowed. Create the broker config directory with `install -d -m 0755 /etc/rabbitmq`. Open `nano /etc/rabbitmq/rabbitmq.conf` and add the following two settings. Save with **Ctrl+O**, **Enter**, **Ctrl+X**.

   ```ini
   listeners.tcp.1 = 127.0.0.1:5672
   distribution.listener.interface = 127.0.0.1
   ```

2. Install RabbitMQ 4.x and its supported Erlang version using the **Ubuntu 26.04 and 24.04** tab under **Apt with Team RabbitMQ's Repositories** in the [official installation guide](https://www.rabbitmq.com/docs/install-debian#apt-quick-start). Use the signed Noble repository on the x86-64 VPS. Then run:

   ```bash
   systemctl enable --now rabbitmq-server
   rabbitmq-diagnostics -q ping
   rabbitmq-diagnostics listeners
   ```

   Expect a successful ping and the AMQP listener on `127.0.0.1:5672`. Keep port 4369 (Erlang discovery) and the distribution port private too. [RabbitMQ networking](https://www.rabbitmq.com/docs/networking)

3. Create one RabbitMQ vhost and one broker login. Generate a password in your password manager using at least 48 random letters and digits so it can be pasted directly into a URL. Run:

   ```bash
   rabbitmqctl add_vhost tradehum
   rabbitmqctl add_user tradehum
   rabbitmqctl set_permissions -p tradehum tradehum '.*' '.*' '.*'
   rabbitmqctl list_user_permissions tradehum
   ```

   The second command prompts for the password. The last command should show permissions for the TradeHum vhost. This login belongs to RabbitMQ. [RabbitMQ user management](https://www.rabbitmq.com/docs/access-control#adding-a-user)

4. Open `nano /etc/tradehum/web.env`. Add the following single line, substituting your broker password. Save and exit. All five Celery services use this file.

   ```dotenv
   WEB_CELERY_BROKER_URL=amqp://tradehum:YOUR_BROKER_PASSWORD@127.0.0.1:5672/tradehum
   ```

5. Install the release requirements, migrate the application, and install the named units. On an existing installation first back up PostgreSQL and stop and drain all **previous-release** billing processes and scheduled tasks connected to this database. Older code predating the ownership switch cannot see its locks. On a fresh installation proceed directly:

   ```bash
   cd /opt/tradehum
   source .venv/bin/activate
   python -m pip install -r web/requirements.txt Telethon==1.44.0
   cd web
   python manage.py migrate
   python manage.py migrate --check
   python manage.py collectstatic --noinput
   cd /opt/tradehum
   install -m 0644 deploy/linux/tradehum_web.service deploy/linux/tradehum_celery_*.service /etc/systemd/system/
   systemctl daemon-reload
   systemctl enable --now tradehum_web tradehum_celery_finance tradehum_celery_reporting tradehum_celery_communications tradehum_celery_capacity tradehum_celery_beat
   systemctl is-active tradehum_web tradehum_celery_finance tradehum_celery_reporting tradehum_celery_communications tradehum_celery_capacity tradehum_celery_beat
   ```

6. Set the broker URL **before the first migrate in step 5**. Fresh installations start all seven groups under Celery automatically. After creating the website owner, check **Plans & billing → Billing processing → Background jobs**. Verify that all rows show Celery and both check-in and last success advance. Substitute your owner username in this read-only check.

   ```bash
   cd /opt/tradehum/web
   python manage.py product_billing_operations --owner OWNER_USERNAME jobs status
   ```

   Existing sites and sites that first migrated without a broker retain their scheduler. For a planned cutover, wait for worker check-ins and switch one group at a time with **Use Celery → Apply** or `python manage.py product_billing_operations --owner OWNER_USERNAME jobs celery --group renewals`. A busy job must finish first. To roll back later, install the optional `deploy/linux/tradehum_billing.service` in `/etc/systemd/system/` and reload systemd before following the rollback section.

## Routine release

Back up the database, then pull as the checkout owner. Use the account that owns your read-only Git key for the pull. From the usual administration session:

```bash
cd /opt/tradehum
source .venv/bin/activate
git pull --ff-only origin main
python -m pip install -r web/requirements.txt Telethon==1.44.0
cd web
python manage.py migrate
python manage.py collectstatic --noinput
systemctl restart tradehum_web tradehum_celery_finance tradehum_celery_reporting tradehum_celery_communications tradehum_celery_capacity tradehum_celery_beat
```

Reinstall changed unit files and run `systemctl daemon-reload` before restarting if the release changes a service definition. Check each service and each job's last successful run after restart.

## Diagnosis and rollback

* **No worker check-in.** Inspect `systemctl status tradehum_celery_beat tradehum_celery_capacity` and `journalctl -u tradehum_celery_capacity -n 50 --no-pager` for the affected worker. Check broker authentication, vhost permissions, database connectivity and environment file. A check-in proves a Beat message reached the worker. The independent last-success timestamp proves business work completed.
* **A job failed.** Consecutive failures and the issue appear on its row. The worker schedules another attempt with backoff. Use **Request check** after correcting the cause, or run `python manage.py product_billing_operations --owner OWNER_USERNAME jobs retry --group capacity`.
* **A delivery is unconfirmed.** Check provider evidence before using the owner's **Retry delivery** action. A process can die after the provider accepts a message and before PostgreSQL records success. Ambiguous claims are shown for review after five minutes. The CLI equivalent is `python manage.py product_billing_operations --owner OWNER_USERNAME retry-delivery --kind capacity --record RECORD_ID`; supported kinds are `capacity`, `trial` and `setup`. Invoice email has its own `email-retry --notice ID` action.
* **Roll back a scheduler group.** Use the **current release's** legacy scheduler, which checks the same ownership locks. Its legacy unit reads `/etc/tradehum/billing.env`. If absent, link it once with `ln -s web.env /etc/tradehum/billing.env`. Start `systemctl enable --now tradehum_billing`. In the owner panel select **Use legacy scheduler** for the group. The CLI equivalent is `python manage.py product_billing_operations --owner OWNER_USERNAME jobs legacy --group capacity`. Inspect overdue records and interrupted sends, then verify last success. Leave Beat and workers running for groups they still own. Database and broker data survive normal service stop/start.
