# VIP management workflow decision - 2 October 2026

## Review actually completed

Owner requested all messages yesterday/today, interpreted in Asia/Dhaka. Requested
start: October1 00:00 (September30 18:00 UTC). Read227 unique accessible messages:
160 on October1,67 on October2. Source timestamps span October1 00:04:38 through
October2 18:18:30. Retrieved October2 18:20:43 Dhaka, three100-message pages reached
before the start boundary. The initial journal-only selection missed22 posts from
early October1; fresh history supplied them. All227 text/caption rows were reviewed,
including commentary, not only keyword hits. Two polls and one document had no
body/caption; their non-text contents were NOT downloaded/viewed. Deleted/unavailable
posts and missed historical revisions remain unknown; ID gaps are not deletions.

Existing parser replay:32 complete initial signals,17 interpreted management
messages,16 claim-only,162 other/unsupported. The162 include normal commentary;
this is NOT a measured162 missed instructions or an accuracy percentage. Recognised
wording is not proof of correct trade linkage or broker execution.

Private artifacts (ignored; do not commit channel bodies):
- `data/p2/reports/message_review_20261002.json`: fresh bounded history with actual
  retrieval timestamps and HISTORICAL_BACKFILL observations.
- `data/p2/reports/channel_workflow_review/index.html` and `report.json`: every
  retrieved text/caption, source time, reply, current parser category and review note.
- Existing `management_review` report regenerated from this input, zero orders.

Owner explicitly approved a controller pause for history. Stop confirmed October2
18:20:10 Dhaka; at that snapshot zero positions/pending orders. Controller remains
STOPPED; no automatic restart, trade close, cancellation or MT5 order by agent.

## Findings and design decision

The channel is managing multiple ideas, allocations and directional groups over
successive messages. The present single-pair/opposite-replacement workflow cannot
faithfully follow that. Merely extending regex phrases or installing an LLM cannot
supply the missing trade state, exposure policy and broker lifecycle.

Examples below use Dhaka time; message IDs refer to the private reviewed artifact.

| Observed sequence | Required behaviour / current gap |
|---|---|
| Oct1 17:58:52,15150: TP2 close replying to older BUY15143, followed by profit annotation split across lines | Close remaining allocation of replied BUY, not newer SELL. Current whole-message grammar rejects the separate annotation line. |
| Oct1 17:03:16/22,15135-36: conditional hold to4173 then TP1 close | Assemble a condition and allocation from successive messages; execute only if our relevant allocation remains open and the condition is reached. Never apply later context retroactively. |
| Oct1 19:10:32,15164: close BUYs, accept loss, then new SELL15169 | Explicit directional close then new entry is reversal; confirm closures before sending new exposure. Not the same as a hedge. |
| Oct1 23:06:58,15225: stop4285;23:21:03,15226: correction4185 | Link the correction to its prior instruction only when unambiguous; apply at correction receipt. Never assume4285 meant4185 before correction. |
| Oct2 16:11:50,15261 then SELL15263 while BUY15260 exists | Explicit HEDGE means retain BUY and open a separately identified SELL if aggregate risk/margin allows; current opposite replacement policy would conflict. |
| Oct2 16:13:11,15264 replies to BUY15260: SL4155 | Exact trade-specific amendment. This widens original4167 stop and currently fails the no-widening rule. Recognition and permission are separate. |
| Oct2 16:14:23,15268 replies to SELL15263: stop to entry | Amend that SELL using its actual fill, not the BUY or provider advertised entry. |
| Oct2 16:18:59/16:23:03,15269/15275: BUY stops4155, SELL stops to entry | Resolve multiple side-specific operations over frozen lists of owned positions, retain BUY/SELL separation. |
| Oct2 16:34:47/57,15283/84: close this at claimed loss/profit, replies to different BUY originals | Close remaining allocations of each specific replied trade; cannot assume newest trade or all BUYs. Pip claims are annotations, not fill prices. |
| Oct2 17:12:32,15299: close SELLs with loss annotation and greeting | Directional basket close despite surrounding annotation; loss does not invalidate a close instruction. |
| Oct2 17:51:17,15305: all-GOLD stops4160 plus commentary | Explicit basket scope needs ownership, direction geometry and risk validation. Do not modify unrelated/manual positions. |
| Oct2 18:16-18:18,15306-09: hedge again, new SELL, keep BUYs open | Preserve original BUY lifecycle and attach distinct hedge; replacement is inappropriate for this sequence. |

The review also found incomplete OPEN alerts before full entry/SL/TP messages,
standalone double-lot/high-lot notes, add-on requests without a count, TP-hit claims,
and later commentary about already closed trades. A precursor must not manufacture
missing SL/TP or copy unlimited positions. Each complete new signal retains its own
identity even if entry/SL/TP equal an earlier signal. A reply can refer to an older
idea even while newer ones exist. Same-second posts must not be sorted arbitrarily
into fictitious original receipt order.

## Bounded implementation order (revises the next step)

### Deliverable1: Phase2.3a/b - intent contract, context ledger and complete replay

Implement typed actions: open precursor, complete entry, close, conditional close,
SL/TP amendment, entry stop, hold, hedge context, add-on intent, size intent,
correction and outcome claim. Preserve evidence spans, message/reply IDs, revision,
side, allocation, target scope, price, conditions and source/receipt times.

Resolve exact original replies first; then bounded reply chains; then explicit
side/basket scope; finally unique contextual trade. Maintain channel idea state
separately from actual broker trades, including signals we skipped. Freeze the
position IDs targeted at receipt. Ambiguous references get a visible unresolved
record, not arbitrary latest-trade selection.

Build reviewed expected actions/targets for every actionable sequence in this227
message snapshot, with commentary/media/claims explicit non-actions. Replay must
show expected versus actual interpretation, target and rejection reason; no orders.
This is the NEXT implementation, not another model training experiment.

### Deliverable2: Phase2.3c/d - management lifecycle on existing positions

Wire validated close/amend/hold/condition intents into persisted idempotent actions.
TP1 allocation can close early; after confirmed first close protect the runner.
TP2 or whole-trade close targets only remaining owned allocations. Corrections
supersede pending intent, never duplicate a send or backdate an order. Persist each
basket member's outcome; partial success is not an all-success report. On restart
reconcile broker results before further action. Verify broker-shaped history field
changes, duplicate revisions, disconnects, ambiguous replies and close/fill races.

### Deliverable3: Phase2.3e - explicit hedge/add-on groups and portfolio limits

New named subphase; previous one-pair policy was insufficient. Keep original and
hedge as separate ideas, each with their allocations/SL/TP. Explicit hedge context
must override replacement semantics, not risk safeguards. Reversal, hedge and add-on
are separate actions. Add-on count, sizing and whether standalone size notes alter
an existing allocation must be specified; narrative high/heavy sizing never invents
volume. Aggregate margin, gross stop risk, pending reservations and active groups
must be checked; opposite positions do not automatically cancel risk.

Current approved size/risk/one-pair limits remain unchanged in this review. Before
activating multi-group execution, produce concrete proposed settings from broker
lot/margin facts and sequence replay. Stop widening needs its own bounded rule and
aggregate-loss check; do not silently remove the original no-widening safeguard.
An instruction may be understood correctly yet exceed the approved account budget.

### Deliverable4: Phase2.3f then2.1/2.2 - sequence acceptance and observed demo

New finite acceptance package: every reviewed actionable case must either resolve
to its expected exact target/action or expose a specifically documented ambiguity/
missing-contract/risk block. No wrong-trade or duplicate sends in replay/fault tests.
Measure action coverage and block reasons, not an undifferentiated test count.
Fresh wording from a later session is prospective evidence, not this known replay.
A bounded demo session verifies actual close, amend, runner and (once approved)
hedge lifecycles. Fix failures in this package rather than expanding ML indefinitely.

## Language models versus predictive ML

A bounded context-aware language interpreter is the design. Deterministic grammar
handles unambiguous supported forms; a constrained LLM interpreter is a candidate
to evaluate for the remaining wording/context, not an assumed accuracy upgrade.
Do not train a custom LLM, install a service or send channel data to an external
model in this review. Any future model use requires an applicable permitted data
basis and explicit deployment configuration. Compare against reviewed expected
intents and reject wrong targets, unsupported numbers, negation mistakes and false
actions from commentary. Model confidence alone cannot authorize a broker action.
This evaluation stays inside2.3a; it does not replace the context ledger or gates.

Predictive exit ML answers whether to hold/close absent a definitive applicable
channel instruction. Explicit close/stop instructions do not wait for prediction.
Phase3 broker-only causal dataset remains implemented; Phase4's bounded two-family,
at-most12-fit experiment is preserved but deferred behind this operational work.
No channel-to-P1 training join or new model fit was performed.

## Remaining roadmap and operational instructions

Phase1 pending functionality remains implemented with observed broker repairs.
Phase2.3a-d exist but only support a narrower workflow; this review reopens their
coverage/completion criteria. Phase2.3e/f are new and planned, not implemented.
Phase2.1/2.2 reports exist; acceptance is not passed. Phase3 prior broker-only work
is preserved. Phases4-6 evaluated ML remain pending. Phases7hosting,8multi-user and
9live release remain pending/conditional. Preserve P1's recorded next step.

Commands ALREADY RUN: p2_demo_run status, p2_demo_run stop, ignored local history
helper data/p2/refresh_management_messages_20261002.py, then:

```powershell
python -m trading_app.services.p2_management_review --input data/p2/reports/message_review_20261002.json
```

No runtime code or .env changes; both broker blocks preserved. No automated tests
needed for this review-only turn: actual history fetch, all-text inspection and
existing offline parser replay were run. The full local report is:

```powershell
Start-Process ".\data\p2\reports\channel_workflow_review\index.html"
```

Controller remains stopped with owner approval. If owner chooses to resume the
existing limited policy, use ONE activated VS Code terminal:

```powershell
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
```

This command does NOT enable the proposed hedge/basket/correction support. Inspect
status in another terminal; never run two controllers. Historical instructions are
review evidence and must not be replayed as fresh orders.
