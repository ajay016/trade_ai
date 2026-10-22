# P2 equity-based provider SL selection

Owner-approved on October 22, 2026. This supersedes SL20/skip30 for the next
configured demo run. It is Phase 2.3c/f policy and execution maintenance, not ML.

## Behavior

- `EQUITY90_SL32_V1`: keep the channel SL when the projected loss across both
  allocations of that signal is at most 90% of current equity. Otherwise cap
  loss-side distance to 32 price units from entry, rounding toward entry to a
  valid broker tick. Never widen an already shorter SL to 32.
- The old rejection at 30 units is removed for this policy. The legacy policy
  remains versioned so old approvals, requests and tests retain their meaning.
- Market entries use executable entry, current broker contract size and frozen
  equity-tier volume for two allocations. Existing slippage/cost buffers remain.
  LIMIT entries use the pending entry price. Native broker funding/order checks
  still apply. A capped stop is not a guarantee that a trade can be funded.
- Management uses native profit calculation with the actual fills and volumes
  of the linked signal's still-open allocations. Closed allocations contribute
  no remaining stop exposure. Another overlapping signal is not added to this
  per-signal percentage. Existing aggregate funding and group limits remain.
- Later details and numeric SL updates may widen the temporary/original stop
  under this new selection rule. SL-to-entry still works and does not move an
  already better stop backwards. TP-only changes do not reapply an obsolete
  original-SL widening veto. Already-matching SL/TP is recorded as
  `ALREADY_PROTECTED` without a native amendment.
- Short OPEN/EXTRA calls still start with temporary SL20 / TP1 5 / TP2 10.
  Equity lot tiers, two active groups, linking, timing and spread limits stay
  unchanged. No double-size rule or live-money feature is added.

On $400 equity the threshold is $360 across the pair. With two 0.02-lot
allocations and a 100-unit gold contract, a 40-unit SL has about $160 combined
loss before buffers and stays at the channel level. A 100-unit SL has about
$400 loss and falls back to 32 units (about $128 before buffers). The 32-unit
fallback is a distance rule, not an additional percentage-loss guarantee.

## Commands

Open this repository in VS Code, select `venv\Scripts\python.exe` as the Python
interpreter, and open a PowerShell terminal. Existing Exness/ICMarkets `.env`
presets are unchanged. Do not put secrets in these commands.

```powershell
.\venv\Scripts\Activate.ps1

# Status is read-only.
python -m trading_app.services.p2_demo_run status

# Cooperative stop. Wait for STOPPED before configuration or restart.
# Does not close positions or cancel broker orders.
python -m trading_app.services.p2_demo_run stop
python -m trading_app.services.p2_demo_run status

# ONE-TIME approved configuration; not a daily startup command.
# Never submits orders or clears a saved halt. Preserves owned open exposure.
python -m trading_app.services.p2_demo_workflow configure-approved --max-groups 2 --lots-per-allocation EQUITY_TIERS_V1 --stop-policy EQUITY90_SL32_V1 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Start only when you choose. Runs continuously until stopped.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

In a second terminal use `status`. Look for a fresh heartbeat, connected state,
`orders_enabled: true`, no `last_error`, and `stop_policy: EQUITY90_SL32_V1`.
The status of an old stopped run can still show its old policy: the account
report separately shows configured next-run settings.

If startup reports a **saved halt**, inspect status first. Do not delete files.
The existing recovery command is read-only and requires a flat, reconciled
account; it does not close positions to force recovery:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Only after P2_DEMO_RESTART_CHECK_PASSED, run the start command above.

# Refresh local report.
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"

# Fake-broker tests: policy boundaries, whole sequences, retries and pending orders.
python -m unittest discover -s tests -p test_p2_equity_stop.py -v
# Settings migration, immutable history and crash rollback.
python -m unittest discover -s tests -p test_p2_settings_migration.py -v
```

Migration success is `P2_SETTINGS_APPLIED` or `P2_SETTINGS_ALREADY_APPLIED`,
with zero orders. An uncertain/unowned position or unresolved management send
blocks migration; it never guesses or drops the ledger. A signed transaction
preserves backups and prevents startup with partially changed settings. Its
rollback is automatic on the next configuration attempt. A checked owned-open
snapshot permits only this policy change with unchanged equity-tier sizing;
it is not permission to clear a halt or resume an uncertain execution.

## Files and remaining work

`equity_stop.py` selects and audits the policy; `engine.py`, `provisional.py` and
`management_execution.py` apply it to entry/details/management. `native_groups.py`
keeps changing equity observations out of immutable request identity while
binding actual SL/provider intent. `settings_migration.py` and
`recovery_inspection.py` publish settings without broker orders, preserving
requests and positions. `p2_demo_workflow.py` exposes the explicit configuration
command. Controller/account reports identify the active or next-run policy.

Tests demonstrate software behavior using fake brokers, not profitability or
universal crash freedom. Operational Phase 2.1–2.2 still needs the ten active
trading days. Remaining message-linking/conditional entry-stop cases require
their own evidence-based repair. Phase 3.2's next ML task remains the frozen
experiment protocol, followed by bounded Phase 4 models; no model sends orders.
MetaApi migration remains after operational acceptance and has separate tests.

Validation: 229 focused regression tests passed across the policy/lifecycle/migration and linking suites. This includes 29 new-policy tests and the existing legacy regressions; repeated runs are not added to this total. The source-matched acceptance matrix and saved-week replay are additionally required before publishing settings.

The acceptance refresh exposed an invalid-price/corrected-signal reference defect: a newer rejected contract did not always block unscoped management from targeting an older trade. The entry-context barrier now includes that rejected contract; the existing wrong-target test and the surrounding69-test linking suite pass. Stale matrix references were aligned with already-approved latest-entry linking, and four private around-entry expectations were reviewed against the owner-approved actual-fill-or-better behavior.

Runtime-test and local activation results are recorded in the current handoff.
Private account/channel evidence remains local and is excluded from Git.

## Final verification

- 229 focused tests passed. Acceptance matrix170/170 passed; these sets overlap.
- Saved-week780-message fake-execution replay:zero halts,160/160 reviewed labels
  passed;620 messages remain unlabelled. This checks execution plumbing with
  invented receipt timing/quotes, not market profitability or 780 accurate trades.
- Read-only MT5 reconciliation passed; policy migration returned
  `P2_SETTINGS_APPLIED`, orders sent0. Only the stop-policy setting changed.
  Signed bindings were verified. No saved halt, no open/pending broker exposure
  at the check. Controller remains stopped for the owner's manual start.
- Account report refreshed; compare its next-run policy with the historical
  last-run policy. No .env changes. Existing broker presets preserved.

**The new policy is configured for demo trading; trading is NOT running.**
The ten-day operational acceptance and the separate ML work remain unfinished.
