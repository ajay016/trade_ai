# P2 cumulative-loss restriction removed — 15 October 2026

The owner explicitly instructed removal after four live VIP signals were rejected
on October 15 despite a USD423.83 account balance. The old USD100 lifetime allowance
had USD88.94 consumed; this left only USD11.06 for planned new risk. That allowance
was independent of account balance and did not renew after profitable trades or
restart. It is now removed from P2 demo runtime, not reset or increased.

## What changed

- `src/trading_app/p2/demo/engine.py`: rehearsal/market planning and second-leg
  rechecks no longer add historical losses to new pair risk. `loss_limit_usd`
  remains a legacy schema field solely to preserve existing signed settings,
  approvals and immutable ledger digests. It is not an active execution limit.
- `native_checks.py`, `native_broker.py`, `pending.py` in the same directory:
  remove cumulative-loss gating from broker-calculated risk and pending orders.
  Pair risk is still checked before each native submission.
- `run_control.py`: read-only halt recovery no longer rejects a solvent, flat,
  reconciled account merely because historical losses reached USD100.
- `controller.py`: version `signal-risk-4`, explicit removed-gate status and a
  reporting-only label for historical loss accounting. Realized losses, account
  movements and evidence remain recorded and reconciled.
- `src/trading_app/services/p2_account_report.py`: distinguishes the policy installed
  for the next run from the policy reported by the currently/previously running
  controller. An old process is not mislabelled as updated.

Unchanged: USD50 combined risk cap per signal, 0.01 lot per allocation, two
allocations, stop-cap policy, spread/entry-distance/quote-age checks, broker stop
rules, margin/reservation/exposure checks, approved replacement and management
policies, account binding, protection, duplicate prevention and uncertain-fill
halts. No daily/weekly loss rule was substituted. This removal can permit losses
on successive signals exceeding USD100; it does not make risk unlimited on each
signal and does not establish profitability. It is an owner-directed P2 demo
policy change; it does not change P1 or approve live-money deployment.

Historical saved reports were not rewritten. The explicit funded-research
simulator's old cumulative-budget scenarios remain historical experiments and
are not the current demo policy. Any new comparison must identify its policy.

## Verification and execution boundary

New tests cover rehearsal and both native-shaped allocations at USD88.94 of
historical losses; pending orders at USD1000 historical losses; real fake-ledger
losses over USD100 followed by read-only recovery, restart and another signal;
and reporting of old versus new running versions. Existing margin, risk,
exposure, unknown-fill and management tests remain. The initial test fixture
incorrectly used a depleted account, then compared unreconciled evidence; those
fixture mistakes were corrected. The focused four-test suite passed.

The final affected suite passed all 302 tests in 53.381 seconds.
These are offline fake-broker tests; no MT5 connection/order, controller stop,
restart or recovery was performed in this implementation. Existing ledgers,
approvals and halt files were not deleted or reset. No .env edits or new packages.
Both ICMarkets and Exness blocks in .env.example are preserved.

## Load the new policy in VS Code

Select the existing `venv\Scripts\python.exe` interpreter. In the running trading
terminal press Ctrl+C once and wait for its prompt. It does not close trades or
cancel pending orders. Do not open a second trading controller.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Keep that terminal open. In a second activated terminal:

```powershell
python -m trading_app.services.p2_demo_run status
```

Success means a fresh heartbeat with `controller_version: signal-risk-4` and
`cumulative_loss_gate: REMOVED_BY_OWNER`. `loss_used_usd` remains historical
accounting, not an available entry allowance. If the existing fresh rehearsal
proof is absent, the first qualifying fresh signal still rehearses without
orders; subsequent eligible fresh signals may execute. No old rejected signals
are retroactively executed. This change alone cannot guarantee every signal is
tradable under remaining checks.

If startup reports an actual saved halt, run this separately, then start only
after `P2_DEMO_RESTART_CHECK_PASSED`:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Graceful stop from the second terminal (does not close/cancel exposure):

```powershell
python -m trading_app.services.p2_demo_run stop
```

Optional offline tests, already run by the agent:

```powershell
python -m unittest discover -s tests -p "test_p2_loss_gate_removal.py"
python -m unittest discover -s tests -p "test_p2_demo.py"
python -m unittest discover -s tests -p "test_p2_pending_native.py"
```

Expected `OK`; these use invented accounts and no real orders. Full ongoing
start/stop/recovery instructions: `docs/p2_demo_operator_guide.md`.

## Plan placement

Phase 2.3 execution-policy correction and 2.1–2.2 status/reporting update.
Next: operator restarts once, confirms the loaded version and records fresh demo
outcomes. Operational acceptance remains pending; Phase 3 data and later ML work
are unchanged. No model was trained and no new trading outcome was produced.
