# P2 Phase 3.2: activity partitions and censored-path diagnosis

## Outcome — October 20, 2026

Implemented and executed an offline audit using the existing broker-only exit
dataset. No new market download, model fit, order, controller command, or risk
setting change occurred. This is research preparation, not a trading result.

The original window is October 4 at 00:10 through October 14 at 00:10, Dhaka
time (end exclusive). It contains 2,880 queried five-minute pages and 1,601,715
ticks. The immutable dataset contains 72 independently selected broker-market
setups and 124 decision rows. These are **not 72 VIP signals**.

The previous calendar split put most validation time over a weekend. The new,
separate protocol allocates 60%/20%/20% of nonempty pages chronologically,
without consulting prices or labels. Empty pages and gaps remain in the paths.
All decisions from a setup stay together. The existing whole-horizon exclusion
and one-hour embargo remain.

| Split | Nonempty pages: old / new | Resolved independent setups before TP1 | Resolved independent setups after TP1 | Required per stage |
|---|---:|---:|---:|---:|
| Training | 1,346 / 1,139 | 9 | 6 | 10 |
| Validation | 34 / 380 | 3 | 4 | 5 |
| Evaluation | 518 / 379 | 3 | 1 | 10 |

**Result: NOT_READY.** Coverage improved in validation, but the existing sample
requirements still fail. This is not a verdict that ML cannot work or that P2
trading fails. No model was trained, and no profit claim follows from this audit.
This is development reanalysis of already inspected data, not an untouched test.
The original calendar-split report and original outcomes were preserved.

## What caused the original censoring?

For the 56 episodes marked `CENSORED_PREFIX`, the first condition that stopped
the existing path calculation was:

- 53: different bid/ask quotes with the same millisecond timestamp.
- 3: a gap between ticks exceeding five seconds.

These counts are **episodes**, not losing trades or a count of the 68 unresolved
decision rows. A flagged episode can still contain a resolved outcome. The audit
reports the first condition only; later defects may exist. Multiple legitimate
quote updates can share a millisecond, so this result does not establish source
corruption. It establishes where the existing conservative calculation stopped.

The next finite implementation is a **same-millisecond ordering study**, still
within Phase 3.2:

1. Inspect original archive order and ingestion/sort behavior around tied quotes.
2. Determine which path decisions have identical outcomes under possible tied
   quote orderings, and which remain ambiguous. Do not invent an ordering or
   silently choose the profitable outcome.
3. Test entry, TP, SL and post-TP1 stop interactions using tied quotes.
4. Publish a separate versioned result, retaining the original labels. Recheck
   independent sample capacity once. If still insufficient, specify one bounded
   additional data block rather than indefinite collection.

This is more targeted than collecting more of the same data before understanding
why so many paths were truncated. Model fitting belongs to Phase 4 once the
registered dataset and protocol are ready.

## What changed

- `src/trading_app/p2/exit_activity.py`: availability-only boundaries, immutable
  source verification, frozen boundary binding, first-defect diagnosis and HTML.
- `src/trading_app/services/p2_exit_activity.py`: saved-file-only report command.
- `src/trading_app/p2/exit_capacity.py`: optional explicit boundaries; original
  default calendar behavior is unchanged.
- `docs/p2_exit_activity_protocol.json`: fixed method and requirements.
- `tests/test_p2_exit_activity.py`: eight focused tests.

Generated local files are under `data/p2/reports/exit_activity/`: `binding.json`,
`report.json`, and `index.html`. They are ignored by Git. The binding prevents a
rerun from silently changing the snapshot, protocol, or chosen boundaries.
The source snapshot is
`6128eb5f45a63a68c1c23e810b55093a98841ec5cee056501d0cfd04bfa1ed71`.

## Verification actually performed

31 tests passed: the eight new activity tests plus existing exit-capacity and
prospective-dataset tests. They cover page coverage/order, independence from tick
density and outcomes, horizon/embargo exclusions, first-defect boundaries,
immutable source/binding rejection, repeatability and HTML escaping.

Ran `python -m trading_app.services.p2_exit_activity` against the saved source
and inspected its report. Verified before/after SHA-256 equality for the original
exit-capacity report, prospective dataset report and saved demo settings.
No broker execution test was run because this change has no execution path.
The last verified controller state from the preceding task was STOPPED; this
research command does not inspect or change the current process state.

## Commands

Open the existing repository in VS Code. Select `venv\Scripts\python.exe` with
**Python: Select Interpreter**, then use its PowerShell terminal:

```powershell
.\venv\Scripts\Activate.ps1

# Already run successfully. Optional repeat: rebuild the frozen offline report.
python -m trading_app.services.p2_exit_activity
Start-Process ".\data\p2\reports\exit_activity\index.html"

# Eight focused tests. Success ends with OK.
python -m unittest discover -s tests -p test_p2_exit_activity.py -v

# Adjacent regression suites; these were also run.
python -m unittest discover -s tests -p test_p2_exit_capacity.py -v
python -m unittest discover -s tests -p test_p2_prospective_dataset.py -v
```

`NOT_READY` with exit code zero means the audit succeeded but the registered
sample floors failed. `SOURCE_CHANGED`, `PLAN_CHANGED`, or
`FROZEN_BINDING_CHANGED` means the input no longer matches this frozen report:
inspect the mismatch; do not delete evidence to force a pass. These commands
require no MT5 connection and do not own the Telegram session.

The demo commands are unchanged. **None was run in this implementation.**
Do not start a second controller if one is already running:

```powershell
# Status first; run in another terminal if the controller already occupies one.
python -m trading_app.services.p2_demo_run status

# Owner starts one continuous demo controller in its own terminal.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Request shutdown from a second terminal, or press Ctrl+C in its terminal.
python -m trading_app.services.p2_demo_run stop

# Refresh the account report.
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
```

If startup specifically reports a saved halt, use
`python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`
for reconciliation. Restart only after `P2_DEMO_RESTART_CHECK_PASSED`; a failed
reconciliation needs its stated cause resolved. Stopping the controller does not
close broker positions or cancel pending orders. Full operating instructions:
[p2_demo_operator_guide.md](p2_demo_operator_guide.md).

No `.env.example` update was needed; both broker configurations were retained.
No repeat sizing/policy migration is needed for this research change.

## Phase status

| Phase / subphases | Status and remaining work |
|---|---|
| 1.1–1.2 pending entry policy and lifecycle | Implemented and tested; operational evidence remains part of Phase 2. |
| 2.1–2.2 observation, reconciliation, reporting and handoff | Tooling implemented; ten active market-day acceptance remains. |
| 2.3a–f interpretation, linking, management, runner, groups and integration | Supported workflow implemented/tested; universal language coverage is not claimed. This turn did not revalidate broker execution or change risk settings. |
| 3.1 dataset eligibility/readiness | Collection and dataset tools implemented; this source remains insufficient for the registered experiment. |
| 3.2 protocol, split and quality analysis | **This implementation:** activity split and censor diagnosis complete. **Next:** tied-quote ordering/ambiguity study and one capacity reassessment. |
| 4.1–4.2 bounded fitting and evaluation | Earlier four-fit cycle closed without deployable evidence; a new fit requires readiness. |
| 5.1–5.2 model recommendations and paired shadow evaluation | Conditional on an evaluated candidate; remains. |
| 6.1–6.2 approved ML policy and controlled demo | Conditional on shadow evidence and authorization; remains. |
| 7.1–7.2 hosting feasibility and recovery | Later; can proceed after operational acceptance independently of ML. |
| 8.1–8.3 multiple accounts, accounting and isolation | Remains. |
| 9.1–9.2 live release decision and bounded deployment | Remains; live-money execution is not authorized. |
