# Manual and automated demo trades together

The owner confirmed that the unrelated positions were opened manually after a
controller crash, and authorized observing their exposure without managing them.
They did not cause the earlier crash. They exposed a separate recovery limitation:
all positions outside the execution ledger were treated as unknown exposure.

## Implemented

- Account-bound `OBSERVE_MANUAL_TRADES_V1` approval, saved without changing risk
  settings, sending orders or starting the controller.
- Manual MT5 positions and pending orders (magic zero, no bot identity/comment)
  contribute gross stop risk and margin to the existing funding checks. Opposite
  trades do not cancel each other's risk. Open margin is already reflected in
  broker free margin; pending margin is reserved conservatively.
- Manual risk also participates in the existing equity90/SL32 stop decision.
  Lot tiers, stop rules and the approved automated group limit are unchanged.
  Manual positions do not consume automated signal-group slots.
- Exact bot ownership remains mandatory for all close, SL/TP and cancellation
  actions. Manual tickets are never adopted into the execution ledger.
- Read-only recovery preserves verified bot and manual positions/pending orders.
- Verified manual trade profit/loss reconciles during a run. Deposits, withdrawals,
  other-EA events, missing history and unexplained balance changes retain review
  checks. A failed bot confirmation cannot be reclassified as a manual trade.
- Status includes `manual_exposure`, including risk, margin, counts via ticket
  lists and `risk_known`. Missing manual SL or unavailable risk calculation blocks
  new entries; owned closes and risk-reducing stop management remain available.
- Funding is checked again after broker order checking, before an order is sent.
  Proven unsent funding failures do not become ambiguous order failures.

## Commands

Open this repository in VS Code and select `venv/Scripts/python.exe`.
The one-time command below is only for the explicitly authorized coexistence
policy, with the controller stopped. It does not connect to MT5.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_manual_trades
```

Success: `P2_MANUAL_COEXISTENCE_SAVED`, `orders_sent: 0`.
After a saved halt, with MT5 connected to the approved demo account:

```powershell
python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Only after `P2_DEMO_RESTART_CHECK_PASSED`, the owner can start:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

In another terminal:

```powershell
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_run stop
```

Use `status` to check an advancing heartbeat and no error. Use `stop` only when
you intend to stop automation, then wait for its terminal to return to the prompt.
Stopping does not close any position. Full short instructions:
[p2_project_start_commands.md](p2_project_start_commands.md).

## Tests and limits

```powershell
python -m unittest discover -s tests -p "test_p2_manual_exposure.py" -v
python -m unittest discover -s tests -p "test_p2_open_recovery.py" -v
python -m unittest discover -s tests -p "test_p2_controller_stream.py" -v
```

`OK` means the synthetic tests passed. They exercise consecutive/overlapping
entries, later details, closes, SL-to-entry, recovery, manual pending isolation,
funding rejection, missing protection, account-history changes and approval locks.
They do not establish that every future channel message or broker outage will
succeed. Uncertain bot submissions, unowned EA exposure and broken history still
block recovery. The manual stop-loss estimate is not a guaranteed maximum loss.

This is Phase 2.3e/f execution/recovery maintenance for the current approved
concurrent demo configuration. Ten-day operational acceptance is still separate.
Phase 3 ML research is unchanged; models do not manage these manual positions.
No `.env.example` change is needed; both broker examples are preserved.

## Verified outcome

225 regression tests passed. After stronger same-symbol isolation and a change
between allocation fills, all 28 focused tests passed. Actual policy enablement
sent zero orders. Actual read-only resume passed and cleared the halt; the
controller remains stopped/READY_TO_START. MT5 had no positions or pending orders
before that check and remained flat afterward. No real order was placed, closed
or modified. Existing settings and approval files were verified unchanged.
Open manual/bot coexistence is covered by synthetic tests; live acceptance remains.
