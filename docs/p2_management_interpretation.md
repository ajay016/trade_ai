# P2 management interpretation and linking — 29 September 2026

## Dynamic channel management — 29 September 2026 (latest)

2.3b/c/d are implemented with 243 passing targeted tests; actual dynamic demo
acceptance remains. No orders/start/recovery or policy activation were run.
Use [p2_management_execution.md](p2_management_execution.md) for the exact current
commands, functions, fresh 222-message review, halt diagnosis and full phase table.
`adopt-management` is the one-time local policy save for the next run; `resume`
must pass for the existing halt before starting ONE trading controller.
Next: operational 2.1/2.2 lifecycle review and causal exit data under 3.1/3.2.
No .env/P1/sizing/risk changes. Historical instructions below remain historical.

## Outcome

Implemented the first slice of channel-driven position management: deterministic
full-message interpretation, validated account/trade/allocation linking and an
offline replay report. This module is deliberately not connected to broker
submission. Existing initial-signal parsing and the running controller are unchanged.

The reviewed 90-message archive produced 12 interpreted management messages,
10 initial signals, one claim-only message and 67 other/unsupported messages.
UNKNOWN includes media, chatter and unsupported wording; it does not mean 67
missed management instructions. All six forms identified in the prior review
are now interpreted. Three management messages have direct original-signal reply
references. No actual broker positions were linked: this historical message
archive does not establish which account allocation was open at each receipt.

| Message | Interpretation |
|---|---|
| 14661 / 14693 | Close the applicable trade's open allocations; target remains unresolved without reply or validated active context |
| 14699 | Provider claims TP1; move runner SL to entry only after confirmed TP1-allocation close |
| 14700 | Amend allocation 2 target to 4130 |
| 14702 | Close allocation 2; direct reply references original signal 14698 |
| 14718 | Close allocation 1, then move allocation 2 SL to entry after confirming the close |

The selected workflow is now recorded explicitly: two equal allocations; first
closes at TP1 or applicable early TP1 instruction; after confirmed first close,
move remaining SL to its actual entry. Runner closes at its target, stop or
applicable close instruction; apply validated target/stop amendments. This
supersedes the earlier preference to keep the original SL after TP1. The owner's
0.08 example is not sizing approval. Existing approved size/risk stay unchanged.
Automatic movement after a broker-confirmed TP1 close is the next execution
component, not implemented by this offline interpreter.

## Important files and functions

- `src/trading_app/p2/signals/management.py`: `interpret` reads the whole message,
  returns ordered structured operations, separates claims from commands, and
  records a stable content/revision identity. It handles reviewed close,
  allocation close, SL-to-entry, numeric SL/TP amendments, hold and compound forms.
  Unknown extra clauses invalidate the proposal. It does not claim general
  language understanding or use ML/LLMs.
- `TradeContext` represents caller-supplied confirmed account state. `link`
  checks provider, channel, account, symbol, time and open allocations. A direct
  reply must match exactly; it never falls back to newest. Without a reply,
  exactly one validated eligible active trade is required. Reply-chain inference
  is not implemented. Context freshness limits are caller-supplied, not new
  production settings. Inputs must use normalized XAUUSD symbol.
- `src/trading_app/services/p2_management_review.py`: `build` reads a bounded
  local single-channel review export, checks original-signal references, deduplicates
  identical revisions, and writes JSON/HTML. Publication ordering is explicitly
  historical reference review, not original live receipt reconstruction.
- `tests/test_p2_management.py`: 17 new tests for reviewed forms, compound
  sequencing, claims, negation, conditional/quoted/global wording, contradictions,
  revisions, duplicate receipt, scope isolation, ambiguous/missing contexts,
  closed allocations, stale/future context and repeatable saved replay.
- Ignored output: `data/p2/reports/management_review/report.json` and `index.html`.
  Report contains derived intent/reference records, not raw message bodies.

All outputs have execution_eligible false. LINKED_FOR_REVIEW is not permission
to submit. Backfills and edited instructions cannot enter the live linkage path;
edits return REVISION_REVIEW_REQUIRED. The future persistent execution ledger
must enforce at-most-once broker actions and reconcile uncertain responses.
This slice supplies revision identity; it does not claim executable idempotence.

## Verification actually completed

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p 'test_p2_management.py' -q
.\venv\Scripts\python.exe -m unittest discover -s tests -p 'test_p2_parser.py' -q
.\venv\Scripts\python.exe -m trading_app.services.p2_management_review
```

17 new + 29 existing tests passed (46 total). Initial testing caught a missing
inline-profit close form; fixed before the successful replay. Reopened the saved
JSON and checked all six reviewed operations/scopes, TP1-close dependency, the
14702-to-14698 reply and zero executable/broker-linked rows. The report was queued
for opening; no rendered-browser inspection claimed. No new MT5/Telegram
connection, orders, controller start/stop/recovery, training or P1 tests/work.
These are software results, not new trade outcomes or a profitability conclusion.

## Commands for the owner

Open the repository in VS Code and select `venv\Scripts\python.exe`.
No .env edits, new dependencies or installs. ICMarkets and commented Exness
example configuration remain intact. Tests and replay above were already run;
you do not need to run them again. Open the report:

```powershell
Start-Process '.\data\p2\reports\management_review\index.html'
```

Optional offline rebuild, requiring the saved source review JSON:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_management_review
```

Expected: MANAGEMENT_REPLAY_COMPLETE_NO_EXECUTION, 90 messages, 12 interpreted
management messages, 3 direct references, 0 broker links and 0 orders. For another
compatible review export, use `--input data/p2/reports/<file>.json --provider
fxtradingvision_vip`. Input is restricted to data/p2 JSON, 5 MB, 1,000 observations
and one channel. Missing input requires restoring/providing the saved export,
not logging into MT5. UNKNOWN/UNRESOLVED means review is needed, not an order.

Existing controller commands are separate and do NOT enable this new management
workflow yet. A later halt was recorded; current health was not checked here.
Inspect before starting; do not launch a duplicate controller:

```powershell
python -m trading_app.services.p2_demo_run status
# Only when ready to start the existing behavior, MT5 connected, no other run:
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

If status identifies a halt, follow its diagnosis and the existing read-only
resume/recovery instructions; do not assume the earlier recovery is current.
Reports and intentional stop:

```powershell
python -m trading_app.services.p2_account_report
Start-Process '.\data\p2\reports\account\index.html'
python -m trading_app.services.p2_exit_comparison
Start-Process '.\data\p2\reports\exit_comparison\index.html'
# When you intend to stop (or Ctrl+C in the controller terminal):
python -m trading_app.services.p2_demo_run stop
```

Stop does not close positions/cancel pending orders. Full operator instructions:
[p2_demo_operator_guide.md](p2_demo_operator_guide.md).

## Plan placement and remaining work

The following 2.3a–d names explicitly subdivide the newly requested management
extension of Phase 2; they are not previously completed unnamed packages.

| Phase/subphase | Current status |
|---|---|
| 1.1 pending replay / 1.2 native pending lifecycle | Previously implemented, including expiry-rounding repair |
| 2.1 observation / 2.2 reporting and acceptance | Implemented; operational acceptance evidence and later halt investigation remain |
| **2.3a interpretation** | **This turn: reviewed grammar + replay implemented**; arbitrary phrasing remains unknown |
| **2.3b trade/allocation linking** | **This turn: tested linking core**; live broker-context wiring and durable instruction audit remain |
| **2.3c guarded management execution** | **Next:** durable close and SL/TP modification intent, broker validation/confirmation, duplicate/restart recovery |
| **2.3d TP1-to-runner lifecycle** | **Next, with 2.3c:** actual TP1 close detection, confirmed-close-to-entry-stop transition, runner update handling and reports |
| 3.1 exit experiment / 3.2 causal exit dataset | Expanded pre/post-TP1 experiment and relevant decision data remain; older independent market dataset is not this dataset |
| 4.1 baselines/models / 4.2 chronological evaluation | Pending exit dataset; previous 15-minute direction experiment deferred, not erased |
| 5.1 recommendations / 5.2 model shadow | Pending evaluated model; fixed observation period, no automatic adoption |
| 6.1 approved model policy / 6.2 demo evaluation | Pending explicit policy activation and evaluation |
| 7.1 Linux/MT5 feasibility / 7.2 hosting/recovery | Pending operational acceptance; independent of ML success |
| 8.1 isolation / 8.2 accounting / 8.3 multi-user tests | Pending |
| 9.1 live release / 9.2 bounded deployment | Not approved or started |

The next implementation belongs to the plan: finish 2.3b integration and implement
2.3c/d in the execution supervisor, investigating the later halt before activation.
Explicit applicable channel closes do not wait for predictive ML agreement.
ML will subsequently compare close/hold when no definitive instruction settles
the action, separately before TP1 and on repeated runner decision events.
P1's recorded Phase 1.4 next step, its datasets and existing dirty work are preserved.
