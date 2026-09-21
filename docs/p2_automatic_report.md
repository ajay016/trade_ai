# Automatic local P2 report

Implemented 21 September 2026. This replaces the need for an assistant to manually
rebuild the daily analysis. It uses local Python calculations, with no AI/model/API
usage. It is separate from order execution and the Telegram recorder.

## Start and use

Open this repository in VS Code and select `venv\Scripts\python.exe`. Keep the
existing demo controller/recorder running in its own terminal to save new messages.
MT5 must be connected to the configured Exness account for fresh broker quotes.
In a **second terminal**, start reporting:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_day_report --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Open **http://127.0.0.1:8766/** in your browser. This is the automatic page; the
old `data/p2/reports/day_audit/index.html` file remains a static snapshot.

The command runs until Ctrl+C or PC shutdown. Ctrl+C in this reporting terminal
stops reporting only. It cannot stop/start demo trading or send/close orders.
After restarting your PC, start this command again alongside the demo controller.
It does not install automatic Windows startup. No .env/install changes needed.

Default behavior:

- Rebuild analysis every five minutes; browser refreshes every 30 seconds.
- Follow today's date in Bangladesh time, rolling over at midnight.
- Read messages already saved by the recorder; do not create another Telegram
  session or retrieve channel history. Reporting alone does not collect signals.
- Download only new broker ticks plus a two-second replacement overlap after
  initial collection. An earlier new signal or settings change triggers a full
  bounded refresh. Source and download receipt times remain separate.
- Show signal outcomes, hypothetical portfolio totals, event times and charts.
  Signal-path counts are not actual account trade counts or realized profits.
- Show last refresh/error and market-data cutoff. Connection errors are logged
  without private content and retried on the next five-minute cycle. If source
  data is unchanged, a previous report may remain visible with its old cutoff
  and a refresh-failure warning. It is not presented as newly collected data.
- Hide cached content when source/settings change, source is deleted, retention
  expires or the local day changes; rebuild on the next refresh. Browser caching
  is disabled. No report content is published outside this PC.

If no signals were saved today, the page waits; it cannot invent missing messages.
Keep the PC awake, MT5/internet connected, and both required terminal processes
open for continuous fresh reporting and demo operation. Closing this chat is fine.

## Optional commands

```powershell
# Fixed past date instead of automatic current-day rollover.
python -m trading_app.services.p2_day_report --date 2026-09-21

# Offline verification from saved ticks; does NOT fetch newer prices.
python -m trading_app.services.p2_day_report --date 2026-09-21 --saved-only

# Read-only status endpoint, when the reporting process is running.
Invoke-RestMethod http://127.0.0.1:8766/status.json

# Focused offline tests; no trading or MT5 connection.
python -m unittest discover -s tests -p "test_p2_day*.py" -v
```

Only run one report process. `--port 8767` can select a different available port;
`--interval 300` sets refresh frequency (30–3600 seconds). A port conflict means
another process owns that port. Report-lock contention never means the demo
controller needs stopping. `/report.json` returns the current source-validated
analysis for later inspection. No generic filesystem or trading endpoints exist.

The report server binds to 127.0.0.1 only. It is not a public/multi-user website
or VPS deployment. Derived output is kept in memory and validated against the
retained source on every request; saved broker ticks support later regeneration.
Only the selected signal day is analyzed, through that day's boundary: a trade
unresolved at midnight is not silently declared a win/loss on a later date.

## Verification and current findings

26 focused tests passed in 0.756 seconds: existing daily chronology plus new
report HTTP routing/refresh headers, source deletion/settings/retention guards,
midnight rollover, failure recovery, secret-free errors, separate lock ownership,
and incremental tick collection with overlap replacement (no duplicated ticks).
A temporary real local server served the saved eight-signal HTML charts and JSON
successfully, then was stopped. It sent no orders and did not touch the controller.
A separate real MT5 read-only refresh succeeded: 110,269 ticks through 23:00:32
Bangladesh time, same eight-signal counts: four both-target paths, three original
stop-outs, one unresolved. This refresh did not collect additional Telegram posts.
No continuous reporting process was left running by these checks; owner starts
the command above. No demo controller, approval, risk rule or .env change occurred.

See [p2_daily_audit.md](p2_daily_audit.md) for the matched portfolio comparison:
the current rule tied for lowest loss among tested alternatives, not profitability.
Next trading capability: evaluate pending-entry instructions across the retained
sample and implement supported pending orders with cancellation/expiry/exposure
handling after validation. Current demo operation can continue alongside research.
