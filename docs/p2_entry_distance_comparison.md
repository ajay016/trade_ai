# Flat and percentage entry-distance comparison — 18 September 2026

Owner requested $3/$4 and percentage alternatives to the flat $2 rule. This is
an offline comparison only: the approved demo limit remains $2. No orders, new
downloads, Telegram connection, ML or P1 research run is required.

## Fixed experiment

Use the same frozen 139-signal selection, retaining only the snapshots still
available under the existing privacy/retention policy. Do not replace missing
signals. Hold additional source-time delay at **60 seconds**, original provider
SL and TP1/TP2, fixed 0.10 adverse slippage, first actionable bid/ask entry and
the original five-hour cutoff. Vary only the maximum entry distance:

- Flat gold-price distances: $2, $3 and $4.
- Percentages of the provider entry-zone midpoint: 0.05%, 0.10%, 0.15%.

For an entry range 2998–3002, the midpoint is 3000. A 0.10% limit allows $3
outside either edge of that range. It is not a percentage of account balance,
stop distance or target distance. Limits include simulated slippage and remain
symmetric: they constrain both favorable and adverse deviations. The report
shows minimum/maximum effective dollar distances across the retained cohort.

Every result retains missing/unsupported/unresolved cases. Counts of additional
entries compare the SAME signal under each limit against its own $2 result.
Additional target hits, stops, open/ambiguous paths and earlier barrier touches
are reported separately. A wider limit is not automatically better. A smaller
percentage can be tighter than $2 and remove entries; those removals are counted.

Outcomes remain conditional historical price paths. They do not model account
margin, $50/$100 budgets, single-pair overlap restrictions or actual broker
acceptance. Gross normalized price units include observed bid/ask and declared
slippage, but not unknown commission/swap. An earlier target touch can make a
delayed instruction questionable even if a simulated reentry later wins. No
retrospective filtering of such cases is used to select a winning parameter.
The same-time quote-order alternatives remain explicit; common target outcomes
with ambiguous prices are excluded from exact completed P&L totals.

## Actual saved-data result

Executed and inspected on 18 September: 127 retained sources from the frozen
139 selection; 12 no longer retained, zero missing quote windows. The $2 row
reproduces the preceding 60-second audit. Each row below uses those same 127
sources; rejected/unsupported/unresolved cases are not silently removed.

| Limit | Both TP1/TP2 | SL before TP1 | TP1 then SL | Distance rejected | Other cases | Completed gross units |
|---|---:|---:|---:|---:|---:|---:|
| $2 | 67 | 6 | 0 | 49 | 5 | 148.9580 |
| $3 | 83 | 10 | 1 | 26 | 7 | 71.5200 |
| $4 | 93 | 12 | 2 | 13 | 7 | 60.0830 |
| 0.05% | 70 | 7 | 0 | 44 | 6 | 129.0800 |
| 0.10% | 93 | 12 | 2 | 12 | 8 | 60.0830 |
| 0.15% | 94 | 12 | 2 | 4 | 15 | 70.4070 |

Percentages correspond to approximately $1.99–$2.34, $3.98–$4.67 and
$5.96–$7.01 across this cohort. Gross units are equal-weight normalized price
results, NOT account-dollar profit. One common exit-path case at $4/0.10%/0.15%
has ambiguous fill prices and is excluded from the exact gross totals.

Compared with $2, $3 adds 23 entries: 16 both-target outcomes, four SL before
TP1, one TP1 then SL, two open unresolved. $4 adds 36: 26 both-target outcomes,
six SL before TP1, two TP1 then SL, two open unresolved. Completed added paths
sum to -77.4380 and -88.8750 normalized gross units respectively. Every tested
alternative has a negative completed-added subtotal relative to $2; this does
not settle unresolved paths or establish a globally optimal $2 limit.

Some added entries already touched targets during the assumed delay: $3 has
three prior TP1 and two prior TP2 touches; $4 has four and three, respectively
(overlapping counts). No added entry shows a prior SL touch in the observed
delay interval. At 0.15%, seven cases instead have invalid entry/protection
geometry, so merely widening the cap does not make every signal executable.

Conclusion: wider limits capture more winners AND more losses. On this fixed
historical scenario, those additional completed paths reduce the gross result.
This is measured evidence against assuming that more entries automatically
improve results, not proof that $2 is optimal or an account-profit forecast.
No demo policy, approvals, SL, allocation or .env setting changed.

## Implementation and verification

- `p2/shadow/entry_distance.py`: declared six-limit grid; midpoint percentage
  calculation; outcomes of extra/missing entries relative to $2; prior-barrier
  diagnostics and effective cap ranges.
- `p2/shadow/entry_delay.py`: reports whether a path entered, including possible
  entries in ambiguous alternatives, without converting them to confirmed fills.
- `services/p2_entry_delay.py`: `--entry-grid --delay 60` reuses the existing
  source-hash, retention, saved-page verification and report machinery. The old
  six-delay command remains available unchanged.
- `p2/storage/live_report_cache.py`: the new report is invalidated with source
  changes/privacy scrubbing, like the original delay report.
- `tests/test_p2_entry_distance.py`: percentage scaling, wider winning/losing
  entries, tighter percentages, BUY/SELL/timestamp alternatives, privacy and
  complete offline service/report generation with invented data.

Only the first market-attempt acceptance depends on this limit. To avoid needless
replays, limits with the exact same acceptance mask for ALL quotes at the first
timestamp share one simulation. Tests compare this optimization against separate
brute-force replays for both sides and same-time alternatives. No path or outcome
is inferred from a neighboring cap when that acceptance mask differs.

Verification: **21 focused entry tests passed in 0.584 seconds**, including nine
new distance-comparison tests. No full P2 rerun was needed for this isolated
offline study. These tests establish implementation behavior, not profitability.

## Commands

Open the existing repository in VS Code and select `venv\Scripts\python.exe`.
No .env edits or dependency installation are needed. ICMarkets and commented
Exness blocks remain untouched.

```powershell
.\venv\Scripts\Activate.ps1

# ALREADY run; no need to repeat this several-minute offline calculation.
python -m trading_app.services.p2_entry_delay --run-id 20260916T180356Z-56750116 --entry-grid --delay 60

# View the comparison without recalculating it.
Start-Process .\data\p2\reports\entry_distance\index.html

# ALREADY passed; optional repeat with invented data, no real orders.
python -m unittest discover -s tests -p "test_p2_entry*.py" -q
```

Success produces six result rows, explicit unavailable-source counts and the
local HTML/JSON comparison. P2_ALREADY_RUNNING means another writer owns a lock;
do not delete lock files. Source/batch validation errors stop the audit. Missing
retained sources are unavailable, not reconstructed or restored from a backup.
This command does not start a trading session or modify demo approval/settings.

The result informs an entry-policy decision. It does not automatically promote
the best-looking historical setting. Continuous demo operation and the first
inspected real demo pair remain the next operational milestone. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
