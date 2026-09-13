# P2 bounded historical broker-price review

## Date selection and new real cohort (13 September 2026)

New `--publication-date-utc YYYY-MM-DD` filters source publication UTC day before
skip/count; hashed manifests preserve it across resume/extension/replay/report.
Old manifests are compatible; full-source binding still applies. Empty dates
fail without replacing latest. `signals_available` refers to the date-filtered
pool when a date is supplied. Run 20260913T135915Z-df01da8f is now latest: ALL five
September 10 signals, fixed 5-minute pre/115-minute post windows, 600 pages.
354 P2 tests passed. Full evidence/commands: [p2_date_cohort.md](p2_date_cohort.md).
Older 'latest' notices below are historical and must not select today's run.


## Batch ceiling correction and new real cohort (13 September 2026)

The ordinary batch row limit now scales as 250000 times the requested signal
count, capped at 1250000. Independent 20000-row page and per-window bounds remain.
This fixes a five-signal batch being stopped by a one-window-sized aggregate cap;
it does not relax chronology, source validation or outcome rules. Two regression
tests verify both the scaled budget and absolute ceiling. The real run resumed
274 saved pages and retrieved 326 more with identical selection/windows.
New cohort/results: [p2_expanded_signal_evidence.md](p2_expanded_signal_evidence.md).

Latest 10 September: longer bounded history and explicit entry-policy comparison
are implemented. See [p2_extended_history.md](p2_extended_history.md) for current
results, 251 tests and exact commands. `latest` now points to the five-hour child
20260910T103112Z-598a3155; prior shorter-window findings below are historical.

Latest 10 September continuation: bounded chronological batches and scenario
comparison are implemented; see [p2_sensitivity.md](p2_sensitivity.md) for 241-test
evidence and the completed new five-signal run. `latest` now points to that batch;
use explicit run IDs for older results. Single-price/slippage restrictions and
claims outside the 30-minute window are now documented. Earlier results below
remain historical snapshots, not current profitability evidence.

10 September: [p2_historical_replay.md](p2_historical_replay.md) adds a separate
conditional historical two-allocation replay with retained source-time updates,
explicit spread/latency/slippage/optional per-unit fees and timestamp alternatives.
233 tests pass. History inspect preserves it only when its base review is identical.
No historical receipts are relabelled live; no account P&L/execution is approved.
Stop other P2 writers before running it. Exact latest results are in p2_handoff.md.

Implemented 10 September 2026: p2-history-review-1.0.0. This adds a separate
read-only ICMarkets history adapter and a resumable local command. It reads no
account deals or orders and has no order/execution/ML capability.

## Actual result and conclusion

Agent downloaded the **three most recent recognized retained signals**, selected
by publication time before reading prices, not by provider claims or outcomes.
Run `20260909T184135Z-4853b8cf` requested five minutes before and thirty minutes
after each signal: **105 one-minute pages, 74,383 rows, 74,382 distinct quotes**.
Counts sum the three windows; any overlapping windows may repeat the same broker
tick. The distinct_quotes field deduplicates within each window, not across the
whole run. All three now have descriptive pre-signal context. There are still 27 recognized
signals outside this first bounded selection; they are not classified as failures.

- Pre-publication five-minute midpoint direction: two UP, one DOWN. This describes
  preceding movement; it does not predict the signal or approve a direction filter.
- Two signals have a quote within the saved entry range, followed by observations
  of both TP1 and TP2 before any observed initial SL. In one, an initial-SL quote
  occurs later; in the other no initial-SL quote occurs in the window.
- One has no observed entry-range quote in the selected thirty-minute period.
  This is unresolved coverage/entry evidence, not a losing trade.
- The two observed entries occur 28.571 and 324.042 seconds after publication.
  Those are historical threshold observations, not measured order latency or proof
  the original signal could be acted on then. No timeout was applied as a loss.
- Inspected preceding midpoint changes were +2.325, +3.995 and -3.020 price units;
  ranges 4.855, 4.055 and 4.79. Largest observed inter-tick gaps across their
  windows were 2.047, 4.762 and 3.896 seconds, respectively. Missing intermediate
  history remains possible. No financing/commission/slippage/P&L was calculated.

**Important measured feed difference:** agent also retrieved one minute overlapping
our earlier live capture `20260909T173019Z-78f0b0f6`. All **172 overlapping source
timestamps and midpoints match**, but **zero exact bid/ask pairs match**. Live bid
minus historical bid was -0.05, and live ask minus historical ask +0.05, for all
172. Thus live spread was 0.10 price units wider in that reference minute. This
supports the chosen time alignment but shows archive quotes are not equivalent
to this account's recorded live bid/ask. The cause and applicability to earlier
dates are unverified. Do not blindly apply a fixed adjustment to all history or
claim these archive threshold observations prove executable account results.
No adjustment was applied. Reference pages/report and fingerprints are saved.

The first review pass treated differing quotes sharing a millisecond as a reason
to withhold all metrics. Real data exposed 501 such transitions. This was improved:
raw rows remain intact; context uses explicitly labelled means of distinct quotes
per millisecond, and path inspection treats each timestamp as an unordered group.
Entry/SL/target ties retain uncertainty. We do not discard entire valid windows
because of ordinary timestamp precision. A coding error reading the parser's
numbered target tuples was also caught and corrected in offline tests.

**210 P2 tests passed in 3.963s**, including 20 new historical tests. Tests cover
read-only identity checks, explicit clock conversion, batch receipts, boundaries,
hashes, equal-time handling/order invariance, BUY/SELL sides, SL before TP,
missing entry/history, partial download resume, locks, source invalidation,
reference spread mismatch and persisted re-inspection. Agent reopened the actual
raw pages, source-bound journal review, reference evidence and report. Independent
saved recomputation passed. Repeated inspect reused all 105 pages, downloaded zero,
and wrote no duplicate review. Existing context and shadow replay were preserved.
Software tests and this three-signal sample do not establish a win rate.

## Data/time/persistence rules

HistoricalSource extends P2's narrow demo-only ICMarkets adapter. It checks actual
identity before/after each request; uses copy_ticks_range with COPY_TICKS_ALL;
requests at most 60 seconds per page; retains original timestamps, bid/ask and flags;
and stamps actual receipt AFTER the call. Every tick in a returned batch shares
that real receipt. No fabricated microsecond increments are added to fit a live
schema. HISTORICAL_BACKFILL never becomes fresh-order eligible. Current symbol
facts are labelled current, not assumed to be historical broker rules.

Default source clock is UTC. The explicitly selected icmarkets-server mode uses
the existing ICMarkets DST convention for the historical date: shifts query bounds
and normalizes the returned source clock, preserves the original value, and rejects
a page spanning an offset change. This local convention was cross-checked against
our live capture; it is not a general claim that all MT5 timestamps need conversion.
MetaQuotes documents UTC-aware requests and the returned tick fields in its
[copy_ticks_range reference](https://www.mql5.com/en/docs/python_metatrader5/mt5copyticksrange_py).

Each successful page is atomically/fsynced saved with a content hash before the
next request. Completed page files are resume checkpoints. Raw page bounds are
half-open [start,end); an API endpoint overlap is retained raw but excluded from
the derived sequence. Identical quote/time duplicates are deduplicated, with one
real receipt retained. Differing same-time quotes remain in the raw evidence.
Empty pages are recorded as empty coverage, not synthetic prices or losses.
Unusable prices/regressing clocks remain explicit review issues. Read errors get
up to three attempts; identity/configuration changes are not retried blindly.
Native MT5 calls may delay shutdown: no process watchdog or unattended service.

Bounds: 1..5 latest recognized signals, before 1..1800 seconds, after 1..7200,
combined window at most 7200 seconds per signal, page at most 20,000 rows and
run at most 250,000 rows (oversized page rejected; run limit checked after each
bounded response). These are acquisition/resource limits, not trade expiration,
risk settings or a basis for marking an unresolved signal a loss. A requested
future-ending window waits for a later operator run rather than fabricating prices.

The manifest freezes source fingerprint, selection count, windows and clock mode.
Resume uses these saved settings. Changed/expired/redacted source gives
P2_HISTORY_SOURCE_CHANGED; create a new bounded run for current sources. Selection
is recomputed and verified against the original source fingerprint. Never rewrite
old pages to change the interpretation. Offline inspect verifies hashes and
recomputes per-signal review from saved pages and retained initial parse terms.

## Files/functions

- `src/trading_app/p2/shadow/history.py`: HistoricalSource.read_page reads and
  normalizes a bounded batch; write_page/read_page save and verify it; pages_for
  divides windows; load_window validates bounds, preserves receipt/tie facts and
  reports coverage. historical_context computes descriptive millisecond aggregates;
  initial_level_path checks observed entry/initial SL/TP1/TP2 using BUY ask entry /
  bid exits and SELL bid entry / ask exits. review_window combines results;
  compare_reference separately compares time, midpoint and exact bid/ask evidence.
- `src/trading_app/services/p2_history.py`: choose selects by publication recency;
  directory_for constrains paths; review_records rebuilds from disk; run owns both
  writer locks, retention/parsing, manifest, download/resume/reference/inspect,
  current-facts recording, client cleanup, source-bound persistence and verification;
  main exposes safe CLI errors and explicit options.
- `tests/test_p2_history.py`: 20 fake/offline tests, no real terminal required.
- Ignored `data/p2/market/history/<run-id>/`: manifest.json, wNN-pNNN.json pages,
  current_symbol_facts.json, status.json; optional clock_reference_page.json and
  clock_reference_validation.json. Broker pages contain no Telegram bodies, IDs,
  provider price levels or account numbers. Query times/selection metadata remain
  private local research metadata, not licensed training data.
- Private `journal.lifecycle.history_review.records`: signal-linked context,
  threshold observations and page/source fingerprints. Inherits source privacy
  deletion/retention/purge invalidation; independent broker pages remain broker
  data. No detached per-message results export.
- Ignored `data/p2/reports/history_summary.json`: aggregate snapshot, provenance,
  reference findings and counts, no message-linked price content. Re-run inspect
  for a current view. Later lifecycle/context/replay runs can replace history_review;
  inspect restores it if original retained sources still match.

## Exact PowerShell commands

Open this same repo in VS Code; select `venv\Scripts\python.exe`. Activate:

```powershell
.\venv\Scripts\Activate.ps1
```

No installation or .env changes. Both ICMarkets and commented Exness example
blocks are preserved. The terminal/server flags affect only this P2 invocation;
shared P1 settings remain untouched. Credentials stay inside MT5/local ignored
configuration. Keep MT5 connected to the same ICMarkets demo account to download.

**Already run by the agent; no need to repeat the completed download or tests:**

```powershell
python -m unittest discover -s tests -p "test_p2*.py"
python -m trading_app.services.p2_history collect --provider fxtradingvision --signals 3 --before-seconds 300 --after-seconds 1800 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
python -m trading_app.services.p2_history reference --provider fxtradingvision --run-id latest --reference-capture-run 20260909T173019Z-78f0b0f6 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
python -m trading_app.services.p2_history inspect --provider fxtradingvision --run-id latest
```

Tests expect 210/OK. Collect creates a NEW run if --run-id is omitted. It downloads
bounded broker history, not Telegram history. Reference downloads one minute only
if its page is missing, then validates it against the selected live capture; it
reuses the manifest clock convention. This reference page was first downloaded
by the agent's bounded diagnostic, then reused by the supported reference command.
Inspect is offline and needs neither MT5 nor Telegram; it verifies/rebuilds the
saved review. Expected success P2_HISTORY_REVIEW_OK, saved_review_verified=true.
Repeated inspect should show pages_downloaded=0 and snapshot_written=false.
This status verifies processing, not trade profitability or source completeness.

Read the aggregate report now (no connection):

```powershell
Get-Content .\data\p2\reports\history_summary.json
```

**Only if a download was interrupted**, resume its missing pages (not needed for
the completed run above):

```powershell
python -m trading_app.services.p2_history collect --provider fxtradingvision --run-id latest --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo
```

History's latest pointer is separate from the live capture pointer. To select
this exact saved review after another run, replace latest with
20260909T184135Z-4853b8cf. Do not run paired/Telegram recording, parsing, lifecycle,
context, replay or maintenance concurrently: they share writer locks. Ordinary
status/report reads are safe. Ctrl+C retains completed pages and closes the client.
No active collector remains after completion. To read in-progress history status:

```powershell
$p2HistoryRun = (Get-Content .\data\p2\market\history\latest.json | ConvertFrom-Json).run_id
Get-Content ".\data\p2\market\history\$p2HistoryRun\status.json"
```

The temporary variable simply selects the latest history run directory. Existing
prospective paired collection/context commands remain in p2_quote_capture.md and
p2_context.md; offline cost-based simulation inputs remain in p2_shadow_replay.md.
Do not pass historical pages or descriptive mean-price aggregates as live quotes.

Common failures: P2_ALREADY_RUNNING means another writer owns the lock;
P2_MT5_CONNECTION_FAILED means MT5/path/login is not ready; identity mismatch
requires the exact demo server/account type; P2_HISTORY_REQUEST_FAILED means the
broker request failed after bounded retries; P2_HISTORY_INCOMPLETE_RESUME_REQUIRED
means inspect found a missing page; P2_HISTORY_HASH_MISMATCH means saved content
changed/corrupted and must be investigated; SOURCE_CHANGED means retained inputs
changed. Preserve old evidence and never delete an active lock to bypass it.

## Remaining work

The path review uses saved initial signal terms, not original missing revisions,
provider amendments, TP1-to-entry stop management, costs, financing, fill guarantees
or a complete strategy simulator. Same-millisecond ordering, absent intervening
ticks and signal edits can affect conclusions. An initial SL observed after both
targets does not mean an already-exited allocation lost. No wins/losses/P&L are
assigned by this command.

Next: account for the measured historical/live quote difference with explicitly
declared, evidence-bounded scenarios; connect chronological provider updates and
two-allocation management to historical reconstruction, then expand the sample
without selecting on outcomes. Do not assume a universal 0.05-per-side adjustment
or zero commission. No profitability prerequisite for continued P2 research.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; no P1 research
reruns, sealed outcome access, training, deployment or order execution occurred.
