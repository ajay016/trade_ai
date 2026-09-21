# Six-month research plan: P2 findings and an independent P1 gold model

## Finite P2 delivery roadmap — 21 September 2026

Owner requested explicit phases and an end to open-ended ML development.
Current sequence and exit criteria: [p2_delivery_roadmap.md](p2_delivery_roadmap.md).
1 pending-entry replay/implementation;2 operational demo acceptance and P1 findings;
3 bounded ML dataset/protocol;4 at most two model families/12 candidate fits;
5 fixed10-market-day shadow decision;6 optional10-day ML demo;7 hosted single-demo
operation;8 isolated two-account demo/private accounting;9 explicit live-release decision.
Operational v1 closes at Phase2 independently of ML. ML closes with adopt/reject/
inconclusive, no automatic extra models or extended observation windows. Phase2
has a10-market-day review, with insufficient observations reported honestly.
Next implementation: Phase1 pending-entry replay and policy specification.
No running process/settings/data permissions changed. No new research result,
training, test run or broker call; this update is documentation only.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

Latest implementation update, 10 September: the automatic signal-path report is
now built and verified (267 tests); see [p2_signal_report.md](p2_signal_report.md).
Next implementation is account-cost evidence, then broker/risk constraints and
prospective shadow. Older next-report statements below record the earlier plan.
The separate future research/training boundaries remain unchanged.

Recorded at the owner's request, 10 September 2026.
Status: proposed future research; collection schedule and training not started.
Controlling specification: [trading_system_blueprint.tex](trading_system_blueprint.tex).

## Owner's intended outcome

Observe gold signals and the surrounding market over at least six months,
investigate why some setups succeed or fail, and use those findings to develop
an independent gold-market model based on P1's graph/setup approach. The eventual
objective is less dependence on Telegram, potentially no dependence on it for
signal generation. This is more than automating message copying.

The owner considers the channel's frequent TP1/TP2 hits a useful research lead.
Treat that as a hypothesis to investigate across complete samples, not a required
positive outcome. Six months is a proposed evidence-collection period, not a
guarantee of enough independent setups or a fixed model-delivery deadline.

## Starting evidence and project boundaries

- P2 has local recording, deterministic parsing/lifecycle, historical broker
  windows, conditional two-allocation replay and one-off chronology charts.
- The latest extended five-case sample completes TP1/TP2 under its declared
  touch-market assumptions. This is positive gross historical evidence, not
  measured account profitability. See [p2_extended_history.md](p2_extended_history.md)
  and [p2_chronology_review.md](p2_chronology_review.md).
- P1 remains graph-first, with no model approved for trading. Its saved next step
  stays LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. Do not rerun P1 or open
  sealed outcomes as part of documenting or implementing P2 collection/reporting.
- No training, P1/P2 training join, deployment, subscription purchase, background
  automation, or live/demo orders are started or authorized by this plan.

## Evidence to collect

Record chronological ICMarkets XAUUSD bid/ask data beyond signal-selected windows,
including comparable periods without channel signals. Record actual receipt time,
source time, spread, broker facts, clock alignment, gaps and reconnects.

For authorized P2 channels, retain publication/receipt/edit times, provider identity,
replies, parsed entry/SL/TP instructions and their revisions. Preserve failed,
cancelled, unparsed and unresolved cases alongside successful cases. Do not replace
earlier instructions with final edited messages or treat backfill as live receipt.

Six months of observation does not silently change the configured retention policy.
Raw messages and derived reports must follow their applicable retention/deletion
requirements. Plan lawful storage duration and source-bound report invalidation;
do not retain deleted material simply to complete a six-month dataset.

Use public and any later premium channel as separate provider identities. Reuse
infrastructure and matching parser rules, but collect separate performance evidence.
Keep TP1/TP2 as the initial scope; TP3/TP4 require a later explicit allocation policy.

## Research progression

1. Build repeatable per-signal charts and event ledgers: entry, initial SL, TP1,
   stop move, TP2, close/cancel and uncertainty, with exact times and source bindings.
2. Establish prospective shadow collection and account-specific cost evidence.
   Begin with no orders. A possible first month is an operational observation
   milestone, not automatic execution approval; no calendar start date is set here.
3. Describe pre-signal market structure causally: confirmed swings, repeated
   levels/third touches, channels, breakout/retest, volatility and spread. Preserve
   P1's independent LONG/SHORT reasoning and dynamic lifecycle design. Features at
   a decision must not use later candles, confirmations, revisions or outcomes.
4. Investigate successful and unsuccessful setups and comparable no-signal periods.
   Measure adverse/favorable movement, entry delay, TP/SL order, holding duration,
   costs and payoff asymmetry. Missing coverage is unknown, not a manufactured loss
   or win. Do not discard inconvenient cases or tune the rules to force success.
5. Define a permitted training dataset and simple baselines before complex models.
   Separate broker-derived features/market labels from provider-derived selections
   or labels. The potential contribution of P2 is a research question, not an
   assumption that a combined model must outperform an independent P1 baseline.
6. Train on earlier data and test on untouched later periods. Keep overlapping
   signal windows together and purge/embargo overlapping outcome horizons. Freeze
   features, rules, cost assumptions and evaluation criteria before final testing.
   Do not reuse P1 sealed outcomes for this program.
7. Compare appropriate permitted candidates under costs and broker constraints,
   then run prospective shadow evaluation. Approved demo execution comes only
   after simulator/risk/broker checks; eventual live execution is a separate gate.

## Data provenance and future training

Broker-market prices are distinct from Telegram instructions. Selecting examples
using channel calls or using those calls/outcomes as labels is provider-derived
guidance, even if numerical model inputs are market prices. Keep that distinction
explicit in the dataset registry; do not relabel such a dataset as independent.

This document records the owner's desired model-research direction without
asserting that private use, existing possession or a premium subscription grants
all required rights. Preserve the current no-Telegram-derived-ML/training-join
boundary. Any provider-learning dataset requires separately obtained appropriate
rights and applicable terms review before use. Independent P1 training can use
permitted market data and independently defined market labels. Current terms
references and the prior discussion are recorded in p2_chronology_review.md.

## Evidence needed before drawing conclusions

Report sample size, independence/overlap, chronological coverage, market conditions,
unresolved cases, gross/net results, losses and drawdown, cost sensitivity and
broker feasibility. Target hit rate alone is insufficient when a full SL can be
larger than several TP wins. Unknown costs remain unknown. Software tests do not
establish strategy quality; a positive research result does not guarantee returns.

## Immediate next implementation, separate from this long-term plan

BUILD_P2_AUTOMATED_SIGNAL_PATH_REPORT remains next. Turn the existing one-off
charts into a repeatable local report with:

- publication/receipt/entry/TP/SL timestamps and elapsed durations;
- bid/ask chart, original and active SL, and separate TP1/TP2 allocations;
- SL-before-TP1, TP1-then-SL, both targets completed, no-entry and uncertain outcomes;
- no credit for later targets after an allocation already stopped or closed;
- source/scenario binding, gap/tie flags, gross and unknown/measured cost fields;
- retention/deletion invalidation for generated artifacts and offline fake tests.

After this: actual cost evidence and prospective shadow collection. No model
training is the next implementation, and P2 need not wait for P1 profitability.
The application only records while its process runs; an inactive chat does not
monitor. Hosting, continuous-service setup and any orders remain separate work.
