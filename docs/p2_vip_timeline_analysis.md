# VIP full chronology and combined-policy report — 25 September 2026

## Outcome

Reran the saved 90-day cohort with exit choices, overlapping signals and supported
explicit provider management in the same chronological simulation. The previous
TP-exit study was an independent-opportunity comparison, not a combined execution
policy. Its independent numbers reproduce; this report supplies the missing joint
comparison and a navigable record for every recognized signal.

**Highest resolved total at 10 seconds:** original SL, TP1/TP2 split, replace only
when an eligible opposite MARKET signal arrives while the remaining open
allocation(s) have negative floating P&L: **+$444.296**, 245 winning / 50 losing
pairs, 15 replacements. This is a descriptive candidate, not proof of a universal
best rule, actual profit, fundability, or a change to the running demo.

The top rule changes with delay. No model was trained, no settings changed, no
controller started/stopped, and no broker or Telegram connection was made.

## Inputs and complete denominator

- Frozen source window: **2026-06-26 14:23:56.512831 UTC to
  2026-09-24 14:23:56.512831 UTC** (Bangladesh: 20:23:56 on each date).
- **4,008 messages; 513 recognized initial signal snapshots; 19,218,796 saved
  Exness bid/ask ticks.** All 513 classified in every comparison; no 3/8-trade
  lifetime-loss cutoff is used in this research comparison.
- At 10 seconds, independent original-stop paths fill 365. The other 148:
  125 entry-distance exclusions, 12 LIMIT nonfills, 4 unsupported entry kinds,
  3 missing TP1/TP2, 2 unavailable entry quotes, 1 stale retained revision,
  1 non-resting LIMIT. Rejections remain individually visible in the report.
- Local backfill receipt time is displayed separately from publication/retained
  edit time. Historical entry delay is assumed, not a measured original receipt.
- Original contract/stop/freeze measurements and signed settings are reused.
  Fixed 0.01 + 0.01 lots. The cap diagnostic uses fixed below-$500 reference
  equity; it does not simulate an account crossing that threshold.

## What the TP2 figures actually mean

With original stops and independent holding: 295 both-target outcomes, 49 SL
before TP1, 21 TP1 then SL. SL-first legs never become winners merely because
price reaches TP later. However, an independent leg can remain open a long time:

- **18** of the 295 TP2 winners reach it after a later opposite signal arrives.
- **71** take more than one hour after entry; **15** more than four hours;
  **9** more than 24 hours. These groups overlap.
- **18** close at TP2 on a later UTC calendar date.
- Median entry-to-TP2: **16.42 minutes**; longest **55.04 elapsed hours**.
  Elapsed time includes market closures; long quote gaps remain flagged.

In replacement policies the old allocation closes at the replacement quote;
its later natural TP2 or SL is not credited again. In one-pair HOLD, later
signals are skipped until the pair closes. Closing both at TP1 can free a slot
so a subsequent signal is admitted; that interaction is included here.

## Main results, 10-second source-to-arrival assumption

Dollar values use saved bid/ask and 0.10 adverse slippage. Commission and swap are
zero **assumptions**, not verified account charges. Pairs contain two allocations;
a winning pair need not have both targets hit.

| Stop / exit / overlap | Entered pairs | Winning | Losing | Gains $ | Losses $ | Net $ |
|---|---:|---:|---:|---:|---:|---:|
| Original / split / every qualified signal | 365 | 295 | 70 | 2,492.74 | 2,523.27 | -30.52 |
| Original / split / one pair HOLD | 269 | 227 | 42 | 1,871.21 | 1,648.95 | +222.26 |
| Original / split / replace every qualified opposite | 296 | 245 | 51 | — | — | +430.07 |
| Original / split / replace opposite only while losing | 295 | 245 | 50 | 2,027.40 | 1,583.10 | **+444.30** |
| Original / both at TP1 / losing-only replacement | 324 | 282 | 42 | 1,869.99 | 1,536.19 | +333.80 |
| Original / reactive TP1 close after 1s / losing-only replacement | 324 | 282 | 42 | 1,881.59 | 1,536.19 | +345.40 |
| Capped / split / one pair HOLD | 278 | 231 | 47 | 1,909.49 | 1,742.22 | +167.26 |
| Capped / split / losing-only replacement | 296 | 244 | 52 | 2,016.85 | 1,626.79 | +390.06 |

The old capped +$390.063 result reproduces exactly. Removing the stop cap changes
the original-stop candidate to +$444.296; these are different policies.

For the +$444.296 candidate: quote-marked drawdown **$195.478**, minimum cumulative
liquidation P&L **-$178.924**, and 40 entered pairs carry quote-quality uncertainty.
An additional $1 per closed pair reduces net to **+$149.296**. A $100 account
cannot be declared capable of following this path: balance, margin, stop-out and
the signed $100 cumulative gross-loss budget are not applied in this comparison.

Monthly original-stop losing-only candidate attribution (by signal month):
June +$11.442 / 6 pairs; July +$45.666 / 69; August +$194.831 / 132;
September +$192.357 / 88. June/September are partial source-window months.

### Delay sensitivity

| Arrival assumption | Original split HOLD | Original split losing-only replacement | Capped split losing-only replacement | Highest resolved total in that delay |
|---|---:|---:|---:|---|
| 10s | +222.261 | +444.296 | +390.063 | Original split losing-only, +444.296 |
| 60s | +149.721 | +358.628 | +365.622 | Capped split losing-only, +365.622 |
| 120s | -47.089 | +223.754 | +257.197 | Capped split every qualified opposite, +291.894 |

This is why the 10s leader cannot be called a proven universal best strategy.
These are the same inspected historical period, not three independent tests or
untouched holdouts. Entry/exit latency, unobserved instructions and costs matter.

## Supported management and claims

Within the frozen cohort, 407 recognized update-shaped messages:

- **154** explicitly linked through native reply chains to retained parsed
  signals; **242** missing reply targets; **11** whose parents are unparsed.
- Linked operations: **151** move-SL-to-entry instructions, **1** numeric SL
  amendment and **304** target claims (compound messages can contain several).
- Applying the supported management subset changes **12** independent paths.
  Its outcomes: 283 both-target, 49 SL-before-TP1, 32 TP1-then-SL and **1 unknown**.
- 23 per-allocation management actions apply, 5 fail the assumed broker geometry,
  1 lacks an executable reaction quote. A claim alone never places/closes a trade.
- Of linked TP1/TP2 claims: 176 already matched the simulated quote hit by assumed
  claim availability; 26 hit only later; 3 allocations had already stopped;
  3 had no matching TP outcome; 94 belonged to signals not filled by entry rules.
  These counts are claims, not distinct trades and not proof of false reporting:
  source timing, bid/ask, entries and missing history can differ.

The missing management quote makes **eight 10s split/linked-update comparisons
INCOMPLETE_DO_NOT_RANK**, including cases later closed by a replacement. We keep
their conditional recorded totals visible but do not rank them as fully observed
strategies. Missing management cannot be repaired by a later known exit. The
60s/120s scenarios are different assumptions, not repairs to the 10s chronology.

Unlinked instructions are NOT attached to the most recent signal. Supported
management coverage is incomplete: this report does not reconstruct every action
the provider intended. No informal global-scope interpretation, image inference,
pending amendment/cancellation replay, or unseen original revision is invented.

## Open and use the full report

Private generated report: `data/p2/reports/vip_timeline/index.html`.
Machine-readable full detail: `data/p2/reports/vip_timeline/report.json`.

The page has 144 comparisons (2 stop choices × 2 management choices × 3 exit
choices × 4 overlap rules × 3 arrival delays), 48 detailed 10s policy ledgers,
all 513 signal decisions, per-leg entry/exit times, source/local receipt times,
UTC/Bangladesh clocks, overlapping signal numbers, original/managed/selected
outcomes, a cumulative realized-P&L chart, individual sampled quote plots, and
explicit unresolved/exclusion reasons. Plot sampling does not affect calculations.

1. Select an arrival delay for the comparison table.
2. Select a 10s policy for its per-signal decisions and realized-P&L curve.
3. Filter by date, side or reason; use the numbered signal selector to inspect
   the exact timestamps, exits and later overlapping signals.
4. Expand the record for management/overlap details. A missing TP2 is shown as
   SL, replacement, unresolved or a skipped/nonfilled signal, as applicable.

### Commands

Open this repository in VS Code and select `venv\Scripts\python.exe`.
No `.env` edits, installs or demo restart are needed. Both broker example blocks
remain unchanged. **The calculation and tests below were already run.**

```powershell
.\venv\Scripts\Activate.ps1

# View the completed report; no need to repeat the calculation.
Start-Process '.\data\p2\reports\vip_timeline\index.html'

# Optional rebuild from retained local sources: no network, MT5 or orders.
python -m trading_app.services.p2_vip_timeline

# Already passed: 70 VIP tests (15 new), 17 exit tests, 15 daily-audit tests.
python -m unittest discover -s tests -p 'test_p2_vip_*.py' -q
python -m unittest discover -s tests -p 'test_p2_tp_exit.py' -q
python -m unittest discover -s tests -p 'test_p2_day_audit.py' -q

# Read-only status if you want to check your separate demo process.
python -m trading_app.services.p2_demo_run status
```

Expected rebuild end: `COMPLETE`, 513 signals, 144 comparisons, orders_sent=0,
training_fits=0 for this retained dataset. Counts can change after source expiry.
The report's publication takes the recorder lock briefly; `P2_ALREADY_RUNNING`
means a controller/recorder owns it. Never launch a second controller or delete
locks; view this completed report instead. `SOURCE_CHANGED_RETRY` means data
changed during calculation; no stale private report is published.
`SETTINGS_CHANGED` means the saved market measurement and signed policy no longer
match. Missing source/quote artifacts require restoring/recollecting legitimate
inputs, not fabricating results. The report follows journal privacy invalidation;
later source deletion/retention can remove it. Close already-open old browser tabs.

Normal demo start/stop instructions remain in `docs/p2_demo_controller.md`; this
analysis does not start demo execution. If already running, leave that terminal
alone. Do not run two controllers. No uptime claim was made from historical status.

## Implementation and verification

- `p2/shadow/vip_timeline.py`: explicit historical reply-chain resolution,
  delayed SL/close counterfactuals, stop/target-before-update order, and overlap
  enumeration. No change to the actual execution engine or live parser.
- `services/p2_vip_timeline.py`: saved-input validation, 144 joint calculations,
  incomplete-management validity checks, full private JSON and interactive HTML.
- `p2/storage/live_report_cache.py`: add this derived report to existing
  privacy/retention invalidation. No source/session copying or training export.
- `tests/test_p2_vip_timeline.py`: 15 synthetic chronology/identity/privacy/HTML
  tests; native order fills or future strategy performance are not tested.
- `docs/p2_vip_timeline_protocol.json`: comparison scope fixed before its run.

**Actually run:** final 70 VIP + 17 exit + 15 day-audit tests passed (**102**).
The real saved-data analysis completed; all 144 decision counts, gains-minus-loss
identities and monthly totals were checked. Existing independent/capped results
reproduce. Generated JavaScript passed Node syntax and DOM-stub initialization,
policy/signal/delay/filter interactions. Browser file-URL inspection was blocked
by the browser tool policy, so a rendered visual inspection is not claimed.
An initial new test fixture left the second SELL unresolved; corrected its final
synthetic quote, then reran the VIP suite successfully.

## Plan accounting and next step

This is **Phase 2.1 policy evidence / 2.2 auditable reporting**, not a new phase
and not Phase 4 ML. This requested calculation/report slice is complete.

| Existing phase/subphase | Status / remaining work |
|---|---|
| 1.1 pending replay, 1.2 pending execution lifecycle | Implemented; actual observations feed Phase 2 |
| 2.1 demo observation/reconciliation | Tooling plus this joint chronology study done; prospective operational evidence and guarded losing-only replacement implementation remain |
| 2.2 acceptance / P1 findings | Report tooling done; 10 market-date / 10 completed-pair acceptance and final findings handoff remain; no new acceptance PASS |
| 3.1 data eligibility/readiness, 3.2 causal preparation | Existing attempts NOT_READY; exit features/protocol prepared, eligible new data and frozen evaluation criteria remain |
| 4.1 bounded model candidates, 4.2 untouched evaluation | Not started; no fitting to this already-inspected period as if it were a holdout |
| 5.1 recommendations, 5.2 paired shadow | Conditional, not started |
| 6.1 approved ML policy, 6.2 demo verification | Conditional, not started |
| 7.1 Linux/MT5 worker, 7.2 hosted recovery | Not started; can proceed after Phase 2 without waiting for ML |
| 8.1 account isolation, 8.2 private accounting, 8.3 isolation verification | Not started |
| 9.1 release readiness, 9.2 bounded real-money deployment | Not approved / not started |

Next implementation remains inside **2.1**: a guarded losing-only opposite-signal
candidate with explicit paired-order reconciliation and prospective comparison,
retaining actual account limits. This study supports testing it; it does not
authorize replacing the execution settings with an unlimited-capital simulator.
Automatic TP1-only switching and broad unlinked-provider management remain
unproven. No claim that ML is unnecessary for future prediction: ML is unnecessary
to calculate which historical price barrier was touched first. P1 work and its
recorded next step remain untouched.
