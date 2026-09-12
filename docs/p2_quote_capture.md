# P2 paired read-only quote capture

## Update: optional explicit pre-capture settings

12 September: record accepts --scenario data/p2/market/shadow_scenario.json for
paired collection after p2_scenario check succeeds. Complete settings, allowlisted
provider and current broker facts are checked, then the settings are stored in
START before sampling. See [p2_scenario.md](p2_scenario.md) for the full workflow,
14 new tests and limitations. Existing collection without --scenario still works.

10 September update: [p2_history.md](p2_history.md) now provides bounded broker
history collection/resume and offline context/initial-level review. Three real
historical signal windows were inspected; 210 P2 tests pass. Historical and live
spread differ in an exact-time reference comparison, so no executable profitability
is inferred. History remains distinct from live-capture quotes; same batch receipt
times are real, not modified for the live replay schema. Stop other P2 writers
before running history commands; later projection rebuilds may replace its cache.

10 September: [p2_context.md](p2_context.md) adds an offline pre-signal descriptive
report using verified captures, with separate linked TP1/TP2 claims and explicit
unknown coverage. It holds both writer locks; stop recording/replay writers first.
Context preserves a matching existing shadow replay; running lifecycle/replay
later may replace context, which can be rebuilt. 190 P2 tests passed; no provider
P&L measured and no new live collection in that implementation turn.

Implemented 9 September 2026: `p2-quote-capture-1.0.0`.
BUILD_P2_PAIRED_READ_ONLY_QUOTE_CAPTURE adds a foreground command that runs the
existing Telegram recorder alongside a separate ICMarkets demo quote reader.
It has no order, position-management, paid API, ML or deployment capability.

## What was built and why

P2's replay now has an acquisition path for real broker bid/ask observations.
Each capture stores actual post-call local receipt, original raw broker timestamps,
explicit source-clock interpretation, bid/ask, and measured symbol facts. This
allows later pairing with Telegram's separately recorded local receipts without
inventing old message arrival or silently replacing invalid source timestamps.

The adapter reuses the existing installed MetaTrader5 package and existing
ICMarkets DST helper. It does not edit P1's gateway, schemas or source datasets.
The current shared reader timestamps before its terminal call and can substitute
receipt for a bad source time; P2 uses its own narrow read-only adapter instead.
No P1 research or sealed outcome was opened or rerun.

One command owns two OS locks and both collectors. Failure/cancellation stops
the sibling collector, closes both clients, and releases the locks after cleanup.
Raw quote records are fsynced with a chained hash. Each invocation gets a new
directory; restarting never overwrites a prior capture or invents a continuous
history across downtime. Inspect rebuilds exports from complete valid commits.

The measured contract size, minimum/maximum/step lots and point-converted
stop/freeze distances populate a **partial** replay template. Commission, slippage,
experimental lot allocation, combined risk and freshness/latency limits remain null.
The existing replay validator rejects that incomplete template. A Standard account
label is not silently converted to measured zero commission. No deals or order
history are requested, and no risk/timeout default is introduced.

## Actual evidence and limits

**Latest clean verification:** after the owner changed the Windows time peer,
agent measured -0.0041 to -0.0042 seconds against Cloudflare. No further clock
repair is needed now. New paired run 20260909T173019Z-78f0b0f6 (17:30:19-17:31:19
UTC) saved **230 samples / 173 distinct quotes / 57 duplicate snapshots**, with
no quality issues and quotes_exported=true. Spread was 0.17-0.19 price units,
source-to-receipt ages 0.169966-0.423385s, maximum observed quote gap 1.271s.
Both collectors stopped normally. There was one retained backfill revision in
that window and zero live revisions; this is no evidence of strategy performance.
Agent reopened and validated the 232 chained raw records and 173 saved quotes,
matched the summary hash and confirmed the incomplete template is rejected.
171 P2 tests passed in 3.274s; selftest also passed and its saved report was read.

Saved journal now contains 374 historical revisions and 27 suppressed keys with
reason UNAVAILABLE_OR_DELETED and unknown source deletion time. These are not
confirmed deletions. Replay recheck verified all 374 source/events and 30 signals;
all 30 historical signals stay excluded. No quote/scenario arguments were supplied
to that replay audit, so it correctly reports no price inputs and no P&L. Existing
clean quotes remain separately available. Older history cursor is still 84490.

**Earlier failed capture, preserved for diagnosis:**

The first real paired minute saved 232 broker observations and 200 Telegram
revisions received in the quote window, including one LIVE_CAPTURE revision.
The journal then held 400 revisions: 399 historical and one live. This proves
simultaneous collection occurred; a live revision is not necessarily a new signal.
Both collectors stopped. The older history cursor remained unchanged.

At that checkpoint every quote failed source-time validation: the PC was about
30.23 seconds behind two independent NTP probes, even after subtracting the
explicit configured three-hour ICMarkets server-clock offset. The failed run
was retained, and no replay quote export was produced. Measured raw spread was
0.15 XAUUSD price units in that minute; this spread observation does not repair
its timing. Broker facts were contract size 100, lot minimum/step 0.01, maximum
100, and observed stop/freeze distances zero. These are that snapshot's facts,
not permanent broker guarantees or an approved risk policy.

The resulting actual saved-journal replay audit recognized 30 historical signals;
all remained excluded from fresh entry. No P&L was measured. Later clean capture
evidence, if available, is recorded at the top of p2_handoff.md.

Tests cover read-only adapter identity checks, post-call receipts, raw timestamp
preservation, explicit DST conversion without hiding independent PC skew, missing/
future/stale/crossed quotes, duplicate snapshots, conflicting tied timestamps,
account/spec changes, retries, hash tampering, torn tails, export verification,
source cleanup, locks and paired failure cancellation. The synthetic selftest
persists four invented samples, exports three distinct quotes and preserves the
first duplicate receipt. It reopens/rebuilds saved files identically and leaves
commission/risk settings unset. Exact final test counts are in the handoff.

## Files and functions

| File/function | Purpose |
| --- | --- |
| `src/trading_app/p2/shadow/quote_capture.py`: `LocalMT5Source` | Checks actual demo identity, exact expected server, USD profit currency and stable account identity in memory; reads whitelisted symbol facts and latest quotes; timestamps after calls. Account numbers are never serialized/logged. |
| Same file: `CaptureLog`, `read_log` | Fsynced hash-chain storage, complete-commit verification and detection of a torn tail. No raw source rewriting. |
| Same file: `capture` | Bounded polling, per-poll identity/spec checks, explicit clock quality, finite retries and shutdown. |
| Same file: `materialize` | Reconstructs distinct quotes, checks chronology, records spread/age/gap statistics, writes a partial scenario template and verifies exported bytes. An incomplete/problematic run has no quote export; a stale export is removed. |
| `src/trading_app/services/p2_capture.py`: `run`, `paired_jobs` | Single foreground paired command, two locks, sibling failure/cancellation cleanup and aggregate temporal-overlap counts. |
| Same file: `selected_run`, `main` | Validated run selection, inspect/status/record commands, P2-only terminal/server/clock overrides and safe errors. |
| `src/trading_app/services/p2_capture_selftest.py` | Invented source/clock and saved-file selftest; no external connections. |
| `tests/test_p2_capture.py` | Adapter, capture durability, clock, privacy, CLI and paired-task tests. |

Files are under ignored `data/p2/market/<run-id>/`:

- `capture.jsonl`: committed START/SAMPLE/ISSUE/END records and hashes.
- `quotes.jsonl`: existing replay-compatible quotes, only for a clean completed run.
- `replay_assumptions.template.json`: supported fields with measured facts and
  explicit nulls; not a runnable or approved scenario yet.
- `summary.json`: rebuilt capture evidence, quality issues and measured statistics.

`data/p2/market/latest.json` selects the newest run. Pair summary is
`data/p2/reports/capture_summary.json`. Heartbeats are `data/p2/state/quotes_status.json`
and the existing Telegram status. `data/p2/reports/capture_selftest.json` contains
only invented quotes. Telegram bodies remain in the existing privacy-managed
journal; market artifacts contain no copied signal bodies, IDs or prices derived
from signals. Ordinary broker bid/ask data are independent of Telegram retention.

## Run locally

Open the same repository in VS Code, select `venv\Scripts\python.exe`, and use
the existing PowerShell terminal. No install or new venv is needed:

```powershell
.\venv\Scripts\Activate.ps1
```

MT5 must be connected to the owner's ICMarkets demo account. Login inside MT5;
never paste credentials here. No need to enable algorithmic order execution.
No `.env` edit is needed for the commands below. Both ICMarkets and commented
Exness blocks in `.env.example` remain intact, with no new configuration keys.

The actual installed terminal was `C:\Program Files\MetaTrader 5\terminal64.exe`.
The connected server was ICMarketsSC-Demo, whereas the existing shared config said
ICMarkets-Demo and had no terminal path. The following overrides affect only P2
for this invocation; shared/P1 config is preserved. The clock mode explicitly uses
the existing TRADE_AI_MT5_HISTORY_OFFSET_MODE=ICMARKETS_US_DST configuration and
was chosen after observing the raw broker clock. Default mode is utc and performs
no conversion. Never choose a mode simply to hide a skew warning.

**Already run by the agent; no need to repeat completed checks:**

```powershell
python -m unittest discover -s tests -p "test_p2*.py"
python -m trading_app.services.p2_capture_selftest
python -m trading_app.services.p2_capture record --seconds 60 --interval 0.25 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
python -m trading_app.services.p2_capture status
python -m trading_app.services.p2_capture inspect --run-id latest
python -m trading_app.services.p2_shadow_replay --provider fxtradingvision
```

The suite checks all P2 code using temporary/fake stores. Selftest success is
P2_CAPTURE_SYNTHETIC_OK, samples=4, distinct_quotes=3, duplicate_snapshots=1,
saved_rebuild_identical=true. Record runs both collectors for the requested
duration; interval controls snapshot polling, not strategy risk or timeout.
Status can run concurrently. Inspect must wait until quote capture stops.
Replay automatically refreshes parsing/lifecycle and audits retained signals;
without quote/scenario arguments it does not measure price outcomes.

Record success means collection completed. `P2_QUOTES_CAPTURED` and
quotes_exported=true additionally mean a validated quote sequence was saved.
`P2_QUOTES_NOT_REPLAY_READY` reports why export was withheld. Neither status means
commission was measured, assumptions are complete or a strategy is profitable.
End state STOPPED is expected. No collector is left running by an inactive chat.

For another bounded paired run, repeat the record command after resolving reported
quality problems. A new run directory is created; repeat collection is not a status
check. Supported duration is 1..3600 seconds and interval 0.1..5 seconds. Ctrl+C
stops both collectors. Native MT5 calls can delay cleanup; no unattended restart
service/process watchdog is implemented. Telegram still performs bounded recent
head recovery with no requested older-history pages; recovered rows stay backfill.

Quote-only diagnostic, without connecting Telegram:

```powershell
python -m trading_app.services.p2_capture record --quotes-only --seconds 3 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
```

Read saved reports yourself (agent also inspects these actual files):

```powershell
Get-Content .\data\p2\reports\capture_summary.json
Get-Content .\data\p2\reports\capture_selftest.json
```

Do not run a separate Telegram record/history/parser/lifecycle/replay/maintenance
writer while paired capture owns `.secrets/p2/process.lock`. Quote recording and
inspect also own `.secrets/p2/quotes.lock`. P2_ALREADY_RUNNING means stop the
earlier command; never delete an active lock. Tests/status/report reads can run
alongside collection. MT5 terminal account changes during a run are rejected.

## Clock and connection troubleshooting

- P2_MT5_CONNECTION_FAILED: open MT5, complete startup/login, and use the correct
  executable path. Initial autodiscovery failed with -10003; an unready terminal
  also timed out with -10005. Those were real local connection problems.
- P2_MT5_IDENTITY_MISMATCH/CHANGED: actual account is missing, not demo, wrong
  server/currency, or changed. Use exact local server selection; do not weaken it.
- SOURCE_TIME_FUTURE: inspect the original timestamp and explicit clock convention.
  P2 never substitutes receipt or a fitted offset. PC synchronization is separate.
- P2_MT5_SPEC_CHANGED: a rule changed mid-run; inspect retained evidence and start
  a new run. The old rule is not silently applied to new quotes.
- P2_CAPTURE_HASH_MISMATCH or interrupted capture: preserve raw data, inspect and
  investigate; no complete/replay-ready output is invented.

Read-only clock checks used by the agent:

```powershell
w32tm /query /status
w32tm /stripchart /computer:time.windows.com /samples:3 /dataonly
w32tm /stripchart /computer:time.cloudflare.com /samples:3 /dataonly
```

A positive ~30-second offset was measured against both peers. Windows Time was
stopped; starting it from the agent process failed for lack of OS administrator
rights, not because Codex auto-review rejected it. Owner started the service, but
resync initially reported no time data. The following recovery commands were
provided for **Administrator PowerShell**, not routine project execution:

```powershell
Start-Service W32Time
w32tm /config /manualpeerlist:"time.cloudflare.com,0x8" /syncfromflags:manual /update
Restart-Service W32Time
w32tm /resync /rediscover
```

They change the Windows time source. Check the latest handoff for the actual
outcome before repeating them. Never rewrite already recorded receipts after
adjusting the PC clock; start a fresh capture and keep earlier timing failures.

## Remaining work

Latest-tick polling can miss intermediate prices. Duplicate snapshots are removed
while retaining the first receipt, but a tied timestamp with different prices is
ambiguous and blocks export. No tick-history recovery, sequence-complete feed,
exchange queue, real fill latency, commission verification, account margin,
hedging/netting execution, position management, ML or strategy validation is built.
The quote's tradable flag reflects full symbol trade mode, not a broker session or
order-check guarantee. All rejection flags remain explicit simulation inputs.

Next is to complete a measured cost/scenario contract and bind a clean capture to
the replay, while collecting enough genuinely new signal/quote overlap. Keep
missing assumptions explicit. No claim about provider profitability is supported.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

Primary references checked during implementation:
[MetaQuotes latest tick](https://www.mql5.com/en/docs/python_metatrader5/mt5symbolinfotick_py),
[symbol information](https://www.mql5.com/en/docs/python_metatrader5/mt5symbolinfo_py),
[Microsoft Windows Time commands](https://learn.microsoft.com/en-us/windows-server/networking/windows-time-service/windows-time-service-tools-and-settings),
[Cloudflare time configuration](https://developers.cloudflare.com/time-services/ntp/usage/).
