# P2 bounded dynamic-exit ML experiment — 3 October 2026

## Outcome

We actually trained ML this turn: **four fits**, two simple model families for
each of PRE_TP1 and POST_TP1. This completes the first bounded **Phase 4.1/4.2**
exploratory experiment after reconciling the existing **3.1/3.2** dataset. There
was enough resolved data to run a small experiment; there is not enough evidence
to deploy its result. No extra hyperparameter search is planned on this dataset.

The source is the frozen independent broker-only breakout dataset, not the 513
VIP signals, channel management messages, P1 datasets or actual account fills.
All **855 decisions from 317 setups** were considered. Training used only known
training labels: 126 pre-TP1 rows from 38 setups and 30 post-TP1 rows from 16.
Repeated rows share total episode weight; unknown labels remain unknown.

Validation selected **Ridge before TP1** and a **depth-two decision tree after
TP1**. Selection used episode-balanced prediction error, not later evaluation
profit. Both candidates and three simple exit rules are reported. The tree alone
scored higher on the later replay, but we did not switch to it after seeing that.

Historical partitions (UTC, end exclusive): train June 19–August 15,
validation August 15–September 3, evaluation September 3–23, 2026. This history
has been inspected before; it is not an untouched final holdout.

## Measured result

| Policy | Validation mean advantage, 17 setups | Evaluation mean advantage, 12 setups |
|---|---:|---:|
| Hold the existing reference exits | 0 | 0 |
| Close at first available decision | +0.2165 | +0.5444 |
| Close runner at first post-TP1 decision | -0.0884 | -0.0362 |
| Ridge in both stages | +0.2193 | +0.5394 |
| Tree in both stages | +0.2079 | +0.6061 |
| Validation-selected stage combination | **+0.2629** | **+0.5536** |

These are **gross ATR advantage per original allocation relative to holding**,
not dollars, account returns or win rates. ATR is the source setup's volatility
scale. Positive means closing improved that historical exit relative to HOLD;
both alternatives could still lose money. A post-TP1 runner affects half the
original pair, so its comparison receives half weight.

The selected policy was better than HOLD on 7 evaluation setups, worse on 2,
and unchanged on 3. Its improvement over the simple close-first baseline was
only **0.0091 ATR** on average. There were 71 evaluation setups in total;
**59 were excluded as unresolved**, not called losses. Training's shared resolved
cohort was 40/184 setups; validation's was 17/62. The comparison requires both a
known first reference label and a known selected close label, leaving 69 shared
resolved setups across partitions versus the dataset's 71 setups with *any*
resolved decision. This is a coverage difference, not selecting eight favorite
signals. Every setup's chosen action and availability are saved for audit.

Pre/post prediction diagnostics are in the report, but their rows are correlated:
post-TP1 evaluation has just 6 resolved rows from 5 setups. No confidence or
generalization claim is supported. Sparse and censored paths, the independent
setup definition, and the limited reference simulation prevent a conclusion about
the VIP account. **No deployable ML edge established; current demo policy stays.**

## What was implemented

- `docs/p2_exit_baseline_protocol.json`: separate frozen four-fit experiment.
  The previous dataset protocol stays unchanged; its `training_enabled=false`
  correctly describes the dataset builder, which still never trains a model.
- `src/trading_app/p2/exit_baselines.py::validate`: verifies IDs, episode groups,
  partitions, feature availability/schema, known-versus-censored labels, and
  outcome chronology. Inputs are hash checked against the saved source report.
- `weights`, `metrics`, `fit_candidates`: equal episode weights, train-only
  scaling and fitting, fixed Ridge/tree candidates, validation-only selection.
  Predicts every saved row, including rows whose future outcomes are unknown.
- `replay`: acts at the first predicted CLOSE per setup, discards later decisions,
  accounts for remaining allocation size, and compares all policies on the same
  resolved cohort. It never sums repeated decision rewards as trading profit.
- `build`, `render`: source/protocol/code/library binding, local JSONL/HTML output
  and cached repeat results. No model pickle or live inference path is created.
- `src/trading_app/services/p2_exit_baselines.py`: one offline report command.
- `tests/test_p2_exit_baselines.py`: 13 new leakage, censoring, episode-weight,
  first-close, sample-size, hash/cache and interrupted-run tests.

This can evaluate a causal first-close-versus-reference policy. It cannot model
arbitrary repeated SL/TP amendments, explicit management messages, hedge/add-on
execution, funded account performance or actual broker acceptance. It sends no
orders and never overrides channel instructions. P1, `.env`, both broker example
blocks, sessions, risk settings, approvals and execution ledgers were unchanged.

## Commands and verification

Open the repository in VS Code; select `venv\Scripts\python.exe` using
**Python: Select Interpreter**. No dependency installation or `.env` edit needed.

```powershell
.\venv\Scripts\Activate.ps1

# ALREADY RUN. Offline ML/report build; repeat returns verified cached results.
python -m trading_app.services.p2_exit_baselines

# View the saved report; this starts no trading process.
Start-Process '.\data\p2\reports\exit_baselines\index.html'

# ALREADY RUN: 13 new tests plus 18 existing dataset tests, all passed.
python -m unittest discover -s tests -p test_p2_exit_baselines.py -q
python -m unittest discover -s tests -p test_p2_dynamic_exit_dataset.py -q
```

You do not need to repeat the build/tests. Build completed in about 1.9 seconds.
Saved files were separately inspected: **855 unique predictions**, **1,902
episode-policy records** (317 x 6 policies), all output hashes matched. A second
build call verified cached retrieval without extra fits. Synthetic test fits are
software checks, separate from the four actual research fits. These tests do not
prove trading profitability. The unrelated P1 and execution suites were not rerun.

Success: `EXPLORATORY_EXIT_BASELINES_COMPLETE`, `training_fits: 4`, orders 0;
a repeated command says `Cached result; no new fits.` Missing source files mean
the local saved dataset is unavailable. `SOURCE_HASH`, `BINDING_CHANGED` or
`OUTPUT_HASH` indicates changed evidence: do not delete bindings to bypass it.
`INSUFFICIENT_GROUPS` means too few resolved train/validation setups.
`INCOMPLETE_RUN` means the prior attempt did not finish; inspect diagnostics
rather than silently rerunning fits. New experiments need a separately versioned
protocol/output. Generated outputs remain ignored under
`data/p2/reports/exit_baselines/` (`report.json`, `index.html`, `binding.json`,
`predictions.jsonl`, `episode_comparisons.jsonl`).

## Normal demo operation, separate from this experiment

**None of these commands was run this turn.** An already running controller
does not need a restart for this research change. Start only one controller:

```powershell
# MT5 must already be connected to the approved demo account.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# In a second activated terminal:
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_management_audit
Start-Process '.\data\p2\reports\management_audit\index.html'
python -m trading_app.services.p2_account_report
Start-Process '.\data\p2\reports\account\index.html'

# Stop when wanted, or Ctrl+C in the running controller terminal:
python -m trading_app.services.p2_demo_run stop

# ONLY when startup reports a saved halt: read-only reconciliation.
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Only after P2_DEMO_RESTART_CHECK_PASSED, retry the single run command above.
```

The controller runs until stopped/faulted while PC, MT5 and internet are available.
Stop does not close broker positions or cancel pending orders. This task did not
inspect current controller health or account state. Complete operating instructions:
[p2_demo_operator_guide.md](p2_demo_operator_guide.md).

## Complete phase accounting and next step

| Phase/subphase | Current position |
|---|---|
| 1.1 pending replay / 1.2 native pending lifecycle | Previously implemented |
| 2.3a interpretation / 2.3b owned trade linkage | Implemented for supported instructions |
| 2.3c guarded actions / 2.3d runner transitions | Implemented; observed broker verification remains |
| 2.3e group reservations/native admission | Single-pair implementation complete; simultaneous hedge/add-on disabled |
| 2.3f finite offline workflow acceptance | Previously 33/33 passed for current policy; unsupported future-condition/hedge cases are rejection tests |
| 2.1 monitoring / 2.2 operational acceptance | Tools implemented; real dynamic-demo observation/reconciliation still pending |
| 3.1 exit protocol / 3.2 dataset | Existing broker-only dataset reconciled this turn; prospective coverage still needed |
| **4.1 bounded models / 4.2 historical evaluation** | **First four-fit dynamic-exit experiment completed this turn; no deployable edge established** |
| 5.1 recommendations / 5.2 prospective ML shadow | Not activated; evidence insufficient for model promotion |
| 6.1 approved ML demo / 6.2 observed evaluation | Pending suitable evidence and approval |
| 7.1 Linux/MT5 feasibility / 7.2 hosting/recovery | Pending operational acceptance; independent of ML success |
| 8.1 isolation / 8.2 accounting / 8.3 multi-user checks | Pending |
| 9.1 live release / 9.2 deployment | Not approved or started |

**Next operational work is already in phases 2.1–2.2:** run the existing supported
provider-management demo when the owner chooses, then reconcile received closes,
SL moves and actual broker outcomes. Existing acceptance targets remain 10 active
market dates and a target of 10 completed pairs, not a promise that fake tests pass
live acceptance. No new model is required to obey an applicable channel close.

**Next development is the prospective component of 3.2:** add bounded independent
broker-only exit-decision/quote coverage collection using the existing market
collector, so the fixed pre/post-TP1 question gets previously unseen, complete
paths. Reuse existing collection infrastructure, keep provider trade auditing
separate, and do not run a new parameter search on these same 12 evaluation setups.
This feeds later 5.1/5.2 if evidence supports a model; it is not a new phase or a
dependency preventing the existing dynamic demo from operating. No P1 training
join, sealed-outcome access or changes to P1's recorded next step occurred.
