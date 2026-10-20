# P2 stop-distance policy — 20 October 2026

The owner requested and confirmed implementation of these price-unit boundaries:

| Channel SL distance | New entry |
|---|---|
| Up to and including 20 | Keep the channel SL |
| Greater than 20 and less than 30 | Cap SL to 20 |
| 30 or greater | Reject with `P2_STOP_DISTANCE_30_OR_MORE` |

Policy identifier: `SL20_SKIP30_V1`. This replaces the earlier provider-stop
policy for the next approved equity-sizing migration. It has no fixed USD50
risk cap. Equity tiers, two allocations, two-group capacity, broker funding,
spread, entry-distance and ownership checks remain. TP1 and TP2 are unchanged.
Temporary OPEN calls still use SL20, TP1 5 and TP2 10 price units.

Before a market fill exists, distance uses the executable ask for BUY or bid for
SELL; limit entries use the requested limit price. Actual fills can differ through
slippage. Later linked details and numeric SL updates use the actual filled entry.
Broker tick rounding moves a capped stop toward entry. This is a price-distance
rule, not a guarantee of an exact cash loss or execution at the requested price.

Oversized later details do not close an already open trade or remove its existing
protection: the whole detail batch is rejected before any amendment. Valid details
update those same owned positions. Move-SL-to-entry and profit-side SL management
remain available. Other existing management/funding guards still apply.

## Expired-source repair

The live ledger contained three verified expired LIMIT allocations from September.
The binder previously exempted only CLOSED allocations from requiring retained
source messages. Once expired orders' Telegram source aged out, unrelated new
short-call processing could fail with `P2_BINDING_SOURCE_UNAVAILABLE`.

`workflow_binding.finished` also exempts verified EXPIRED/CANCELED limits with the
exact client identity. Unverified or unresolved history remains blocking.
This does not delete ledger entries or guess which open trade a message targets.

## Files

- `src/trading_app/p2/demo/stop_distance.py`: decimal boundary selection and audit.
- `engine.py`: apply policy to both allocations; LIMIT planning reuses this path.
- `provisional.py`: filled-entry detail batch transformation before any send.
- `management_execution.py`: numeric SL cap; existing break-even path retained.
- `equity_sizing.py`: distinguish signed price policies from legacy dollar limits.
- `settings_migration.py`: publish the new policy through stopped/flat reconciliation.
- `controller.py`, `services/p2_account_report.py`: expose the actual policy.
- `workflow_binding.py`: terminal limit evidence no longer needs expired source text.
- `tests/test_p2_stop_distance.py`: boundaries, limits, details, restart and exits.
- `tests/test_p2_workflow_binding.py`: verified expiry and unresolved-history cases.
- `tests/test_p2_equity_sizing.py`: migration preserves history/halt and new policy.

## Commands

Open this repository in VS Code and select `venv\Scripts\python.exe`.
No `.env` changes, new interpreter or install is required.

```powershell
.\venv\Scripts\Activate.ps1

# Read saved status; a STOPPED result means no collection/execution is running.
python -m trading_app.services.p2_demo_run status

# Stop a running controller from a second terminal; wait for its terminal to exit.
python -m trading_app.services.p2_demo_run stop

# One-time saved-policy migration: STOPPED + broker-verified flat account required.
# This command sends no orders and does not start the controller.
python -m trading_app.services.p2_demo_workflow configure-approved --lots-per-allocation EQUITY_TIERS_V1 --max-groups 2 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Only if a saved halt exists: read-only reconciliation, no new orders.
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Start ONE controller. This command can place demo orders.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Migration success is `P2_SETTINGS_APPLIED` or `P2_SETTINGS_ALREADY_APPLIED`.
Recovery success is `P2_DEMO_RESTART_CHECK_PASSED`. Do not delete halts/ledgers.
After starting, check status in another activated terminal. Require an advancing
heartbeat, no error, `stop_policy=SL20_SKIP30_V1`,
`max_combined_risk_usd=SL20_SKIP30_V1` and `lots_per_allocation=EQUITY_TIERS_V1`.
The monetary-field name is retained for signed settings compatibility; its value
is a versioned policy identifier, not a dollar amount.

```powershell
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"

# Offline tests: fake broker only, no Telegram/MT5 orders.
python -m unittest discover -s tests -p test_p2_stop_distance.py -v
python -m unittest discover -s tests -p test_p2_workflow_binding.py -v
```

Ctrl+C or `stop` ends the controller, not broker positions/pending orders.
An already running old process cannot load the new code or signed policy.

## Plan placement and limits

This repairs Phase2.3b source binding, updates2.3c/e stop execution, and tests2.3f.
It does not complete ten-active-day operational acceptance (2.1–2.2), prove profit,
or guarantee that every message will be executable. Phase3 data/protocol work,
bounded model experiments and subsequent model shadow/demo remain separate.
P1's saved research direction is unchanged.

## Verification and activation record

The final affected-module regression run passed **166 tests**. The source-bound
`workflow-acceptance-10` matrix passed **161/161** cases (counts overlap).
This uses fake brokers with native networking forbidden; it proves software
behavior for those cases, not profitability or universal channel comprehension.
Initial test iterations exposed two fixture mistakes (a source-changing duplicate
and a mock missing account-binding fields); both were corrected. A matrix attempt
also failed while checks overlapped; the isolated rerun passed.

The owner explicitly authorized stopping the controller and applying settings,
then leaving it stopped. The stop command was run and STOPPED status inspected.
The retained-week replay passed: **780 messages, 160/160 reviewed expectations,
620 unlabelled, zero halts**. Unlabelled messages are not an accuracy verdict.
The first replay correctly failed after test-source edits; the final unchanged
source replay passed. Final source digest:
`b2b3af20ff729ab2e2ca9659040fb095dbb828e56b33675f830e1e9e1cf3d284`.

**APPLIED at 18:36 Dhaka, October20; CONTROLLER LEFT STOPPED.**
The sandbox MT5 inspection timed out; the authorized migration outside the sandbox
succeeded with `P2_SETTINGS_APPLIED`, `EQUITY_TIERS_V1`, `SL20_SKIP30_V1`, max2groups.
Read-only MT5 reconciliation reported USD438.55 equity/balance, zero positions,
zero pending orders,20 historical attempts, and restart check would pass.
No orders sent. No halt was present or cleared.

Post-migration inspection verified matching signed settings, engine, native and
concurrency bindings. All20 historical request records remained exactly unchanged.
The account report was regenerated. Its "last run" fields describe the stopped
old process; "configured ... next run" reflects the new saved policy.

**Already run: stop, migration, verification, tests, account report. Do not repeat
migration.** To start now, keep the approved MT5 demo connected and run only:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Then use the status command in a second terminal. Resume is only needed if a new
saved halt appears later. Starting and evaluating the next fresh signal remain
operator actions; no controller was started by this implementation.
