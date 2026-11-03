# Account message controller and exclusive sessions — November 3, 2026

Later continuation: [product_live_message_transport.md](product_live_message_transport.md) adds the authenticated live queue and processing bridge; the collector/worker launcher and activation still remain.

**Local component implementation in 8.6c.3b; customer trading is not activated.**

## What changed and why

`AccountController` connects the existing Telegram interpreter and durable native
execution path to `AccountNativeBroker`. It uses the product's short request-bound
authorization grants instead of generating or adopting an owner-demo consent file.
Fresh inline validation still applies to the first eligible signal. Details previews
get their own short authorization context; actual sends obtain fresh grants again.
The controller cannot manufacture the legacy 30-second send permit.

AccountFeatures is now part of AccountSettings and its approved digest. Management,
pending orders, stop-cap support, replacements, linked entries and group capacity
cannot be enabled by changing a runtime flag after approval. Defaults are disabled
and one group. These are component defaults, not changes to any owner's saved risk
settings. No real product approval existed at the previous checkpoint, and none was
created here. Legacy Settings serialization, approved digests and risk formulas are
unchanged. Numeric validation still checks the same base Settings fields.

All message, proof, report and stop paths must belong to the account's UUID folder.
The implementation rejects shared paths, collisions with native ledgers and redirected
directories. It does not attach the separate ML observer.

`AccountSession` locks both the account directory and terminal installation before
constructing the controller. Two account IDs cannot use the same terminal concurrently
under one host workspace. Different terminals/accounts can run independently. OS locks
are released when the process exits; lock files and financial evidence remain. Receipt
delivery is serialized. Ending a session disarms its controller but does not close
positions, clear halts, start another process or restart a trading session.

## Tested behavior and limits

Tests use injected MT5-shaped objects and synthetic prices/accounts. No installed
terminal was connected and no demo money was used. Coverage includes:

- First OPEN, later details updating the same tickets, TP1 close, entry SL, TP2 close,
  then another signal, on Exness and ICMarkets profiles.
- EXTRA and hedge entries with overlapping parent positions; reply-based management
  affects the intended child only. Unknown replies cannot manage current positions.
- Three concurrent groups within the configured risk checks; expired management
  receipts do not alter either allocation, and a later valid update can handle both.
- Rejected management followed by another entry; duplicate receipts and reconstruction
  do not duplicate sends. Unknown entry acknowledgements remain blocked after restart.
- Revoked grants and denial between allocations; stopped/expired sessions; changed
  policy flags; account/terminal/path isolation; concurrent process/thread exclusion.

The first full-sequence run exposed two product integration defects: provisional
validation still read the legacy approval file, and details preview lacked a scoped
product authorization context. Both were fixed through default-preserving controller
hooks. A three-group fixture also used a constant fake loss for all stop prices; its
price-dependent calculation was corrected without raising the configured risk cap.

Validation: 236 selected trading regression tests passed in136.849s. The expanded
14 controller tests passed in22.331s. Product authorization/gateway/browser regression:
45 tests passed in25.590s, including account isolation and390/768/1440px owner diagnostics.
Final40 adapter/controller/session/client tests passed23.861s. Suites overlap; do not add counts.

This does not verify real broker latency, Windows host failover or300 simultaneous
MT5 terminals. The existing product inbox remains replay-only. These components are
not connected to an authenticated live fan-out service or an enabled account launcher.
Do not feed imported history as fresh live messages or promote rehearsal fills.

## Run and test

Open the repository in VS Code. Select `venv/Scripts/python.exe` for broker component
tests or `web/.venv/Scripts/python.exe` for Django. Explicit paths below need no virtual
environment activation or temporary PYTHONPATH. No .env edits are required.

```powershell
Set-Location "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai"
Push-Location tests
..\venv\Scripts\python.exe -m unittest test_p2_account_adapter test_p2_account_controller test_p2_account_session test_p2_account_authorization_client
Pop-Location
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_native_authorization operations.test_entry_access worker_gateway portal.test_browser.TemplateBrowserTests.test_submission_recovery_record_navigation
```

Success is `OK`. Push-Location enters the test folder; Pop-Location returns. Broker
tests inject effects and cannot send real orders. Django tests use the isolated
PostgreSQL cluster on55438 and a headless browser, not product database5432.

Website commands remain:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

Visit http://localhost:8000/. Ctrl+C stops only the website; repeat runserver to
restart it. Existing separate Telegram demo commands are in
[p2_project_start_commands.md](p2_project_start_commands.md). No trading command was
run here. There is intentionally no customer-account start command at this stage.
Native-grant status remains available through the commands in
[product_account_adapter.md](product_account_adapter.md).

`PRODUCT_FEATURE_POLICY_CHANGED` means a running capability differs from the approved
digest. `PRODUCT_CONTROLLER_PATH_SCOPE` rejects another account's files.
`P2_ALREADY_RUNNING` means an account/terminal lock is held; do not delete it.
`PRODUCT_SESSION_NOT_ACTIVE` prevents use after a session ends.
An unknown acknowledgement needs evidence-based reconciliation, never blind resend.

## Local PC

Completed in this checkpoint: controller-to-adapter integration, exact feature-policy
binding and exclusive session components of8.6c.3b, with simulated acceptance.
The existing8.4f HMAC/TLS per-send service is reused, not bypassed.

Next implementation: authenticated live receipt fan-out, account worker launch and
explicit policy activation, preserving arrival chronology and independent account
queues. Then8.6d.2 real Start/Stop/Resume/Restart screens and equivalent audited CLI;
8.6e confirmed close-all;8.6f order-aware recovery;8.5e customer-worker reporting.
8.6c.3c/8.8c require real multi-account acceptance;8.6g requires measured MT5 capacity.
Owner phone MFA and fresh managed-terminal enrollment acceptance remain external
local checks. They do not block continuing the next coding step.

## Live server

8.7c–f deployment, restricted service identity, TLS, startup/reboot, alerts, secrets,
off-site backups and recovery.8.6g/8.8d–e deployed capacity/failover acceptance.
Server/domain selection is required for those acceptance checks.

## Payment + email

8.3g commercial terms;8.4d/g Whop and crypto real payment integration/acceptance after
domain/hosting/merchant setup.8.1/8.7 actual email delivery remains unverified after
the earlier SMTP disconnection; this turn sent no email or SMTP authentication probe.

MetaApi and native Android stay deferred. ML remains separate and untouched.
