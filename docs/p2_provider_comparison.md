# VIP versus free: bounded historical comparison

Generated 24 September 2026. The report is available at
`data/p2/reports/provider_comparison/index.html`, with detail in `report.json`.

## What the measured replay says

Signal window: 23 September 20:53:29 through 24 September 19:11:52 Dhaka.
Outcome prices run through 24 September 19:37:46 Dhaka: 252,663 Exness bid/ask ticks.
This is the overlap window selected by the 100-message VIP onboarding sample,
not two complete days or three months of both channels.

| Equal-policy measure | Free | VIP |
|---|---:|---:|
| Complete retained signal snapshots | 2 | 17 |
| Pairs that entered in the replay | 0 | 5 |
| Realized simulated USD before commission/swap | 0 | +41.388 |
| Floating simulated USD at cutoff | 0 | +11.961 |
| Tick-sampled drawdown USD | 0 | 24.628 |
| TP exits / SL exits, individual allocations | 0 / 0 | 8 / 1 |
| Allocations still open | 0 | 1 |

VIP's five pairs comprise three fully closed profitable pairs, one fully closed
losing pair, and one partly open pair. Both free signals exceeded the combined-risk
cap, so zero does not mean they lost or that their raw target paths were inferior.
VIP was more usable and produced a better conditional result under these rules
in this window. There is insufficient evidence for a general VIP/free ranking.

Important limitation: largest quote gap is 3,751.044 seconds (about 62.5 minutes).
One VIP portfolio pair spans that gap. Missing quotes cannot prove whether an
unseen stop/target touch occurred. Do not infer the gap was an outage or a scheduled
closure without separate evidence. The displayed result is conditional on the
observed ticks, not verified historical fills or a guaranteed lower bound.

## Rules held equal

Each channel starts an independent hypothetical $100 account. The same approved
settings apply: 0.01 lots per TP allocation, original SL, TP1/TP2, one active pair,
risk/spread/entry-distance/age checks, near LIMIT endpoint, one-hour expiry, and
qualified replacement of unfilled pending pairs. No new rehearsal is skipped.
Delivery is assumed 10 seconds after the saved edit/publication time for BOTH
channels; live-free latency is not advantaged over unknown VIP historical latency.
Original edits, deleted posts and missing formats may be unavailable.

Historical bid/ask and approved slippage are included. Contract/margin/stop
assumptions use current broker information. Commission and swap are zero in this
scenario, not claimed verified for these hypothetical positions. Limit allocations
are assumed to fill together, with no broker rejection/cancellation delay or
stop-out model. Provider management updates are not applied. Open trades remain
floating rather than becoming completed winners.

The free channel's reviewed `USE DOUBLE LOTSIZE` suffix is normalized in this
REPORT ONLY to avoid excluding complete signals solely because of that suffix.
One of the two free signals needed this. The production parser and approved lot
size are unchanged; the table shows live-parser support explicitly.

All 19 selected signals appear in the report, including rejections. Portfolio
columns respect overlapping trades. Independent columns evaluate each signal
alone from a new $100 account; their sum is not a viable portfolio result.
Exit times, stop/target order and holding-period gaps are shown per allocation.

## Commands and verification

Already run: bounded read-only quote download, report generation and repeat with
saved quotes. No trades, controller start/stop, Telegram download, .env edit or
ML training took place. Open the report now:

```powershell
Start-Process ".\data\p2\reports\provider_comparison\index.html"
```

To rebuild later, use the existing VS Code venv when the demo/recorder is stopped:

```powershell
python -m trading_app.services.p2_provider_comparison
# Optional read-only quote refresh (extends outcome cutoff, not signal window):
python -m trading_app.services.p2_provider_comparison --download --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Publication refuses an active source process rather than stopping it. Do not stop
trading just to regenerate this historical report. As with other managed detailed
reports, a new journal mutation/deletion/retention change invalidates its files.
Do not make unmanaged permanent copies of source-derived detail. Rebuild before
the source window expires; changed source selection requires refreshed metadata.

Tests already run: 8 new comparison tests, 15 day-audit tests, 16 pending-study
tests, all passed. They check equal rules/delay, stop before later targets, open
legs, gaps, cohort boundaries, report-only normalization, source preservation,
HTML escaping and deletion invalidation. Exact commands:

```powershell
python -m unittest discover -s tests -p "test_p2_provider_comparison.py" -q
python -m unittest discover -s tests -p "test_p2_day_audit.py" -q
python -m unittest discover -s tests -p "test_p2_pending_study.py" -q
```

The saved JSON totals and per-signal entries/exits were inspected. Software tests
validate calculations, not strategy profitability. Next remains actual VIP demo
observation and Phase 2 acceptance, with the existing account and risk policy.
