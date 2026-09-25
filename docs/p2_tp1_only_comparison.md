# TP1-only comparison - 26 September 2026

The requested TP1-only policy already exists in the offline study as `both_tp1`.
This focused report extracts those results and checks the detailed 10s ledgers.
No new quote replay or demo-policy change was performed this turn.

## Exact comparison

- Same 513 recognized VIP snapshots, 26 June-24 September 2026, and 19,218,796 saved Exness bid/ask ticks.
- Split: 0.01 lot at TP1 plus 0.01 at TP2. TP1-only: both allocations target TP1 from entry; the entire 0.02 lots exits there. No TP2 runner.
- Both retain SL and losing-only opposite-signal replacement. A trade can close at SL or replacement before TP1.
- Equal initial volume isolates exit choice. One 0.01-lot trade total is a different sizing experiment, not tested here.
- Same entry rules and assumed source-to-arrival delays. Earlier TP1 closure frees the slot for more later signals, so entered counts differ.
- Capped SL uses a fixed below-$500 reference; it does not simulate equity crossing that threshold.
- Capital-unconstrained: balance, margin, stop-out and cumulative loss budget are not applied. These are not forecasts for the current $100 account.
- 0.10 adverse slippage; commission/swap zero assumptions, not verified charges. Shared split-baseline eligibility remains: three signals missing TP1/TP2 were excluded at 10s. This is not an expanded TP1-only parser.

## Losing-only opposite replacement results

| Delay | SL | Exit | Entered | Wins | Losses | Win rate | Net $ | Drawdown $ |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 10s | original | TP1 + TP2 | 295 | 245 | 50 | 83.1% | +444.30 | 195.48 |
| 10s | original | All at TP1 | 324 | 282 | 42 | 87.0% | +333.80 | 202.00 |
| 10s | cap | TP1 + TP2 | 296 | 244 | 52 | 82.4% | +390.06 | 215.78 |
| 10s | cap | All at TP1 | 325 | 281 | 44 | 86.5% | +280.91 | 208.96 |
| 60s | original | TP1 + TP2 | 235 | 193 | 42 | 82.1% | +358.63 | 179.82 |
| 60s | original | All at TP1 | 256 | 219 | 37 | 85.5% | +208.73 | 181.20 |
| 60s | cap | TP1 + TP2 | 235 | 192 | 43 | 81.7% | +365.62 | 145.92 |
| 60s | cap | All at TP1 | 256 | 218 | 38 | 85.2% | +223.26 | 157.94 |
| 120s | original | TP1 + TP2 | 221 | 176 | 45 | 79.6% | +223.75 | 253.19 |
| 120s | original | All at TP1 | 242 | 202 | 40 | 83.5% | +97.35 | 252.84 |
| 120s | cap | TP1 + TP2 | 221 | 175 | 46 | 79.2% | +257.20 | 212.59 |
| 120s | cap | All at TP1 | 242 | 201 | 41 | 83.1% | +136.82 | 212.32 |

TP1-only earns less in all six matched comparisons above. Higher win rate does
not compensate for smaller winners; drawdown is not consistently lower. This
neither proves TP2 always better in the future nor validates a per-signal selector.

At 10s capped SL: split gains $2,016.85, losses $1,626.79; TP1-only gains $1,860.44,
losses $1,579.53. TP1-only reduces losses but sacrifices more gains: net -$109.15
relative to split. Neither is actual account profit.

## Verification this turn

17 TP-exit tests and 15 timeline tests passed. These cover SL-before-TP chronology,
TP1-only versus delayed reaction and overlapping signals. Four detailed 10s
ledgers reconcile net/counts with summaries; every case classifies 513 signals.
Empty-leg pending reservations are not counted as executed trades. Every entered
TP1-only pair in these two cases has matching targets, exit times and outcomes.
60s/120s rows are extracted summaries; detailed ledgers were saved only for 10s.
Source report generated 2026-09-25T16:46:44.568225+00:00. No new broker outcome,
message-body copy, model training or policy change.

## Commands and report

In VS Code select `venv\Scripts\python.exe`. No .env edit or demo restart needed.
Tests below already ran; repeat only if wanted. Full source report already exists:

```powershell
.\venv\Scripts\Activate.ps1
Start-Process '.\data\p2\reports\vip_timeline\index.html'
python -m unittest discover -s tests -p 'test_p2_tp_exit.py' -q
python -m unittest discover -s tests -p 'test_p2_vip_timeline.py' -q
```

Select `cap/fixed/both_tp1/opposite_if_losing` in the report's detailed policy
selector; compare `cap/fixed/split/opposite_if_losing`. Original-SL choices start
`original/`. All per-signal chronology remains available there.

Optional full rebuild: `python -m trading_app.services.p2_vip_timeline`. Not rerun
this turn because these cases already exist. It needs retained inputs and a free
recorder publication lock; do not stop a running demo to duplicate this calculation.

## Plan and files

`p2/shadow/tp_exit.py:both_at_tp1` provides the existing exit transformation;
`services/p2_vip_timeline.py` combines it with chronological overlap policies.
Paths are under `src/trading_app/`. No runtime code changed in this turn.

This is existing Phase 2.1/2.2 comparison evidence, not acceptance PASS. Current
demo remains split TP1/TP2 with the previously saved replacement option. Next
operational step stays naturally qualifying demo verification. A prospective
TP1-only shadow comparison is possible follow-up, not automatically enabled.
ML, real-money and multi-account phases remain unchanged. P1 is untouched.
