# Dynamic channel management — 29 September 2026

## Outcome

Phase 2.3b live linking, 2.3c guarded management execution and 2.3d TP1-to-runner
transition are implemented and tested with a fake broker. The controller can now
act on supported, fresh, applicable channel instructions instead of relying only
on fixed SL/TP hits. This is implementation evidence, not an operational acceptance
PASS or new profitability finding. No controller start, policy activation, recovery,
real broker order/close/modification, sizing change or ML training was performed.

The owner's requested workflow is preserved: two existing approved allocations;
first closes at TP1 or a linked early-close instruction; after confirmed closure,
the runner's SL moves to its actual entry. The runner then closes at its TP2,
its stop, or a linked close instruction. Explicit supported SL/TP amendments are
validated separately. The 0.08-lot example did not change approved sizing.

## Important functions and files

- `src/trading_app/p2/demo/management_execution.py`: `contexts` constructs active
  trade/allocation contexts from retained source messages and actual broker fills;
  `process` links and journals instructions; `prepare` checks ownership, policy,
  age, price steps, stop/freeze distance and broker acceptance; `refresh` resolves
  uncertain intents without resending; `protection` returns confirmed amendments;
  `protect_runner` implements the confirmed-first-close-to-entry-stop transition.
- `src/trading_app/p2/demo/native_broker.py`: `manage` persists intent BEFORE sending,
  checks authorization again, sends at most once, and confirms actual broker state.
  Uncertainty saves a halt. Submission remains inside this native adapter.
  `evidence` identifies actual TP closures and includes audited protection changes.
- `src/trading_app/p2/demo/engine.py`: `confirmed` verifies the actual stop/target
  against confirmed amendments while retaining the original request and fill checks.
- `src/trading_app/p2/demo/controller.py`: routes management receipts before the
  initial-signal filter; periodically checks actual TP1 closure and runner protection.
- `src/trading_app/p2/signals/management.py`: expands reviewed whole-message grammar
  for pip/pops annotations, including explicit close messages without “profit”.
- `src/trading_app/services/p2_demo_run.py`: `adopt-management` saves an additive,
  signed account/settings-bound policy; repeated adoption preserves its original date.
- `src/trading_app/services/p2_account_report.py`: exposes the management/runner policy.
- `src/trading_app/services/p2_demo_acceptance.py`: dynamic observations use a separate
  policy epoch and `acceptance_dynamic` directory. Old fixed-exit observations cannot
  certify the new lifecycle. Dynamic lifecycle review remains explicitly outstanding.
- `tests/test_p2_management_execution.py`: integrated fake broker effects and injected
  rejection, lost response, duplicate, restart, stop, scope and price-rule scenarios.

Private action/event audit: `data/p2/demo/owner_demo/native.management.json` (the
native ledger's sibling). Actions contain allocation/client key, exact position,
operation, sequence, intent time, confirmation time/status and returned broker code.
Receipt/source/revision/link decisions remain tied to the recorded messages.
Existing controller diagnostics remain under `data/p2/logs/`. Do not delete ledgers
or halt files to force a restart. No new `.env` keys or dependencies are needed;
both existing broker example blocks remain unchanged.

## What it does not assume

- A “TP1 hit” channel claim is not evidence that this account closed TP1.
- An SL/manual loss on the first allocation does not trigger the TP1 transition.
- An unlinked instruction cannot target an older account trade when a newer channel
  signal was skipped. Exact reply linkage or unique eligible current context is needed.
- Historical, edited, stale, ambiguous or unsupported messages do not execute.
  Reply chains, conditional “close around entry”, mixed “move SL / open extra sells”
  and arbitrary language remain unsupported; no model guesses those instructions.
- A stop cannot widen beyond the original approved stop. Other existing risk and
  broker restrictions remain. This does not guarantee following every message.
- If entry SL is temporarily invalid due to price/stop/freeze rules, the existing
  stop remains and a later controller check can retry preflight. An uncertain SEND
  is never retried. Channel instructions are not queued indefinitely when stale.
- The controller must be running and healthy to manage positions. Broker SL/TP
  remains after stopping, but dynamic early exits do not run while the PC is off.
- No new pending-order management grammar, account-size change, LLM parser, predictive
  exit model, real-money execution, multi-user execution or VPS deployment was added.

## Checks actually performed

1. Fetched accessible allowlisted VIP history from 28 September 00:00 Dhaka,
   bounded to eight pages, reaching that boundary: **222 messages**, latest
   **29 September 23:20:13 Dhaka** (17:20:13 UTC). This was read-only history retrieval,
   not live-receipt reconstruction; missing edits/deletions cannot be recovered.
2. Inspected relevant management bodies and replayed the saved file:
   **31 interpreted management messages, 2 claim-only, 189 other/unsupported**.
   Five exact original-signal references; zero historical broker-position links.
   The 189 count includes ordinary messages, not 189 missed management instructions.
   This is not an exhaustively human-labelled accuracy/recall measurement.
3. **243 targeted regression tests passed in 30.891 seconds**: management (39),
   native broker, controller, pending, replacement, continuous operation, recovery,
   account movements/reporting, parser and acceptance. Includes BUY/SELL direction,
   actual TP1 evidence, early first close, TP2-only close, amendments, duplicate
   intents, revoked approval, temporary stop rejection and lost confirmation.
   All broker effects were fake. This does not establish actual broker acceptance.
   After tightening the final pre-send quote-age check, the 21 management execution
   tests passed again (7.947s); CLI `--help` also confirmed the new command exists.
4. Read saved controller status and ledger: later halt is still saved. On September
   28 at 16:29:15 UTC, the second SELL allocation requested 4146.771 and filled at
   4146.579: **0.192 adverse slippage**, exceeding the approved **0.10** allowance.
   That caused fill confirmation failure despite a filled position. This differs
   from the earlier pending-expiry rounding bug; neither action was resent and the
   slippage limit was not relaxed. The historical snapshot is not current exposure.

## Commands: already run versus yours to run

Already run: saved status, history retrieval, the replay below, and the regression
command below. You do not have to repeat these to complete this implementation.

In VS Code open this repository and select `venv\Scripts\python.exe` using
**Python: Select Interpreter**. In the repository PowerShell terminal:

```powershell
.\venv\Scripts\Activate.ps1

# Already run: reproduce the fresh saved-message report without broker orders.
python -m trading_app.services.p2_management_review --input data/p2/reports/message_review_20260929_execution.json
Start-Process ".\data\p2\reports\management_review\index.html"

# Already run: relevant regression suites, entirely fake/offline.
python -c "import unittest; patterns=['test_p2_management*.py','test_p2_native_broker.py','test_p2_demo_controller.py','test_p2_pending_native.py','test_p2_replacement.py','test_p2_demo_continuous.py','test_p2_broker_recovery.py','test_p2_account_movements.py','test_p2_account_report.py','test_p2_parser.py','test_p2_demo_acceptance.py']; suite=unittest.TestSuite(unittest.defaultTestLoader.discover('tests',pattern=p) for p in patterns); result=unittest.TextTestRunner(verbosity=1).run(suite); raise SystemExit(not result.wasSuccessful())"
```

Success is `OK`, 243 tests; the message review reports zero orders. The input file
is private ignored local data and is not included in Git. Missing input means it
is unavailable on that computer; tests do not require this private file.

**These next commands were NOT run by Codex.** Stop an old controller first with
Ctrl+C and wait for its terminal prompt. Do not run two controllers. With the
approved Exness DEMO terminal connected, enable this already requested management
workflow locally once, then reconcile the saved halt:

```powershell
# Local policy save only: zero orders, existing sizing/risk approval retained.
python -m trading_app.services.p2_demo_run adopt-management

# Read-only broker reconciliation; does not start the controller or send orders.
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Expect `P2_MANAGEMENT_POLICY_SAVED` (or `ALREADY_SAVED`), then
`P2_DEMO_RESTART_CHECK_PASSED`. If reconciliation fails, do not delete files or
run repeatedly: inspect the reported cause/current broker positions. No successful
current-account recovery is claimed here. Pending uncertainty or an unresolved
fill can still block starting. Only after a successful check, the owner starts:

```powershell
# ONE trading terminal. May place and manage approved DEMO orders.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

It runs continuously until stopped/faulted; there is no default one-hour expiry.
Keep that terminal, PC, internet and MT5 running. In a SECOND terminal:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"

# Optional report-only watcher; refreshes while this command stays running.
python -m trading_app.services.p2_demo_acceptance --watch
# After generation, open in another terminal or VS Code:
Start-Process ".\data\p2\reports\acceptance_dynamic\index.html"
```

Healthy status has a recent heartbeat, `CHANNEL_MANAGEMENT_V1`, no error and
`CONNECTED_IDLE`/`RECORDING`; `orders_enabled=true` also requires existing fresh
rehearsal and broker gates. `POLICY_NOT_RUNNING` indicates an old/nonmatching process.
`INSUFFICIENT_OBSERVATIONS` is not a broker error or a profitability verdict.
Stop the watcher with Ctrl+C before typing another command in its terminal.

To stop trading, Ctrl+C in the TRADING terminal and wait, or from another terminal:

```powershell
python -m trading_app.services.p2_demo_run stop
python -m trading_app.services.p2_demo_run status
```

Stopping does not close positions or cancel broker pending orders. Do not confuse
the report watcher with the trading process. No OS automatic startup was installed.

## Full phase/subphase position

| Phase/subphase | Done / remaining |
|---|---|
| 1.1 pending replay; 1.2 native pending lifecycle | Previously implemented; expiry-rounding repair retained |
| 2.1 observation; 2.2 reporting/acceptance | Tooling implemented; dynamic broker lifecycle observation/review and final acceptance remain |
| 2.3a interpretation | Reviewed grammar implemented; expanded against fresh messages this turn; unknown phrasing remains explicit |
| 2.3b trade/allocation linkage | Live context wiring and durable decisions implemented/tested this turn |
| 2.3c guarded closes and SL/TP amendments | Implemented/tested this turn; actual demo confirmation remains |
| 2.3d first-close/runner-entry-stop lifecycle | Implemented/tested this turn; actual demo transition/restart evidence remains |
| 3.1 exit experiment; 3.2 causal dataset | Next research implementation: freeze pre/post-TP1 decisions, retain actual applicable actions and close/hold outcomes; old broker-only datasets are not this new dataset |
| 4.1 baselines/models; 4.2 chronological evaluation | Pending suitable exit dataset; bounded comparison (two families, at most 12 fits), no indefinite ML phase |
| 5.1 recommendations; 5.2 ML shadow | Pending evaluated candidate and bounded prospective comparison |
| 6.1 approved ML policy; 6.2 demo evaluation | Pending; no automatic model promotion or model order submission |
| 7.1 Linux/MT5 feasibility; 7.2 hosting/recovery | Pending operational acceptance; independent of ML success |
| 8.1 isolation; 8.2 accounting; 8.3 multi-user tests | Pending |
| 9.1 live release; 9.2 bounded deployment | Not approved or started |

**Next:** confirm current broker reconciliation, then observe the first applicable
dynamic demo lifecycle under this policy and match receipt → linked allocation →
broker action → actual confirmation in the report (2.1/2.2 operational review).
Build Phase 3.1/3.2 causal pre/post-TP1 exit data alongside collection. Explicit
channel instructions do not wait for ML; prediction addresses close/hold decisions
where no definitive instruction determines the action. The previous direction
experiment is deferred, not erased. P1 Phase 1.4 and all unrelated work remain intact.
