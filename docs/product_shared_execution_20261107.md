# Shared Demo/Real execution and worker key rollover — November 7, 2026

## Outcome

Local implementation for **8.6c.3c / 8.6e–f** now uses one product execution pipeline for Demo and Real accounts. Account registration selects the environment; the actual MT5 trade mode must match it before observation, preparation, activation and each native operation. Real account mode is no longer rejected solely because it is real.

The existing policy is unchanged: equity/SL rules, account lot overrides and recommended tiers, spread/quote/entry checks, account capacity, subscriptions for customers and admin billing exemption. No real-money orders were placed. No account or regular demo controller was activated/restarted in this implementation.

## Implemented

- Shared account provisioning/observation, protected credentials, permission preparation, activation, private manifest, supervisor, Telegram routing, per-send grants, risk checks, entry/pending orders, SL/TP management, closes and reconciliation. The broker-reported Demo/Real mode is verified, including a final check after terminal observation.
- Explicit environment in new account manifests; old manifests default to Demo. Existing demo workspace and reservation bindings remain compatible. Real bindings are pinned in their workspace. A mismatched account type cannot silently reinterpret an existing approval.
- Customer and owner cards/details expose the same Activate trading/Disable automation controls for both modes. Verification is still read-only; activation is a separate user action. Customer entitlements and cross-account isolation remain enforced.
- Owner Close all from the panel explicitly covers registered Demo **and Real** accounts. It still requires confirmation, owned command scope, fresh authorization, exact tickets and broker outcome evidence. Historical demo-only commands retain their original scope. Stopping a worker is not Close all.
- **8.6f automatic key rollover:** during a valid account lease, a key with at most 24 hours left is replaced by a fresh 30-day key on the same dedicated worker. Only the key ID changes in an immutable successor manifest. Policy renewal remains subject to the existing owner delegation; rollover itself never extends trading approval.
- Replacement secrets travel only in the authenticated HTTPS lease response with `Cache-Control: no-store`; they are encrypted in PostgreSQL and never put in manifests, URLs, status files or audit messages. A lost response receives the same successor. The next lease authenticated with the new key retires the old key. Concurrent renewals serialize on the account; they cannot create competing successors. Worker ID, account scope and lease epoch stay unchanged.
- Temporary manifest-write failure rolls back issuance and retries on a later lease while existing authority remains valid. Revoked, expired, wrong-scope, wrong-account or stopped workers cannot mint or resurrect a key. Recovery reads the committed current manifest. A process with an unknown broker outcome still requires reconciliation; rotation never resends an order or clears a halt.

## Validation

- Native account regression: **174 passed** in 170.103s, including shared Demo/Real controller, message, pending-order and closure scenarios.
- Follow-up runtime suite: **16 passed** in 5.478s, including the additional running-controller key-handover regression (overlaps the 174; do not add counts).
- Legacy demo/native/pending/reservation regression: **101 passed** in 11.263s.
- Product PostgreSQL/browser suite: **633 passed** in 543.399s. The first 631-test run found one stale Close all browser label expectation; both navigation and test wording were corrected.
- Final read-only CLI mode-parity and settled responsive Close all browser checks: **2 passed** in 4.591s. Browser coverage includes 1440px desktop, 768px tablet and 390px phone layouts. The new Real-account activation/disable journey uses a mocked activation boundary and sends no orders.
- Django `check`: no issues. `makemigrations --check --dry-run`: no changes detected.

Coverage includes consecutive and overlapping signals, later details, both allocations, TP1 closure and break-even management, TP2 update/close, pending cancellation, rejection/partial fill, lost acknowledgement/restart, wrong account/mode, entitlement checks, concurrent rotation, lost handover response, revocation, file-write rollback, unchanged policy, customer controls and owner closure screens. All new Demo/Real order tests inject broker modules; none connect to a funded account. Full product tests use disposable PostgreSQL on 55438 and Chromium. The operational product database stays on 5432.

The additive `worker_gateway.0003_credential_rollover` migration was applied locally after a private backup. Before/after hashes confirmed that saved lot overrides, policy presets, account manifests and controller desired states were identical. No `.env` or `.env.example` edit was needed; broker presets remain unchanged.

## Screens and commands

Open the Django project using [the start guide](product_project_start_commands.md). Sign in with your existing email/password and MFA. Go to **Accounts** to register/connect a Demo or Real account. Use **Activate trading** only for an account you intend to trade; real accounts use real funds. **Signal history** shows each delivered message and recorded execution/rejection; **Operations → account worker** shows status, incidents and recovery controls. Key rollover is automatic; the owner configuration page shows credential expiry and renewal events.

For operators updating another installation (not trading commands):

```powershell
Set-Location 'E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai'
.\web\.venv\Scripts\python.exe web/manage.py migrate worker_gateway
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

Run tests separately:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
.\venv\Scripts\python.exe -m unittest discover -s tests -p 'test_p2_account*.py'
```

Success ends with `OK`. Operator account status (replace the UUID):

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_account_runtime status --owner platformowner --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_account_credential list --owner platformowner --account ACCOUNT_UUID
```

Owner Close all CLI equivalents are documented in [the closure guide](product_close_all.md). `--confirm-all-demo-exposure` stays Demo-only; `--confirm-all-account-exposure` includes Real accounts. Neither was executed in this work.

## Completed and left, in the agreed categories

### Local PC

**Completed implementation:** 8.6c.3c / 8.6e–f shared Demo/Real account execution and automatic transport-key handover. These are from the existing plan, not additional phases. Legacy demo commands remain Demo-only; product accounts use the shared mode-bound pipeline. ML is separate and untouched.

**Still to verify:** market-open fresh-terminal demo entry/management and recovery with positions open (8.6c.3c / 8.8c); sustained host load and dispatch latency (8.6g); remaining deal attribution and nine-day/ten-day message acceptance evidence (8.5e / 2.1–2.2). A funded-account pilot has not been run and requires separate authorization. Tests with broker fixtures do not certify a live broker's actual execution. The strategy still requires a supported USD hedging account and verified tradable gold contract; it is not arbitrary instruments/netting/multi-currency support.

**Next step:** continue the existing market-open multi-account demo acceptance using the same implementation, followed by capacity and operational audit evidence. No new parallel real trading engine is needed.

### Live server

**Left:** 8.7–8.8 deployment on the selected Windows host, service identity, TLS/networking, reboot/logoff/update recovery, alerts, backups and measured capacity. Apply the additive migration before using new workers. Existing running old workers do not hot-load Python changes; deploy/restart through the normal lifecycle when approved. No operational trading restart was performed here.

### Payment + email

**Left:** production Whop/crypto settlement and callbacks, renewal scheduling and actual production email/receipt acceptance (8.1 / 8.3 / 8.4 / 8.8b) after domain/hosting/provider setup. These are independent of Demo/Real engine parity. MetaApi stays deferred; ML stays with the other chat.
