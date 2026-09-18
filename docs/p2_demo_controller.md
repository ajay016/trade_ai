# Approved foreground demo controller — 18 September 2026

## Current operational update — 18 September 2026

Continuous operation, graceful stop/Ctrl+C and checked recovery are now implemented.
Use [the operator guide](p2_demo_operator_guide.md) for current commands. Older
bounded-run and stop behavior below describes the first implementation only.
Publication age is now 300s, processing remains 10s after receipt. The owner
approval persists; do not repeat the historical approval command below.
Full P2 regression531 passed; final continuous tests16 passed. Actual restart
check passed with no exposure/attempts. Application left stopped, ready to start.

The owner explicitly confirmed approval of the recorded final settings and asked
that implementation proceed while away. This supersedes the older notices saying
risk approval is outstanding. No additional approval is requested for those same
settings. Approval is distinct from a successful connection or fresh rehearsal.

## Exact approved settings

- One Exness USD hedging DEMO account, starting balance $100, gold XAUUSDm.
- Two separate 0.01-lot positions: 0.02 total, first TP1, second TP2.
- Original provider SL retained on both positions, including after TP1.
- $50 estimated combined stop-risk cap, $100 persistent cumulative loss budget.
- Spread at most 0.50 gold price units; entry deviation at most 2.00.
- Adverse slippage allowance 0.10; assumed extra cost buffer $1 per pair.
- Signal age at most 10 seconds; quote age at most 2 seconds.
- Maximum one outstanding signal pair; no real-money account, automatic volume
  increase, stop tightening, or risk-limit change.

Approved digest:
`88b4796be54f66c3380d3dc1490e25691c80bfc0aa496830953b041a48cc4524`.
The $50 cap still rejects a $30 stop distance at 0.02 total (about $60 before
additional costs). Approval does not guarantee catching every signal or cap an
actual gap/slippage loss. The $100 budget is not an automatic daily reset.

## What is implemented

`p2/demo/controller.py` joins the existing recorder, deterministic parser, request
rehearsal, execution engine and native adapter. It persists receipt data before
acting. Signed local consent pins the exact settings and binds the first verified
empty $100 demo account using an opaque identity. Changing accounts/settings or
losing the private key cannot silently reset that binding.

The first qualifying NEW LIVE_CAPTURE signal runs through both native request
checks without sending orders. Its retained journal revision, check timestamp,
settings digest and account binding become signed rehearsal evidence. The whole
qualifying batch remains shadow-only. Subsequent fresh signals may execute; the
rehearsal signal is never recycled into an order. Backfills, stale messages,
revisions and pre-session receipts cannot open positions. Deleting or revising
the rehearsal source invalidates the evidence and requires a new rehearsal.

`NativeBroker.authorized()` now also rechecks controller consent, rehearsal,
expiry and durable stop immediately before each native send. The independent
engine and adapter risk/protection/at-most-once checks remain in force. A failed
or uncertain leg halts further entries; it is never blindly retried. No automatic
close/rollback is implemented if only one leg fills or protection is uncertain.

While connected, status processing reconciles broker evidence at least every
five seconds. Restart reconciles existing execution state first. It does not
resubmit old signals or erase losses. Source collection and result monitoring run
only while the Python process runs. There is no automatic OS startup or VPS yet.

`services/p2_demo_run.py` provides approve/run/status/stop, shared writer locks,
a bounded child worker and parent watchdog. Duration is 1–3600 seconds per run.
Ctrl+C or worker timeout persists a stop: a killed API call may still have filled.
Normal expiry disarms entry and ends collection; server-side SL/TP remain active.
Stopping does not close positions. A later run/inspection reconciles them.

Consent/proof/native/engine records live under ignored
`data/p2/demo/owner_demo/`; the identity/signing key is ignored
`.secrets/p2/owner_demo.key`. Never delete these files to reset a halt or loss
budget. HMAC detects edits without the key; it is not protection against someone
who controls this Windows user and can read the key. Keep local access private.

`p2_account_report` displays approval, controller mode/heartbeat/attempt count
and tracked broker costs/results. It remains saved HTML, not an automatically
refreshing dashboard. It rebuilds after approval, run completion and stop, or on
the explicit report command. Viewing an old page does not prove collection is on.

## Real verification and limitations

- Full final P2 regression: **494 tests passed in 24.694 seconds**. Seventeen new
  controller tests exercise shadow-to-demo progression, no same-batch execution,
  restart/settlement/losses, source deletion, edits/backfills/pre-session receipts,
  signed approval tampering/account binding, stop/expiry, lost replies, exposure,
  missing secret recovery refusal, worker error redaction and quote-clock waiting.
  One additional report test checks approved state and escaped controller output.
- Read-only MT5 inspection succeeded: balance/equity/free margin $100, USD demo
  hedging, connected, trading permissions enabled, zero positions/pending orders.
- An earlier inspection and first controller attempt hit SOURCE_TIME_FUTURE.
  Independent Cloudflare time samples put this PC about 0.169 seconds behind;
  Windows Time service was stopped. No system time configuration was changed.
- Native demo checks now wait in real time for a captured quote up to one second
  ahead of the local clock. Both original source and local receipt timestamps are
  preserved, including the original quality label. The tick must actually cease
  being future-dated before use; negative quote ages or larger skew still fail.
  Existing signal/quote age limits were not increased. The first test assertion
  was corrected to account for the fake native poll's own latency; final suite passes.
- Successful real controller window: **08:17:03–08:18:04 UTC, 18 September**.
  Telegram connected, no error, zero fresh initial signals, zero submission
  attempts, balance $100 and no positions. Approval saved; fresh rehearsal remains
  pending. The saved report and execution ledger were inspected, not just stdout.
- A bounded one-hour run was then started while the owner was away. Use `status`
  for its latest state and expiry; a saved launch notice is not ongoing monitoring.

Tests establish software behavior with invented fills, not actual broker fills
or profitability. No signal result changed; no extra historical analysis or ML ran.
First inspected actual demo pair remains the immediate milestone. Once a fresh
rehearsal passes, a later eligible signal can reach demo execution under the saved
approval without another settings-approval question.

## Commands

In VS Code open the existing repository and select `venv\Scripts\python.exe`.
No `.env` edits/install/new environment are needed; ICMarkets and commented Exness
blocks are unchanged. Leave MT5 logged into the approved Exness demo, PC awake
and internet connected for the entire run.

```powershell
.\venv\Scripts\Activate.ps1

# Safe NOW, including while the controller runs: read the saved heartbeat.
python -m trading_app.services.p2_demo_run status

# ALREADY done: saves the owner's exact approval, no connection or orders.
# Do not repeat unless verifying the same consent; repetition does not reset it.
python -m trading_app.services.p2_demo_run approve --settings-digest 88b4796be54f66c3380d3dc1490e25691c80bfc0aa496830953b041a48cc4524

# A one-hour session was ALREADY started. Do NOT launch a second writer.
# For a later session after the current process ends:
python -m trading_app.services.p2_demo_run run --seconds 3600 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# May run in another terminal. Prevents new orders, does NOT close positions.
# A saved stop requires inspection/review; no blind resume/clear command exists.
python -m trading_app.services.p2_demo_run stop

# Safe while the controller runs: refresh the saved local report.
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"

# After collection stops: read-only broker inspection/reconciliation.
# Do not run concurrently with a recorder, quote capture, shadow or demo writer.
python -m trading_app.services.p2_demo_account inspect --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# ALREADY passed; optional local verification with invented data, no real orders.
python -m unittest discover -s tests -p "test_p2_demo_controller.py" -q
python -m unittest discover -s tests -p "test_p2*.py" -q
```

CONNECTED_IDLE plus WAITING_FOR_FRESH_SHADOW means connected and awaiting the
qualifying rehearsal; it does not mean failed. DEMO_EXECUTION means rehearsal is
retained and subsequent eligible signals may trade. Submission attempts and
confirmed fills are separate fields; an attempt is not proof of a fill.
STOPPED means this process is no longer collecting. STALE_PROCESS means the saved
heartbeat is too old to claim current health. HALTED/FAILED needs review, especially
if a send may have occurred. P2_ALREADY_RUNNING means another writer owns the lock;
do not delete lock files. Quotes/Telegram may be quiet without any eligible signal.

## What remains

Observe a fresh rehearsal, inspect the first actual eligible demo pair, then track
its broker-confirmed exits/costs. Existing original-SL policy and risk limits apply;
no new bulk-history or P1-profitability prerequisite is added. No fixed date/time
for a provider posting or eligible fill can be promised.

Later hosting target is Linux for the main application. MT5 execution stays a
separate worker: Windows worker is the initial recommendation; an all-Linux Wine
deployment requires compatibility/recovery testing. No Linux readiness is claimed.
Multi-user execution, billing and real-money trading remain separate later work.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
