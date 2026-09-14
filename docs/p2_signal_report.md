# P2 automatic signal chronology reports

## Current market-entry comparison report (15 September 2026)

Current run 20260913T150809Z-2ce3bb73, scenario 4: bounded market-on-availability,
cap 2.00. Two both-target outcomes, one TP1 then moved-SL stop, two open paths.
The later TP2 touch on the stopped case is explicitly uncredited. No dollar
calculation was run for changed entries; current report has no money section.
Deviation rejection is classified as a policy rejection. All four comparison
scenarios remain saved. Results/commands: [p2_market_entry.md](p2_market_entry.md).


## September 9 results and entry-quote explanation (13 September 2026)

Report version 1.2.0 adds entry_quotes to JSON and readable adjusted quote ranges/
counts after each event ledger. The activation boundary is retained edit (or
publication) plus scenario delay; BUY uses ask, SELL bid, with scenario widening.
Counts cover the full remaining window, not entry permissions after cancellation,
expiry or prior exits. Prices on both sides never manufacture an exact-zone quote.
The real no-entry BUY demonstrates this: no 4409 ask among 43763 quotes, despite
prices above/below. No replay policy changed. 359 P2 tests passed.
Current report is A=20260913T150809Z-2ce3bb73, containing five cases; B's sixth
case was built/checked separately. All-six results, limitations and explicit-ID
commands: [p2_september09_evidence.md](p2_september09_evidence.md).


## Date-bound September 10 report (13 September 2026)

Report selection now inherits publication_date_utc from the history manifest and
persists it in report.json. Current managed signal_paths charts show run
20260913T135915Z-df01da8f: four SELL and one BUY, five conditional TP1/TP2
completions, zero stops; verified build/check and inspected JSON/HTML/five PNGs.
The prospective strict-zone entry rule remains unchanged. Source-time backfill
outcomes are not live receipt fills. Full timing/results/commands and 354-test
conclusion: [p2_date_cohort.md](p2_date_cohort.md). Prior charts below are historical.


## New real cohort and elapsed-time overview (13 September 2026)

Five additional 11 September signals now have verified time/price charts in run
20260913T131639Z-63269a25. All five complete TP1/TP2 under the previously declared
touch-market scenario. New timing_summary and the overview table show event
minutes at a glance, while JSON retains exact seconds and UTC timestamps.
The older five-signal findings below remain historical. Full new results and
commands: [p2_expanded_signal_evidence.md](p2_expanded_signal_evidence.md).

Implemented 10 September 2026: BUILD_P2_AUTOMATED_SIGNAL_PATH_REPORT.
This is a repeatable local report command, not a background monitor or dashboard.

## What it does

Build an offline HTML report, a JSON event ledger and one PNG chart per signal in
an existing historical replay (up to five signals). The command first verifies
history, source/retention/reference bindings, then independently reconstructs the
selected saved scenario and compares it to the journal before rendering.

Each case includes publication and actual receipt timestamps, capture mode,
source/update times, simulated entry/TP/SL/close events, seconds after publication,
original/moved SL, original entry/TP1/TP2 levels, coverage issues and gross/net
price-unit fields. HTML also shows publication in Dhaka (UTC+6). Simulated event
times are never presented as actual order-fill receipt times. Provider claims and
updates remain distinct from scenario exits. No message bodies or account secrets
are rendered. All HTML fields are escaped; no external assets or scripts.

Outcomes distinguish BOTH_TARGETS_COMPLETED, SL_BEFORE_TP1, TP1_THEN_SL,
provider-close/cancel cases, NO_ENTRY, ENTRY_REJECTED_BY_POLICY, UNRESOLVED and
UNCERTAIN_PATH. Ambiguous branches remain alternatives instead of becoming an
invented exact path. Targets touched after an allocation is already closed can be
reported as later raw-archive observations, explicitly not credited as exits.

Charts use first/last and bid/ask extrema in five-second display buckets, while
outcomes use all recorded quotes. Lines break at gaps over ten seconds. The active
SL ends when all allocations close, and the later price region is shaded. A later
price move cannot retroactively change an allocation that already closed.

## Important changed files and functions

- src/trading_app/p2/shadow/path_report.py: classify distinguishes path outcomes;
  scenario_events builds typed simulation chronology; build_case attaches genuine
  source/receipt records, later uncredited touches, alternatives and costs;
  display_points reduces only chart display data, preserving extremes.
- src/trading_app/p2/shadow/path_report_render.py: chart produces PNGs without
  changing replay; html_report emits escaped, self-contained local HTML with
  source/scenario/receipt columns and separate allocation IDs.
- src/trading_app/services/p2_signal_report.py: run validates dependencies,
  reconstructs and compares the saved scenario, writes report files and their
  final checksum binding; check_files verifies the managed artifact set; main
  exposes build/check with safe error messages. No native trading connection.
- src/trading_app/p2/storage/report_cache.py: fixed-file invalidation/reconciliation;
  refuses linked paths, never recursively deletes or removes unrelated files.
- src/trading_app/p2/storage/journal.py: invalidate managed reports BEFORE durable
  source/lifecycle changes; reconcile incomplete/stale caches on journal opening.
  A failed scrub prevents that mutation from committing, rather than falsely
  reporting privacy deletion success while retaining a managed report.
- tests/test_p2_signal_report.py: 16 new outcome, chronology, extrema, HTML escaping,
  saved-file, expiry/deletion/provider-purge, source/scenario change, crash/failure
  and private-error tests. Storage tests use fake chart bytes; the real PNGs were
  separately rendered and inspected.
- pyproject.toml: optional reports extra adds matplotlib>=3.10,<4. No new venv.

## Actual tests and results

Agent ran the full P2 suite: 267 tests passed in 9.030 seconds. These are software
checks, not strategy evidence. Agent installed the reports extra into the existing
venv, ran build on 20260910T103112Z-598a3155 scenario index 4, then ran check.
Both succeeded: P2_SIGNAL_REPORT_OK / P2_SIGNAL_REPORT_VALID with
saved_report_verified=true. No new Telegram/MT5 connection or price download.

The chosen saved scenario is archive, touch-market, one-second declared delay,
0.10 adverse slippage per fill and unknown fees. It independently reproduced
five BOTH_TARGETS_COMPLETED cases. Each case has entry -> TP1 -> SL change -> TP2,
4.30 gross price units and unknown net/account USD; no later uncredited target
touches in these already-completed paths. This reports the same historical sample,
not five new independent signals or fresh profitability evidence.

Agent reopened the actual report: five cases, five HTML sections and linked PNGs,
correct receipts, explicit declared-cost basis and null net values. All five PNGs
passed image-file verification. BUY and SELL charts were visually inspected.
No orders, ML/training, P1 rerun or sealed outcome access. P1 next stays
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Exact PowerShell commands

Open the repository in VS Code and select venv\Scripts\python.exe. Activate:

```powershell
.\venv\Scripts\Activate.ps1
```

**Already run successfully by the agent; no need to repeat installation/tests:**

```powershell
python -m pip install -e ".[reports]"
python -m unittest discover -s tests -p "test_p2*.py"
python -m trading_app.services.p2_signal_report build --provider fxtradingvision --run-id 20260910T103112Z-598a3155 --scenario-index 4
python -m trading_app.services.p2_signal_report check --provider fxtradingvision --run-id 20260910T103112Z-598a3155
```

Build selects a ONE-BASED saved scenario index, not new assumptions. The same run
and index were already processed; no need to rebuild merely to view. The check
command verifies source/history and file integrity without rerendering; success
prints P2_SIGNAL_REPORT_VALID. To inspect current output now:

```powershell
Get-Content .\data\p2\reports\signal_paths\report.json
Start-Process .\data\p2\reports\signal_paths\index.html
```

The second command is for the owner to open the local report in the default
browser. Alternatively open the HTML or PNG files in VS Code. No server required.
Neither viewing a static file nor this chat monitors new messages automatically.

For a DIFFERENT dataset, first build/verify its history and managed replay using
p2_history and p2_historical_replay/p2_sensitivity, then use its explicit run ID
and desired saved scenario index. The report never silently invents a missing
replay. Existing commands are in [project_commands.md](project_commands.md).

No .env changes. Both ICMarkets and commented Exness blocks in .env.example are
unchanged. Fees remain unknown unless declared in the upstream scenario; account
cost measurement is not implemented by supplying a hypothetical numeric fee.

## Privacy, concurrency and common failures

The managed set is data/p2/reports/signal_paths/{index.html,report.json,binding.json,
case_01.png...case_05.png}. Only one current report set is retained. Source receipt/
revision changes, deletion, expiry, provider purge or lifecycle replacement remove
these managed files. Missing bindings after interrupted builds are scrubbed on
the next journal open. Partial-render failures also remove the managed files.

Enforcement occurs when project commands/processes run: files do not expire by
themselves with every process stopped, and externally copied or already displayed
content cannot be recalled. Older one-off visual_review snapshots are not part of
this managed set and retain their documented manual cleanup requirement. Existing
unrelated artifacts/files are preserved. Do not use report data for ML.

One P2 writer at a time; build/check use both existing locks because source
maintenance may run. Reading the HTML/JSON is safe alongside a writer, but a source
change can remove the underlying snapshot. Do not delete an active lock.

- P2_SIGNAL_REPORT_REPLAY_REQUIRED: build a managed replay for this run first.
- P2_SIGNAL_REPORT_SCENARIO_NOT_SAVED: select an index present in that saved replay.
- P2_SIGNAL_REPORT_INVALID_OR_MISSING: stale, incomplete or changed managed files;
  investigate/rebuild from verified sources. Invalid managed files are removed.
- P2_SIGNAL_REPORT_REPLAY_MISMATCH: recomputation disagrees; investigate before use.
- P2_REPORT_DEPENDENCY_MISSING: install the optional reports extra above.
- P2_HISTORY_SOURCE_CHANGED/HASH_MISMATCH: original dependency binding no longer
  matches; do not bypass it or restore deleted messages to make a report pass.
- P2_ALREADY_RUNNING: finish/stop the other P2 writer first.

## Limits and next implementation

Current scope is saved historical replay, TP1/TP2 and explicit scenario costs.
This does not establish actual broker acceptance, commission, lot sizing, margin,
combined account risk, financing or live fills. It does not continuously generate
reports as messages arrive, execute orders, train models or extend TP3/TP4 policy.

Next: BUILD_P2_ACCOUNT_COST_EVIDENCE, starting with bounded read-only evidence
where available and preserving unknowns. Then bind broker/risk/lot constraints
and prepare prospective paired shadow collection. The separate six-month research
proposal remains a future program, not a Telegram-derived training job.
