# Start and operate the VIP channel demo

Completed 24 September 2026. The same repository, venv, Telegram session, MT5
account and execution ledger are used. The owner selected FXTV | VIP 3.0.

## What is already done

- Confirmed the old controller STOPPED; no new controller was started.
- Resolved the exact joined VIP channel locally and passed the existing access
  and protection checks. No invite links, credentials or channel IDs are in Git.
- Retrieved 100 accessible messages from 23 September 14:53:29 through
  24 September 13:11:52 UTC (20:53:29 through 19:11:52 Dhaka). These are backfill
  observations; original live receipt times and missed revisions are unknown.
- Reviewed and parsed 17 complete signal snapshots: 11 immediate-entry and 6
  LIMIT instructions. All 17 entry, SL, TP1 and TP2 sets were checked against
  saved source text. Other results: 44 irrelevant, 39 unsupported update/media/
  commentary messages. This is format coverage, not 17 winning trades.
- Changed ONLY `P2_CHANNELS` in the ignored local `.env` to the locally resolved
  VIP ID under `fxtradingvision_vip`. No owner .env edits are required now.
  Credentials, retention and existing review-date keys were left unchanged.
- Retained free-channel records/binding under existing retention. Free messages
  are no longer an active source. Do not reuse `fxtradingvision` for the VIP ID.
- Read-only MT5 check at 13:24:03 UTC: connected Exness USD hedging demo,
  trading allowed, zero open positions/pending orders, balance/equity $79.53.
  Old realized loss $20.47 and one earlier attempt remain recorded.
- Existing signed account approval and broker rehearsal remain valid. This
  switch does not impose another first-signal rehearsal. Normal checks still
  apply; expired/deleted/conflicting proof can invalidate readiness later.

No orders, live trading session, ML training or historical profitability test
were run. Private summary: `data/p2/reports/vip_onboarding_summary.json`.

## Run now

Open this repository in VS Code, select `venv\Scripts\python.exe`, and keep MT5
connected to the same approved Exness demo with Algo Trading enabled. If a
controller is already running, use it or stop it first; never launch two.

Trading terminal:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

Second activated terminal:

```powershell
python -m trading_app.services.p2_demo_run status
# Stop an older REPORT watcher first, if one is already running.
python -m trading_app.services.p2_demo_acceptance
Start-Process ".\data\p2\reports\acceptance\index.html"
python -m trading_app.services.p2_demo_acceptance --watch
```

Fresh heartbeat, CONNECTED_IDLE/RECORDING, DEMO_EXECUTION and orders_enabled:true
indicate the controller can evaluate new signals. It runs continuously until
stopped or a fault requires attention. PC awake, internet and MT5 are required.
The reporter is separate and read-only. Its timeline labels providers; retained
free and VIP records may coexist in reports, so do not attribute pooled results
to VIP alone. No existing acceptance observations or account history were reset.

Press Ctrl+C in the trading terminal to stop the controller, or from another:

```powershell
python -m trading_app.services.p2_demo_run stop
```

Wait for STOPPED/the trading prompt. Stopping does not close broker positions
or cancel pending orders. Ctrl+C in the REPORT terminal stops only reporting.
Do not repeat resume unless a new durable halt requires reconciliation. Do not
run channels/history/parse or a standalone recorder concurrently with demo.

## Supported behavior and limits

The VIP-specific grammar accepts the reviewed complete NEW TRADE IDEA envelope,
an unnumbered first `TP` followed by explicit `TP 2`, numeric entry/SL and reviewed
footer. Numbered targets remain supported. Duplicate/ambiguous targets, unknown
extra instructions and invalid price geometry are rejected. Both DOUBLE LOT and
DOUBLE LOTSIZE are recorded as provider notes; neither can change approved lots.
The free parser's accepted forms remain unchanged.

Trading still uses two separate 0.01-lot allocations, TP1/TP2 and the original SL.
Saved PENDING_V1 remains active. Existing risk, spread, entry-distance, age,
exposure and broker checks can reject signals. Informal OPEN GOLD SELLS/BUYS,
unlinked close/cancel/SL-change updates and unsupported media cannot create trades.
Not every VIP message is a complete signal. General provider management updates
are not a replacement for the approved KEEP_ORIGINAL_SL policy. Backfill and old
edited messages are never fresh trading opportunities. VIP profitability is unknown.

## Validation and next step

Already run (optional to repeat while the demo is stopped for parsing):

```powershell
python -m trading_app.services.p2_parse --provider fxtradingvision_vip
python -m unittest discover -s tests -p "test_p2_vip_provider.py" -q
python -m unittest discover -s tests -p "test_p2*.py" -q
```

Nine VIP tests passed in 0.421 seconds; full 734 P2 tests passed in 40.955 seconds.
Tests use invented prices and identities. Migration integration confirms retained
broker proof, rejected backfill, deselected free messages, and two 0.01-lot fills
from a fresh synthetic VIP message. Real checks verify access, format and account
readiness only; they do not prove future fills or profits.

Next: start VIP demo, keep the acceptance watcher running, and inspect actual
fresh decisions/fills. Phase 2 acceptance remains the existing finite observation
plan; no new phase, ML cycle or P1 change. All later hosting/multi-user/live-money
milestones remain as documented in `p2_delivery_roadmap.md`.
