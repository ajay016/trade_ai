# Native demo adapter and broker reconciliation - 18 September 2026

The native Exness demo adapter is implemented and tested with invented MT5
responses. It is **disarmed**. There is no submission/activation CLI and no native
order was sent during development. Only the fake module exercised the send path.

## Settled owner choices and unresolved limits

Keep the intended starting balance at **$100**, not $500 or $5,000. Open two
separate **0.01-lot** trades at entry, **0.02 total**: TP1 for the first and TP2
for the second. Both use the original provider SL; do not move the second SL to
entry after TP1. Neither the balance nor the volume agreement approves a dollar
loss budget. The saved draft stays **$50 combined estimated risk / $100 loss
budget**, unapproved. It would reject a $30 gold-price stop distance at 0.02 total
(approximately $60 before extra costs). No speculative higher risk limit was set.

The adapter requires a $100 starting ledger balance before any armed submission.
Inspection never changes the terminal balance or creates an execution ledger.
An actual $100 balance has not been verified in this turn because MT5 connection
failed. No .env changes are needed; ICMarkets and commented Exness blocks remain.

## Important files and behavior

- `p2/demo/native_broker.py`: `NativeBroker` implements the engine's snapshot,
  check, submit and evidence boundary. It requires Exness USD demo identity,
  hedging, terminal permissions, fresh prices/instructions, correct lots/stops,
  combined margin/risk and no foreign exposure. `DemoPermit` binds settings,
  opaque account identity, expiry, owner approval and fresh-shadow assertion.
  This is a library contract; a durable trusted approval issuer is not implemented.
- `submit()` verifies the engine's durable intent and writes a second per-account
  attempt BEFORE the one native send. Any prior attempt, including a lost response,
  prevents resending. Native sends exist only in this explicit adapter; recorder,
  parser and shadow modules remain unable to send orders. The AST boundary test
  was narrowed only for this module, not removed.
- `evidence()` resolves the returned ORDER ticket to an entry deal, then uses
  the stable POSITION identifier to verify current volume and original SL/TP or
  exact closed volume from exit deals. Position tickets need not equal identifiers.
  A successful return code or an absent position alone never proves protection or
  closure. Multiple entry deals, partial volume, missing history and unsupported
  close types remain UNKNOWN and require review, rather than guessed completion.
- `snapshot()` enforces a persistent ledger loss budget: the greater of decline
  from initial equity and accumulated negative per-leg realized net results plus
  negative floating position results. Known deal net includes signed profit,
  commission, swap and fees. It recomputes by unique deal IDs, not cumulative
  re-addition on every poll. Other balance changes/deposits/withdrawals are blocked
  for review; restarting cannot reset the budget. There is no daily reset.
  This first version deliberately blocks on unexplained balance adjustments or
  separately posted charges instead of treating them as zero.
- Opaque account binding uses a private identity key, server and login in memory;
  no account login/name is serialized. Recreating a lost ledger creates a new epoch
  and cannot match an existing engine's binding. Future accounts need isolated
  keys, workers, ledgers and approvals; there is no multi-user execution yet.
- `p2/demo/engine.py`: carries instruction expiry into durable requests and gives
  the adapter both allocation plans before each native check. Existing intent,
  stop switch, one-pair, partial-failure and no-resend controls remain in force.
- `services/p2_demo_account.py`: read-only `inspect`/`status`, bounded worker and
  shared demo/quote locks. Without an execution ledger it reads current account
  facts only, with no deal-history search. With a ledger it reconciles recorded
  order/position IDs and engine state, without sending any replacement order.
- `services/p2_account_report.py`: page includes last account inspection, observed
  balance versus the selected $100 start, and tracked profit/commission/fee/swap/net
  fields. No broker evidence means unavailable, not zero. Service charge remains
  unconfigured. Old saved shadow/proposal capability flags describe their older
  generation; current adapter capability is explicitly in the new account report.

Future private runtime locations: `.secrets/p2/owner_demo.key`,
`data/p2/demo/owner_demo/native.json`, and `engine.json` in that same directory.
Native journals contain requested/actual broker trade data and hashed signal
references, never Telegram message text. This slice creates no real execution
ledger or identity key. They are not templates to copy between users or delete
to clear a halt. Loss budget/approval changes require a reviewed transition.

## Tests and actual runs

- Full P2 regression suite: **475 tests passed in 39.600 seconds**.
- Final read-only inspection was connected to engine reconciliation and an
  integration test added: **21 native-adapter tests passed in 4.141 seconds**.
- Report tests passed; one new test checks native cost labels/private-field
  exclusion. Native test cases cover BUY/SELL, actual request protections, stable
  identifier mapping, both closes, signed costs, restart loss accounting, absent
  history, duplicate deals, partial fills, second-leg rejection, unprotected
  fills, lost replies/no resend, wrong account, real/netting accounts, disabled or
  expired permits, missing shadow approval, $100 starting-balance enforcement,
  stop switch, ledger replacement, and read-only scoped inspection.
- Actual `p2_demo_account inspect` attempted twice (including outside sandbox):
  both returned `P2_MT5_CONNECTION_FAILED`, zero orders. The saved
  `data/p2/reports/demo_account.json` was inspected. Owner was asked to restart MT5.
- Local HTML regenerated. It reports the failed inspection and unavailable live
  account results; historical strategy findings are unchanged. Tests establish
  software behavior, not broker acceptance, live fills or profitability.

## Commands NOW

Open this repository in VS Code; select `venv\Scripts\python.exe`.
Keep credentials in MT5/ignored local files, never paste them into chat.

```powershell
.\venv\Scripts\Activate.ps1

# ALREADY attempted twice; retry only after MT5 connection is restored.
# This checks/reconciles only. It cannot submit an order.
python -m trading_app.services.p2_demo_account inspect --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"

# Read the last saved inspection without connecting.
python -m trading_app.services.p2_demo_account status

# ALREADY regenerated. Repeat after inspecting to update the saved page.
python -m trading_app.services.p2_account_report
Start-Process ".\data\p2\reports\account\index.html"

# Optional fresh-signal rehearsal; NOT started this turn.
# Run instead of other recorder/capture/inspection writers, not concurrently.
python -m trading_app.services.p2_demo_shadow run --seconds 3600 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
python -m trading_app.services.p2_demo_shadow status

# ALREADY passed: native adapter (21 tests); report (covered by full suite).
python -m unittest discover -s tests -p "test_p2_native_broker.py" -q
python -m unittest discover -s tests -p "test_p2_account_report.py" -q
# Full suite ALREADY passed before the final inspection integration/test.
python -m unittest discover -s tests -p "test_p2*.py" -q
```

Inspection success is `P2_DEMO_ACCOUNT_INSPECTED`, demo/hedging/connected true,
and `orders_sent_this_command=0`. `balance_matches_requested_start` reports whether
MT5 actually holds $100; the command does not top up or alter funds. Unknown
history, unexplained balance movements, changed identity or settings stop the
adapter. `P2_ALREADY_RUNNING` means another collector owns the lock; do not delete
lock files. No process remains running after either failed inspection.

## Remaining to first demo order

1. Finish the foreground execution controller: issue/load durable per-account
   owner consent, validate retained fresh-shadow evidence against the exact
   settings, feed only fresh allowed signals into Engine and poll reconciliation
   while positions remain. Add no blind restart/retry or implicit consent.
2. Complete a fresh eligible signal rehearsal; finalize the unresolved combined
   risk/loss limits for the selected $100 account. Present the resulting exact
   settings and approval command together. No abstract plan approval is requested.
3. After explicit activation, inspect the next eligible signal's actual demo
   entries and server-side SL/TP. Unexpected/unprotected exposure requires prompt
   operator review; this adapter intentionally has no automatic close/rollback.

No real-money execution, extra history study, ML, multi-account service, billing
or VPS deployment occurred. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

Official native semantics checked:
[order_send](https://www.mql5.com/en/docs/python_metatrader5/mt5ordersend_py),
[history_deals_get](https://www.mql5.com/en/docs/python_metatrader5/mt5historydealsget_py),
[position identifiers](https://www.mql5.com/en/docs/constants/tradingconstants/positionproperties).
