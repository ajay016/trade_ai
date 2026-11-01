# Phase 8.5b — read-only broker reporting

**Implemented and verified on the owner's running Exness demo terminal.** The product can now capture MT5 account balances, open positions and bounded deal history, import them into an exactly matched PostgreSQL account, and display them on the Django dashboard. This is read-only reporting, not order execution or continuous monitoring.

## Actual operator evidence

- The product database initially contained no users/accounts. The user created `platformowner` themselves; no password was requested, stored by Codex or printed in chat.
- Initial capture returned WAITING_FOR_MT5. Once the existing MT5 application was available, capture succeeded without changing its login or starting trading.
- Seven-day capture imported **177 broker accounting rows** and **zero open positions at capture**. These rows are not 177 complete signal trades; entries and exits are individual deals.
- The same file replay returned REPORT_ALREADY_IMPORTED with **zero new rows**.
- A new overlapping seven-day capture through the single `product_report_collect` command succeeded with **zero duplicate deals**.
- Independent comparison of the private source file against PostgreSQL confirmed matching row counts, history net total, balance and equity. This checks captured-source agreement; it does not prove a complete account statement or signal/TP attribution.
- Source files and pre/post-change database backups remain private under ignored data/product_platform. Raw login, balances and trade details are not committed in this report.
- No order, close, SL/TP change, account switch, controller start/stop/restart/resume, risk change or ML change occurred. `orders_sent=0`, `controller_changed=false`.

## What the implementation does

`web/reporting/mt5_source.py` runs using the existing root MT5 virtual environment. It first checks that the exact terminal executable is already running, then calls only initialize/terminal_info/account_info/positions_get/history_deals_get/shutdown. No login or order function is called. Shutdown disconnects this Python client; it does not close MT5. The identity is checked before/after reads. Reads returning None are failures, never empty successes.

Captures are bounded to 1–31 days,10,000 deal rows and 1,000 positions, with a stable half-open UTC history interval. Broker data includes observed time; PostgreSQL records arrival time separately. A capture contains only allowlisted fields, no holder name/comments/passwords. MT5 binary floating-point values are normalized to the 8 decimal-place report contract.

The importer binds by server/login fingerprint and environment, not masked account digits. Existing customer accounts must already be registered. The explicit owner registration option requires an active superuser and creates only an owner's reporting account; it does not grant subscriptions, trading eligibility or verified customer broker ownership.

Deal rows and the capture checkpoint commit atomically. Changed evidence under the same identifier is rejected. Duplicate/overlapping collection does not duplicate deal history. A late imported older capture does not overwrite the latest displayed state. Successful zero-position captures are valid. A failed import leaves existing records unchanged.

The dashboard shows account balances/equity, floating P&L, margin, credit, captured positions/SL/TP, capture/arrival times and the history window/count/net/cashflow. More than 120 seconds old is labelled stale. Broker capture freshness does not establish controller health. Existing report filters/CSV remain tenant-scoped; customer A cannot read customer B's report.

## Tests and fixes

Final full command:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
```

**222 tests passed in 177.804 seconds**, including 13 browser journeys. The change adds 25 read-only capture/import tests and one browser journey. PostgreSQL test execution used only the isolated 55438 cluster and disposable test_product_templates database.

Covered cases: duplicate/overlapping/concurrent imports; changed-deal rollback; wrong login/server/environment; missing fingerprint; root-only reporting registration; foreign-user API rejection; no fresh/stale/empty snapshots; unsupported accounting types; invalid chronology, identifiers and amounts; failed reads; account changing mid-capture; terminal absent; collector timeout/malformed output; safe private paths; both CLI target modes; and responsive browser views at 390/768/1440 widths. The MT5 call allowlist test asserts that no order/login API is used.

Failures discovered and fixed during testing/actual use:

1. Empty position lists failed Django model validation; allow an explicitly empty successful capture.
2. The existing account-detail browser assertion became ambiguous when the report added another account heading; scope the assertion to the account-detail heading.
3. manage.py changes working directory to web; report paths now resolve consistently relative to repository root or accept an absolute path.
4. Twelve actual broker price fields contained binary-double representation noise; normalize floats to the report precision while rejecting non-finite/oversized values and overly precise explicit decimal strings.
5. Django call_command treated an explicitly passed None target as a supplied mutually exclusive argument; the collector now passes only the selected account/owner-registration mode. A real-delegation regression covers both paths.

System/schema checks, static collection and pip dependency checks passed. A post-change private backup/restore matched **37 tables and 34 migration records**; the disposable restore database was removed. The existing Starlette TestClient/httpx deprecation warning remains non-fatal and unrelated to reporting.

## Running and viewing it

Open the repository in VS Code; website interpreter is web/.venv/Scripts/python.exe. No .env changes were needed; existing ICMarkets/Exness presets and risk settings remain unchanged.

Start the website if it is not already serving localhost 8000:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py runserver
```

The user already created platformowner. Owner MFA still needs enrollment/confirmation before normal owner sign-in. Run privately if not already provisioned:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py root_mfa platformowner
```

Add the private setup key to a time-based authenticator, then use the current six-digit code with your website password at http://localhost:8000/login/. Never share that key. Overview/Accounts show Broker account reports; Trades & reports shows imported deal rows. Browser verification used synthetic users; actual owner login was not bypassed for testing.

Refresh the report when MT5 is open on the existing account:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_report_collect --register-owner-account --owner platformowner --broker Exness --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --days 7
```

Expected REPORT_IMPORTED and zero orders. New_deals=0 is normal when the history has not changed. This command ends after collection/import; there is no reporting process to stop afterward. Ctrl+C on runserver stops the website only. Full setup, customer-account imports, capture-only/import-only commands, tests and failures: [product_platform_commands.md](product_platform_commands.md).

## Phase status and remaining work

| Subphase | Result |
|---|---|
| 8.5b | Implemented and exercised on actual MT5 data: bounded read-only collector, atomic importer and dashboard |
| 8.5c | **Next:** controller heartbeat, halt/failure and recovery-log ingestion; currently no live controller connection |
| 8.5d | Retry/overlap/late-arrival/atomicity tested; automatic scheduling and incremental recovery still pending |
| 8.5e | Captured counts/net/balances matched; complete historical coverage, manual/bot origin and signal/TP grouping still pending |
| 8.4e–f / 8.6c–g | Customer broker ownership, worker entitlement enforcement, actual trading controls and deployment capacity still pending |

Unsupported standalone charges/corrections/cancelled-deal accounting types are rejected explicitly, not silently dropped. Pending orders are not imported in this subphase. Positions/balances are sequential broker reads rather than an atomic broker transaction. No background polling, realtime connection, signal-level win rate, profitability conclusion, attribution inference or trading-management capability is claimed by this report.
