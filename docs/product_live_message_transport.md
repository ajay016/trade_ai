# Authenticated account message delivery — November 3, 2026

**Local PC8.6c.3b continuation. Implemented and tested components; no customer
trading launcher, collector process or real account activation was started.**

## Outcome

The product can now store authenticated collector receipts in PostgreSQL, queue
them separately for each assigned demo account, and let an authorized account
worker claim and acknowledge processing. The worker-side component converts the
receipt into the existing AccountController's message format. This connects the
message transport contract to the tested account-specific execution component.

The actual Telegram collector still needs its production connection and lifecycle,
and the customer worker launcher/activation controls remain to be wired. The
existing owner-demo Telegram controller was neither stopped nor restarted.

## Important behavior

- Replay imports and their routes remain separate. A rehearsal cannot become a
  live trade by being claimed from this queue. Collector history is explicitly
  HISTORICAL_BACKFILL; original publication, edit and receipt times are preserved.
- Channel publishers have channel assignments and signals.publish credentials.
  Consumers have account assignments and signals.consume credentials. Neither
  permission grants native order authorization. Native sends still need the
  separate short-lived request grant and unchanged deterministic broker checks.
- All new endpoints require TLS, HMAC signatures, fresh nonces and scoped keys.
  Duplicate JSON fields, changed event IDs, wrong workers/accounts/channels,
  expired leases and old acknowledgement tokens are rejected.
- Messages retain arrival order within each stream. An already-claimed message
  prevents later details or closes overtaking it for that account. Another account
  can progress independently. A claim timeout retries delivery, never a broker
  order. The account journal prevents repeat sends after a lost acknowledgement.
- Receipt acknowledgements mean processing was recorded; they do not claim a
  fill, profit or successful SL update. Native ledgers remain broker evidence.
- Channel/provider identity is frozen on each receipt. Route changes are audited.
  No existing replay route is automatically enabled for live delivery.

## Files

- web/operations/live_signals.py and models/migrations: receipt validation,
  separate routes, ordering, claims, acknowledgements and owner status.
- web/worker_gateway/api.py, security.py and models.py: authenticated channel
  publishing and account consumption; publisher stream assignments.
- src/trading_app/p2/demo/account_messages.py: bounded TLS/HMAC claim/ack client,
  receipt validation, and one-message dispatch into an exclusive AccountSession.
- account_authorization_client.py: shared signed HTTPS request implementation;
  existing native-grant validation remains in place.
- Owner Submission recovery records page and product_live_signals command:
  identical read-only queue diagnostics. No start/close action is exposed here.

## Run locally and inspect

In VS Code open the repository and select web/.venv/Scripts/python.exe for Django.
Use venv/Scripts/python.exe for the account broker component tests. Explicit paths
below require no activation or PYTHONPATH variable. From the repository root:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py migrate --noinput
.\web\.venv\Scripts\python.exe web/manage.py check
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
```

Open http://localhost:8000/, sign in as owner, then Controllers → Message delivery
rehearsal → the account's Submission recovery records. **Live message delivery**
shows routes and queued/claimed/processed counts. Ctrl+C stops only the website;
repeat runserver to restart it.

Copy the account UUID from its page URL and replace ACCOUNT_UUID:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py product_live_signals status --owner platformowner --account ACCOUNT_UUID
```

Expected at this checkpoint: transport disabled, no live routes/messages and
execution_launcher NOT_CONNECTED. This is accurate customer-worker status, not
the status of the separate owner-demo controller. Its existing commands remain in
[p2_project_start_commands.md](p2_project_start_commands.md).

Only web/.env.example gains WEB_LIVE_SIGNALS_ENABLED=0. No actual .env changes are
needed or made. Keep that flag and native grants disabled until explicit worker
activation and acceptance are implemented. Both existing broker presets remain.

## Tests

```powershell
Push-Location tests
..\venv\Scripts\python.exe -m unittest test_p2_account_adapter test_p2_account_controller test_p2_account_session test_p2_account_authorization_client test_p2_account_messages
Pop-Location
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_live_signals worker_gateway portal.test_browser.TemplateBrowserTests.test_submission_recovery_record_navigation
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
```

Push-Location enters the test directory; Pop-Location returns. Success is OK.
Broker effects are injected; database tests use disposable PostgreSQL55438 and
browser tests use Chromium. No installed MT5 or real broker credentials are used.

The account component selection passed45 tests in41.294s. Earlier focused queue,
gateway and browser run passed38 tests in35.438s. The full421 product tests passed291.290s. Final41
security/concurrency/fan-out/browser tests passed33.320s; suites overlap.

The transport-to-controller tests exercise OPEN → EXTRA → details → TP1 close and
entry SL → TP2 close; wrong scope/digest/expired claim; lost processing ack with
no duplicate native sends; delayed and historical receipts retaining chronology.
The full contract test exposed a capture-mode spelling mismatch, corrected to
the existing HISTORICAL_BACKFILL enum before acceptance.

The300-account test checks database fan-out and deduplication only. It is not an
MT5 CPU/RAM measurement or a claim that this PC supports300 running terminals.

Common failures: EMPTY means no pending message; BUSY means the predecessor is
leased. LIVE_ACK_SCOPE_INVALID rejects a stale/wrong worker token. SCOPE_DENIED
rejects an unassigned channel/account. PRODUCT_MESSAGE_RECEIPT_INVALID means
identity, digest or chronology did not match. No automatic bypass or order retry
is appropriate for these conditions.

## Local PC

Completed components:8.6c.3b account controller/session plus authenticated live
receipt transport and processing bridge;8.4f short request-bound authorization.
Both still require activation/lifecycle integration before real acceptance.

Next: connect the collector and account worker launcher with explicit approved
policy snapshots; implement8.6d.2 Start/Stop/Resume/Restart and8.6e close-all using
the same audited UI/CLI services; finish8.6f recovery and8.5e reporting attribution.
Then8.6c.3c/8.8c actual multi-account tests and8.6g measured terminal capacity.
Phone MFA/new managed-terminal enrollment acceptance remains a later dependency.

## Live server

8.7c–f and8.8d–e still require selected hosting/domain, restricted Windows service
identities, TLS, startup/reboot, alerts, backups, recovery and deployed acceptance.

## Payment + email

8.3g final terms and8.4d/g Whop/crypto live integration wait for domain/hosting and
merchant setup.8.1/8.7 actual email delivery remains unverified. No email was sent.
MetaApi/native Android stay deferred; ML remains separate and untouched.

Operator checks: a63-table product backup restored successfully; additive migrations
operations0011/0012 and worker_gateway0002 applied to5432. Both transport/native-grant
flags remainFalse, with0 live routes,0 receipts and0 execution approvals.
