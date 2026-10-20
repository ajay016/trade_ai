# P2 equity sizing and provider-stop policy — 20 October 2026

## October 20: SL20/skip30 policy and expired-limit source repair

Owner confirmed: keep SL distances up to20, cap greater-than20/below30 to20,
and skip30 or more. New signed policy SL20_SKIP30_V1 replaces the old USD50
cap through the existing stopped/flat migration; equity tiers remain unchanged.
Market plans use executable quotes, LIMIT plans their limit price, later details
actual fills. TP targets remain unchanged. Oversized later details preserve the
already-open trade's protection. No automatic replay of today's rejected signals.

Phase2.3b/c/e/f: repaired verified expired/cancelled LIMIT source binding and
implemented/tested the distance policy. Three historical expired allocations in
two groups had no retained source; they must not block unrelated new messages.
Unknown history still blocks. 2.1-2.2 operational acceptance remains, and Phase3
causal dataset/protocol work remains separate. P1 is unchanged.

See [p2_stop_distance_policy.md](p2_stop_distance_policy.md) for exact boundaries,
changed files, commands and the final executed verification/activation result.
No .env changes. Do not mistake compiled code for the policy loaded by a running
process. Owner explicitly authorized stopping, migrating, then leaving stopped.

ACTUALLY RUN:166 regression tests passed;161/161 acceptance cases;780-message
replay160/160 reviewed,620unlabelled,0halts. Counts overlap; no profitability proof.
Owner-authorized stop and no-order migration completed18:36Dhaka:SL20_SKIP30_V1
and EQUITY_TIERS_V1 are now SAVED/APPLIED. Broker checkedUSD438.55 equity,0open,
0pending.20 historical requests unchanged; signed bindings verified. No halt
present, no orders sent, controller LEFT STOPPED. Account report refreshed.
Owner can run p2_demo_run run with the documented terminal path; do not repeat
migration. Status fields from the last stopped run remain historical until start.

## Outcome and activation state

Phase 2.3c/e/f implementation: owner equity tiers, frozen two-allocation sizing,
provider SL without the old fixed USD50 cap, temporary short-call prices, and a
stopped/flat signed migration. No controller was stopped/started, no settings
migration was applied, and no orders were sent by the agent. An inspected live
heartbeat still showed the legacy 0.02-per-target / USD50 configuration.
The new policy requires the one-time migration below. Existing processes do not
reload code. This is not completion of all Phase2 or a profitability result.

## Exact owner policy

| USD equity (inclusive lower boundary) | Lots per TP allocation | Total per signal |
|---|---:|---:|
| Positive, below100 | 0.01 | 0.02 |
| 100 to below600 | 0.02 | 0.04 |
| 600 to below800 | 0.03 | 0.06 |
| 800 to below1000 | 0.04 | 0.08 |
| 1000 to below1500 | 0.05 | 0.10 |
| 1500 to below2000 | 0.06 | 0.12 |
| 2000 to below3000 | 0.08 | 0.16 |
| 3000 to below5000 | 0.10 | 0.20 |
| 5000 to below6000 | 0.12 | 0.24 |
| 6000 to below8000 | 0.15 | 0.30 |
| 8000 to below10000 | 0.18 | 0.36 |
| 10000 and above | 0.25 | 0.50 |

Use current equity at new-signal planning, freeze that selection for both legs,
and record it in each request. Equity crossing a tier after leg one does not
resize leg two. Later signals can move down a tier. Existing positions and
historical order requests are never resized/rewritten. DOUBLE LOTSIZE wording
does not override these tiers. Invalid/zero equity or unsupported broker volume
is rejected, not rounded up. The two-group/linked-child policy is unchanged.

The owner explicitly removed the fixed USD50 cap. Risk is still calculated and
reported from lot size, actual/provider stop geometry, broker specification and
existing buffers. Existing free-margin-plus-stop-risk funding checks, unknown
exposure rejection and broker checks remain. Thus removing the fixed cap does
not mean every signal can be afforded. Twenty gold price units is not USD20 loss.

For an early OPEN GOLD BUY/SELL without prices, the owner selected temporary
SL20 / TP1 5 / TP2 10 PRICE units relative to ask(BUY) or bid(SELL), reversed for
SELL. Later uniquely linked complete details amend those same positions, including
a farther stop if funding/broker checks pass. Under the old signed policy, the
USD50 cap still applies until migration. Both proposed amendments are evaluated
together against all reserved/open/pending exposure, with a recheck after native
preflight. Future tightening cannot free capacity before it happens. Missing or
rejected details keep existing protection. No automatic entry replay or timeout
close. Ordinary standalone stop-management rules and unresolved wording are not
claimed universally supported by this change.

## Files and functions

- `src/trading_app/p2/demo/equity_sizing.py`: `allocation_lots`, `freeze`, `validate`,
  request-volume validation and explicit legacy/new risk-policy distinction.
- `engine.py`: planned/frozen tier on each allocation; keeps provider stop under
  new policy; immutable history and legacy settings behavior preserved.
- `native_broker.py`, `native_checks.py`, `pending.py`: enforce selected volume
  through actual adapter paths, including LIMIT requests; keep native funding checks.
- `native_groups.py`, `group_reservations.py`: no fixed-dollar/baseline-equity cap
  for the new policy, while all group ownership, reservations and funding checks remain.
- `provisional.py`: approved 20/5/10 temporary prices; existing detail aliases.
- `amendment_risk.py`, `management_execution.py`: source-bound batch revaluation
  before wider provisional-stop replacement. Native writer lock serializes with entries.
- `settings_migration.py`, `services/p2_demo_workflow.py`: stopped/flat migration,
  signed backup/rollback, unchanged historical requests and saved halt.
- `services/p2_equity_sizing.py`: offline tier/risk illustration, no configuration or orders.
- `controller.py`, `services/p2_account_report.py`: policy labels match the new settings.
- `tests/test_p2_equity_sizing.py`, `tests/test_p2_provisional.py`: boundaries,
  broker guards, migration and full short-call/detail/EXTRA/close sequence.

## Commands — owner operation

Open this repository in VS Code; select `venv\Scripts\python.exe`. No install,
LLM setup or `.env` edits are needed. Both ICMarkets and Exness example blocks
remain unchanged. Do not start a second controller.

```powershell
.\venv\Scripts\Activate.ps1
# Read saved controller status; fresh/advancing heartbeat is required.
python -m trading_app.services.p2_demo_run status

# Pure offline sizing preview; never changes settings or connects MT5.
python -m trading_app.services.p2_equity_sizing --equity 600 --stop-distance 20 --contract-size 100
```

The preview uses the supplied hypothetical contract size. Expected:0.03 per
allocation,0.06 total; illustrative loss60 each/120 total before costs. Do not
mistake this for a live account measurement.

To switch policy, Ctrl+C in the existing controller terminal and wait for the
prompt. This stops collection/execution, not existing broker positions or
pending orders. This migration requires verified flat account state. Do not
close/cancel trades just to force migration; let them settle or decide separately.
Keep MT5 connected to the approved Exness DEMO account.

```powershell
# ONE TIME: changes signed local policy only; no orders and no trading start.
python -m trading_app.services.p2_demo_workflow configure-approved --lots-per-allocation EQUITY_TIERS_V1 --max-groups 2 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Proceed only after `P2_SETTINGS_APPLIED` or `P2_SETTINGS_ALREADY_APPLIED`.
The previous halt is preserved deliberately. Then reconcile before starting:

```powershell
# Read-only broker reconciliation; may clear a resolved saved halt.
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Only after P2_DEMO_RESTART_CHECK_PASSED; this command CAN place demo orders.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Use another terminal for these:

```powershell
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
# Request stop; wait for the controller terminal to return to its prompt.
python -m trading_app.services.p2_demo_run stop
```

Status must show EQUITY_TIERS_V1 and PROVIDER_SL_V1, a fresh advancing heartbeat
and no last_error. Old 0.02/50 means migration is not active. Stop/restart does
not close positions or cancel pending orders. Never delete halts/ledgers.
The old registered operational acceptance window is bound to old settings; do
not count it as acceptance of this revised sizing release.

Common failures: lock/session-owned means the controller has not fully stopped;
MIGRATION_BLOCKED means account state could not be verified flat (read its reason);
WORKFLOW_ACCEPTANCE_REQUIRED means source-bound offline evidence is missing or
stale; margin/volume/stop-distance errors are broker feasibility, not a hidden
USD50 cap. Migration preserves an exact signed rollback journal. Do not hand-edit it.

## Offline tests and scope

```powershell
python -m unittest discover -s tests -p test_p2_equity_sizing.py -v
python -m unittest discover -s tests -p test_p2_provisional.py -v
python -m trading_app.services.p2_workflow_acceptance
python -m trading_app.services.p2_workflow_week_acceptance --input data/p2/reports/week_messages_20261012_16.json --expectations data/p2/reports/week_workflow_expectations_entry_exit_20261019.json
```

These are fake-broker checks, not actual demo fills or strategy evidence. The
saved week has780messages with128 reviewed expectations and652 unlabelled rows;
it is not a manually labelled two-week coverage audit. Exact executed results
are appended below after the final run. Repeating passed tests is optional unless
source changes. The agent did not run configuration, resume, start or stop.

## Remaining Phase 2 work

This slice belongs to2.3c/e/f with2.3a/b short-call integration. Next: complete the
available two-week message inventory and reviewed expectation coverage, fix any
demonstrated interpretation/link/execution gaps, then finish expanded2.3f.
Do not claim every wording understood or full Phase2 complete from these tests.
2.1-2.2 actual10-active-day operational acceptance follows/continues separately;
Phase3 market-ML data/protocol preparation can proceed alongside that observation.
No LLM is required by this execution plan; phases4-9 remain as recorded.

## Actually executed results

- 197 affected regression tests passed (equity/native/pending/reservations,
  migration, provisional entry and account-report modules).
- Added race and full dynamic sequence checks passed separately; the full
  sequence also passed in the final fixed matrix. Counts overlap.
- Final workflow-acceptance-7:139/139 passed.
- Final saved October12-16 week:780messages,128/128 reviewed expectations,
  652unlabelled,0halt rows,WEEK_SEQUENCE_CHECK_PASSED. This fake-quote/fake-broker
  replay is not historical trading profitability or complete two-week review.
- Both final reports bind to source digest
  d9eea5fbe3c2872f1dc9d46f54f69ce213d94b5ab7573054b400a4b5e6f4651c.
- Ran offline --equity600 --stop-distance20 --contract-size100 preview and
  configure command --help; correct output, no connections or configuration.
- git diff --check passed. No new installations or .env changes.

Initial test runs exposed a constant-profit fake fixture that could not measure
stop-distance risk, and new-policy test setup using an unbound legacy100-dollar
account. Fixtures were corrected, broker-distance-dependent checks and a
migration-bound full sequence added, then the affected checks rerun. These were
fake-test issues, not observed real broker trades.

The existing current-release observation window is not certified for changed
settings. Do not reset or overwrite old acceptance evidence. Prospective new-
policy observation/report-window handling remains part of operational follow-up.
