# Opposite signals while a trade is open — 18 September 2026

## Decision

**Do not enable unconditional automatic reversal on the evidence available.**
The owner's instruction was conditional: implement closing and switching if it is
a better policy. A targeted saved-data comparison is mixed and too small to
establish that. The current one-active-pair rule and original SL/TP remain.
No extra approval is needed to continue the already approved demo settings.

One active pair limits simultaneous exposure on the $100 demo and keeps ownership,
loss limits and recovery unambiguous. It is an operational limit, not a demonstrated
profit-maximizing strategy. Earlier per-signal historical results did not test a
full account portfolio with this overlap rule or with automatic reversal.

An opposite NEW signal is not automatically a CLOSE instruction for the old one.
Both can be separate setups with different targets/horizons. Current floating loss
alone does not establish that closing is better. On a hedging account, merely
sending an opposite order adds another position; existing positions require an
explicit closing operation. See [MetaTrader 5 position accounting documentation](https://www.metatrader5.com/en/terminal/help/trading/general_concept).

## Actual analysis performed

Used the existing frozen 139-signal cohort and saved Exness bid/ask pages. There
are 127 retained sources; the other 12 were not restored. No downloads, Telegram
connection, ML, broker order calls or live setting changes were made.

First screened consecutive retained snapshots, using edited time when present,
otherwise publication time. There were 99 adjacent pairs within five hours,
including 16 opposite-direction pairs. Replayed only those 16 earlier signals
under the existing $2 maximum entry deviation, 60-second additional source-time
delay, original SL, TP1/TP2 and 0.10 adverse slippage assumption:

- Seven earlier signals did not enter (five distance rejections, two unsupported).
- Five earlier pairs had already closed before the later signal's assumed arrival.
- Four earlier signals still had at least one allocation open.

For the four relevant cases, checked the later signal and compared keeping the
old trade against closing its remaining allocations at the new signal's first
actionable quote and entering the new pair. Previously closed allocations remain
in the total. BUY closures use bid minus slippage; SELL closures ask plus slippage.
An ineligible replacement is not permission to close the old trade.

| Case | Old trade if held | Replacement | Hold | Close plus replacement | Difference |
|---|---|---|---:|---:|---:|
| 1 | TP1 and TP2 | TP1 and TP2 | +2.7050 | +0.8470 | -1.8580 |
| 2 | SL before TP1 | TP1 and TP2 | -21.3600 | -1.8510 | +19.5090 |
| 3 | TP1 and TP2 | Rejected by $2 distance | +3.1400 | Not eligible | Not compared |
| 4 | TP1 and TP2 | TP1 and TP2 | +5.3350 | -6.4890 | -11.8240 |

**Units are equal-weight normalized gross price units, NOT account dollars.**
For the THREE eligible comparisons, holding totals -13.3200 and switching totals
-7.4930: switching improves the subtotal by +5.8270, but worsens two of three cases.
One avoided large loss drives the improvement. Arithmetic consistency was checked
independently: the three per-case differences sum to the subtotal difference.

This also explains why the new trade hitting both targets does not settle the
question: its gains may not recover the loss locked in by closing the old one.

## Interpretation limits

- This is an adjacent-pair diagnostic, not all possible overlapping positions or
  a chronological account backtest. Twelve missing records can affect adjacency;
  an older position spanning intervening same-direction messages is not covered.
- Edited historical snapshots do not establish original receipt times or full
  revision history. A 60-second delay is an experiment, not measured latency.
- Closing and reopening at the same quote is a counterfactual. It does not test
  actual closure latency, rejects, partial closure or price movement between sends.
- Bid/ask and stated slippage are included. Unknown commission/swap and the
  account's risk, margin and cumulative loss limits are not applied. A later
  historical entry passing $2 does not prove it would pass every live check.
- Three eligible comparisons cannot establish a general improvement. No policy
  was chosen based on a single attractive aggregate number.

## What changed and how to view it

Created a local comparison report with the counts, case table and assumptions:

```powershell
Start-Process .\data\p2\reports\opposite_signals\index.html
```

The analysis was already run programmatically against retained files; this command
only opens its result. No new collection/replay service or reversal executor was
added. `src/trading_app/p2/storage/live_report_cache.py` now invalidates this
derived report on privacy/source changes. Its binding preserves the source
fingerprint; the report may disappear after collection changes rather than
present stale evidence. Historical aggregate findings remain documented here.

Two focused privacy tests passed in 0.030s:

```powershell
# Already run; optional repeat. Tests report invalidation, not profitability.
python -m unittest discover -s tests -p "test_p2_opposite_report_privacy.py" -q
```

No full P2 regression was repeated for the fixed report-folder addition. Existing
demo execution behavior and .env are unchanged; ICMarkets and commented Exness
configuration remain intact. No test claims that reversing is profitable.

## Current demo commands and next step

In VS Code select the existing `venv\Scripts\python.exe` interpreter. Keep MT5
connected to the approved Exness demo. Use a second terminal for status/stop:

```powershell
.\venv\Scripts\Activate.ps1
# Continuous; can place approved demo orders. Not started by this analysis.
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_run stop
python -m trading_app.services.p2_account_report
Start-Process .\data\p2\reports\account\index.html
```

See [operator guide](p2_demo_operator_guide.md) for checked recovery and Monday
restart. This task inspected status as STOPPED/READY_TO_START and did not start,
stop or extend a session.

Next operational step is still the first eligible actual demo pair and its
broker-confirmed exits/costs under existing settings. This policy review does not
add another prerequisite to that demo run. Continuous operation is implemented.
Multi-user execution, live money and VPS deployment remain later work.

If reversal is pursued later, compare a fixed chronological keep-versus-switch
policy with the same account constraints first. Execution must validate the new
signal, close only this system's remaining positions, confirm each closure,
recheck price/risk/margin, then open the replacement. Any uncertain close must
block replacement and reconcile without duplicate retries. No speculative live
close/reverse function is enabled by this document. P1 next step is unchanged.
