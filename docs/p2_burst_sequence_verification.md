# October 20: burst-message and broker execution verification

## Outcome

The owner explicitly authorized real DEMO trades for this test. No real-money
orders, risk-setting changes or continuous-controller start occurred.

Two gaps were fixed after inspecting today's saved messages and replaying their
sequence: narrow phrase variants were not recognized, and a second quote check
could halt after the first allocation filled. This is additional Phase 2.3b/c/e/f
execution maintenance. It is not evidence that every future message will execute.

## What changed

- `signals/workflow_phrases.py` recognizes bounded emphatic `OPEN EXTRA GOLD
  SELLSSS`, `ALL STOPLOSSES AT ... PLEASE`, and the reviewed gold stop instruction
  with its support/target annotation. Conditional commentary remains non-actionable.
  `workflow.py` advances the grammar version to 7.
- `demo/native_broker.py` and `quote_guard.py` identify a quote rejection occurring
  before native intent and `order_send`. A generic failure after submission never
  supplies permission to resend.
- `demo/engine.py` makes at most three pre-send quote checks, revalidating account,
  timing, protection and risk. A second allocation with proven no-send status can
  be refreshed without duplicating the first. Exhausted checks leave a known,
  managed partial pair, rather than halting the whole controller.
- A native no-send rejection of the first allocation retires that signal without
  an order. `native_groups.py` and `run_control.py` preserve that evidence through
  reconciliation/restart. Uncertain submissions still require reconciliation.
- `tests/test_p2_burst_messages.py` adds nine regressions covering these paths,
  duplicates, restart, concurrent groups, management, and the following signal.
- `tests/replay_p2_channel_sequence.py` provides a reusable offline sequence replay
  and HTML report using saved messages/ticks and a fake broker.

## Commands actually run and artifacts inspected

1. Retrieved one bounded history page per configured provider while the controller
   was stopped. Inspected 35 VIP message versions published October 20,
   14:12–14:45 UTC (20:12–20:45 Dhaka).
2. Read 17,664 broker ticks for 14:12–14:46 UTC. Private inputs:
   `data/p2/incident_sequence_20261020.json` and
   `data/p2/incident_ticks_20261020.npz`.
3. Replayed all 35 messages against those ticks: **8 simulated allocations,
   zero controller halts, zero actual orders from the replay**. Original edit
   and receipt timing after the incident is unavailable; assumed receipt delay
   is 0.5 seconds. Latest backfilled text, fake margin/fills and tick crossings
   make this a workflow regression, not a profitability backtest.
4. Automated verification: **226 adjacent tests + 9 new burst tests + 16 continuous
   restart tests passed**. The restart suite initially stalled in Windows'
   sandbox socket-pair initialization; it passed outside that sandbox.
5. Ran a separately tagged, bounded actual DEMO broker smoke test at
   15:03:08–15:03:09 UTC (21:03 Dhaka): two 0.02-lot BUY entries, two confirmed
   SL/TP amendments, then two closes of only those test positions. All six broker
   responses were successful (10009). Balance changed **398.92 → 398.20 USD
   (−0.72)**. No positions remained. This verifies broker operations, not the
   entire Telegram-to-controller path. The test's separate magic excludes it
   from production strategy statistics.
6. Ran read-only `p2_demo_run resume` at 15:03:26 UTC:
   `P2_DEMO_RESTART_CHECK_PASSED`, zero open/pending orders, zero orders sent by
   recovery. The smoke-test balance movement was reconciled. Controller left
   stopped; settings, approvals and ledgers preserved.

Private report: `data/p2/reports/incident_sequence_20261020/index.html`.
Private audit: `data/p2/demo_api_smoke_20261020.json`.
Historical snapshots above are not assertions of current account state.

## Remaining skips shown by the replay

| Message | Result |
|---|---|
| 17493 → 17494 | OPEN pair, then details updated |
| 17495 → 17496 | EXTRA pair, then details updated |
| 17497 | Two SL amendments confirmed; two blocked as risk increases |
| 17501 | Existing two-group limit prevented another group |
| 17505 | SL changes blocked as risk increases |
| 17506 | No owned open allocation remained for this instruction |
| 17508 → 17509 | Another OPEN pair and details update, without a halt |
| 17515 | Stop already protected; remaining text was context/dependency only |
| 17521 | Another OPEN pair, without a halt |
| 17522 | EXTRA had no uniquely attributable parent |
| 17525 | Later details could not be unambiguously assigned |

These outcomes must not be described as all signals passing. Recognition does
not establish a unique target or override the saved group/SL policy. Improving
the later EXTRA/details association is still necessary for fuller coverage;
it needs sequence tests that also reject wrong-target amendments. The two-group
limit and risk settings were not relaxed.

## Owner commands

Open the repository in VS Code and select `venv\Scripts\python.exe` as the Python
interpreter. From its PowerShell terminal:

```powershell
.\venv\Scripts\Activate.ps1

# Start ONE continuous demo controller. This can send demo orders.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

In a second activated terminal:

```powershell
# Read heartbeat, connection, orders-enabled state and rejection reasons.
python -m trading_app.services.p2_demo_run status

# Request graceful shutdown; existing broker positions/SL/TP remain.
python -m trading_app.services.p2_demo_run stop
```

If a future saved halt is reported, inspect status first, then reconcile:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Only restart after `P2_DEMO_RESTART_CHECK_PASSED`. Do not delete ledgers or halt
files. **Recovery was already run successfully in this turn; do not repeat it
just to reproduce our work.** Do not run two controllers or the recorder history
command while the controller owns the Telegram session.

Offline verification, no orders:

```powershell
python -m unittest discover -s tests -p test_p2_burst_messages.py -v
python tests/replay_p2_channel_sequence.py --messages data/p2/incident_sequence_20261020.json --ticks data/p2/incident_ticks_20261020.npz --output data/p2/incident_sequence_after.json --html data/p2/reports/incident_sequence_20261020/index.html
```

The first command should show nine passing tests. The second uses local private
inputs and shows the full sequence and remaining skips. Those commands were
already run; repeating them is optional. The actual broker smoke-test helper is
not a routine start command.

No `.env.example` change was required; both broker examples remain available.
Phase 2.1–2.2 operational acceptance still needs the observed trading-day record.
The next execution task is reliable EXTRA/details association under ambiguity,
followed by another full-sequence regression. Phase 3.2's bounded market-data
extension remains separate; this turn did not train or enable ML.
