# Phase 3.1–3.2: prospective exit-data capacity

## October 20 actual completion and conclusion

**ALREADY RUN: the complete registered interval is now WINDOW_QUERIED. Do not
repeat collection for this finished window.** Original dates remain October4
00:10 through October14 00:10 Dhaka, end exclusive (Oct3 18:10–Oct13 18:10 UTC).
2880 pages,1601715 ticks,25007562 bytes;805290 additional ticks retrieved this turn.
The final bounded catch-up used13 batches after the initial120-batch run.
No collector was left running. Initial sandbox connection failed; host retries
succeeded. No controller process was stopped or restarted.

Actual assembly:72 selected independent broker-only setups,42 with decisions,
29 without usable decisions,1 outside the full horizon.124 decision rows,
56 resolved comparisons,68 censored. These are NOT VIP signals or profit/loss counts.
Relative alignment matched5676/5676 comparable minutes at zero offset; absolute
UTC and original live-receipt parity remain unverified.

| Split | Resolved PRE_TP1 setups | Resolved POST_TP1 setups | Nonempty queried pages |
|---|---:|---:|---:|
| Train |10|7|1346/1728|
| Validation |0|1|34/576|
| Evaluation |4|2|518/576|

**Result: NOT_READY for another bounded ML fit. Zero fits were run.** The fixed
calendar validation period is October9 18:10–October11 18:10 UTC, mostly weekend.
This is a material split-design limitation, not evidence that ML or P2 fails.
56 episode paths reported CENSORED_PREFIX; current strict gap/ambiguity censoring
was preserved. Large tick count does not solve sparse independent exit examples.

Next Phase3.2 work: specify a market-activity-aware chronological experiment using
availability metadata before outcome comparison, and diagnose censored paths.
Preserve this v1 report and dates; do not move its boundaries to manufacture a pass
or claim a newly untouched test. A new fit requires adequate causal groups and a
bounded frozen protocol. Demo Phase2.1–2.2 continues independently.

Actually tested:23/23 capacity+assembler tests,including11 new capacity tests.
The final run took4.994s. Existing source-bound workflow evidence is refreshed
separately; fake sequence checks are not trading/profitability evidence.
No .env/risk/sizing changes and no P1 edits. Details of command runs are in ignored
`data/p2/prospective_catchup_20261020*.log` and `data/p2/exit_capacity_run_20261020.log`.

This continues the existing ML data work alongside the signal-driven demo.
It does not change trading rules, controller settings, risk, sizing or approvals.
No Telegram data or P1 dataset is joined.

## What was built

`p2/exit_capacity.py` reads the existing immutable prospective snapshot and checks
the evidence available for a bounded close-versus-hold study before and after TP1.
It verifies source hashes and decision/label joins, then assigns complete setups
to fixed chronological train/validation/evaluation windows.

The split uses 60/20/20 of the originally registered calendar interval, with a
one-hour embargo at later split starts and the whole reserved 7203-second outcome
horizon inside one split. Completed historical bars may inform causal indicators;
future quotes, features and labels cannot enter the decision. Split admission does
not depend on profit/loss, CLOSE/HOLD direction, or which policy performed better.

Repeated minute-level decision rows count as **one independent setup**, not many
trades. All selected setups, including those without decisions or with censored
outcomes, remain in the population summary. Missing outcomes are not losses.

`docs/p2_exit_capacity_protocol.json` fixes exploratory sample floors of 10 train,
5 validation and 10 evaluation resolved setups **for each stage**. The first two
reuse the earlier experiment's floors; the evaluation floor is a small diagnostic
minimum, not statistical confidence or permission to deploy. No automatic training
or promotion follows even if these floors pass.

`services/p2_exit_capacity.py` produces a private HTML/JSON report. The old four-fit
experiment remains closed with no deployable edge established. No repeated tuning
or claim of a fresh untouched test is introduced.

## Source and collection

The existing collector had stopped at October 8 05:45 UTC, with 1291 saved pages
and 796425 ticks. Its fixed window ends October 13 18:10 UTC (October 14 00:10
Dhaka). The plan was not re-registered or extended.

The initial sandbox collection attempt failed to connect to MT5. The same bounded
read-only collection command outside the sandbox successfully resumed from the
saved checkpoint. This uses the existing interpreter and broker-history adapter.
No Telegram session or trading-controller restart is needed.

## Commands

In VS Code select `venv\Scripts\python.exe`, then:

```powershell
.\venv\Scripts\Activate.ps1

# Saved-data assembly and capacity report: no broker calls or orders.
python -m trading_app.services.p2_prospective_dataset
python -m trading_app.services.p2_exit_capacity
Start-Process ".\data\p2\reports\exit_capacity\index.html"
```

Only if the recorded source window still has missing pages, with MT5 connected:

```powershell
python -m trading_app.services.p2_prospective_market status
python -m trading_app.services.p2_prospective_market collect --pages 12 --batches 120 --hours 0.1 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

This collection is read-only, capped at 120 batches and approximately six minutes.
Repeating resumes; it does not re-download committed pages or move the window.
`WINDOW_QUERIED` means the fixed interval has been queried, not that every page
contains prices or every setup has a usable label. Empty market-closure pages
and gaps remain explicit.

The existing demo can continue. Keep its reporter in another terminal:

```powershell
python -m trading_app.services.p2_demo_acceptance --current --watch
```

If that watcher already runs, do not start a second one. Trading start/status/
stop/recovery commands are unchanged in
[p2_demo_operator_guide.md](p2_demo_operator_guide.md).

## Tests and failure meanings

```powershell
python -m unittest discover -s tests -p "test_p2_exit_capacity.py"
python -m unittest discover -s tests -p "test_p2_prospective_dataset.py"
```

Tests cover correlated row counts, fixed partitions/embargoes, independence from
profit sign, unknown labels, future data rejection, joins/duplicates, source
tampering, unchanged snapshot files and HTML escaping. Synthetic data is not
added to the broker archive.

- `NOT_READY`: the report lists sample shortfalls, incomplete window or alignment.
  It is not a finding that the trading strategy fails.
- `EXPLORATORY_CAPACITY_AVAILABLE`: the small diagnostic floors pass; a frozen
  experiment is still separate from model promotion or live deployment.
- `SOURCE_CHANGED` / `PLAN_CHANGED`: preserve source/snapshot files and inspect
  the mismatch rather than bypassing validation.
- `CAUSALITY` / `OUTCOME_HORIZON`: source rows violate the timing contract;
  they cannot be silently admitted.

Both .env.example broker blocks are preserved; no .env edits or dependencies
were added. No ML model controls the demo. No net profitability or receipt-parity
claim follows from reconstructed broker history.

## Plan position

This is the existing **Phase 3.1–3.2** prospective data-readiness work.
**Phase 2.3a–f** supported signal workflow remains implemented; **2.1–2.2**
continues collecting actual demo evidence. Prior **4.1–4.2** four-fit work is
complete without promotion; a further fit requires adequate new evidence and a
bounded frozen protocol, not retuning old evaluation results.
**5–6** remain conditional model shadow/demo; **7** hosting/API follows the demo
review; **8** multi-user and **9** real-money approval remain pending. P1 is untouched.

Final source-bound checks:119/119 fixed workflow cases passed; the retained week
processed780 messages with128/128 reviewed expectations passing,652unlabelled,
zero halt rows. Both reports match the final P2 source fingerprint. These are fake
execution checks,not strategy results. `git diff --check` passed. Final saved demo
status at15:20:51Dhaka had an advancing heartbeat,CONNECTED_IDLE,no error,
0.02 per allocation,two groups andUSD50 gross-risk limit unchanged.
