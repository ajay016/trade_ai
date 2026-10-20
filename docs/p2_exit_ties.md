# P2 Phase 3.2: tied-quote ordering study

## Result — October 20, 2026

Implemented and ran a separate, versioned exit-data calculation. It retains every
quote and permits conflicting quotes at the same millisecond only when their
order cannot change the result under the existing proxy execution assumptions.
This recovers useful data without guessing which quote arrived first.

| Measure | Previous dataset | New separate dataset |
|---|---:|---:|
| Independent broker-only setups selected | 72 | 72 |
| Decision rows | 124 | 312 |
| Resolved gross close-versus-hold labels | 56 | 281 |
| Unresolved labels | 68 | 31 |

All **56 previously resolved labels and their decision features were preserved
exactly**. The original dataset, original capacity report, activity report and
saved demo settings were not changed. Labels are hypothetical gross comparisons,
not account profit. Repeated decision rows are not independent trades.
These are independently selected broker-market setups, not VIP signal counts.

The data window remains October 4 at 00:10 through October 14 at 00:10 Dhaka,
end exclusive. The activity-based chronological boundaries and independent-sample
requirements remain frozen. No favorable partition was selected after this result.

| Split / decision stage | Resolved independent setups | Required |
|---|---:|---:|
| Training, before TP1 | 30 | 10 |
| Training, after TP1 | 17 | 10 |
| Validation, before TP1 | 11 | 5 |
| Validation, after TP1 | 6 | 5 |
| Evaluation, before TP1 | 10 | 10 |
| Evaluation, after TP1 | **5** | **10** |

**Conclusion: five of six capacity checks pass. Overall status remains NOT_READY
because the post-TP1 evaluation set is five independent setups short.**
This is a specific remaining evidence gap, not a rejection of ML. No model was
trained or promoted. All of this remains inspected development evidence, not an
untouched final test or a verified net-profit comparison.

## What the ordering investigation established

`independent_history.page_quality` copies time/bid/ask fields and filters the
requested interval without sorting or deduplicating. `prospective_market` saves
that array directly. `prospective_dataset.load_pages` concatenates pages in
manifest order. Thus retained array order has not been rearranged by these steps.
However, the retained three-field schema has no separate broker sequence number.
Array position alone is not used as proof of within-millisecond chronology.

Across the 71 evaluable setup windows, the audit found 5,815 conflicting
timestamp groups: 3,292 certified and 2,523 conservatively blocked. Groups are
counted across the full reserved paths, including times after a hypothetical
position may already have closed; these are not counts of lost trades or
necessarily relevant censor events. Block reasons can overlap.

The sufficient certificate:

- Keeps all quotes, so price extrema across a complete group remain exact.
- Allows order-invariant fixed-price target hits.
- Censors a group used for an entry price, decision quote, delayed manual-close
  quote or horizon-close price.
- Censors potentially variable-price original-stop executions, runner-stop
  executions and stop-activation races.
- Retains the original invalid-quote, regressing-timestamp and over-five-second
  gap checks.

This is deliberately a sufficient test: an uncertified group is unresolved, not
proof that every ordering would differ. No cheapest/best/worst quote is silently
substituted for an observed execution price.

## Tests and inspection actually performed

**63 distinct relevant tests passed:** 14 tied-quote tests plus 49 existing
dynamic-exit, activity, capacity and prospective-dataset tests. The original
62-test run passed; the additional seeded permutation test then passed along with
the full 14-test tied-quote suite.

Tests enumerate every permutation of small multi-quote groups and compare the
certificate's features and outcomes with uncensored per-order calculations.
They cover both sides, extrema, TP crossings, runner protection, ambiguous entry,
decision/manual-close/horizon quotes, SL overshoots, simultaneous TP/SL,
activation races, gaps, invalid prices, regressions, future-data isolation,
unchanged inputs, immutable bindings and original snapshot preservation.
No-tie numerical results match the previous calculation.

Executed `python -m trading_app.services.p2_exit_ties`, inspected JSON/HTML output,
and checked original artifact/settings hashes. No MT5, Telegram, controller,
order, risk migration, ML fitting or P1 research operation ran. Existing execution
tests were not needlessly repeated for this isolated research-only change.

## Changed files and commands

- `src/trading_app/p2/exit_ties.py`: sufficient certificate, separately versioned
  path calculation, immutable source binding, preserved-label checks and report.
- `src/trading_app/services/p2_exit_ties.py`: offline command.
- `docs/p2_exit_ties_protocol.json`: frozen method and assumptions.
- `tests/test_p2_exit_ties.py`: permutation, chronology and persistence tests.
- Plan, handoff, command and file-map documents: actual results and next step.

The old path calculation remains untouched so its snapshot is reproducible.
Outputs are ignored local files under `data/p2/reports/exit_ties/`: `binding.json`,
`episodes.jsonl`, `decisions.jsonl`, `outcomes.jsonl`, `ties.jsonl`, `report.json`
and `index.html`. Features and future labels remain separate.

Open the existing repository in VS Code, select `venv\Scripts\python.exe` through
**Python: Select Interpreter**, and use the PowerShell terminal:

```powershell
.\venv\Scripts\Activate.ps1

# Already run. Optional repeat from the same frozen source.
python -m trading_app.services.p2_exit_ties
Start-Process ".\data\p2\reports\exit_ties\index.html"

# Fourteen focused tests; success ends with OK.
python -m unittest discover -s tests -p test_p2_exit_ties.py -v

# Adjacent regression suites, already tested.
python -m unittest discover -s tests -p test_p2_dynamic_exit_dataset.py -v
python -m unittest discover -s tests -p test_p2_exit_activity.py -v
python -m unittest discover -s tests -p test_p2_exit_capacity.py -v
python -m unittest discover -s tests -p test_p2_prospective_dataset.py -v
```

`NOT_READY` with exit code zero means successful analysis with insufficient
independent evaluation examples. Frozen-binding/source-change errors mean an
input or algorithm no longer matches the saved analysis: inspect the mismatch,
do not delete old evidence to force a pass. No `.env` change was needed; both
ICMarkets and Exness configuration alternatives are preserved.

Demo commands remain unchanged; none was executed here:

```powershell
python -m trading_app.services.p2_demo_run status

# Owner starts exactly one controller if it is not already running.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Second terminal: request stop. It does not close broker positions.
python -m trading_app.services.p2_demo_run stop
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
```

If startup explicitly reports a saved halt, the documented read-only recovery is
`python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
Start only after `P2_DEMO_RESTART_CHECK_PASSED`. Full operating instructions:
[p2_demo_operator_guide.md](p2_demo_operator_guide.md).

## Finite next implementation and phase status

**Next: one additional broker-data block, October 14 at 00:10 through October 20
at 00:10 Dhaka, end exclusive.** Freeze its separate collection/eligibility
protocol before opening new labels. Maximum 1,728 five-minute pages, five million
ticks and 100 MiB compressed storage; stop at the first limit. This six-calendar-day
block follows the existing window, includes closures, and is a development
continuation, not a freshly claimed untouched test. Do not overwrite the old plan
or repartition its training/validation sets. Count additional independent
post-TP1 examples once under the same rules and publish coverage/readiness.

The five-example shortfall is not a promise that this block will supply five.
If this one block remains insufficient, close this capacity attempt as
INCONCLUSIVE and report the exact gap; do not automatically extend collection
or lower thresholds. If it passes, finalize the bounded experiment protocol,
including a genuinely later evaluation period, before Phase 4 fitting.

| Phase / subphases | Status |
|---|---|
| 1.1–1.2 pending-entry behavior | Implemented/tested. |
| 2.1–2.2 operational observation and reporting | Tooling exists; actual ten-day acceptance remains. |
| 2.3a–f message workflow through execution readiness | Supported workflow implemented/tested; prior reliability verification remains. No execution behavior changed this turn. |
| 3.1 dataset eligibility/capacity | Tools exist; post-TP1 evaluation capacity remains short. |
| **3.2 protocol/data preparation** | **This tie study is complete. Next bounded additional block is in this phase.** |
| 4.1–4.2 fitting/evaluation | Earlier four-fit cycle closed without deployable evidence; next cycle remains conditional on readiness and a frozen protocol. |
| 5.1–5.2 ML recommendations/shadow | Remain, conditional on an evaluated candidate. |
| 6.1–6.2 approved ML demo | Remain, conditional on shadow evidence and authorization. |
| 7.1–7.2 hosting/recovery | Remain; independent of successful ML after operational acceptance. |
| 8.1–8.3 multiple accounts/accounting/isolation | Remain. |
| 9.1–9.2 live release/deployment | Remain; live-money trading is not authorized. |
