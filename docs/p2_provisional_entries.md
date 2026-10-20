# P2: enter on the short call, amend on the details

## October 20: explicit provisional hedges (Phase 2.3b/e/f)

The retained October12 sequence contained an explicit SELL hedge while keeping
BUY positions open. Two implementation gaps are repaired: the opposite HOLD no
longer conflicts with the new hedge direction, and a directional OPEN + HEDGE
message can enter using the approved provisional protection before details arrive.
It requires a unique owned opposite original group (or an exact applicable reply).
Later details/TP1/TP2 closes stay bound to the hedge; original exposure is retained.
HOLD cancels its older unsent conditional close, but not an uncertain/failed send.
No direction is inferred from a hedge announcement alone. Sizing, group capacity,
funding and risk policy are unchanged; no production migration/start/stop/orders.

Next remaining2.3 work: reviewed two-week sequence coverage and demonstrated gaps;
this fixes a specific native execution case, not universal language coverage.
2.1-2.2 actual operational acceptance remains separate. Phase3 data/protocol work
can proceed alongside it;4 bounded ML,5shadow,6model demo,7hosting/API,8multi-user,
9real-money release remain as recorded. Phase1 implementation is complete.
See p2_provisional_entries.md for behavior, executed tests and limits, and
p2_demo_operator_guide.md for start/status/stop/recovery commands.

ACTUALLY RUN:122 affected regression tests passed; workflow-acceptance-9
153/153 passed; saved-week780messages,160/160 reviewed expectations,620unlabelled,
0halt rows. Source-bound acceptance gate and diff checks passed. Counts overlap;
no actual orders/profitability result. Fingerprint:
6cfda4aacbc79c73a62ba249299859e8ddda952ec33ac9317e796082b4a94f26.
Status inspected12:09:15UTC:CONNECTED_IDLE,heartbeat0.6s,no error,0positions/
0pending,legacy0.02/USD50,no hedge-policy field. Historical snapshot; owner restart
is needed to load this code, and equity migration remains separate. No production
start/stop/resume/configure command was run. Logs: data/p2/hedge_*.log (ignored).

The first regression run exposed the cancelled-close dependency bug, which was
fixed and tested. One test initially expected the lower entry gate, but the
controller correctly halted earlier after a rejected close; the assertion now
verifies that earlier halt and no new sends. A misspelled test module in the
initial command was corrected. The final six-module regression run passed.

### What this hedge repair does

For example: an owned BUY pair is open; the provider explicitly says OPEN GOLD
SELLS / hedge / keep the buys open. The controller can open a separate protected
SELL pair under the existing signed policy. It does not close the BUY pair or
net the two risks away. Later SELL details update the SELL positions, and replies
to those details close the appropriate SELL allocation. BUY and SELL directions
are both tested. A standalone hedge announcement still waits for a direction.

If a prior close-at-entry instruction is waiting without a broker submission,
the explicit HOLD supersedes that trigger before admitting the hedge. A failed
or uncertain submitted close is not erased by HOLD. The entry prerequisite check
still blocks it for reconciliation. A HOLD remains effective even if admission
of the new hedge fails a separate capacity or funding check.

Exact replies cannot fall back to another group. Missing/ambiguous parents,
conflicting directions, historical messages, recursive children and ordinary
capacity/funding failures remain non-executable. Unknown clauses are not stripped
from the message. Duplicate receipts and restart cannot repeat the hedge. Lost
acknowledgement intentionally blocks further sends until broker reconciliation.

Updated tests are in tests/test_p2_provisional.py and tests/test_p2_linked_entries.py;
fixed matrix is workflow-acceptance-9. The real-source example motivated invented
native-broker sequences; those tests are not original broker fills or P&L.
The retained-week report still has160 reviewed expectations/780 messages; no
extra message-accuracy count is claimed from these new synthetic test scenarios.

### Run instructions

No .env changes; ICMarkets and commented Exness example blocks are preserved.
No dependency installation or new approval is required for this code repair.
An already-running Python process must be restarted by the owner to load it.
In VS Code select venv/Scripts/python.exe and use the consolidated operator guide.
Do not start a second controller. Stop/start does not close positions or cancel
pending orders. Equity-policy migration is separate and requires stopped/flat.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run status
# After stopping the old controller and only if a saved halt exists:
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# After successful recovery, or normal clean stop, start ONE controller:
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Second terminal: status should have a fresh heartbeat, no error, and
provisional_hedge_policy=EXPLICIT_HEDGE_V1. Stop with Ctrl+C in the trading
terminal, or `python -m trading_app.services.p2_demo_run stop` elsewhere.
Refresh the account page with `python -m trading_app.services.p2_account_report`.
These production commands were NOT run by the agent during this repair.


## October 20: reviewed short-call wording repaired (Phase 2.3a/b/f)

Inspected the saved October12-16 source and surrounding messages for32 rejected
rows containing action terms. Four explicit opening instructions were missed:
NOW OPEN GOLD SELLS, Open again gold sells, and OPEN calls preceded by the exact
reviewed lead-ins Anyways / New scalp. Grammar channel-workflow-6 now supports
these variants (both directions). Unknown conditions/negations remain whole-message
rejections. AGAIN means a new independent idea, not an implicit close or hedge;
existing two-group and broker checks still apply. Nine malformed/invalid contracts
and19 commentary/retrospective/unsupported claims remain non-executable.

The latest private expectation manifest is
`data/p2/reports/week_workflow_expectations_short_calls_20261020.json`:160 reviewed
messages,620 unlabelled out of780. This targeted review is NOT complete two-week
coverage. No source message bodies were added to Git. Tests verify short call ->
same-position details -> TP1 close/runner protection -> TP2 close, duplicate
receipts, next opposite entry, AGAIN while a group remains open, and capacity.

No trading start/stop, orders, configuration migration, risk, .env or P1 changes.
Saved status inspected11:52:36UTC:CONNECTED_IDLE,heartbeat age0.2s,no error,
0positions/0pending,old grammar5 and legacy0.02/USD50 settings. This is a snapshot.
The running process must be restarted by the owner to load grammar6; the approved
equity policy separately requires the stopped/flat migration in p2_equity_sizing.md.
Do not run a second controller. Operational commands: p2_demo_operator_guide.md.

Implemented now:2.3a interpretation repair,2.3b existing detail/reply linkage used,
2.3f regression coverage. Existing2.3c/d/e protection/management/concurrency remain.
Remaining2.3:available two-week reviewed sequence coverage and demonstrated gaps;
no claim of universal comprehension or full Phase2 completion.2.1-2.2 actual
10-active-day acceptance remains separate. Phase3.1/3.2 causal-data capacity and
protocol work can continue alongside observation; Phase4 bounded experiments,
5model shadow,6model demo,7hosting/API,8multi-user,9real-money release remain.
Phase1 pending-entry implementation is complete. No new ML fits or profit result.

ACTUALLY RUN:87 affected regression tests passed; final workflow-acceptance-8
143/143 passed; saved-week replay780messages,160/160 reviewed expectations,
620unlabelled,0halt rows. Matching source digest
`d8800a0f9ee86459a18bb5f06520591401a19f441d440bb248f3bef05a9d59c4`.
Source-bound acceptance gate and git diff --check passed. Counts overlap.
Week fake execution sent6 entry calls/4 management calls; many rows were blocked
by fixture capacity/risk. This is not a simulation of every signal's P&L or proof
that all780 messages were understood. No actual orders were sent.

### Run and test this repair

No .env edits or installation. Existing ICMarkets and commented Exness keys stay.
The implementation uses workflow.understand / workflow_phrases.reviewed_clause;
provisional.short_call consumes the interpreted operation through the existing
native entry guards. No new execution path bypasses risk or ownership checks.
Acceptance matrix version8 includes the new language and native sequence cases.

Already run: the four-module offline regression suite (87 tests passed),
143/143 fixed acceptance and160/160 reviewed week checks, as recorded above.
Optional repeat commands, from the project in VS Code with venv selected:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest discover -s tests -p test_p2_weekly_workflow.py -v
python -m unittest discover -s tests -p test_p2_provisional.py -v
python -m trading_app.services.p2_workflow_acceptance
python -m trading_app.services.p2_workflow_week_acceptance --input data/p2/reports/week_messages_20261012_16.json --expectations data/p2/reports/week_workflow_expectations_short_calls_20261020.json
Start-Process ".\data\p2\reports\workflow_replay\index.html"
```

Success: unittest OK; fixed acceptance pass; WEEK_SEQUENCE_CHECK_PASSED with no
halts and all160 reviewed expectations passed. Fake quotes/receipts/broker calls
are software checks, not market fills or profitability. Retention errors mean
this saved historical input is no longer eligible; do not backdate timestamps.
A rejected invalid provider contract retains provisional protection; the bot must
not silently move a BUY stop above entry or guess a mistyped pending-order type.


## Latest October 20: equity tiers and provider-stop revision

The owner has approved equity tiers and temporary SL20/TP1 5/TP2 10 price
distances. Implementation is separate from activation: the inspected running
controller still uses legacy0.02/USD50 settings. See [p2_equity_sizing.md](p2_equity_sizing.md)
for the exact table, stopped/flat migration, start/status/stop commands and limits.
Later details may widen provisional stops after account-wide risk/funding checks.
The older blanket prohibition and fixed-sizing descriptions below describe the
previous release. No agent start/stop/orders or migration occurred.


October 20, 2026. Phase 2.3a–f extension requested by the owner.

## Behaviour

An explicit `OPEN GOLD BUY/BUYS/SELL/SELLS` can now open two protected market
allocations immediately. It does not need a full provider envelope to pass the
first-message gate. `OPEN EXTRA GOLD BUYS/SELLS` opens a linked additional pair
only when one eligible owned parent is resolved (a reply takes precedence).
Unknown direction, an ambiguous parent, recursive extras and excess capacity
are rejected. Size annotations do not multiply the approved volume.

The current approved settings remain **0.02 lot per target**, **0.04 per signal**,
**two groups**, and **USD50 aggregate gross risk**. No approval, `.env`, secret,
broker/account choice or risk setting was changed by this implementation.

Provisional protection policy `PROVISIONAL_ENTRY_1`:

1. Per-group provisional budget = approved aggregate cap / allowed group count.
   Current values give USD25 including the existing USD1 cost buffer.
2. Price distance = `(budget - cost buffer) / (contract size * lot * 2) -
   slippage buffer`. Round the stop towards entry to a supported tick.
3. Place SL at that distance from the current executable ask for BUY / bid for
   SELL, TP1 at one distance in the profit direction, TP2 at two distances.
4. Freeze these prices for the pair. The normal engine rechecks quote age,
   spread, distance from the frozen entry, lot step, protection, margin, native
   order checks and gross account reservations before sending.

For a 100-ounce contract and the current settings, this gives an approximately
5.90 price-unit stop distance, TP1 distance 5.90 and TP2 distance 11.80 (subject
to tick rounding). This is transparent temporary protection, **not a researched
optimal exit or a promise of profit**. The existing USD2 price-movement bound
still applies between the short call's frozen quote and actual submission.

Later full details are amendments, not another entry, when linked to an owned
provisional group. An explicit reply wins. Without a reply, exactly one
unconsumed compatible group and no intervening independent entry/call are
required. Details may arrive much later than the initial call, but the details
themselves must be received live and processed within the existing deadlines.
Their stated entry price is not used to re-enter or apply an entry-distance
rejection to an already-open position.

Both allocations are preflighted first. Each native modification sets its SL
and TP together. **Details cannot widen the original or current stop.** Invalid
broker geometry or increased risk retains the existing protection and records
the rejection. Missing details also leave protection intact; there is no
invented timeout close. Closed allocations are never reopened.

The detail message becomes an alias for the original trade identity, so later
replies to either message can close TP1/TP2 or amend protection. Two unlinked
groups awaiting details are ambiguous: the bot requires a usable reply rather
than guessing.

## Persistence and failures

The engine records the source revision and frozen provisional contract before
any submission. `native.provisional.json`, beside the native ledger, freezes
detail-to-group mappings and per-allocation outcomes before amendments. It is
private runtime data, not a config file. Do not delete it to retry.

Duplicate delivery and restart do not resend an entry or unfinished amendment.
If one amendment succeeds and the next fails, the report records a partial
result; the already-confirmed change is preserved. An uncertain send uses the
existing halt/reconciliation mechanism. A later fresh explicit instruction can
be processed after recovery; old commands are not automatically replayed.
Two MT5 orders/modifications cannot be made atomic.

## Owner commands

Open the repository in VS Code and select `venv\Scripts\python.exe`.
No install or `.env` edits are required. In a PowerShell terminal:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run status
```

**The agent did not start or stop trading. An already-running Python process
does not acquire this new entry handler automatically.**

When you choose to switch to this release, stop the old controller with Ctrl+C
in its trading terminal and wait for the prompt. Alternatively, from a second
terminal:

```powershell
python -m trading_app.services.p2_demo_run stop
python -m trading_app.services.p2_demo_run status
```

Wait until the controller has actually stopped before starting another instance.
Stopping the controller does not close positions or cancel broker pending orders.
If the saved status indicates a fault/halt, run read-only reconciliation:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Proceed only after `P2_DEMO_RESTART_CHECK_PASSED`; do not delete halt/ledger files.
This task did not run resume. When you choose to start execution, run **one**:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

This command can place DEMO orders. In a separate terminal, check:

```powershell
python -m trading_app.services.p2_demo_run status
```

Look for `provisional_entry_policy: PROVISIONAL_ENTRY_1`, a fresh advancing
heartbeat, connected state, and no `last_error`. A short call can produce
`PROVISIONAL_OPEN_PAIR`; later details can produce `PROVISIONAL_DETAILS_UPDATED`.
`P2_PROVISIONAL_DETAILS_AMBIGUOUS` means ownership could not be resolved;
`P2_MANAGEMENT_RISK_INCREASE` means the proposed stop would widen protection.
Broker rejections, quote problems and capacity limits still prevent execution.

For the account report and ongoing observation:

```powershell
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"
python -m trading_app.services.p2_demo_acceptance --current --watch
```

Run only one acceptance watcher. Ctrl+C in the watcher stops reporting, not
trading. Existing observation history is preserved; release-specific operational
review must include this new sequence rather than claiming old checks proved it.

## Tests and phase completion

Offline tests use invented messages, quotes, fake native positions and broker
responses. They exercise the actual controller/engine/management boundary.

```powershell
python -m unittest discover -s tests -p test_p2_provisional.py -v
python -m trading_app.services.p2_workflow_acceptance
python -m trading_app.services.p2_workflow_week_acceptance --input data/p2/reports/week_messages_20261012_16.json --expectations data/p2/reports/week_workflow_expectations_entry_exit_20261019.json
```

The week check requires those retained private artifacts; it does not download
messages, contact MT5 or place orders. It uses invented prices and cannot
establish historical P/L. Actual results: 178 affected regression tests passed during implementation;
after the final context-read optimisation, 56 focused tests (including all 21
new provisional cases) passed. Fixed matrix:126/126. Saved week:780 messages,
128/128 reviewed expectations,652 unlabelled,0 halted rows,4 fake entries and1
fake management call. Counts overlap. Both acceptance reports match current
source. No actual broker orders or market-outcome conclusions.

This extends 2.3a/b interpretation/linking, 2.3c/d protection updates, 2.3e EXTRA
concurrency and 2.3f integrated tests. Operational acceptance in 2.1–2.2 remains
the next demo step. Phase3 data quality and bounded Phase4 ML are separate
research tasks; phases5–6 remain conditional,7 hosting/API,8 multi-user and9
real-money release remain pending. No ML, real-money execution or P1 change was
introduced here.
