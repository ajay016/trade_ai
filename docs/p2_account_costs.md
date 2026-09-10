# P2 read-only account cost evidence

Implemented 10 September 2026: BUILD_P2_ACCOUNT_COST_EVIDENCE.

## Outcome and conclusion

P2 can now query existing ICMarkets USD demo deal history, sanitize the returned
fields, summarize observed commission/fee/swap by entry type and verify a saved
local snapshot. It never opens trades to obtain evidence, joins Telegram records,
or changes replay costs automatically. Zero observations remain unknown costs.

Agent actually ran a seven-day query, then a 31-day query with the already-used
P2 terminal/server overrides. Both succeeded and returned no deals. The final
snapshot requests 2026-08-10 17:55:10.969575 UTC through 2026-09-10
17:55:10.969575 UTC (23:55:10 Dhaka at each endpoint). This is the requested
deal-history window, NOT 31 days of newly recorded gold prices or signals.
All 31 daily pages were received on 10 September, between 17:55:10.972229 and
17:55:10.993515 UTC. Accessible history is not a guarantee of account completeness.

Conclusion: the reader works, but this account/window supplies no actual fee
measurements. There is no measured per-side or round-trip commission and no
account profitability result. The previous five historical TP1/TP2 paths are
unchanged. No extra orders are needed or authorized just to fill this evidence gap.

The broker specification snapshot reports contract size 100, volume minimum 0.01,
step 0.01, maximum 100, point/tick size 0.01, and zero reported stop/freeze distance.
Those are current observed facts, not a guarantee of later order acceptance or
approved lot size. Next use broker facts for read-only lot/risk feasibility.

## Implemented files and functions

- `src/trading_app/p2/shadow/account_costs.py`: `CostSource` reuses the existing
  ICMarkets demo identity gate and adds connected-terminal checks and read-only
  `history_deals_get`. `collect` requests 1-31 daily windows, permits at most
  10,000 returned rows total, deduplicates boundary deliveries using memory-only
  tickets, rejects conflicting duplicate costs and checks identity around reads.
  `decimal_text` rejects nonfinite/invalid values; missing cost fields stay null.
  `summarize` separately reports IN, OUT, INOUT reversal and OUT_BY close-by
  observations. Signed broker cash postings are retained; observed debit per lot
  is minus total signed postings divided by total volume, so rebates stay negative.
- `src/trading_app/services/p2_account_costs.py`: `run` exposes collect/check,
  preserves existing terminal/server overrides, uses the shared P2 quote writer
  lock, atomically saves a checksummed snapshot and reopens it. `verify` checks
  the digest and independently recomputes the summary. CLI errors suppress vendor
  exception text and private details.
- `tests/test_p2_account_costs.py`: 15 tests covering weighted costs, unknown and
  missing fields, rebates, reversals, privacy, actual receipt/source separation,
  bounded paging/deduplication, changed duplicates, query failures, numeric bounds,
  disconnect/account switch, persistence/tamper/failure behavior, shared writer
  exclusion, CLI error redaction and terminal overrides.
- `data/p2/account_costs/latest.json`: ignored runtime output; one current
  checksummed snapshot, replaced only after a successful collection. No account
  number, ticket, position/order identifiers, comments, balance or trade profit.

The API returns a full daily response before the row limit can be checked. This
is a bounded query/accepted-row budget, not server-side pagination or a hard
memory/time bound on the native call. None means query failure; an empty tuple is
an empty successful response, never an inferred zero tariff.

All-symbol daily queries allow counting non-trade rows, including potentially
unallocated charges. Other symbols and non-trade details are not persisted.
Non-trade counts can also include deposits/adjustments, so they are NOT a count of
commissions. Per-trade fields do not prove that all costs are assigned to trades.
Entry/exit matching, standalone-charge attribution and complete position matching
are not implemented. No entry commission is doubled into a round-trip assumption.

Deal epoch fields and actual response receipt are separate. The readable epoch
rendering is explicitly BROKER_REPORTED_EPOCH_UNVERIFIED; the price-history clock
adjustment is not silently applied to deal timestamps. This prevents an unsupported
signal/deal time join. Account identity is verified within one run, not persisted
for cross-run account matching, and this snapshot must not automatically set costs
for an old replay or a different account. Demo observations are not live tariffs.

## Tests and actual commands run

Final full suite: **282 P2 tests passed in 11.919 seconds**, including 15 new
tests. Fake modules deliberately expose no order methods. Synthetic charged-deal
tests prove software calculations, not actual broker charges. An earlier 14-test
run passed before adding the terminal-override test; the final suite includes it.

The default sandbox connection failed. Outside the sandbox it connected but
reported a server mismatch against shared settings. A sanitized diagnostic showed
a connected USD ICMarkets demo account and only the configured-server mismatch.
The same explicit P2 terminal/server used in prior history commands resolved it;
no .env change or identity-gate bypass was required. No approval rejection occurred.

Agent already ran the commands below successfully using the existing venv Python;
no need to repeat to view the saved result:

```powershell
.\venv\Scripts\Activate.ps1
python -m unittest discover -s tests -p "test_p2*.py"
python -m trading_app.services.p2_account_costs collect --days 7 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
python -m trading_app.services.p2_account_costs collect --days 31 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
python -m trading_app.services.p2_account_costs check
```

Collection returned P2_COST_EVIDENCE_OK and the offline check returned
P2_COST_EVIDENCE_VALID, both saved_report_verified=true. Agent separately reopened
the 8,050-byte JSON: 31 pages, zero returned rows, no account identifiers, null
commission rates and the broker specification above. Git ignore was verified.
The seven-day snapshot was replaced by the successful 31-day snapshot as designed.
No Telegram capture, market-price download, P1 rerun, sealed outcomes, ML or orders.

## Run and inspect now

Open the same repository folder in VS Code; select venv\Scripts\python.exe.
No install, dependency change, new .env key or .env.example edit is needed. Both
ICMarkets and commented Exness configuration blocks remain intact. This adapter
continues to support only the configured ICMarkets USD demo account and XAUUSD.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_account_costs check
Get-Content .\data\p2\account_costs\latest.json
```

Check is offline: success validates saved integrity, not freshness or current MT5
connection. Get-Content displays the sanitized evidence. For a fresh collection,
open and connect the previously used ICMarkets demo terminal and rerun the
31-day collect command above. Credentials belong only in MT5. Do not run collect
or check alongside P2 quote/history/report writers: they share .secrets/p2/quotes.lock.
The commands finish; this chat does not continuously collect account history.

The full project workflows remain in [project_commands.md](project_commands.md).
The previous chart is still available without rebuilding:

```powershell
Start-Process .\data\p2\reports\signal_paths\index.html
```

Common failures: P2_MT5_CONNECTION_FAILED means open/connect the intended terminal;
P2_MT5_IDENTITY_MISMATCH means the demo/USD/server check failed, so use the documented
explicit settings, not a relaxed gate. P2_COST_HISTORY_UNAVAILABLE is a query error,
not empty history. P2_COST_ROW_LIMIT_EXCEEDED means choose fewer days; the reader
does not silently truncate. P2_COST_DEAL_CHANGED requires investigation of changed
deliveries. P2_ALREADY_RUNNING means stop/finish the other writer; do not delete its
lock. Missing/corrupt snapshots fail check. Generic errors intentionally omit
private details. A failed collection preserves the prior snapshot; inspect its
collected_at and never present it as a fresh successful run.

This cost snapshot contains no Telegram-derived content. It has no automatic
retention timer and keeps only the latest successful capture; the owner may delete
this single ignored snapshot when no longer needed. Copies are outside management.

## Next implementation

BUILD_P2_BROKER_LOT_RISK_FEASIBILITY: use current symbol rules and read-only broker
calculations to show whether two equal allocations fit lot steps, minimum volume,
initial SL and combined risk. Keep unknown commission/slippage and margin evidence
explicit. Do not hard-code an approved risk budget or enable orders. Then continue
prospective paired shadow evidence. Actual costs can be revisited when legitimate
deal evidence or an applicable account tariff becomes available; do not label an
assumed tariff as measured. P1 stays at
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. Six-month research remains separate.

API references consulted: [MetaQuotes history_deals_get](https://www.mql5.com/en/docs/python_metatrader5/mt5historydealsget_py)
documents time-window retrieval and None on error;
[deal properties](https://www.mql5.com/en/docs/constants/tradingconstants/dealproperties)
defines deal entry categories and commission, fee and swap fields.
