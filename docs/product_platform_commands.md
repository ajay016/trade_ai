# Product platform — local commands

Open the repository in VS Code. For this web app select `web/.venv/Scripts/python.exe`
as the Python interpreter. Keep the existing trading terminal and root `.env` alone.
These commands are for the separate product platform, not demo trading.

Run from `E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai`.

## First setup (already performed on this computer)

```powershell
python -m venv web/.venv
.\web\.venv\Scripts\python.exe -m pip install -r web/requirements.txt
.\web\.venv\Scripts\python.exe -m playwright install chromium
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py init --bin "E:\Software\PostgreSQL18\bin"
.\web\.venv\Scripts\python.exe web/manage.py migrate
.\web\.venv\Scripts\python.exe web/manage.py createsuperuser
```

`init` creates only the project's development cluster and ignored web/.env with
random secrets. It refuses existing files. Do not repeat init for an existing
cluster. For another PostgreSQL installation, edit web/.env using web/.env.example;
never use production DB credentials for tests. Development role has CREATEDB for
Django's disposable test DB; production must use separate restricted credentials.
Broker ICMarkets/Exness configuration remains in the unchanged root config.

## Start and stop

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py status --bin "E:\Software\PostgreSQL18\bin"
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py start --bin "E:\Software\PostgreSQL18\bin"
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8018 --noreload
```

Only run `start` when status says this project cluster is stopped. Open
http://127.0.0.1:8018/admin/ for the framework admin; API health is
http://127.0.0.1:8018/api/v1/health/. `execution_connected:false` is intentional.
Ctrl+C stops this web server only. To stop the isolated product database afterward:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/local_postgres.py stop --bin "E:\Software\PostgreSQL18\bin"
```

## Test

```powershell
.\web\.venv\Scripts\python.exe web/manage.py test accounts tests.test_browser_foundation --noinput
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py makemigrations --check --dry-run
```

Expected:13 tests OK, system check no issues, no model changes. Tests create/drop
`test_product_platform`, never the trading ledger. Browser tests use fictional users.
Connection refused: start the isolated PG cluster. Password error: check web/.env.
Missing Chromium: run the Playwright install command. CSRF403: reload/login through
the session flow; don't disable CSRF. This development server is not production hosting.
