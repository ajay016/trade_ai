# P2 exit experiment v2: frozen inputs and bounded training plan

## Outcome on 23 October 2026

**Phase 3.2's experiment registration is complete. Next is Phase 4.1 training.**
This implementation freezes the data, model candidates, comparison rules and a
future evaluation window. It does not fit a model or change demo execution.
The previous four-fit exploratory experiment remains separate and was not promoted.
This new experiment has used **zero of twelve fit slots**.

The actual `register` and `status` commands succeeded. The inspected report says
`EXPERIMENT_PROTOCOL_FROZEN`, `ready_for_bounded_training: true`,
`training_fits: 0`, `orders_sent: 0`, `execution_eligible: false`.

| Split | Decision rows | Resolved pre-TP1 setups | Resolved post-TP1 setups |
| --- | ---: | ---: | ---: |
| Training | 175 | 30 | 17 |
| Validation | 70 | 11 | 6 |
| Previously inspected development evaluation | 337 | 41 | 30 |
| Total | 582 | — | — |

There are 544 resolved rows and 38 censored rows; 23 boundary-purged rows stay
excluded. Many rows describe the same setup at successive decision times, so
582 rows are not 582 independent trades. These are **broker-only market setups,
not 582 VIP signals, actual fills or account profits**. Original training and
validation boundaries stay unchanged. The recent extension adds development
evaluation data only. Unresolved labels are not converted into zero profit.

## What is frozen

- Question: close the remaining allocation(s) now or hold the reference exit
  path, separately before TP1 and after TP1. Reassess at retained one-minute
  decisions; once a policy closes, ignore its later decision rows.
- Inputs: 15 causal market features plus 10 trade-state features. They include
  EMA/SMA, RSI, ATR, returns, spread, elapsed time and distance to SL/TP.
- Models: Ridge with alpha 1/10/100 and small decision trees of depth 2/3/4,
  separately for each stage: **two families, twelve fits maximum**, including
  failed/interrupted attempts. This retains the existing simple-tree research
  family; older roadmap references to boosted trees do not add a third family.
- Train preprocessing on training data only; give each episode equal total
  weight. Select by validation error only. No selection using evaluation results.
- Baselines: hold the reference exit, close at the first decision, or close the
  runner at the first post-TP1 decision.
- Cost evidence: existing bid/ask, one-second latency and 0.1-price-unit adverse
  slippage assumptions, plus additional close penalties of 0/0.05/0.10 ATR.
  These are gross outcome proxies, not verified net fees or a full broker replay.
- Preserve file hashes, causal audits, original purges and selection rules.
  Repeating registration verifies the same experiment rather than rolling dates.

The untouched evaluation interval is reserved for **24 October 00:00 UTC to
7 November 00:00 UTC (exclusive)**, or **24 October 06:00 to 7 November 06:00
in Dhaka**. It is `RESERVED_NOT_COLLECTED`: this command starts no collector or
scheduler. Acquisition is a separate next implementation. Models can be trained
now; final evaluation requires the later data. This reservation does not reset
or replace the demo controller's ten-trading-day operational trial.

The protocol requires adequate independent setups and ten distinct decision
dates, sealed model choices before opening labels, one final evaluation, paired
date-cluster uncertainty estimates and comparison with every frozen baseline.
Insufficient evidence means INCONCLUSIVE. Unverified broker costs, capital,
rejects and live receipt parity remain deployment blockers even if gross results
improve. This is not permission to train indefinitely or enable ML execution.

## Implementation and tests

| File | Purpose |
| --- | --- |
| `docs/p2_exit_experiment_protocol.json` | Machine-readable fixed experiment rules |
| `src/trading_app/p2/exit_experiment.py` | `assemble` audits/copies rows; `register` freezes inputs and fit plan; `verify` checks immutable bindings; `publish` produces the local report |
| `src/trading_app/services/p2_exit_experiment.py` | `register` and `status` CLI; sanitized failure messages |
| `tests/test_p2_exit_experiment.py` | 17 synthetic registration, chronology, integrity and isolation tests |

**81 research tests passed** across experiment/extension/ties/capacity/activity/
baseline modules. They cover future-data leakage, duplicate/orphan labels,
censored outcomes, preserved purges, nonfinite features, source/output/manifest
changes, interrupted publication and repeat registration.

The refreshed controller acceptance passed **202/202** offline scenarios. The
780-message saved-week replay passed **160/160 reviewed expectations**, with zero
halts; 620 messages have no human accuracy label. Its quotes and executions are
synthetic and its fixture policy is historical: it proves neither profitability
nor recognition of every real instruction. No broker orders were sent by tests.
The source-matched acceptance validator also returned without error.

No controller lifecycle command, risk/configuration change, MT5 connection or
Telegram collector was used. Read-only status at 06:41:45 UTC showed the existing
controller still connected, orders enabled, fresh heartbeat and no current error.
This is a point-in-time observation, not a future uptime guarantee.

## Run and verify

Open the repository in VS Code and select `venv/Scripts/python.exe` using
**Python: Select Interpreter**. Use a second PowerShell terminal while the demo
controller remains in its original terminal:

```powershell
.\venv\Scripts\Activate.ps1

# Verify the already-frozen experiment and refresh its report.
python -m trading_app.services.p2_exit_experiment status
Start-Process ".\data\p2\reports\exit_experiment\index.html"

# First registration, or idempotent verification if it already exists.
python -m trading_app.services.p2_exit_experiment register

# Run the 17 new tests using synthetic data only.
python -m unittest discover -s tests -p "test_p2_exit_experiment.py"

# Read the running controller's status; this does not stop it.
python -m trading_app.services.p2_demo_run status
```

Success is `EXPERIMENT_PROTOCOL_FROZEN` and tests ending `OK`. A binding/hash
error means an input or output changed: inspect it, do not delete the frozen
experiment or regenerate historical sources to bypass the check. A partial
registration requires inspection; it is deliberately not silently overwritten.

To reproduce the full 81-test research regression:

```powershell
@'
import sys, unittest
sys.path.insert(0, 'tests')
names = ['experiment', 'extension', 'ties', 'capacity', 'activity', 'baselines']
suite = unittest.defaultTestLoader.loadTestsFromNames(['test_p2_exit_' + n for n in names])
result = unittest.TextTestRunner(verbosity=1).run(suite)
raise SystemExit(not result.wasSuccessful())
'@ | python
```

All trading start/stop/recovery commands stay in the short operator guide
[p2_project_start_commands.md](p2_project_start_commands.md). Do not start a
second controller or restart the current one for this research change. No new
environment variable is needed; `.env.example` and both broker presets are unchanged.

## Plan status and next implementation

| Phase/subphase | Status and remaining work |
| --- | --- |
| 1.1 pending policy; 1.2 pending lifecycle | Implemented/tested; operational evidence belongs to Phase 2 |
| 2.1 monitoring; 2.2 operational acceptance | Tooling implemented; ten active trading days and reconciled acceptance remain |
| 2.3a–f channel workflow | Supported grammar/linking/actions/concurrency/recovery implemented and regression-tested; observed faults still require repair, ambiguous instructions can remain blocked |
| 3.1 eligible dataset | Ready for this bounded broker-only experiment, not general VIP decision training |
| 3.2 frozen experiment | Completed here: fixed dataset, candidates, criteria and future reservation; future data not yet acquired |
| 4.1 bounded candidates | **Next implementation:** train the twelve declared slots, select on validation, compare with baselines; implement separate acquisition for the reserved interval |
| 4.2 untouched evaluation | Pending later data and sealed models; candidate/reject/inconclusive, with execution-cost limitations explicit |
| 5.1 advice; 5.2 paired shadow | Pending, conditional on sufficient evidence; recommendations cannot send orders |
| 6.1 controlled ML demo; 6.2 decision | Pending and requires approval; risk controls remain outside ML |
| 7.1 hosting feasibility; 7.2 deployment validation | MetaApi/Linux after the ten-day trial; migration tested separately |
| 8.1 two accounts; 8.2 accounting; 8.3 isolation | Pending |
| 9.1 readiness decision; 9.2 approved bounded deployment | Pending; no real-money release authorized |

The benefit is a reproducible, finite experiment that cannot quietly change its
data splits or claim inspected history is unseen. **It can validate and freeze ML
inputs; it cannot yet predict exits, interpret new language with an LLM, or prove
that ML improves these channel trades.** Next work is actual bounded training,
not another open-ended data extension.
