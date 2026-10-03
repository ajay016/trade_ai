# Controlled overlap scenarios — 3 October 2026

This is the research/comparison part of planned Phase 2.3e. It does not complete
hedge/add-on execution or enable extra demo positions. The owner's latest preference
is conservative operation with occasional controlled risk, tested across scenarios.

## What was implemented

- `src/trading_app/p2/shadow/vip_opportunities.py`: `portfolio()` adds one opposite
  hedge while losing and one same-direction add-on while winning, at most two
  simultaneous pairs, with no further extra entry until fully flat. A shared
  cost-inclusive initial risk reservation counts both directions and pending orders.
  All five comparison rules use the same $50 reserve. Defaults for existing callers
  remain unchanged. Margin is an estimate, not historical broker acceptance.
- `src/trading_app/services/p2_controlled_scenarios.py`: `build()` verifies retained
  cohort/settings/quote inputs and runs five rules at three delays; `assess()` exposes
  predeclared conservative checks; `render()` produces an escaped local report with
  monthly/split outcomes, uncertainty and every decision/allocation. Failed source
  validation invalidates this report instead of leaving an old success visible.
- `tests/test_p2_controlled_scenarios.py`: 12 new regression cases plus the imported
  14 existing opportunity cases. No broker connection is involved.
- `docs/p2_controlled_scenarios_protocol.md`: comparison rules frozen before results.

No `.env` or `.env.example` edits were needed. ICMarkets and commented Exness blocks,
approvals, lots, risk limits, live ledgers and unrelated P1 edits are preserved.

## Actual run and findings

Used 513 recognized VIP signals from 4,008 messages and 19,218,796 saved bid/ask ticks.
Window: **26 June 2026 14:23:56.512831 UTC through 24 September 2026
14:23:56.512831 UTC**, 90 days. Every signal received one decision in each of 15 runs.
Not all signals become trades: eligibility, overlap, risk and pending-fill rules apply.
Both legs are 0.01 lot; stops use the existing capped-stop experiment for comparability.

| Scenario | Net at 10s | Net at 60s | Net at 120s |
|---|---:|---:|---:|
| Hold pair / skip overlaps | $167.26 | $104.75 | -$99.32 |
| Replace on qualified opposite | $375.84 | $293.61 | $291.89 |
| Replace only while losing | $390.06 | $365.62 | $257.20 |
| One opposite hedge while losing | $199.39 | $138.92 | -$100.61 |
| One same-direction add-on while winning | $169.99 | $103.85 | -$83.61 |

At 10s: hold had 231 winning/47 losing pairs; opposite replacement 244/53;
losing-only replacement 244/52; hedge 233/47; add-on 232/48. These count combined
two-allocation signals, not individual orders. All accepted pairs resolved under
the simulation; 28–35 pairs per run retained coverage uncertainty flags.

At 10s, hold/hedge/add-on drawdown was $227.96 versus $215.78 for either replacement.
At 60s replacement drawdown was $145.92 versus $220.51; at 120s $212.59 versus $338.14.
Hedge and add-on admitted only 1–3 extra entries per run under the shared cap, so
their incremental evidence is especially sparse. All 513 signals were still evaluated.
Peak reserve never exceeded $50. Peak margin estimates were about $4.66 for single
pairs and up to $8.73 for the hedge rule; these are not minimum-deposit estimates.

Conclusion: losing-only replacement ranks highest at 10/60s, while unconditional
qualified opposite replacement ranks highest at 120s. Hedging/add-ons show little
or inconsistent improvement here. There is no universal winner, and **no demo
policy was changed**. No policy meets the strict predeclared conservative label:
replacement increases entry frequency and all runs include uncertain paths. Failing
that label does not mean a policy was unprofitable. These are exploratory results.

Important scope: this isolates overlap using fixed TP1/TP2/SL paths. It does NOT
replay the new contextual provider closes, SL amendments or runner entry-stop policy.
It omits account depletion/stop-out, historical margin changes, actual partial fills
and broker rejects. It therefore cannot predict a $100 account return or establish
the best dynamic management policy. Timing is assumed, not original live receipt.
The report shows the additional $1-per-entered-pair sensitivity and quality-filtered
descriptive totals; filtering is not a replacement causal portfolio replay.
No ML fits, new downloads, MT5/Telegram connections or orders occurred this turn.

## Commands and verification

Open this repository in VS Code; choose `venv\Scripts\python.exe` as interpreter.
In its PowerShell terminal:

```powershell
.\venv\Scripts\Activate.ps1
# ALREADY RUN: 26 tests passed (12 new + 14 existing); offline only.
python -m unittest discover -s tests -p test_p2_controlled_scenarios.py -q
# ALREADY RUN: complete saved-data report. No need to repeat unless inputs change.
python -m trading_app.services.p2_controlled_scenarios
# Open the existing report without recalculating:
Start-Process ".\data\p2\reports\controlled_scenarios\index.html"
```

Success: tests end `OK`; report ends `COMPLETE`, `signals: 513`, `cases: 15`,
`orders_sent: 0`. Zero candidates is a research finding, not a command failure.
The first attempted pytest command failed because pytest is not installed; the
repository's unittest runner was used successfully, with no dependency installation.
Saved report assertions additionally checked one decision per signal and reserve
<= $50 across all 15 runs. Tests establish software behavior, not profitable trading.

`P2_SCENARIO_FAILED` means missing/expired/changed inputs or metadata mismatch;
inspect private diagnostics under `data/p2/logs`. Do not bypass validation or copy
expired messages. Report files contain private source-derived paths and remain
ignored/local, subject to the source's retention/deletion policy. No report watcher
or background cleanup was added. One report build at a time; it does not own the
Telegram session and does not need the demo controller stopped.

Existing demo commands, **not run this turn** (one controller only):

```powershell
# Start only when you intend to run approved demo execution:
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# In another activated terminal, check or stop it:
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_run stop
# Refresh existing management/account reports:
python -m trading_app.services.p2_management_audit
python -m trading_app.services.p2_account_report
```

Do not start a duplicate controller. Stop/Ctrl+C does not close positions or cancel
pending orders. This research change needs no trading restart. If a saved halt
blocks start, use `python -m trading_app.services.p2_demo_run resume --terminal-path
"C:\Program Files\MetaTrader 5\terminal64.exe"` for read-only reconciliation;
only start after `P2_DEMO_RESTART_CHECK_PASSED`. Never delete ledgers/halt files.
Full operational instructions: [p2_demo_operator_guide.md](p2_demo_operator_guide.md).

## Phases and next implementation

| Phase/subphase | Done and remaining |
|---|---|
| 1.1–1.2 pending-entry replay/lifecycle | Existing implementation complete; preserved |
| 2.3a interpretation / 2.3b allocation binding | Implemented; unseen wording and actual operation remain unproven |
| 2.3c/d guarded direct close/amend/recovery | Prior implementation and fake tests complete; conditional price continuations still unsupported |
| 2.3e hedge/add-on groups and aggregate risk | **This turn: offline scenario comparison implemented and run.** Runtime group reservations and funded/dynamic-workflow validation remain; extra exposure not activated |
| 2.3f integrated sequence/fault acceptance | Pending full workflow, including explicit disposition of unsupported conditions |
| 2.1–2.2 monitoring/reporting | Tooling implemented; observed dynamic demo acceptance remains |
| 3.1–3.2 dataset and frozen preparation | Existing broker-only preparation preserved; no readiness claim added |
| 4.1–4.2 bounded ML candidates/evaluation | Pending readiness/operational repair; two families, at most 12 fits |
| 5.1–5.2 ML shadow | Conditional, pending |
| 6.1–6.2 optional approved ML demo | Conditional, pending |
| 7.1–7.2 Linux/MT5 hosting | Pending; can follow Phase 2 independently of ML |
| 8.1–8.3 multi-user/private accounting/isolation | Pending |
| 9.1–9.2 real-money readiness/deployment | Pending; not approved |

Next implementation remains **2.3e**: durable original/hedge/add-on group
reservations and an integrated fake-broker replay with channel close/SL updates,
partial failures and restart recovery. Keep extra order execution disabled while
validating gross exposure, margin and available balance against unchanged limits.
Do not repeat an unbounded policy search or infer that historical fixed-exit profits
approve more exposure. Then complete 2.3f and collect 2.1/2.2 dynamic demo evidence.
P1 and its separately recorded latest next step remain untouched.
