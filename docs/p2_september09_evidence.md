# P2 September 9 full-day signal sample — 13 September 2026

## Result and interpretation

Evaluated all six recognized initial signals published on September 9 in the
retained journal, using bounded five-plus-one batches. Kept the same archive
bid/ask, one-second instruction delay, 0.10 adverse price-unit slippage,
five-minute pre/115-minute post-publication windows, equal TP1/TP2 allocations,
provider initial SL and delayed survivor SL-to-entry rule. No horizon extension
or entry-rule change was made to improve these results.

Touch-market results: **two both-target completions, three still-open paths at
the cutoff, one no-entry path, zero simulated stop exits**. Strict-zone: five
observed-zone/slipped-fill rejections plus one missing-zone-touch case; no entries.
Unknowns and no-entry cases are not losses. The fixed research window is not an
approved trading timeout or automatic close instruction.

| Batch/case | Publication UTC, Sep 9 | Side | Entry after publication | TP1 | SL to entry | TP2 | Outcome at 115 min |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| B/1 | 07:04:58 | SELL | 4695.802s | — | — | — | Open/unresolved |
| A/5 | 07:48:09 | BUY | 208.305s | — | — | — | Open/unresolved |
| A/4 | 08:55:18 | BUY | 328.153s | — | — | — | Open/unresolved |
| A/3 | 12:38:36 | BUY | 324.042s | 400.952s | 402.181s | 408.643s | Both targets |
| A/2 | 14:36:57 | BUY | 28.571s | 1435.459s | 1436.469s | 1436.544s | Both targets |
| A/1 | 17:00:58 | BUY | — | — | — | — | No qualifying entry |

All six message snapshots were actually received as HISTORICAL_BACKFILL at
2026-09-09T17:20:07.835419+00:00. Source publication/edited timestamps are separate
from that receipt. Simulated events are conditional on retained instructions,
not actual trades or proof of the original unedited message. Dhaka is UTC+6.

At .01 lot EACH allocation (.02 total per signal), the TWO completed paths each
give $8.60 gross / $8.46 after the frozen published Raw commission assumption:
**$17.20 gross / $16.92 commission-only subtotal**. This is not whole-day P&L.
Three open paths remain unvalued and the no-entry case is not an executed trade.
Both report batch totals and actual account net remain unknown. No loss or zero
profit was invented to fill these gaps. See p2_replay_money.md for tariff provenance.

## Relation to the earlier five successful signals

The three unresolved morning publications overlap the original five-hour study
20260910T103112Z-598a3155. Reopened/verified its first-page hashes and used each
saved start plus its manifest's 300-second pre-window to establish publication
dates. The original cases 1/2/3 correspond to 08:55:18, 07:48:09 and 07:04:58.
That earlier documented study found TP2 at about 150.389, 242.552 and 145.542
minutes respectively—outside today's 115-minute comparison window.

The earlier source fingerprint is different, so it was not bypassed or falsely
reported as a newly verified current replay. Earlier documented longer-window
findings remain historical evidence. This turn adds three previously unevaluated
afternoon publications and retests three known morning publications at a shorter
fixed horizon. Do not count all six as additional independent successful signals.

P2 has not been shown to fail. The evidence demonstrates why window length and
entry semantics matter: an incomplete observation is not a loss, and a target
price appearing in the chart does not establish a simulated entry or account profit.

## Important newly diagnosed entry limitation

The 17:00:58 BUY specified exactly 4409. After its retained edit plus 1s delay,
the active time is 17:01:00 UTC. There are 43,763 eligible-time adjusted ask quotes,
first 4410.55 at 17:01:00.014, range 4405.20–4421.60, but zero quotes exactly 4409.
Both target levels appear in the market path, but this particular entry rule
never starts an allocation. The archive has prices on both sides of the entry;
that does not prove an observed exact touch between ticks or guarantee a fill.
This is a limitation of the tested exact-touch policy, not proof the signal failed.

Implemented a small report improvement to expose this explanation automatically:

- `p2/shadow/path_report.py`: new `entry_quote_summary` uses retained edit (or
  publication) plus scenario latency, BUY ask/SELL bid and scenario spread widening.
  It saves quote count, first quote, range, zone quote count and whether prices
  appear on both sides. It never interpolates ticks or infers an execution.
  `build_case` persists this in report JSON; report version is now 1.2.0.
- `p2/shadow/path_report_render.py`: human-readable quote explanation below each
  event ledger. It explicitly covers the full post-activation window, including
  after exits/cancellations, so counts are not misrepresented as entry permission.
- `tests/test_p2_entry_quote_summary.py`: five new tests cover skipped exact prices,
  edit/latency cutoffs, BUY/SELL spread sides, inclusive zones and absent data.

No execution/parser/entry policy was changed. No configuration, dependencies or
.env/example edits; both ICMarkets and commented Exness blocks remain preserved.
No orders, account deal search, new Telegram collection, ML or P1 research runs.

## What was actually run and inspected

- A: **20260913T150809Z-2ce3bb73**, date Sep 9, count 5, skip 0. Download paused
  normally at 360 pages, then resumed with 240 new / 360 reused pages. 347,437 raw
  rows / 347,432 loader-distinct quotes; 332,979 unique timestamp/bid/ask tuples.
- B: **20260913T151031Z-7988b630**, same date, count 1, skip 5. 120 pages;
  36,611 raw/distinct quotes. Across both overlapping batches: **384,048 raw rows
  and 345,917 globally unique timestamp/bid/ask tuples**, not independent signals.
- Actual A page receipts: Sep 13 15:08:10.960090–15:09:43.967198 UTC; B receipts:
  15:10:31.923388–15:10:38.784452 UTC. Never original tick receipt times.
- Requested window union on Sep 9: 06:59:58–10:50:18, 12:33:36–16:31:57,
  16:55:58–18:55:58 UTC. Gaps remain between those intervals. Six two-hour
  windows overlap; they are not twelve distinct hours of market data.
- A has 1,773 and B 174 conflicting same-timestamp observations; the branching
  replay retained them. No unresolved-order alternative was reported. The three
  unresolved paths reflect the cutoff, not ambiguity. No empty-page issue; max
  observed gaps 3.195–8.317s across the six windows. Completeness is not guaranteed.
- Both entry-policy replays saved and independently recomputed successfully.
  B's money/chart build and offline check passed before A's build replaced it.
  A was rebuilt after the report improvement and checked again. Actual JSON/HTML
  and all six generated PNGs verified; B's SELL, A's missing entry and A's completed
  BUY chart visually inspected. No raw message bodies or credentials printed.
- Baseline 354 tests passed in 18.057s. After implementation, **359 P2 tests passed
  in 15.880s**. These are software checks, separate from market evidence.

## Commands ALREADY run; do not redownload to view

In VS Code open the existing repo and select `venv\Scripts\python.exe`. The agent
used that executable; after activation the equivalent commands are below.

```powershell
.\venv\Scripts\Activate.ps1
# A: completed in the following two calls. Do not start a duplicate run.
python -m trading_app.services.p2_history collect --provider fxtradingvision --publication-date-utc 2026-09-09 --signals 5 --skip-signals 0 --before-seconds 300 --after-seconds 6900 --max-new-pages 360 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
python -m trading_app.services.p2_history collect --provider fxtradingvision --run-id 20260913T150809Z-2ce3bb73 --max-new-pages 360 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
# B: remaining sixth signal, also complete.
python -m trading_app.services.p2_history collect --provider fxtradingvision --publication-date-utc 2026-09-09 --signals 1 --skip-signals 5 --before-seconds 300 --after-seconds 6900 --max-new-pages 360 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
```

The following commands were run for B first, then A. `$p2Run` is an ordinary
PowerShell variable containing the chosen saved run ID, not a secret or config.
For B use `20260913T151031Z-7988b630`. A's build ran again after adding the diagnostic.

```powershell
$p2Run = '20260913T150809Z-2ce3bb73'
python -m trading_app.services.p2_historical_replay --provider fxtradingvision --run-id $p2Run --spread-scenario archive --latency-seconds 1 --slippage-price-units 0.1 --entry-policy both
python -m trading_app.services.p2_signal_report build --provider fxtradingvision --run-id $p2Run --scenario-index 2 --lots 0.01 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
python -m trading_app.services.p2_signal_report check --provider fxtradingvision --run-id $p2Run
python -m unittest discover -s tests -p "test_p2*.py" -q
```

## Commands to run NOW

```powershell
.\venv\Scripts\Activate.ps1
Start-Process .\data\p2\reports\signal_paths\index.html
# Optional repeat of the successful OFFLINE current report verification:
python -m trading_app.services.p2_signal_report check --provider fxtradingvision --run-id 20260913T150809Z-2ce3bb73
# Optional repeat of software checks:
python -m unittest discover -s tests -p "test_p2*.py" -q
```

Success: `P2_SIGNAL_REPORT_VALID`, saved_report_verified true. Unknown totals
and NO_ENTRY/UNRESOLVED in this report are expected findings, not test failures.
No need to rerun collection, replay, build or tests just to view the results.
MT5 is needed only for history or a money build with --lots; check/replay and
build without --lots are offline. No new .env values are required.

The current single managed chart folder holds A's five cases. B's six-signal-day
contribution is documented above; its earlier chart was verified then replaced
under existing cache rules. To view B's chart again, use its ID in the three
replay/build/check commands; this replaces A's derived report. Do not merely check
B while A is current. Raw pages of both runs remain. The history latest pointer
is B, so use explicit IDs. There is no combined six-case HTML yet.

Stop other P2 writers before these operations. P2_ALREADY_RUNNING means another
writer owns a lock. PARTIAL means resume the printed ID. SOURCE_CHANGED means
new/expired/edited/deleted source requires reassessment; do not bypass binding.
REPLAY_REQUIRED means first replay that same run. Existing privacy/retention
invalidation still applies; an inactive chat does not collect automatically.

## Next implementation

Compare an explicitly parameterized market-entry-on-availability scenario against
the existing exact-touch policy on this same sample, with an explicit maximum
entry deviation and unchanged SL/TP chronology. Preserve today's benchmark and
report rejected/late/missed entries, rather than changing rules until every signal
wins. This addresses the newly observed missed-entry limitation before further
prospective shadow work. Do not infer a provider order type, pick a live risk
budget or enable orders. The known longer-window morning findings need not be
rediscovered solely to relabel today's shorter-window unknowns.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
