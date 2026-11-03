# Account message interpretation — local Phase 8.6c.3b subset

This connects the product message inbox to the existing Telegram language
interpreter. It does not connect a Telegram session or a broker sender. It is
not a claim that multi-customer trading is ready.

## What it does

- Each account and stream has private language context and a durable checkpoint.
- OPEN, EXTRA, full contracts, closes and SL/TP instructions use the existing
  `trading_app.p2.signals.workflow` grammar, rather than a second parser.
- Original envelope arrival times, publication times, replies, edits and deletion
  evidence remain separate. Imported messages are historical, never fresh entries.
- Import receipt times are not original Telegram receipt times. Historical
  recency-based links are review proposals, not proof of live timing or fills;
  results explicitly carry `IMPORT_RECEIPT_ONLY_NOT_LIVE_TIMING`.
- Context and results commit together. A failed commit can retry without skipping
  a message; competing workers cannot process the same account simultaneously.
- One bounded tick selects the oldest waiting account. Transient failures back
  off 60 seconds. Three failures require owner retry; other accounts continue.
- Grammar changes, context over 4 MB or a mismatched child result require review.
  The child process has a 20-second timeout, hidden console and no broker API.
- Owner screen and CLI use the same services. Customers cannot inspect the inbox.

Links identify **channel ideas**, not verified broker positions. Provisional
OPEN/EXTRA fills and later-detail binding still need the account execution adapter.
The language interpreter alone must not be used to dispatch broker orders.
This implementation does not change any risk policy or the running legacy bot.

## Use the screen

Open the repository in VS Code; select `web/.venv/Scripts/python.exe`.
Start Django, sign in as the owner, then open **Controllers → Message delivery
rehearsal**. Import a private replay sequence using the existing inbox controls.
Bind its provider and channel ID, select the account, then **Interpret next
message**. **Interpret next waiting account** chooses a waiting account fairly.
The status and results show message numbers, intent, idea links and failure codes.
No scheduled task is installed by these controls.

## Equivalent PowerShell commands

Run from the repository root. Replace `ACCOUNT_UUID`, `STREAM` and channel ID
with the intended product account, replay stream and source channel. These are
not broker account numbers or credentials.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8000
.\web\.venv\Scripts\python.exe web/manage.py product_interpretation bind --owner platformowner --stream STREAM --provider fxtradingvision_vip --chat-id=-100123
.\web\.venv\Scripts\python.exe web/manage.py product_interpretation step --owner platformowner --stream STREAM --account ACCOUNT_UUID
.\web\.venv\Scripts\python.exe web/manage.py product_interpretation tick --owner platformowner --stream STREAM
.\web\.venv\Scripts\python.exe web/manage.py product_interpretation status --owner platformowner --stream STREAM
.\web\.venv\Scripts\python.exe web/manage.py product_interpretation retry --owner platformowner --stream STREAM --account ACCOUNT_UUID
```

`INTERPRETATION_RECORDED` means language processing committed, not an order.
`NO_INTERPRETATION_DUE_OR_BUSY` means no available work for this tick.
`INTERPRETER_BACKOFF` waits before another attempt. `INTERPRETER_REVIEW_REQUIRED`
retains the failed message; it does not discard it or pause another account.
`INTERPRETER_UNAVAILABLE` can mean the root `venv` is missing; it is separate from
the Django environment. `INTERPRETER_VERSION_CHANGED` requires reviewed migration
or replay in a new stream, not deleting production context.

Stop only the Django terminal with Ctrl+C; start it again using the same command.
These bounded interpretation commands exit themselves. They neither stop nor
start demo trading. Existing demo commands remain in `p2_project_start_commands.md`.

## Tests

```powershell
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_interpretation accounts.test_mail_check portal.test_browser.TemplateBrowserTests.test_message_replay_routing_import_receipt_and_customer_denial portal.test_browser.TemplateBrowserTests.test_email_connection_screen_uses_no_send_check
.\web\.venv\Scripts\python.exe web/scripts/test_product.py
```

The first command exercises the real interpreter in a broker-free subprocess,
isolated PostgreSQL context, consecutive/overlapping ideas, exact and wrong
replies, edit/delete evidence, commit failure/retry, stale grammar, competing
workers, backoff, root/MFA/CSRF access and Chromium navigation at 390/768/1440 px.
The second runs the complete product regression suite on disposable port 55438,
not the owner's product database on 5432. No trades or real emails are sent.

## Earlier prerequisites and email

Owner MFA is still not enrolled. Check safely:

```powershell
.\web\.venv\Scripts\python.exe web/manage.py root_mfa platformowner --status
.\web\.venv\Scripts\python.exe web/manage.py product_email_check
```

For first MFA enrollment, run `root_mfa platformowner` privately in your own
terminal. Add its setup key to your phone authenticator, then sign in with the
six-digit code. Do not paste the key into chat. The status command never prints
a secret or creates enrollment.

Email screen: **Controllers → Email connection check**. It authenticates only;
it sends no mail. On November 3 the configured Gmail connection closed during
authentication (`SMTPServerDisconnected`), including the no-spaces check.
Password shape was 16 characters; no formatting spaces were present. This is
not proof that Google rejected the password. Actual email delivery remains
unverified. Do not claim email ready from a successful mock test.

## Remaining work in the agreed categories

**Local PC:** 8.1c owner phone enrollment; 8.4e.2 real fresh prepared-terminal
login acceptance; remaining 8.6c.3b broker adapter, account-bound policy/approval,
private order ledgers, filled-ticket targeting and order-aware recovery;
8.4f checks immediately before each actual entry; 8.6d.2/e real owner trading
controls; 8.6c.3c / 8.8c multi-account demo acceptance; 8.5e unresolved accounting
evidence and separate Telegram trading-day audit. The next implementation is
the execution side of 8.6c.3b, not ML.

**Live server:** 8.6g measured terminal/node capacity; 8.7 deployment, Windows
service identity/ACLs, remote secrets/private network, monitoring and recovery;
8.8 deployed acceptance. No VPS is required for the local interpretation tests.

**Payment + email:** 8.3/8.4 Whop and crypto integration/real payment acceptance
after domain and hosting selection; 8.1 actual SMTP delivery and recovery-link
acceptance. MetaApi is deferred; ML remains assigned to the other chat.

## Recorded validation — November 3, 2026

- Full product suite: **382 passed**, 257.940 seconds.
- Final focused suite: **18 passed**, 5.301 seconds.
- Chromium navigation checked at phone/tablet/desktop widths 390/768/1440 px.
  The first email-page check exposed overflow; it was fixed and retested.
- Real SMTP greeting, TLS and secure EHLO succeeded (250/220/250). Loaded password
  matches web/.env. Authentication still disconnects; zero messages sent.
- Product backup and disposable restore verified 55 tables. Migrations 0007/0008
  applied successfully. No customer routes, signals, credentials or trading
  policies were created. No broker orders, demo restart or ML changes.

Continued independently into per-allocation submission recovery records; see
[product_submission_recovery.md](product_submission_recovery.md). This is a
rehearsal persistence foundation, not the completed MT5 execution adapter.

Latest combined continuation validation:390 full product tests and final21
focused tests passed; see product_submission_recovery.md. Counts overlap.
