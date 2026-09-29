# Channel-management and ML exit review — 29 September 2026

## Dynamic channel management — 29 September 2026 (latest)

2.3b/c/d are implemented with 243 passing targeted tests; actual dynamic demo
acceptance remains. No orders/start/recovery or policy activation were run.
Use [p2_management_execution.md](p2_management_execution.md) for the exact current
commands, functions, fresh 222-message review, halt diagnosis and full phase table.
`adopt-management` is the one-time local policy save for the next run; `resume`
must pass for the existing halt before starting ONE trading controller.
Next: operational 2.1/2.2 lifecycle review and causal exit data under 3.1/3.2.
No .env/P1/sizing/risk changes. Historical instructions below remain historical.

## Fresh channel-message recheck — 29 September 2026

At the owner's request, re-fetched the allowlisted VIP channel under the existing
session ownership lock, bounded to four history pages and starting 28 September
00:00 Dhaka. Retrieved 90 available messages, boundary reached; latest publication
29 September 00:42:52 Dhaka. Compared IDs/text/captions/replies/publication/edit
fields against the prior review: no new IDs or changed available messages.
Private refresh: data/p2/reports/message_review_20260929_refresh.json.
Historical retrieval does not reconstruct missing original revisions/receipts.

Independently read the message bodies this turn: 14693 requests closing after the
21:04 SELL; 14699 reports TP1 and asks SL to entry; 14700 revises TP2; 14702 is a
native reply to 14698 asking to close TP2; 14718 asks close TP1 and move SL to
entry. The last instruction is first-allocation close plus remaining-stop
management, not unconditional close-all. 14661 says Close here without a reply;
exact target remains ambiguous. This confirms management support is necessary,
not proof all unclosed trades would have lost or any ML policy already works.

Re-read the saved tick diagnostic, not rerun: idea14692 TP1 precedes original SL;
idea14717 TP1 occurs after the early-close call and no original SL touch in its
previously inspected window. Owner's exact 0.04-lot fills and reported profits/
avoided loss remain unmatched; no claim against their actual account result.
Next plan unchanged: management intent/linkage replay, guarded execution, then
separate bounded pre-TP1/post-TP1 baseline and ML evaluation. Explicit applicable
provider closes must not wait for predictive model agreement. No runtime edit,
training/test run, MT5 connection, orders, restart or sizing change this turn.

## Conclusion and requested direction

The owner wants TP1 to be the initial profit-taking focus, with an ML decision
about holding or closing the remaining TP2 allocation, and exits before TP1 when
appropriate. Reviewing the 28 September trading session and the early hours of
29 September supports a concrete software gap: the channel manages positions
through later messages, while the demo controller largely executes initial
signals and linked pending cancellations. It does not implement the channel's
full position-management workflow. This review changes the proposed development
priority; it does not change trading settings or enable a new policy.

## Evidence inspected

Read the retained journal and retrieved 90 available Telegram observations from
28 September 00:00 Dhaka onward, reaching the requested date boundary within
three bounded pages. Latest retrieved publication was 29 September 00:42:52.
Backfilled messages are current available revisions, not proof of original
receipt, completeness of deleted messages or original text before edits. No
messages were sent. Private runtime evidence:

- `data/p2/reports/message_review_20260928.json`
- `data/p2/reports/early_exit_price_review_20260928.json`
- retained `data/p2/raw/journal.jsonl`

No raw channel archive or market data is included in this document's commit.

| Dhaka time | Message | What it establishes |
|---|---|---|
| 28 Sep 19:57:02 | 14661: “Close here” | Close instruction with no native reply; target ambiguous from this text alone. The next message reports a 40-pip loss, so this is not evidence of a profitable exit. |
| 28 Sep 21:08:35 | 14693: “Close + 10 pips profit” | Close instruction after the 21:04:28 SELL 4122 idea; no native reply. Association is contextual, not an established exact position mapping. |
| 28 Sep 21:09:14 | 14695: leaving for dinner, exiting with small profit | At least one exit is explicitly motivated by personal availability. Price-only ML cannot be expected to recover that private motivation. |
| 28 Sep 22:30:00 | 14699: TP1 claim and move SL to entry | Provider requests management after TP1; a claim is not proof of this account's actual fill. |
| 28 Sep 22:36:33 | 14700: move TP2 to 4130 | Provider revises the target after entry. |
| 28 Sep 22:43:48 | 14702: close TP2 here | Explicit reply to idea 14698; close the remaining allocation, not a new trade and not necessarily all gold positions. |
| 29 Sep 00:16:30 | 14718: close TP1 here, +30 pips, move SL to entry | Early management of the first allocation and stop management of the remainder; does not mean close every allocation. |

The original live journal proves message 14693 arrived at
15:08:37.539764 UTC (21:08:37.54 Dhaka), about 2.54 seconds after publication.
Its stored demo outcome is NOT_PARSED_INITIAL_SIGNAL. It was delivered and then
skipped. The 19:57 call was only backfilled at 20:46:08 Dhaka; do not treat that
one as a timely live opportunity available to the stopped controller.

## Current code gap

`p2/signals/parser.py` and `updates.py` use narrow whole-message grammar and
require native reply references for supported updates. All six inspected forms
14661, 14693, 14699, 14700, 14702 and 14718 return UNPARSED /
MISSING_SIGNAL_ENVELOPE in the current parser, even the linked TP2-close form.

`p2/demo/controller.py::persist` has an execution branch for a fresh linked
CANCEL of pending orders, then requires NEW_SIGNAL. A recognised CLOSE, stop
amendment or target amendment still has no corresponding live management branch.
Expanding vocabulary alone therefore cannot solve the problem. The offline
lifecycle can record some updates, but recording is not broker execution.

After the previously repaired expiry incident, the saved controller report shows
a separate later halt at 22:29:15 Dhaka on the next attempted signal. This report
is historical status, not a new live health check. No operational recovery or
trading action was attempted during this review.

## What the price check does and does not prove

Queried returned Exness XAUUSDm ticks using their timestamps as UTC, executable
ask thresholds for closing SELL positions, and fixed original target/stop prices.
This is a bounded diagnostic, not a slippage/cost-complete backtest or independent
certification of broker historical clock alignment and feed completeness.

- Idea 14692: in 58,682 returned ticks from 21:04:28 to 00:04:28 Dhaka,
  first ask at/below TP1 4118 occurred at 21:47:09.242; first ask at/above
  SL 4137 occurred later at 22:25:43.014. At the published close-call time,
  ask was 4124.005, above both the stated entry 4122 and the first observed
  bid 4121.161. The channel's profit claim does not match this hypothetical
  entry on this feed. Do not label it this owner's profitable trade.
- Idea 14717: in 16,251 returned ticks through 01:37:08 Dhaka, first ask
  at/below TP1 4133 occurred at 00:32:20.186; no ask reached original SL 4152
  in the inspected window. Close-call ask was 4135.102 versus first bid 4136.464.
  A 0.04-lot illustrative gross close at those quotes was $5.45, not evidence
  of the owner's exact fill or net profit.
- Maximum gaps between returned ticks were about 3.17 and 2.53 seconds. Small
  gaps do not prove complete tick coverage. No trade receipt latency was
  simulated; publication-time comparisons must not become production labels.

The user's reported $3.50/$4.50 profits and roughly $100 avoided loss remain
user-reported. Neither reviewed sequence proves that both original TP1-or-SL
trades would have hit SL first. Exact owner positions, actual entries, execution
times, stops and broker feed are needed to identify their two trades. This does
not negate the verified software omission or the need to evaluate dynamic exits.

## Proposed design, in implementation order

1. Keep collecting channel management events even when execution halts, with
   independent health visibility and actual receipt timestamps. Resolve session
   ownership so collectors do not concurrently corrupt the Telegram session.
2. Add structured message interpretation: CLOSE_ALL, CLOSE_ALLOCATION_1,
   CLOSE_RUNNER, MOVE_SL_TO_ENTRY, AMEND_SL, AMEND_TP, HOLD, and UNKNOWN.
   Text ML/NLP can handle varied phrasing. Retain the source text, parsed intent,
   scope and confidence. Negations, quoted boasts, conditional advice and vague
   global messages must not become orders by keyword matching.
3. Resolve the intended provider/account/symbol/position and allocation. Prefer
   native reply links and established conversation links. An unlinked message
   needs a unique validated active-trade context; multiple candidates are
   unresolved. Do not attach a late message to whichever position is newest.
4. A deterministic execution supervisor validates freshness, identity, remaining
   volume, authorised scope and existing broker state, then performs idempotent
   position closes or SL/TP modifications. Models produce structured proposals;
   they never hold a direct order-send capability. Historical messages must not
   be replayed into live management. A close request does not add exposure.
5. Entry-to-TP1 policy can exit earlier on a valid provider management instruction
   or a separately tested model/risk condition. At an actual TP1 fill, realise
   the approved first allocation. The owner has not approved changing current
   lot sizes to 0.04 or determined a new split. Those are separate settings.
6. After TP1, a runner model estimates the incremental value/risk of continuing
   versus closing at the next executable quote, after spread, fees and latency.
   Reassess on specified decision events while the runner remains open; do not
   treat a single initial HOLD as a permanent instruction to wait for TP2/SL.
   Valid provider close instructions retain priority under the proposed policy;
   ML should not silently veto an explicit exit. Broker protective stops remain.

## ML work that is actually needed

Message interpretation and market prediction are distinct tasks. The first learns
what the channel says and which allocation it concerns. The second estimates
whether waiting is worthwhile when no definitive applicable instruction already
settles the decision. Irregular wording is a reason to evaluate language models;
it is not proof that a profitable market exit rule is learnable from these examples.

For a price-based model, collect causal state snapshots at entry, management
messages, actual TP1, and predefined later checkpoints. Features can include
current net P&L, adverse/favourable excursion, time held, remaining target/stop
distance, spread, realised volatility, recent completed-bar momentum and only
management instructions actually received by that moment. Personal motivations
like dinner cannot be inferred reliably from price alone.

Define labels from feasible future actions: close after realistic processing
latency versus hold under a specified protected exit policy and finite horizon.
Do not label “channel exited” as automatically optimal, and do not use the
future high/low, next close message or the eventual result as an input.
Evaluate pre-TP1 management and post-TP1 runner decisions separately.

Compare fixed TP1/TP2, all-close-at-TP1, provider-management-following, a simple
protected-runner rule and the ML alternative. Use chronological splits with
whole trades/days kept together and overlapping decision snapshots grouped;
fit preprocessing on training data only. Report net results, drawdowns,
false/wrong-scope closes, coverage, delays, abstentions and stability. A win-rate
increase without net cost/risk improvement is insufficient.

Existing project handoff reports only 21 usable gross runner comparisons and
no ready net runner labels; the 2,654 price-direction labels from independent
market setups are not equivalent to training examples for this position policy.
Preserve the earlier frozen experiment and its NOT_READY result. Register a
separate expanded experiment for early exits/message management rather than
silently rewriting its criteria. This inspected day is a case study/development
example, not untouched evaluation data. No arbitrary promise of ML profitability
or completion follows from two anecdotes.

## Status and next step

Completed: channel review, source/code inspection, six real-message parser
checks and bounded historical price diagnostics. Saved this plan and private
reports. No runtime code edits, training, order submission, lot changes or
controller start/stop. No automated runtime suite was needed for documentation.
Next implementation: structured management-event handling and its replay tests,
then causal exit-dataset construction and baseline/ML comparisons in shadow mode.
Do not keep presenting the present entry-only behaviour as full signal copying.
