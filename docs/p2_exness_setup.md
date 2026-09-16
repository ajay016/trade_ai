# P2 Exness Stage 1 — 16 September 2026

Update: historical count requests now succeeded for June 19, August 17 and
September 15; Stage 1 access feasibility is complete. See
[p2_exness_history.md](p2_exness_history.md) for verified batches and commands.
The earlier timeout narrative below is historical; continuous coverage is still
not established. The default history method is now count-limited, not range.

Stage 1's **real connection, paired capture and sampled history access passed**.
Earlier range requests timed out; count-limited retrieval subsequently succeeded.
Read-only Exness capture and discovery are implemented; no further setup confirmation is
needed for the terminal/account used below.
No demo orders, P1 runs, ML or new TP/SL outcomes occurred.

## Owner setup

For the first trial, the assistant recommended **Standard / Demo / MT5 / USD**.
The owner subsequently completed setup; MT5 verified Exness USD demo/hedging and
XAUUSDm, but the pricing label itself is not exposed reliably by MT5. Standard
is not a claim of always being cheapest. It uses market execution and no separate trading
commission; spread still matters. Demo uses virtual money; no deposit is needed.
Create it in Exness Personal Area -> My Accounts -> Open Account, then sign into
desktop MT5 with its exact assigned server. Enter credentials only in MT5.
Add gold to Market Watch (normally XAUUSDm for Standard). Verify the exact name.

Official references consulted: [account creation](https://get.exness.help/hc/en-us/articles/4408633634322-How-to-create-trading-accounts),
[Standard](https://get.exness.help/hc/en-us/articles/17537782738460-Standard-account),
[demo accounts](https://get.exness.help/hc/en-us/articles/360013191919-Real-and-demo-accounts),
[suffixes](https://get.exness.help/hc/en-us/articles/360014560220-Account-type-suffixes),
[UTC server clock](https://get.exness.help/hc/en-us/articles/4405235684498/).

## Run now after logging into Exness

Open this repository in VS Code; select `venv\Scripts\python.exe`. No installation,
new environment or PYTHONPATH is required. Stop other P2 writers first.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_exness_check --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --broker-symbol XAUUSDm --skip-history
```

Use your actual executable path if a separate Exness terminal is installed. This
command checks the connected Exness USD demo identity, symbol facts, current quote
and margin mode. Omit `--skip-history` to additionally request up to 1,000 ticks
from noon UTC near 1, 30 and 89 days ago (weekday-adjusted). It saves
`data/p2/reports/exness_check.json`. A child process enforces a 60-second total
native-check limit, records the last phase and is terminated/joined before the
parent releases the quote lock on timeout or interruption.
It never calls an order-send function or retrieves account deal history.
An OK result confirms that check's identity/quote, not complete price-history
coverage, shadow approval or observed commission. Empty probes are not proof that
all nearby history is unavailable. Successful count probes persist raw batches
under `data/p2/market/exness_probes/`; actual returned timestamps define coverage.

After `P2_EXNESS_CHECK_OK`, use the exact verified server/symbol from the local
report to run a short paired capture (these variables contain no credentials):

```powershell
$p2Exness = Get-Content .\data\p2\reports\exness_check.json -Raw | ConvertFrom-Json
if ($p2Exness.status -ne 'P2_EXNESS_CHECK_OK') { throw 'Resolve the Exness check first' }
python -m trading_app.services.p2_capture record --broker Exness --broker-symbol $p2Exness.specification.broker_symbol --expected-server $p2Exness.server --source-clock utc --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --seconds 60 --interval 1
python -m trading_app.services.p2_capture readiness --run-id latest
```

Check that the capture succeeded and `latest` identifies the new run. Expected:
broker Exness, correct broker_symbol, clean exported quotes and an advancing
`P2_CAPTURE_WINDOW_READY`. Keep source UTC and receipt timestamps separate. Do not
apply the ICMarkets DST offset. A failed capture can leave latest on an older run.

Status from another terminal; Ctrl+C in the recording terminal stops collection:

```powershell
python -m trading_app.services.p2_capture status
```

After the short capture is verified, Exness rotation uses the same explicit
overrides (not yet run):

```powershell
python -m trading_app.services.p2_capture_loop record --broker Exness --broker-symbol $p2Exness.specification.broker_symbol --expected-server $p2Exness.server --source-clock utc --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --segments 2 --seconds 60 --interval 1
python -m trading_app.services.p2_capture_loop status
python -m trading_app.services.p2_capture_loop resume --loop-id latest
```

Resume is only for an interrupted loop after resolving its issue; do not run it
alongside record. These overrides are saved for resume and do not modify `.env`.
Keep the PC awake, online and MT5 connected during collection. Do not yet start an
unattended extended trial: the comparison and demo operating settings remain pending.

## Implementation and verification

- `quote_capture.py`: `LocalMT5Source` verifies supported broker/symbol, demo/USD
  identity and Exness XAU/USD contract. Captures retain canonical XAUUSD plus exact
  broker symbol, and exports preserve Exness identity. Supported non-cent names:
  XAUUSD, XAUUSDm, XAUUSDr, XAUUSDz; account pricing is not inferred from suffix.
- `p2_capture.py` / `p2_capture_loop.py`: P2-only `--broker` and `--broker-symbol`
  overrides require explicit `--expected-server`. No P1/shared config edits.
- `inputs.py`, `scenario.py`, `replay.py`, `capture_series.py`: accept Exness quote
  identity; drafts retain their source broker; bindings/replay/series reject broker
  mixing. This does not implement the planned original-SL comparison.
- `p2_exness_check.py`: bounded demo discovery, whitelisted metadata and sparse
  history probes. No account number, password or account name in its report.
- Existing `history.py`, `account_costs.py`, `broker_feasibility.py` remain explicitly
  ICMarkets-only to prevent false Exness labeling or reuse of ICMarkets tariffs.
  Exness bulk historical replay adaptation belongs to Stage 2, not this probe.
- `test_p2_exness.py`: ten tests for identity/clock/symbol constraints, preserved
  Exness exports, .env isolation, mixed-broker rejection, private probes and native
  worker timeout/interruption cleanup.

**Actually run:** first targeted run exposed a test-fixture argument error, fixed;
then 396 and 397 tests passed as coverage was added. A real native hang justified
adding process isolation. Final regression result: **399 P2 tests passed in
16.670 seconds**, including ten Exness tests (targeted final run also passed).

```powershell
# Already run; no need to repeat unless you want to verify locally.
python -m unittest discover -s tests -p "test_p2_exness.py" -q
python -m unittest discover -s tests -p "test_p2*.py" -q
```

Actual initial discovery before owner setup failed connection. After owner said
done, an unbounded native attempt hung and only its two Python processes were
stopped; MT5 was left running. This prompted the tested process timeout above.
The identity-only check then passed on Exness-MT5Trial14, XAUUSDm, USD demo,
HEDGING mode: contract size 100, min/step .01 lot, tick size .001, observed minimum
stop/freeze distances zero. Zero distances do not guarantee future order acceptance.

**Actual paired capture:** `20260916T151137Z-256e0551`, September 16
15:11:37.069383–15:12:37.076779 UTC. 60 snapshots, 15 distinct quotes, 45 duplicate
snapshots, no issues, clean export. Spread .260 throughout; distinct-quote ages
1.793347–10.773021 seconds, largest observed source gap 11.588 seconds. Across
all raw snapshots including repeats, maximum quote age was 13.086305 seconds. The existing
collection freshness check passed, not a claim of sub-second delivery or an approved
shadow freshness threshold. Telegram recovered 114 revisions during the quote
window; none was LIVE_CAPTURE. No new live signal outcome was evaluated.

Saved raw log was reopened: 62 valid hash-chain records, END present, no torn tail;
all 15 exported quotes identified Exness. The readiness command was run after the
history check released the quote lock (an earlier overlapping inspection correctly
reported P2_ALREADY_RUNNING). Paired recording stopped automatically; no collector
remains running. This short command has ALREADY run; do not repeat just to complete
setup. The two-segment rotation example above has NOT run against Exness.

The final full native check timed out at `HISTORY_1_DAYS`; its current quote was
valid, but no history probe completed. Progress was saved/reopened and worker
terminated. This is **unknown historical availability**, not evidence of zero ticks
or complete three-month coverage. The other two probes were not reached.

Actual local Telegram inventory (saved/reopened `exness_stage1_coverage.json`):
After paired recovery: **846 distinct message keys, 850 revisions**, all
HISTORICAL_BACKFILL. Publication range **2026-09-04 09:15:43 to
2026-09-16 15:10:27 UTC**; actual receipt range September 7 19:16:01 to
September 16 15:12:15 UTC. Existing retention was applied; zero keys expired.
Before the capture it held 742 keys/744 revisions; new revisions and superseding
updates mean final count is not a simple sum of receipt events. These are messages,
not 846 parsed signals or complete channel
coverage. Three months/500 usable signals and Exness historical prices remain
unverified. Software tests are not trading evidence.

## Configuration, failures and remaining plan

No `.env` or `.env.example` changes: both existing ICMarkets and commented Exness
blocks are preserved. The explicit P2 command overrides avoid switching P1's broker.
Do not use an old ICMarkets scenario for Exness; broker mismatch is rejected.

Connection failed: open the intended desktop terminal and finish login, then retry.
USD_DEMO_REQUIRED: wrong broker, real account or non-USD account. SELECT_BROKER_SYMBOL:
choose the supported gold symbol shown in the local report. Stale/future quotes:
check terminal connectivity and PC clock; do not relax freshness to force a pass.
CONFIG_INVALID from older history/cost tools: they are still ICMarkets-only.

Next: resolve or document a usable bounded route to Exness tick history (remaining
Stage 1 blocker; connected quotes already work). Stage 2 adapts historical collection and runs
the single fixed original-SL versus moved-SL comparison. Stage 3 implements/tests
demo execution, obtains approval of exact settings and places the first eligible
demo order. P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
