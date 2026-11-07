## November 7 — scope update

The owner panel now confirms closure of **all registered Demo and Real accounts**, including manual positions and pending orders. Actual closure still requires an authorized, connected account worker and broker evidence. The CLI equivalent uses `--confirm-all-account-exposure`; the existing `--confirm-all-demo-exposure` flag and historical demo requests remain Demo-only. No Close all command was run in this change. See [shared execution and acceptance](product_shared_execution_20261107.md). Older dated Demo-only descriptions below describe the previous scope.

# Owner Close all — Phase 8.6e

Local implementation: owner screen, equivalent CLI, signed worker transport and
account-native broker executor are connected. Tests use injected MT5 and disposable
accounts. **Real multi-account broker acceptance remains; customer trading is not
activated or production-ready.**

Validation November4:493 full product tests and112 account tests passed;29 final
focused checks passed after the last pre-send changes (overlapping suites).
Browser navigation/layout checked at390/768/1440px; mobile screenshot inspected.
Additive migrations0017/0018 applied after verified backup restore. No actual
close request, worker launch, policy/environment change or broker order occurred.

## Behavior

- `/controllers/close-all/` requires the root owner session/MFA policy and CSRF.
- Explicit confirmation covers all registered **demo** accounts: manual and bot
  positions and pending orders. Live accounts are excluded.
- The request blocks new entries and queues every demo account, including stopped
  or disconnected accounts. It does not start workers or MT5 terminals.
- Existing approved workers handle closure before channel work: cancel pending
  orders, then close exact position tickets/current remaining volumes. One effect
  is submitted per iteration; account and terminal locks remain exclusive.
- Every send needs fresh identity/policy/lease checks and a single-use TLS/HMAC
  grant. This privileged endpoint rejects entry and SL/TP modification payloads.
- Durable intent precedes MT5 submission. Missing acknowledgements use history;
  no blind resend. Partial closes require history and remaining-volume agreement.
- Explicit no-send rejections retry only with unchanged exposure, fresh quotes
  and new grants, at most three attempts per target. Exhaustion displays BLOCKED.
  Existing slippage, quote-age and account policy settings are unchanged.
- Success requires fresh zero positions/pending orders/unresolved sends. A stopped
  account can now receive an explicit closure-only worker request; it cannot disappear from the result. New
  entries remain blocked after completion.

## Local commands

Open the project folder in VS Code. Product commands use `web/.venv`; broker
tests use the root `venv`. No Node/React process is required.

```powershell
Set-Location "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai"
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

Open `http://localhost:8000/`, sign in as owner, then **Controllers → Close all
demo exposure**. Refresh to see per-account progress. Queued is not closed.

Read-only status:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_close_all status --owner platformowner
```

This command **requests real demo closures** once product activation is configured.
Do not run it as a status check. Replace REQUEST_UUID with a new UUID; reuse it only
for the identical request. UI and CLI use the same authorization/audit service.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_close_all request --owner platformowner --request-id REQUEST_UUID --reason "Owner emergency closure" --confirm-all-demo-exposure
```

`NATIVE_AUTHORIZATION_DISABLED` means the product execution gate is off; this
implementation does not enable it. Start/stop/restart/read-only resume guides:
[product_account_configuration.md](product_account_configuration.md),
[product_account_runtime.md](product_account_runtime.md). Stopping a worker does
not close trades. The legacy Telegram demo runbook is unchanged.

## Verify

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_close_all worker_gateway.test_close_all portal.test_browser.TemplateBrowserTests.test_owner_close_all_screen_scope_confirmation_and_responsive_results
Push-Location tests
..\venv\Scripts\python.exe -m unittest test_p2_account_close_all test_p2_account_runtime test_p2_account_messages
Pop-Location
```

Success: `OK`, no real broker connection. Tests cover permissions, idempotency,
account/epoch isolation, close-only payloads, TLS/HMAC scopes, browser navigation
at phone/tablet/desktop widths, manual/bot exposure, both OPEN allocations,
partial fills, lost acknowledgements, missing history, quote/grant expiry,
ICMarkets clock normalization, cancellation/fill races and bounded retries.

## Left

**Local PC — 8.6e real acceptance:** MFA, reviewed account configurations,
approvals, trusted HTTPS and active isolated workers, then an authorized real
demo test. No actual closure request was issued during development.

Requests permit sends for 30 minutes. Expired, uncertain, rejected and disconnected
cases remain visible, never overridden automatically. Stopped/halted-on-start
workers are not launched secretly. **8.6f** now includes explicit stopped-account
closure-only dispatch, read-only unknown-close proof and same-host loss recovery.
Real acceptance remains; see [product_emergency_recovery.md](product_emergency_recovery.md).
FOK support and fresh quotes are required; unavailable history/market closure
cannot be called successful liquidation.

**Live server — 8.7c–f / 8.8d–e:** service identity, deployment, TLS, alerts,
recovery and load acceptance. **Payment + email:** Whop/crypto/domain setup and
real email delivery remain separate. ML and all risk settings are unchanged.

## Files

- `web/operations/close_all.py`: owner requests and worker grant/ack service.
- Models/migration0017: durable close plans and send grants.
- `product_close_all.py`: matching CLI; portal view/template: owner screen.
- Worker gateway close endpoints: account-scoped TLS/HMAC transport.
- `src/trading_app/p2/demo/account_close_all.py`: native executor and journal.
- `account_runtime.py`: closure priority before ordinary channel processing.
