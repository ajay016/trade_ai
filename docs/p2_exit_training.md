# P2 Phase 4.1: bounded exit-model training

## Outcome — 23 October 2026

**Actual training completed: twelve attempts, twelve successful fits. No model
was enabled in trading.** This is the next planned implementation after the
frozen Phase 3.2 experiment, not another data-preparation phase.

The two selected candidates, chosen using validation error only, are:

| Decision stage | Candidate | Validation setups | Episode-weighted validation MAE |
| --- | --- | ---: | ---: |
| Before TP1 | Decision tree, depth 4, minimum leaf 8 | 11 | 1.208834 ATR |
| After TP1 | Ridge regression, alpha 10 | 6 | 0.665938 ATR |

Both selected model artifacts and the baseline protocol hash were sealed at
06:50:42 UTC before calculating development comparisons. Selection did not use
development outcomes. There is no refit, extra search or model promotion.

## What the results actually mean

These are independent broker-market setups with reconstructed decision histories,
not VIP signals or actual account fills. The 582 retained rows include repeated
decisions within a setup. Training uses resolved training labels only; censored
rows stay unknown. This experiment tests a first-close policy against a fixed
reference path, not arbitrary repeated SL/TP changes or interpreting messages.

On previously inspected development data, the mean advantages versus holding
were as follows, before the additional CLOSE penalty:

| Scope | Shared resolved setups | Hold reference | Close first available decision | Close first post-TP1 decision | Selected ML |
| --- | ---: | ---: | ---: | ---: | ---: |
| Before TP1 only | 41 of 43 | 0 | -0.061510 | 0 | -0.207474 |
| After TP1 only | 30 of 31 | 0 | +0.097408 | +0.097408 | +0.067397 |
| Combined first-close policy | 48 of 51 | 0 | -0.028113 | +0.060880 | -0.161072 |

Units are **gross ATR advantage per original allocation**, not dollars, trade
win rate or total account profit. Positive means better than the reference HOLD
path on the shared resolved cohort. Post-TP1 closes affect one of the original
two allocations, so their contribution is halved. The combined row stops at the
first selected close; it does not add correlated pre/post decision profits.

With an additional 0.10 ATR CLOSE penalty, the combined ML advantage becomes
-0.237114, versus +0.029630 for closing at the first post-TP1 decision. Original
labels already include bid/ask, one-second latency and 0.1-price-unit adverse
slippage assumptions. Additional penalties are sensitivities, not verified fees
or a new fill simulation. Net costs, broker rejects, margin and live receipt
parity remain unverified.

**Conclusion: the selected combined ML policy did not improve the development
result.** Its post-TP1 component improved on holding but did not beat the simple
post-TP1 close baseline. Small samples and date-cluster intervals do not establish
a dependable edge. The local report includes paired 95% date-cluster intervals,
downside statistics, excluded counts and every candidate's validation metrics.
This is descriptive development evidence, not an untouched-test PASS or a reason
to alter the demo controller. It also does not prove every possible ML approach
fails. The current bounded experiment must not expand automatically.

## What was implemented

- Durable twelve-slot fit accounting: write STARTED before fitting. A failed or
  interrupted fit consumes its slot; rerunning never fits that slot again.
- Training-only episode-weighted scaling and fitting, separate before/after-TP1
  candidates, deterministic validation selection and persisted selection seal.
- Plain JSON model artifacts and offline prediction, without loading executable
  pickle objects. Tree inference matches sklearn's float32 input comparison.
- First-close replay, equal episode comparisons, shared resolved cohorts,
  runner allocation weighting, cost stresses and paired date-cluster intervals.
- Read-only result verification and HTML report. Repeated `run` returns the
  verified cached result without more fits. `status` never starts fits.

The tool can train, save, predict and compare these fixed offline candidates.
It cannot send orders, modify risk settings, interpret Telegram wording with an
LLM, evaluate the future interval before it exists or claim net profitability.
Explicit applicable channel instructions retain priority in any future integration.

| File | Purpose |
| --- | --- |
| `src/trading_app/p2/exit_training.py` | `fit_one`/`predict` numeric models; `choose` validation-only selection; `compare` first-close replay; `build` durable fit slots, sealing, cache verification; `publish` local report |
| `src/trading_app/services/p2_exit_training.py` | Offline `run`/`status`, sanitized errors and local diagnostics |
| `tests/test_p2_exit_training.py` | 18 synthetic training/persistence/leakage/comparison tests |
| `data/p2/research/exit_training_v2/` (ignored) | Attempts ledger, model artifacts, selection seal, predictions, policy decisions and result |
| `data/p2/reports/exit_training/` (ignored) | Owner-readable HTML and JSON report |

The earlier `exit_experiment` report is the immutable registration snapshot and
therefore still records zero fits at registration time. Use **exit_training
status** for the completed training result. Frozen source protocols were not edited.

## Commands and success/failure indicators

Open the repository folder in VS Code. Select **Python: Select Interpreter →
venv/Scripts/python.exe**. Use a second PowerShell terminal while demo trading
continues in the original terminal:

```powershell
.\venv\Scripts\Activate.ps1

# Run the fixed slots once; subsequent runs verify/reuse saved results.
python -m trading_app.services.p2_exit_training run

# Verify saved artifacts and refresh the report, without fitting.
python -m trading_app.services.p2_exit_training status
Start-Process ".\data\p2\reports\exit_training\index.html"

# Run the 18 synthetic tests; no actual broker orders.
python -m unittest discover -s tests -p "test_p2_exit_training.py"

# Read-only controller status, without stopping/restarting it.
python -m trading_app.services.p2_demo_run status
```

Successful research execution reports `BOUNDED_TRAINING_COMPLETE`,
`training_attempts: 12`, `completed_fits: 12`, `orders_sent: 0` and
`execution_eligible: false`. This means training completed, not that ML won.
`TRAINING_INCOMPLETE` reports unfinished slots. `FAILED_FITS_NO_SELECTION` means
an attempt failed/interrupted and no candidate may be selected from an incomplete
competition. Binding/output errors mean source/code/library/artifact changes;
inspect rather than deleting the ledger to refit. Errors are saved under the
existing ignored local diagnostics directory.

To reproduce the **99 passing research tests**:

```powershell
@'
import sys, unittest
sys.path.insert(0, 'tests')
names = ['training', 'experiment', 'extension', 'ties', 'capacity', 'activity', 'baselines']
suite = unittest.defaultTestLoader.loadTestsFromNames(['test_p2_exit_' + n for n in names])
result = unittest.TextTestRunner().run(suite)
raise SystemExit(not result.wasSuccessful())
'@ | python
```

They check cached no-refit behavior, failures and process interruption, sealing
before scoring, evaluation-label isolation, training-only scaling, censored and
insufficient data, artifact tampering, allocation/cost arithmetic, deterministic
intervals, prediction parity and runtime-file isolation. The refreshed controller acceptance passed202/202 offline scenarios. The saved-week
fake replay passed160/160 reviewed expectations among780messages with zero halts;
620messages are unlabelled. Source-matched acceptance verification also passed.
These are execution tests, not real trading profit or perfect-recognition claims.
No new dependencies or environment variables were required. `.env.example` and both broker presets are
unchanged. Daily controller start/stop/resume instructions remain in the short
[p2_project_start_commands.md](p2_project_start_commands.md); no restart is needed
for this offline research change and no second controller should be started.

## Phase/subphase status and next work

| Phase/subphase | Current state |
| --- | --- |
| 1.1 pending policy; 1.2 lifecycle | Implemented/tested |
| 2.1 monitoring; 2.2 acceptance | Tooling implemented; ten-day operational evidence/decision remain |
| 2.3a–f supported channel workflow | Implemented/tested; operational observation continues, ambiguous cases may remain blocked |
| 3.1 dataset; 3.2 frozen experiment | Complete for this bounded broker-only question |
| **4.1 fixed candidates** | **Completed here: twelve fits, sealed choices and development comparison** |
| **4.2 untouched evaluation** | **Next: bounded acquisition for the reserved interval and one-time evaluator**; no new fits |
| 5.1 advice; 5.2 paired shadow | Pending/conditional; no promotion justified by these results |
| 6.1 approved ML policy; 6.2 demo evaluation | Pending/conditional and requires approval |
| 7.1 hosting feasibility; 7.2 migration validation | MetaApi/Linux after ten-day demo observation, separately tested |
| 8.1 two accounts; 8.2 accounting; 8.3 isolation | Pending |
| 9.1 readiness decision; 9.2 approved bounded deployment | Pending; no real-money authorization |

The fixed future window remains **24 October 00:00 UTC–7 November 00:00 UTC
(exclusive)**, or 24 October 06:00–7 November 06:00 Dhaka. It is reserved, not yet
collected. This turn does not start a collector/scheduler. Phase 4.2 can be built
while the controller runs; final results require that later data and adequate
coverage. The ten-day controller trial is a separate operational requirement.
The next implementation is from the existing plan, not another tuning cycle.
