# P2 bounded capture rotation — 15 September 2026

## Latest: quote readiness and stop-on-bad-quotes — 15 September 2026

The coordinator now stops with `P2_LOOP_QUOTES_REQUIRE_REVIEW` after a segment
has quote issues or no clean quote export. Its completed raw segment is retained,
phase becomes `STOPPED_REQUIRES_REVIEW`, and later segments await explicit resume.
Resuming keeps that bad segment in the record; it does not turn it into a clean
capture. This supersedes the earlier behavior of continuing through stale segments.

New `p2/shadow/quote_readiness.py: inspect_readiness()` verifies saved logs and
reports source/receipt clocks, age including rejected samples, quality counts,
connection counts, and whether an advancing clean quote window was observed.
`services/p2_capture.py` exposes it through `readiness` and saves
`data/p2/reports/quote_readiness.json`. Inspection regenerates existing derived
capture exports/summary, under the quote lock, but leaves the raw log unchanged.
`p2/shadow/quote_capture.py: LocalMT5Source.poll()` now records only the terminal's
connection boolean; disconnected/unknown connections exclude even recent cached
quotes. No account identifiers or terminal-info objects are saved. Old captures
have UNKNOWN connection status; that does not prove disconnection.

Already run in this implementation:

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_capture record --seconds 10 --interval 1 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
.\venv\Scripts\python.exe -m trading_app.services.p2_capture readiness --run-id 20260914T215142Z-32d9901d
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2*.py" -q
```

The ten-second command was attempted twice (normal and outside sandbox); both
failed with `P2_MT5_CONNECTION_FAILED` before quote capture. A terminal process
exists at the specified path, but that does not prove Python/account connectivity.
Owner was asked to open MT5 and confirm connected, updating XAUUSD quotes. No
longer session was started. Do not keep retrying before resolving terminal access.

The readiness command inspected the actual saved second segment from the earlier
smoke: 3 STALE_QUOTE snapshots, 0 usable quotes, source ages 3163.012109–3165.026920
seconds (about 52 minutes 43–45 seconds), unchanged source timestamp throughout,
and 3 UNKNOWN connection observations. It correctly returned
`P2_CAPTURE_WINDOW_REQUIRES_REVIEW`. This establishes old quotes, not their cause.
The report JSON was also reopened from disk. Earlier TP/SL findings are unchanged.

**389 P2 tests passed in 20.094 seconds**. Five new tests cover cached quotes on
disconnected/unknown terminals, stale-age explanation without modifying raw logs,
clean-window scope, repeated snapshots without source advancement, and stopping
rotation until explicit resume. No strategy result, orders, ML, P1 run or .env
change. Existing ICMarkets and commented Exness settings remain intact.

After MT5 is connected, run the short two-minute paired command below, then:

```powershell
python -m trading_app.services.p2_capture readiness --run-id latest
```

Use the run ID printed by that new capture when possible. If capture fails before
START, `latest` still refers to an older capture; always check printed run ID and
timestamps. `P2_CAPTURE_WINDOW_READY` means at least two distinct usable quotes in
that saved window, not current connectivity, full Telegram coverage or approved
shadow settings. CLI exit zero means inspection succeeded even if review is needed.
`TERMINAL_DISCONNECTED` means the sampled terminal reported disconnected;
`TERMINAL_CONNECTION_UNKNOWN` means that status could not be established. Do not
increase quote-age limits or change clock offsets just to make stale data pass.

Next remains a successful fresh short capture, explicit shadow assumptions, and
then an extended local forward trial. Those shadow settings remain incomplete;
no risk/commission defaults were invented. The commands and original rotation
evidence below remain available; earlier successful smoke is historical evidence.

P2 can now run several consecutive paired Telegram/MT5 recording segments from
one foreground command, save each capture ID durably, and explicitly resume the
remaining segment budget after interruption. This removes manual hourly restarts.
It does not place orders or automatically evaluate signals as they arrive.

## What changed

- `src/trading_app/services/p2_capture_loop.py`: `run()` coordinates bounded
  segments, freezes optional scenario identity, and stops on failures;
  `save()`/`read_state()` atomically persist and verify the checkpoint;
  `public_status()` exposes progress and issues without message bodies or secrets.
- `src/trading_app/p2/shadow/quote_capture.py`: `capture()` calls `on_started`
  after the durable START record and before sampling. Recovery links the exact
  capture instead of guessing from a global latest pointer.
- `src/trading_app/services/p2_capture.py`: forwards that callback through the
  existing paired recorder. Existing client cleanup, reconnect bounds and locks
  remain in force.
- `tests/test_p2_capture_loop.py`: six offline tests cover rotation, completed
  resume, failed/interrupted attempts, exact run linkage, changed scenario,
  size/sample bounds, checkpoint corruption and callback-before-sampling.

Loop state is ignored runtime data under `data/p2/market/loops/<loop-id>/`.
The coordinator lock is under ignored `.secrets/p2/`. No new `.env` keys are
needed; `.env` and `.env.example`, including ICMarkets and commented Exness
configuration, were left unchanged.

## Commands already run and evidence inspected

Using the existing repository interpreter:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_capture_loop.py" -q
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2*.py" -q
.\venv\Scripts\python.exe -m trading_app.services.p2_capture_loop record --segments 2 --seconds 3 --interval 1 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
.\venv\Scripts\python.exe -m trading_app.services.p2_capture_loop status --loop-id 20260914T215131Z-abc459d9
```

The six focused tests passed in 0.538 seconds; all **384 P2 tests passed** in
17.736 seconds. Tests establish software behavior, not strategy performance.

The real read-only loop `20260914T215131Z-abc459d9` completed two segments and
stopped automatically with `COMPLETE_WITH_REVIEW`. Both Telegram/MT5 paired calls
returned normally. The two raw capture logs were reopened with `read_log()`:
each had START, three SAMPLE records and END, with no torn tail and valid hashes.

| Capture ID | Start UTC | End UTC | Result |
| --- | --- | --- | --- |
| `20260914T215132Z-e300f0c1` | 2026-09-14 21:51:38.003056 | 21:51:41.013836 | STALE_QUOTE; no quote export |
| `20260914T215142Z-32d9901d` | 2026-09-14 21:51:42.276950 | 21:51:45.288457 | STALE_QUOTE; no quote export |

Total recording windows: 6.022287 seconds; rotation gap: **1.263114 seconds**.
The first sample in segment 1 carried source time September 11 20:56:57.576 UTC;
segment 2's first sample carried September 14 20:58:59.276 UTC. Both were older
than their local receipt times. The reason MT5 returned these old ticks was not
established. Raw evidence was retained, but these runs cannot supply eligible
shadow quotes. No new signal outcome or profitability conclusion was produced.
Historical findings remain unchanged. P1 was not run; no orders or ML were run.

You do not need to repeat the completed six-second smoke or its tests. Repeating
`record` creates a new loop and new captures; `status` is safe to repeat. No
collector from this smoke remains running.

## Run a new trial locally

Open this repository folder in VS Code. Select `venv\Scripts\python.exe` using
**Python: Select Interpreter**. Keep MT5 logged into the expected demo server.
Stop other P2 recording commands before starting; the loop lock excludes another
loop, while existing child locks protect each segment, not the whole interval
between segments. Do not launch a second standalone recorder beside this loop.

```powershell
Set-Location "E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai"
.\venv\Scripts\Activate.ps1
```

First run a new two-minute check when MT5 displays current, updating gold quotes:

```powershell
python -m trading_app.services.p2_capture_loop record --segments 2 --seconds 60 --interval 1 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
```

In a second terminal, using the same interpreter:

```powershell
python -m trading_app.services.p2_capture_loop status
python -m trading_app.services.p2_capture status
```

The first command shows loop attempts; the second shows the existing paired
capture status/heartbeat. `COMPLETE`, empty `quote_issues` and
`quotes_exported: true` for both segments indicate clean quote recording. They
do not prove uninterrupted Telegram coverage or profitable signals.

After a clean short check, this NEW command runs eight one-hour segments:

```powershell
python -m trading_app.services.p2_capture_loop record --segments 8 --seconds 3600 --interval 1 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe" --expected-server ICMarketsSC-Demo --source-clock icmarkets-server
```

This longer command was **not run** in this implementation. Keep the PC powered,
awake, online, MT5 connected and the recording terminal open throughout it. The
screen may be off. Code development and later offline analysis do not require
continuous power. An inactive chat does not monitor the program.

Ctrl+C in the recording terminal stops collection and saves reviewable progress;
native client cleanup may take time. Inspect status, resolve the cause, then
explicitly resume using the printed loop ID (or `latest`):

```powershell
python -m trading_app.services.p2_capture_loop resume --loop-id latest
```

Resume uses saved settings. An interrupted attempt stays marked for review and
counts toward the original segment budget; it is not silently repeated or called
complete. Only remaining segments run. Resuming an already completed loop starts
no new captures. Missing prices and Telegram revisions cannot be reconstructed
by this checkpoint. Do not edit checkpoint JSON manually.

## Bounds, failures and next step

- One loop supports 1–24 segments, 1–3600 seconds each, 0.1–5 second polling, and
  at most 95,000 nominal samples in aggregate. This leaves room below the existing
  combined-report quote ceiling. Initialization/rotation adds wall-clock time.
- Both clients reconnect between segments, so there are explicit coverage gaps.
  Existing within-segment reconnect limits apply; a failed segment stops the
  coordinator until explicit resume. There is no Windows auto-start service,
  automatic crash restart, background alerting or VPS deployment.
- `COMPLETE_WITH_REVIEW` / `STALE_QUOTE`: inspect MT5 quote freshness and status;
  old prices remain excluded. `STOPPED_REQUIRES_REVIEW`: inspect status and fix
  the connection/configuration before resume. Writer-lock errors usually mean
  another recorder is active; do not delete active locks.
- `P2_LOOP_SAMPLE_LIMIT`: reduce segments/duration or increase the polling interval.
  `P2_LOOP_SCENARIO_CHANGED`: restore the original scenario or start a new loop;
  do not mix policies in one study. `P2_LOOP_STATE_INVALID`: checkpoint damaged;
  preserve it for inspection. `P2_LOOP_LOCAL_FAILURE` suppresses private exception
  details and can include unavailable local files or clients.
- An optional `--scenario data/p2/market/shadow_scenario.json` on `record` requires
  a complete scenario before capture. The current local scenario still has nine
  unset operating values; this turn neither selected nor changed them. Collection
  without a scenario is allowed, but does not establish an approved shadow policy.
- Next: obtain a clean short paired capture, settle explicit shadow assumptions,
  then run an extended local forward trial and build the existing combined
  receipt-based shadow report. Automatic report generation is not part of this
  coordinator. See [p2_shadow_market_entry.md](p2_shadow_market_entry.md) for
  scenario/report commands and [project_commands.md](project_commands.md) for the
  complete existing command reference. P1's saved next step remains
  `LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL`.
