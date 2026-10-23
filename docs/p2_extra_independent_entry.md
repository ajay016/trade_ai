# Explicit EXTRA entries after skipped signals

## Behaviour

A fresh, self-contained `OPEN EXTRA GOLD BUY/SELL` instruction can create a new
pair even when the latest earlier signal was skipped, closed, or never existed
in this account. A uniquely resolved open parent still retains its existing
ADDON relationship. Without such a parent, the new pair is admitted as an
independent group and records `INDEPENDENT_EXTRA` in its provisional provenance.

Later details update this new pair through its own source identity and reply
aliases. Closing TP1, moving the runner SL to entry, closing TP2, and numeric
SL/TP updates continue to use owned allocation identities. A skipped signal's
reply cannot close the older surviving group or the new EXTRA group.

This fallback applies to an explicit unscoped OPEN, not a vague extra-position
remark, an unknown/invalid explicit reply, or a hedge with no parent. Ownership,
approval, freshness, geometry, margin, equity sizing, stop policy and group-count
checks remain in force. Changed source context and uncertain submissions remain
blocked. Valid linked-child limits remain unchanged. Duplicate delivery or a lost
acknowledgement never authorizes resending an order.

## Files and phase

- `src/trading_app/p2/demo/provisional.py`: `entry_lineage` separates independent
  entry eligibility from existing-position management binding.
- `tests/test_p2_entry_linking.py`: skipped calls, consecutive EXTRA, later details,
  wrong targets, duplicate replay and uncertain sends.
- `tests/test_p2_controller_stream.py`: full async receive-loop/supervisor sequence.
- `tests/test_p2_provisional.py`: first EXTRA can open without an existing parent.
- `tests/test_p2_equity_stop.py`: equity sizing and the approved equity/cap policy
  remain applied to the independent EXTRA and its later details.

This is Phase 2.3b/c/f execution/linking maintenance. Phase 2.1-2.2 ten-trading-day
operational acceptance remains separate. Existing Phase 3/4 ML research and the
reserved holdout schedule are unchanged; models do not execute these entries.

## Run tests

Open this repository in VS Code, select `venv/Scripts/python.exe`, and use a
separate PowerShell terminal. These tests use temporary ledgers and fake external
adapters; they do not stop the controller or send real/demo broker orders.

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest discover -s tests -p "test_p2_entry_linking.py" -v
python -m unittest discover -s tests -p "test_p2_controller_stream.py" -v
python -m unittest discover -s tests -p "test_p2_provisional.py" -v
python -m unittest discover -s tests -p "test_p2_equity_stop.py" -v
```

Success is `OK` with zero failures/errors. The stream suite also tests reconnect,
consecutive signals, failures and management while another group remains open.

## Verification results

243 tests passed across controller, provisional/linked entries, management binding,
reservations, quote retry, reliability and equity-policy suites. The primary run
had 204 passing tests plus one invalid module name in the test command; running
the correct concurrency module with the additional risk regressions passed all
39 tests. A new fixture initially used the wrong provider syntax; it was corrected
to reproduce a parsed, rejected entry and then passed. Windows sandbox socketpair
restrictions blocked asyncio setup, so the offline stream suite ran outside that
sandbox with fake external adapters. No MT5 order test was run.

A local replay of 16 saved NEW messages also passed: the skipped full signal
remained skipped, and the later standalone EXTRA opened a separate pair. That
replay uses recorded text/order/publication intervals and quote observations,
but invented fills/account state, a shifted calendar and an injected earlier
quote rejection. It is not a profitability backtest or proof of live fills.
Private channel data and the replay artifact remain under ignored `data/p2/`.

## Activation and limits

**Implemented on disk; the existing running controller has NOT been restarted.**
It keeps its previously loaded code. This change takes effect on an operator's
next deliberate restart; it does not hot-reload or replay old rejected signals.
The operator's start/stop/recovery commands remain in
[p2_project_start_commands.md](p2_project_start_commands.md).

Read-only status, while the current controller stays running:

```powershell
python -m trading_app.services.p2_demo_run status
```

No `.env.example`, saved approval, lot schedule, stop policy or risk-setting
migration is required. Tests establish these covered behaviours, not an error-free
system or a guarantee every channel instruction will execute. The separately
observed provisional precheck quote-aging gap is addressed by the subsequent
[stale-quote recovery repair](p2_stale_quote_retry.md); that repair also requires
an operator-controlled restart to become active.
