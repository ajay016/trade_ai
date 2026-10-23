# Recovery with existing owned trades

The saved October 23 startup failure had two steps: `run` refused a persisted
account-movement halt, and the operator's `resume` failed because the account
still held positions. The old recovery implementation required a completely flat
account, leaving valid trades without channel management until manually closed.

`recover_halt` now delegates to `recover_owned_exposure` when exposure exists.
It verifies account binding, broker evidence, exact engine/native request
identity and statuses, protection, full ledger coverage and group reservations.
Both open positions and pending orders can survive recovery, including a pending
pair with one allocation already filled. It does not fill a missing allocation,
change SL/TP, cancel an order, change sizing or start a trading process.

Unowned exposure without the explicit manual-coexistence policy, mismatched requests,
unknown fills, missing bot protection,
unconfirmed management and unfinished replacement transactions still block.
Verified one-leg states are preserved; unexplained incomplete pairs remain blocked.
The existing flat-account reconciliation path is unchanged. Audit evidence is
saved before the durable halt is cleared; the broker remains disarmed.

This repairs Phase 2.3e/f startup/recovery. Ten-day operational acceptance and
the separate ML/holdout work are unchanged. No risk settings or `.env` broker
presets need migration. The fix does not remove the account-movement audit rule.

## Commands

Open the repository in VS Code and select `venv/Scripts/python.exe`. With MT5
connected to the approved demo account and the old controller stopped:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Only after `P2_DEMO_RESTART_CHECK_PASSED`, start it yourself:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

In another terminal, `python -m trading_app.services.p2_demo_run status` should
show an advancing heartbeat and no `last_error`. A `READY_TO_START` state following
resume means recovery passed but automation has not started. Full lifecycle
instructions are in [p2_project_start_commands.md](p2_project_start_commands.md).

## Tests

```powershell
python -m unittest discover -s tests -p "test_p2_open_recovery.py" -v
python -m unittest discover -s tests -p "test_p2_demo_continuous.py" -v
python -m unittest discover -s tests -p "test_p2_recovery_inspection.py" -v
```

Success is `OK`. The new tests preserve overlapping pairs through recovery, then
exercise TP1 close/SL-to-entry, TP2 close and the next signal; verify idempotence;
preserve pending orders and partial activation; and reject unsafe ownership,
request, protection, management and replacement cases. All use fake external
adapters and temporary ledgers. They do not connect to MT5 or start the user's
controller. Local test logs and any real recovery audit remain private.

## Verification outcome

157 regression tests passed; after the final adjustment, all 10 focused tests
passed. A previous stale-quote test expectation was updated to reflect bounded
retry ending at the unchanged message deadline. Actual no-order recovery reached
the broker but remains blocked by RECOVERY_UNOWNED_EXPOSURE. Open positions
outside the bot ledger need resolution; no positions were adopted, modified or
closed, no risk settings changed, and trading was not started. This repair does
not claim the current account is ready to run.

Update: [manual coexistence](p2_manual_trade_coexistence.md) supports the owner-confirmed
manual positions without adopting their ownership. The historical unowned-exposure
block described above is superseded after that policy is saved and recovery passes.
