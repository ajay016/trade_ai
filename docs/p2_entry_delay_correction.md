# P2 delivery-delay and revision correction — 18 September 2026

The owner correctly challenged the unsupported 10-second publication-age cutoff.
The earlier 139-signal study compared stop policies; it did not justify that
cutoff or measure original delivery delays. This correction separates network
delivery delay from our own processing backlog and tests declared delays against
the saved Exness paths. No ML, new download, order or P1 run is involved.

## Actual rejected live message

The prior report's two rejected initial-signal observations were ONE distinct
signal: a NEW receipt and an EDIT receipt in the same batch. Published
08:38:12 UTC on September 18; receipts were 08:38:21.877682 and
08:38:21.877715 UTC. The EDIT source timestamp equaled publication. Parsed action,
side, entry, SL, targets and expiry were identical. Original live delivery was
about 9.88 seconds, leaving almost no time under the old ten-second rule.
This is actual evidence for this one message, not a delivery distribution for
the historical cohort. Message bodies, prices and private channel IDs are omitted.

`conflicting_revision()` now compares the complete parsed trading contract.
Equivalent metadata/cosmetic edits do not invalidate a NEW candidate or rehearsal.
Changed or unparseable instructions still block. EDIT observations cannot independently
open a new trade or inflate the initial-signal counter. Existing duplicate keys
and durable execution controls remain. This does not prove the actual rejected
message would have passed price/risk/margin checks or filled.

## Fixed historical experiment

Reuse original frozen run `20260916T180356Z-56750116`; do not select a new cohort.
Six declared additional delays: 1, 10, 30, 60, 120 and 300 seconds after the retained
snapshot's source time (edit time when present). Every delay uses the same source
snapshots, original SL, original TP1/TP2, first available bid/ask quote, fixed
2.00 entry deviation, 0.10 adverse slippage and existing five-hour cutoff.

Only 127/139 frozen revisions remain retained. Twelve unavailable sources are
reported, not restored from backups or replaced by new signals. Whole-journal
fingerprints changed during later collection; this new audit validates each
retained revision's original content hash against the frozen revision list, and
reverifies the saved price batches. It does not bypass the old study's source guard.

Quotes before availability are also checked for original SL/TP touches. Those
counts flag potentially stale instructions; a later conditional winning reentry
does not erase an earlier stop or establish permission to reuse the signal.
Earlier touches are reported rather than silently selecting winners. A reported
absence of a touch is not proof of tick completeness. Coverage gaps, ambiguity,
no entry and open paths remain separate from wins and losses.

These are conditional price-path experiments, not measured delivery, live fills,
or an account backtest. Margin, $50/$100 risk limits and one-pair overlap constraints
are not simulated; commission and swap remain unknown. Completed-sample totals
have different denominators across delays and must not be ranked as account returns.

## Corrected timing policy

Measured audit finished at 11:33:43 UTC. All six scenarios evaluated the same
127 retained signals; no quote windows were missing. Result categories below
describe common barrier outcomes; at 30 seconds, two common-outcome cases have
alternative fill prices and are excluded from the single-outcome P&L count.

| Delay | TP1 and TP2 paths | SL before TP1 | TP1 then SL | Entry-distance rejection | Single-outcome completed |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 second | 86 | 7 | 1 | 26 | 94 |
| 10 seconds | 79 | 8 | 1 | 33 | 88 |
| 30 seconds | 70 | 9 | 1 | 42 | 78 |
| 60 seconds | 67 | 6 | 0 | 49 | 73 |
| 120 seconds | 63 | 7 | 0 | 50 | 70 |
| 300 seconds | 48 | 3 | 0 | 70 | 51 |

The remainder at each delay is unsupported, data-unresolved or still open.
At 60 seconds there were 17 observed earlier TP1 touches and 13 earlier TP2
touches across the full cohort; none had an observed earlier SL touch. These
overlap outcome/rejection categories and are not additional signals. At 300
seconds the corresponding prior-touch counts were 45, 40 and zero. This is why
the report does not claim every delayed instruction remains valid.

Conclusion: a one-minute delay does not automatically erase a trade opportunity.
This is not evidence that delaying deliberately improves performance. The fixed
2.00 entry-distance rule still rejects many cases; it was held unchanged to isolate
delay, not optimized or established as the best threshold.

Publication-age allowance: **300 seconds**. Processing allowance after actual
receipt: **10 seconds**. Entry must satisfy BOTH plus any explicit provider expiry.
A one-minute-old post received now can be checked; a callback sitting in our own
queue for over ten seconds cannot be reused as fresh. The original actual receipt
time is never rewritten. Five minutes is the outer boundary tested in this audit,
an explicit demo operating limit, NOT an optimized or universally correct expiry.
This does not establish that delays beyond five minutes are untradeable.

All existing position size, original-SL policy, price distance, spread, quote age,
margin and risk/loss limits remain. Catch-up callbacks published before the current
Telegram connection boundary are now historical even if received through the NEW
handler. Widening delivery allowance must not turn reconnect backlog into orders.

`revise-delivery` changes only timing before any execution attempt. It verifies
the old signed approval/digest, requires no engine execution state or stop, checks
the native ledger is unused, and preserves the account binding, epoch, equity
anchor and old approval archive. Intermediate mismatched digests fail closed.
The owner's instruction to correct delayed-signal handling authorizes this change;
it does not approve a higher loss limit or real-money trades.

Timing migration ALREADY ran successfully. New settings digest:
`168d4eab131e67aad7b8e37a0decc3675b67936cba04e57821dde47bfac77896`.
Actual recorded NEW message tested hypothetically at receipt +1 second now passes
the timing check at publication age 10.877682 seconds, and has no conflicting
revision. This is not a replayed order or proof of broker acceptance. Approval and
account/loss anchor were preserved; the controller remains stopped.

Tests actually run: full P2 suite 505 passed in 25.259 seconds; after adding the
reconnect classification checks, 50 recorder tests passed; after updating proposal
defaults, 55 demo tests passed. Seven final delay tests passed in a focused run. They include a one-minute successful
path, missed entry, earlier SL followed by a conditional winning reentry, data gaps,
fixed-grid validation, privacy invalidation and explicit ambiguous-price accounting. Native sends in tests are fakes.
No tests prove profitability. Saved comparison JSON, HTML, revised settings and
the original rejection's metadata were inspected. No new real orders were sent.

## Important files

- `p2/shadow/entry_delay.py`: six fixed delay scenarios, original-SL outcomes,
  required-path quality and earlier barrier diagnostics.
- `services/p2_entry_delay.py`: reuses retained frozen inputs, reads saved quotes
  once per signal and writes an escaped local comparison page; no native imports.
- `p2/storage/live_report_cache.py`: removes the delay report after source changes
  or privacy invalidation.
- `p2/demo/engine.py`: separate publication and receipt deadlines.
- `p2/demo/coordinator.py`, `controller.py`: equivalent-versus-conflicting revisions,
  NEW-only decisions and rehearsal-proof validation.
- `telegram_gateway/telethon_source.py`: explicit connection boundary for catch-up
  versus live delivery.
- `services/p2_demo_run.py`: guarded pre-execution timing migration.
- `services/p2_demo.py`, `p2_account_report.py`: corrected proposal defaults and
  clear labels for delivery versus processing allowances.

## Commands and remaining work

Use the existing VS Code interpreter `venv\Scripts\python.exe`. No .env edits;
ICMarkets and commented Exness blocks remain. There is no new installation.

```powershell
.\venv\Scripts\Activate.ps1
# Audit ALREADY run: optional reproduction, reads ~1.6 GB of saved pages.
# Do not run beside collection; unavailable retained sources stay unavailable.
python -m trading_app.services.p2_entry_delay --run-id 20260916T180356Z-56750116
Start-Process .\data\p2\reports\entry_delay\index.html

# Safe status/report commands; do not assume viewing the page starts collection.
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_account_report
Start-Process .\data\p2\reports\account\index.html

# Tests use invented prices/messages, not real broker orders.
python -m unittest discover -s tests -p "test_p2_entry_delay.py" -q
python -m unittest discover -s tests -p "test_p2_demo*.py" -q
python -m unittest discover -s tests -p "test_p2_recorder.py" -q
```

No controller session was restarted in this correction. The existing bounded
controller and fresh-rehearsal requirement remain; continuous foreground operation,
restart supervision and visible health are still the next operational work.
Do not describe current hourly commands as continuous coverage. P1 next stays
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. No strategy profitability claim.
