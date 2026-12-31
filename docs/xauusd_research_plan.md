## 31 December 2026 UTC · P2 notice logo

Customer service email branding only. The isolated 81-test suite and offline HTML checks passed. No change to research, execution or P1 work.

## 31 December 2026 UTC · P2 announcement formatting

Owner service emails now support Quill formatting and shared email previews. The 81 local web checks and a separate draft round trip passed. Research inputs, gates and P1 files are unchanged. [Deployment notes](current_project_handoff.md).

## 31 December 2026 UTC · P2 customer service notices

The separate P2 web checkout adds owner service emails and delivery tracking. No P1 data, trading strategy, signal channel, broker execution or research gate changed. See [operator checks](project_commands.md#p2--customer-service-emails).

## 29 December 2026 UTC · P2 remote reporting

The [gateway reporting change](project_file_map.md#p2--worker-status-after-automatic-renewal) restores fresh status from the same Windows process after permission renewal. P1 research, market data and trade execution rules are unchanged.

## 29 December 2026 UTC · P2 onboarding only

The [customer journey report and trial welcome](project_file_map.md#p2--customer-journey-and-trial-welcome) are web-only changes in an isolated worktree. No change to P1 research, datasets, execution, broker connectivity or trading gates.

## 26 December 2026 · P2 trial administration only

The [trial deadline editor](project_file_map.md#p2--individual-trial-deadlines) passed isolated local tests. Production deployment and inbox verification remain separate. No change to P1 research, datasets, trading signals or execution strategy.

## P2 only · Web registration measurement

Deployed the website change on 25 December 2026. The remaining live check is receipt of a new consenting verified signup in Meta Events Manager. This does not affect the P1 research plan.

The P2 waiting tab can report a verified signup in the consenting browser when email verification opened elsewhere. This work is isolated from P1, market data, trading logic, workers and execution. See the [measurement handoff](marketing_analytics.md#diagnosing-a-missing-registration).

## P2 only · Customer directory

The owner directory now sorts by registration and filters customer, billing and attribution records. This is a web-only change. P1 research, trading policy, MT5 workers and historical datasets are unchanged.

## P2 only · Trial review

Free trial server selection now shows the enrolled server code. Portal presentation and regression tests only. No P1 or trading research changes.

## P2 only · Web release verified

The navigation update is deployed. Continue monitoring normal dashboard navigation. No P1 datasets, workloads, research gates, trading rules or worker deployments were involved.

## P2 only · Dashboard performance

The follow-up removes a redundant sort in the P2 dashboard and account polling queries. It has no effect on research data ordering.

Web delivery and dashboard read queries changed independently of P1. No research dataset, validation split, holdout, strategy, execution rule or worker artifact changed.

## P2 · 24 December · Customer sign-in

Web-only rollout for optional customer authenticator setup, responsive forms, queued identity mail and locked Windows capacity checks. [Test evidence](current_project_handoff.md). P1 research, P3, broker workers and trading rules are unchanged.

## P2 · 23 December · Entry-relative gold exits

**Local PC.** Workflow 22 recognizes the two missed sell instructions, preserving the owner-selected fill-or-better condition. Saved messages were compared in memory and broker actions were simulated. No P1 research, P3 or trading policy changes.

**Live server.** Linux and Windows workflow 22 rollout verified for both hosted demos. The local PC worker is separate. Compare a new conditional exit with broker deals, watch heartbeat freshness and investigate the unrelated stop wording in 24616 offline. Never resend historical instructions. [Handoff](current_project_handoff.md).

**Payment + email.** Unchanged.

## P2 · 22 December · Management recognition

Local simulated management and the Linux receipt replay passed for the observed examples. The native local demo is on workflow 21. A second line of emphasis on an unconditional gold entry was reproduced, fixed and tested for duplicate delivery. The Windows VPS reported the matching release and both demos resumed listening with unchanged protection. A fresh management event still needs comparison with broker evidence. No P1 dataset, model or strategy result changed. [Handoff](current_project_handoff.md) and [test steps](project_commands.md).

## Website · 23 December 2026

Optional Facebook conversion measurement is isolated to the website. No changes to P1 research, collection, signals, terminal workers or order handling.

## P2 · 22 December · Historical re-entry isolation

Local listening and a fresh no-target decision were verified after restart. The later workflow 21 rollout on the Windows VPS is verified. Deployment evidence is separate from all strategy and broker performance research.

The [close-reply incident](current_project_handoff.md) is a worker history defect. Local synthetic controller tests and read-only interpretation of retained observations are operational evidence only. P1 datasets, features, splits and holdout access are unchanged. Fresh broker verification remains pending worker rollout.

## P2 · Marketing Analytics

The [first-party conversion report](marketing_analytics.md) is confined to the web platform and public acquisition links. It consumes no strategy, Telegram signal, tick, worker or execution data. No P1 research step or holdout status changes. Check the handoff for rollout status.

The 14 acquisition links are verified on the public channel and the Linux web release. Marketing Analytics went live on 22 December 2026. Signal and gateway processes continued running throughout the rollout.

## P2 · Public channel onboarding

The [welcome message](project_commands.md#p2--telegram-welcome-post) is a manual owner action. It uses no research data, signal collector, execution worker or customer records. P1 research and P3 experiments are unchanged.

## 21 December · Separate P3 demo hypothesis

Collect contemporaneous Exness Zero demo quotes and broker ticks separately
for [the P3 pilot](p3_demo.md). A 0.020 spread in a short sample supplies no
profitability evidence. First 0.05 lot pair closed +$0.25 after fees with
53 ms between entries. One result cannot establish profitability. The 0.20
preview failed MT5 margin checks at 1:500. Measure coverage for 24 hours while allowing a
single approved pair after the first preview. Compare fill timing, actual
commissions, net and slippage by size. No P1 model, dataset, holdout or
P2 strategy changes.

## 20 December · Private owner alerts

**Local PC** · Hosting and trial alerts now support individual Telegram recipients. A competing trial approval must retain its slot while other reviewers wait. **Live server** · Apply migration 0048 with the matching web and alert processes, then verify delivery privately. **Payment + email** · No change to payment processing, customer email preferences or research logic. [Owner checklist](project_commands.md#private-telegram-alerts).

## 19 December · Customer help library

**Local PC** · Ten written and narrated walkthroughs use illustrative data. **Live server** · Deploy the web release before publishing the video links. **Payment + email** · No changes to payment, delivery or research rules. [Publishing checklist](project_commands.md#customer-help-and-tutorial-publishing).

## 19 December · Customer onboarding before advertising

**Local PC** · Signup, pending trial and paid capacity notifications are implemented. **Live server** · Rollout and queue checks remain. **Payment + email** · Confirm receipt in controlled inboxes with a sandbox capacity rehearsal before promoting the service. [Test sequence](project_commands.md#customer-emails-before-advertising). Trading and research rules are unchanged.

## P1 R2 source audit

**Local PC · 21 December 2026.** [R2 correction complete](p1_source_audit.md#results)
before S06. This repairs source attribution and replays the entry/stop
rules with the owner's exits on development quotes. It does not consume
a new blind sample or add another search round. Preserve the original
record. Keep alternatives separate: V05 M15 range then M5 raid/retest,
V08 M5 throughout, V21 earlier H1 swing then M5 rejection, V27 return vs
V29 break of completed retest. No universal timeframe, stop or confluence.

- **Done:** S05.3 parked (decision 1/3). R2: 25 negative, 8 positive
  (≤10 paired entries each), 29 no paired outcomes at primary settings,
  excluding two owner comparisons and the non-source V24 break.
- **Next: S06, decision 2/3.** [Existing design](p1_entry_research.md#2-s06--does-waiting-for-the-bigger-break-pay):
  test the earlier baby close vs waiting for mother close on identical
  M15/M5 setups on the existing 2016–25 development charts. This is an
  isolated timing comparison, **not** a substitute for V18 H4 or the full
  SNIPER PDF. Its three-bar entry watch is not an exit clock. Keep original
  evidence gates. No new account, terminal or data service needed for it.
- **Then S07a, decision 3/3.** Pre-London reclaim vs more confirmation;
  stop this sequence including parks. No retrospective threshold or TP hunt.
- **Separate replication gate, not a next grid:** HUNT resistance first;
  bare V18 only as an H4 comparison. Keep geometry, risk and both grouped
  exits unchanged. These are exploratory, selected after seeing results.
  Require different authorized, non-reserved ordered bid/ask data and a
  predeclared coverage and equal-risk check before claiming an improvement.
  Without those, leave them unverified. A first move on M1 cannot settle
  these exits. S01 4.3B–D still needs separate quote coverage. 4.4 ML,
  5 forward and 6 shadow remain gated. No P1 trading authorization.

**Live server** · None. **Payment + email** · None.

## P1 S05.3 breakout versus trend

**Local PC · 21 December 2026.** Current P1 sequence, superseding the
next-step references below. No new model or P1 trading permissions.

1. **S05.3 complete, parked.** [Protocol and results](p1_s05_trend.md).
   Fresh dates for this rule, backward check only. Matching failed the
   80% minimum in each period. 118/246 favorable first vs 130/246 for
   trend without the break. No consistent gain. Do not widen matching,
   choose SHORT or retune on 2010–15.
2. **S06 next.** Freeze and compare the smaller M5 inside-candle boundary
   versus the enclosing mother boundary on identical M15-trend setups.
   [Design and criteria](p1_entry_research.md#2-s06--does-waiting-for-the-bigger-break-pay):
   existing 2016–19, 2020–22, Jan 2023–28 Dec 2025 development charts,
   three M5 closes for the trigger only; preserve skip vs unknown.
3. **S07a remaining.** Pre-London failed range break: immediate reclaim
   vs one more confirmation. Stop after three decisions including parks.

S01 4.3B–D requires separate ordered bid/ask coverage. Equal-risk costed
replay only for justified candidates. 4.4 ML, 5 forward, 6 shadow gated.

**Live server** · None. **Payment + email** · None.

## P1 R1c swing retest

**Local PC · 21 December 2026. Done, parked.** [R1c](p1_sweep_retest.md)
corrects only V21 and tests the V01 return clock; retain R1b for the other
rules. V05 is M15 range → M5 sweep → later M5 rejection. Never use V21_high
as evidence about an older H1 peak. The corrected SHORT had five complete
groups; LONG mirror eight. One extra stacked rejection, one push, zero
stacked returns. No comparison passed the matched support rule. No
new data, TEST, ML, risk changes or approval. Don't keep fitting filters
on the same 64 days.

**Next S05.3**, not run by R1c: check permission and coverage of the
separate 2010–15 bars, predefine comparable trends with/without the M5
break in H1 direction, then measure movement in both periods. Stop or park
on unavailable data, poor coverage or an inconsistent difference. This is
chart evidence, not bid/ask group P&L. Then S06 and S07a as below;
S01 4.3B–D needs independent quote paths. 4.4 ML, 5 forward and 6 shadow
remain gated. Same phase numbering and stopping rule.

**Live server** · None. **Payment + email** · None.

## P1 R1 source retest

**Local PC · 20 December 2026.** Owner correction R1/R1b complete for
[the measured variants, with exclusions](p1_source_retest.md#findings).
Source-specific entry, invalidation and chart SL take precedence over
shared screen defaults. Use R1b except for the R1c changes above. Both grouped exits
tested without a time stop. No new ML. No strategy promoted. V18 H4
earned more on ten finished cases but less per dollar risked than the
fixed stop. Two missing groups could erase it. S01 D is sensitive to TP1.
Do not turn missing volume, vague confirmations, zero opportunities or
a single example into a successful test.

1. **Done:** phases 1, 2.1, 2.2 tooling (recognition paused), O1/O1b,
   O2 closed, 3.1–3.2 simulator/labels, 3.3a/b diagnostics (parked),
   4.1–4.2 S01, 4.3A public bars, S05 through S05.2a. R1/b is a
   source correction to those development comparisons, **not 4.3B or S05.3**.
2. **Next: S05.3** unchanged H1-aligned M5 breakout vs comparable trend
   without the break. Verify permitted separate 2010–15 chart history,
   lock matching before scores. Require adequate matched samples and a
   stable advantage in both periods; stop or park on unavailable data,
   insufficient coverage or inconsistent outcomes. Never infer grouped
   fills from those public bars. S01 4.3B–D still need disjoint bid/ask.
3. **Then S06, S07a** as below; stop after three decisions including
   parks. V18 H4 is not M15/M5 SNIPER. For a future independent V18
   replication require reliable quote coverage, both directions, actual
   adverse outcomes and equal-risk comparison on disjoint dates. Do not
   optimize TP1, loosen the gap rule or adjust the filter here. No
   automatic additional search. 4.4 ML, 5 forward, 6 shadow remain gated.

**Live server** · None, P2 isolated. **Payment + email** · None.

## 20 December · P1 entry research and next three comparisons

**Local PC · current recommendation, not implemented.** [Evidence review,
example, combinations and stopping rules](p1_entry_research.md).
This sets the next P1 priorities; it does not reopen earlier decisions.
Keep movement first. No P1 strategy approved. Test one decision at a time:

1. **S05.3 next** — does the unchanged H1-aligned M5 zone break add
   information beyond trend? Check permission, isolation and sample
   capacity for 2010–15, then lock matching and the decision rule before
   any scoring. The pinned source lists those dates; no acquisition yet.
   This is a different historical period, not a forward test. Park if
   ineligible, insufficient or unstable. No new S05 filters.
2. **S06** — M15 trend + M5 mother/inside baby. Compare closing beyond
   baby versus mother on the same opportunities. Earlier SNIPER endpoint
   screening is not this timing test. No volume claim from price bars.
3. **S07a proposed refinement** — pre-London range + failed break:
   immediate reclaim vs one further M5 confirmation, both sides. Test
   whether avoiding bad moves pays for missed moves and later entry.
   S07b candle variants, S08–10 and other combinations remain backlog.

Stop after these three decisions, including parked cases. No automatic
parameter search, ML or new family. A survivor needs independent evidence
and equal-risk native-quote replay before any trading claim. S01 4.3B–D
remain separate; 4.4 ML, 5 forward evaluation and 6 shadow are conditional.
[Research reference](project_commands.md#p1-entry-research) · [file map](project_file_map.md#p1-entry-research).

**Live server** · No work. **Payment + email** · No work.

## 20 December · P1 S05.2a stop correction complete

**Local PC** · [Absolute invalidation stops vs fixed five](p1_s05_stops.md).
Same clocks, same TP1/TP2 and protection. All 77 fixed paths reproduced.
Structural stops were wider on all 13 breakout fills. Ten matched
settlements: 9 TP1 each, +$378.08 fixed vs +$274.58 structural. One
larger stop loss, not evidence of superiority for either rule. No
promotion or risk setting change. Keep S05.3 independent breakout check
below separate; any execution comparison needs the same initial risk
budget, rounding and no-trade handling when sizing is infeasible.
**Live server** · No action. **Payment + email** · No action.

## 20 December · S05.2 complete · no waiting rule advances

**Local PC** · [S05.2 protocol and findings](p1_s05_structure.md).
Owner requested a video-based correction before S06. Five distinct
M5 clocks at graded H1 zones, channel comparison, and offline partial
TP1 / entry-stop simulation completed. Public sweep 169/352 stopped;
gap 16/41, block 2/6, contextual gap 1/3, retest 34/66 insufficient.
Not a result for all discretionary variants. The **control** (trend-aligned
M5 body break) scored 391/722 favorable first and reached TP1 first
in 10 of 14 separate quote-replay signals (2 stops, 1 unknown, 1 no fill).
Small, post-hoc lead, no promotion.

**Recommended next, not yet implemented:** one independent check of
the unchanged breakout before spending time training. Find disjoint,
permitted development history, not an alternate broker for the same
calendar sample. Lock the exact rule, trend-only comparison matched by
side/session and volatility, period/sample/uncertainty gates **before**
scoring. Distinguish predictive movement from native execution. If no
eligible input or no stable advantage, park and resume S06. No further
S05 parameter sweeps, sealed-data use or automatic trading. S06–10 and
conditional later stages below remain. **Live server** · No rollout.
**Payment + email** · No action.

## 20 December · P1 movement first · Batch 2

**Local PC** · This changes the order of work, not the rules or results
of the older S01 experiment. [S05 design and evidence](p1_s05_channels.md)
· [commands](project_commands.md#p1-s05-channels).
Do not wait on broker spreads or connect to P2 to test chart ideas.

- **4.3A historical expansion done.** January 2016–December 2025 public
  bid/ask M1 snapshot, 120/120 verified months, 3,542,222 retained. For
  development comparisons end before 2025-12-29. This does not admit
  public data as ICMarkets fills or open previously sealed tests.
- **Batch 2 S05 measured: stop this version.** H1 projected channel,
  M15 touch, M5 rejection then break. 873/1,759 touch favorable first,
  86/168 after waiting. Skips scored zero. Change in score per opportunity
  +0.0097, weekly 95% interval [−0.0391, +0.0561]. No improvement in
  2020–22, worse in 2023–25. ICMarkets 18/28 is a small overlapping
  check, not a reason to select a different rule. No new ML or return.
- **Next distinct family: Batch 2 S06 compression.** Before measuring, lock one
  completed M15 trend definition, an M5 mother with body ≥60% of range
  and a strictly inside baby. On the same opportunities compare a close
  beyond the baby versus beyond the mother, both directions. Keep
  cancellation, scale, sample floors and decision rule explicit before
  looking at outcomes. Use the three chronological periods and the same
  first-movement and skip accounting. No threshold search. Report the
  price-only comparison as such. SNIPER's activity requirement needs
  actual historical activity on a compatible source; no proxy M1 row
  counts. Test it separately only if available. Do not mix in V09.
- **Remaining research:** S07 location plus rejection; S08 swing and gap;
  S09 top-down liquidity beyond the prior restricted 3.3a use; S10
  repeated raid. One bounded comparison at a time. Preserve failed
  or insufficient studies. No supervised training from these results.
- **Separate S01 track:** 4.3B recheck the frozen A/B/D chart logic
  across feeds if prioritized; 4.3C needs ordered quotes for the TP1 /
  break-even replay; 4.3D broker transfer requires its own evidence.
  These are not completed by 4.3A. The original 4.3 ICMarkets export
  condition remains in force for broker-specific claims. Any 4.4 ML
  research, 5 independent validation, 6 shadow and separately approved
  demo remain conditional. No S05 candidate advances.

**Live server** · None. **Payment + email** · Unchanged. P2, Windows
collectors, MetaApi and native Android are separate.

## 19 December · P1 strategy-first plan (local PC)

[Active Batch 1 definitions, decisions and coverage](p1_strategy_shapes.md).
This supersedes the **next action** below, not any frozen experiment or negative result.
Phase 1.1 source mapping, 1.2 flexible chart measurements and 1.3 chronological
multiframe archive and visual checks complete. Four families, both directions;
11,482 distinct times matched at least one rule; usefulness unknown.

[Phase 2.1 delivered; 2.2 scoring tested, independent reviews pending](p1_blind_review.md).
216 charts inspected by one AI designer, not two raters. Park supervised
recognition (2.2–2.3) unless independent reviews qualify.

**[O1 and O1b completed](p1_sweep_outcomes.md).** Development ML on M5
S02 did not improve probability or size over the simple control (539 later
examples). V34 M15 had five complete examples across 485 eligible days:
insufficient, no model. Preserve both decisions and all sealed data.
**[O2 completed: STOP](p1_rejection_outcomes.md)**. The 16-input
repeated-level/third-touch model scored 493/980 directions right, versus
484/980 for earlier frequency. Its probabilities were worse in all four
blocks and its movement errors were larger. Close this Batch 1 directional
line; do not try variants or combinations on the same results.

**[3.1 simulator and 3.2 group labels completed](p1_trade_groups.md)**.
Owner priority supersedes the separate range idea. This is a new question:
which target or stop occurs first, not the one-hour closing price. No O1/O2
promotion. 996 simulated entries, 706 known TP1 races (345 TP1, 361 stops),
290 unknown. Average simulated net on the same 637 settled development
cases: two targets -$8.60, three -$8.58. No evidence to prefer either.

**3.3a · [entry timing tested, inconclusive](p1_entry_timing.md#33a-results).**
Only S09 context for S03. D1 → H1 → M5 produced 200 pre-return blocks;
24 inside bound tick history. V27 return vs V29 confirmed break: 21
unknown pairs, two mutual skips, one common LONG (both stopped). No
evidence of a better entry rule. No training. The fixed 30-pair floor
per period is impossible with 23 earlier and one later block.

**[3.3b complete: park the comparison](p1_entry_coverage.md).**
Diagnostic 1 → 7 informative comparisons, all LONG, only 6 earlier and
1 later. Better observation, no supported strategy gain. Of 176 older
blocks, 113 possible returns on M1; not known fills, not later dates.
Prior 3.2 study separately has 647 known first outcomes after grouping,
with selective coverage. No 3.3c training.

**[4.1 S01 complete · NO_ADVANCEMENT](p1_s01.md).** Brought one bounded
comparison forward, replacing breakout-now vs retest. M15 level breakout
and M5 retest A −$1,369.02, B with wick +$264.60, C with closed H1
trend −$895.28, D with both +$571.10. Same known base opportunities
after overlap control. D positive in both periods, but only 49/85 completed,
17 later and only 11 completed overall on repeated levels. No support
for promotion. Strict TRAP count zero, not a negative cash result.

**[4.2 complete · PARK_S01](p1_s01_evidence.md).** Reproduced 172
interrupted groups. D: three order-invariant results (+$8.82), now
52/85 complete (+$579.92) in the separate diagnostic. 33 gaps remain.
Later D beat B by only $3.06 with four unresolved differences. Even
24/24 later D fills cannot reach 30. No additional authorized chunks.
No more tuning, ML or side selection here. The 4.1 study stands.

**[4.3 implemented · count PASS · PARK_S01](p1_s01_extension.md).**
Fixed dates and criteria before counting. On 695,441 earlier development
candles, D had 343 and 349 possible entries in 2024 and 2025 through
December 28, respectively. Of these, 76 and 91 were at repeated levels.
Enough candidates to warrant asking for quotes, not 692 known fills.
The offline import matched 1,379/1,379 candles on one old duplicate day,
never counted as new evidence. The separate bid/ask export is missing.

**Parked dependency for S01 only:** a separately authorized ICMarkets Standard
source isolated from P2. If available, verify availability, then admit
all 518 registered dates and replay the fixed two-leg A/B/D comparison
once. Both steps implemented, tested with synthetic exports, not yet
run to completion on the earlier real quotes. The 328 B-only decisions
test the value of H1. If unavailable or insufficient, stop. No tuning,
3.3c ML, automatic backfill or account switching. 5 independent validation
and 6 shadow then separately approved demo still conditional. Older next
actions below are historical. Protected data, P2, live server, payment
and email unchanged.

## P1 local playbook screen

Separate development study, no replacement of frozen protocols. [Evidence and exact rules](p1_playbook_screen.md). Library review, four PDF configurations, one distinct video configuration and first-touch diagnostic complete. Zero passed. Stop the two price-only variants and park the three sparse ones. One bounded follow-up remains: predefine TRAP breakout/retest versus breakout alone, same 60-minute gate; end this branch on failure or insufficient sample. Replication and realistic simulation conditional, no ML or execution approved.

## 18 December · Public link previews

Public website presentation only. The chart behind the logo is decorative. Production preview delivery was verified. No research data, trading rules or order handling changed.

## 18 December · Subscription status

The current work covers customer billing visibility and reconciliation of delayed payment confirmations. The first real receipt was checked through the customer UI. The new behaviour still needs deployment verification. No changes to XAUUSD research, trading policy, signals or execution.

## 17 December · Checkout and receipt presentation

Compact checkout uses the workspace colors, an expandable phone invoice and an explicit network selection. Provider verification, trading and account allocation rules remain unchanged. A disconnected host still needs to acknowledge terminal cleanup before a sandbox profile reset can finish.

Standalone customer payment pages share a printable invoice and use the existing verified status. See [local browser checks](project_commands.md#standalone-checkout-and-receipts). This UI change leaves the trading gates, data collection, billing calculations and research plan unchanged. A simulated receipt cannot establish live settlement.

## 17 December · NOWPayments connection checks

The [read-only owner check](project_commands.md#nowpayments-production-review) distinguishes outbound API access, accepted callbacks and credited payments. A real payment remains outstanding. This work does not change trading, research, data collection or risk controls.

## 17 December · Merchant review

The [production checkout deployment](current_project_handoff.md#17-december--nowpayments-production-deployment) verified the four USD payment choices and current minimums. The global webhook is saved. A real signed notification and final credit remain unverified. Local checkout stays in sandbox. No trading or research parameters changed.

## 17 December · Gateway database recovery

The [11:13 UTC production signal](postgresql_gateway_incident.md#confirmed-trading-impact) predates the fix. One demo missed entry and the other confirmed only one of two protection changes. Post-deployment entry and follow-up verification still require a fresh signal.

**OPEN** · Keep [gateway database connection exhaustion](postgresql_gateway_incident.md) open at the owner's request. Verify sustained production traffic and capacity separately from the short rollout checks.

Production release `a456b6f` bounds database sessions across the three Linux gateway processes and checks database access in the health probe. Deployment checks covered public pages, session counts, fresh reports and both demo leases. The incident and verification limits are recorded in the handoff. No strategy, execution policy or research input changed.

## 17 December · After demo removal

Release `7f8ee82` is active on the Linux VPS. The isolated rollback, deletion and Celery recovery checks passed. All 187 selected tests passed across the suite and separate disposable Windows MT5 run. The next normal deletion can be verified using the queue and inventory checks in `project_commands.md`.

Two demo listeners and their reporting remained healthy. Both deleted slots were released and both stale Linux manifests were removed. Central file cleanup now runs after commit, with independent retries and Windows receipts. Keep regression coverage for local and remote paths, rollback, retries, transfers and unrelated accounts. Independent verification of protected Windows roaming data remains open. Trading and research logic are unchanged.

## 17 December · Four-demo observation

The gateway timed out during account renewals and signal polling. Deployed database connection reuse, a bounded idle poll and separate Linux renewal processes. Three natural channel events reached all four demos once each during the rollout. These acknowledgements give no evidence of order execution or strategy performance. Track any recurrence by slow request scope, heartbeat and lease continuity. Verify removal of Demo 4 and Demo 5 only after the owner deletes them.

## 17 December · Fallback latency

A delayed loopback response exceeded a 550 ms budget before the repair. Cancellation now releases the interpreter so it can review the next message. The local 77-test suite passed. On Linux, a synthetic request passed worker validation in 3.411 seconds. The delayed loopback request stopped at 552 ms, then two requests succeeded. Natural channel acceptance is still pending. No changes to trading logic, freshness limits or eligibility.

## 17 December · Demo permission restart verified

The owner completed MT5 preparation for Demo 2. Both demos then passed independent no-order reconciliation and continued reporting. Next verify the two demo listeners and delivery of a new eligible signal following explicit activation. An unsupported message timed out during fallback interpretation while automation was stopped. Investigate fallback latency separately without changing the trading window. No broker order was submitted.

## 17 December · Full update handoff

Worker 1.9 reported running on the Windows VPS. Each demo sent 13 advancing reports by 07:22 UTC with continuous history windows across the earlier interruption. The no-order check passed for Demo 3. Demo 2 reported terminal Algo Trading off despite both broker permissions being on. Verify its permission restart separately. End-to-end automation and signal delivery remain unverified. No orders, payments or customer messages were part of this test.

## 17 December · Activation acceptance

The demo permission restart revealed an MT5 LiveUpdate handoff failure and an independent HTTP timeout. The 13 portal checks passed. Verify the separate Windows fix against advancing reports and a new permission check before claiming trading readiness. No research or trading rules changed.

## 17 December · Common Windows worker 1.8

- [x] Bundle validated MT5 support programs with the common release. Check two independent clean installs, partial installation, a stopped terminal, vendor updates, tampering and ambiguous repeated handoffs.
- [x] Verify the Linux release pointer, approved broker template and matching setup response over trusted HTTPS.
- [x] Confirm the 1.8 release digest and running version on the existing Windows VPS. Both demos passed repeat logins and delivered fresh, overlapping broker history windows.
- [ ] Check each demo after an authorized no-order activation restart. Watch for the newer MT5 build downloaded on the recovered terminal. Confirm the reviewed stream is bound to each demo after activation. Verify fresh enrollment on the next independently authorized Windows server.

## 17 December · Windows worker 1.7

- [x] Confirm the signed 1.6 response, release the temporary retry hold and verify the first restored demo's login, report, no-order reconciliation and start validation with rollback.
- [x] Isolate the other demo's stalled first LiveUpdate handoff after a cold restart. Add recovery for the exact journal sequence even when no duplicate updater exists.
- [x] Pass 242 isolated worker and activation tests, 20 native tests and 208 reporting tests. Deploy the checked worker source on Linux and inspect broker snapshot timestamps separately from collection status.
- [x] Verify the running 1.7 response and both demos' initial fresh reports. Confirm Demo 3 reconciliation and rollback-only start validation.
- [x] Identify the second LiveUpdate stall during Demo 2 activation. Locally verify the isolated signed support file repair and the future staging message.
- [ ] Confirm repair on the VPS, continued Demo 2 reporting after no-order reconciliation and rollback-only start validation. Signal delivery, listening and broker execution are separate checks.

## 17 December · Windows worker 1.6

- [x] Confirm signed worker 1.5, inspect failed MT5 LiveUpdate handoff and reproduce hidden-window shutdown with an isolated Windows test.
- [x] Test the 1.6 worker, publish the verified release on Linux and copy the paired host's update kit.
- [ ] Confirm the running 1.6 release, fresh imports for all three accounts and no-order recovery for both demos. Signal delivery and automated execution remain separate acceptance checks.

## 17 December · Windows worker 1.5

- [x] Implement per-account desktop selection, cold login recovery, failure reporting and remote runtime status. No signal parsing, order, sizing or risk policy changes.
- [x] Verify the Linux migration, published release digest and a fresh collector heartbeat for the stopped owner demo. Show missed scheduled reports separately from the last import outcome.
- [ ] Verify the running Windows upgrade, fresh reports on every account, authenticated demo activation, signal delivery and reconciliation on the servers. See the [acceptance checklist](paired_worker_recovery.md).
- [ ] Confirm production operating scope and customer eligibility with evidence. Keep sandbox payments separate from trading acceptance.

## 17 December · Phase 3 · Deployment parity

- [x] Validate the original reviewed configuration locally. Add an idempotent deployment transfer and automated import checks for protected settings, account isolation and server scope.
- [x] Deployed the checked bundle, verified the imported settings on a second comparison and validated the configurations and reports for two demos and one real account. Confirmed the running interpreter is restricted to the two owner demos. Retained sandbox payments.
- [ ] Complete private Telegram sign-in. Verify routing, actual message delivery, demo management and recovery independently before live AI rollout. A synthetic AI result is separate from broker execution evidence.

## 16 December · Phase 3 · Local and production parity

- [x] Compare the local owner's approved demo and real settings and signal providers. They matched after excluding the assigned server name. Retain the original policy logic.
- [x] Validate the Linux publisher lookup, wait states and credential revocation offline.
- [ ] Verify authorized production configuration, separate Telegram login and actual end-to-end delivery. Passing MT5 permission checks and current reports alone do not establish execution. Keep payments in sandbox.

## 16 December · Phase 3 · Telegram sign-in

- [x] Verify source settings locations, correct Linux interpreter selection and test the scoped environment and owner browser flow.
- [ ] Verify the separate production session, reviewed broker settings and channel delivery before demo acceptance. Keep payment testing in sandbox. Configuration and read-only reporting do not demonstrate trading performance.

## 16 December · Phase 3 · Activation gates and optional Bitcoin

- [x] Distinguish verified login, execution settings and approved policy. Verify three assignments after demo deletion. Add opt-in native BTC for USD invoices and test locally.
- [ ] Verify gateway and reports after rollout. Keep execution off pending approved policy, a tested signal route and explicit trading authority. Merchant credentials, coin settings and real settlement are separate from broker connectivity. No strategy or live order conclusions follow from these checks.

## 16 December · Phase 3 · Windows status after slot reassignment

- [x] Refresh the two owner terminal tables automatically and discard outdated process results. Retain the manual diagnostic.
- [ ] After the Linux web rollout, verify two fresh process samples on the mixed ten-account host, then check read-only report freshness through a longer observation. Keep concurrency at one. This is an infrastructure check and provides no order execution or strategy evidence.

## 16 December · Phases 3 and 8.6g · Ten-demo gateway retest

- [x] Enforce one outstanding remote login check on the current host, protect due broker reports and reserve a bounded retry opportunity. Reproduced contention locally and passed all 421 targeted regressions.
- [x] Deploy the two gateway changes and verify the existing ten Windows demo terminals through at least two checks each. The 12-minute acceptance window had 21 successful rechecks, zero overlaps, 114 reconciled snapshots and no report interval above 120 seconds.
- [x] Pass 1,000 server-side report, snapshot and CSV checks plus all 1,023 nonempty selections. See the [handoff](current_project_handoff.md) for the separate intermediate failure, timings and limits.
- [ ] Hold at 10/10. Observe a longer run before an incremental test at 12. Track transient Windows failures, CPU burst duration, report ages and actual account health. Trading, order attribution under load and maximum sustainable capacity remain untested.

## 16 December · Phase 3 · Batch test target of ten demos

- [x] Verify the seventh read-only demo, increase the terminal limit to ten with one concurrent check and confirm fresh reports on all seven existing demos.
- [x] Verify ten distinct assignments and Windows processes, report completeness, CPU recovery, memory and gateway health during the short batch test. All 150 mixed server-side report reads passed at ten.
- [x] Investigate report delays and overlapping login checks. See the ten-demo gateway retest above for the fixes and the remaining longer-term observation.

## 16 December · Phase 3 and 8.6g · Six-demo load and recovery

- [x] Confirm six unique running terminals and six verified owner demos with automation off. Reconcile 77 report snapshots and all 63 nonempty account selections. Pass 450 server-side report reads, including exports. The slowest read took 1.15 seconds and the repeat peaked at 369 ms.
- [x] Verify all six reports advanced within 62 seconds of a controlled gateway restart. Open a seventh test slot and confirm unchanged assignments, subsequent reports and a single concurrent login check.
- [ ] Add one seventh Exness demo for a monitored run. Watch the duration of CPU peaks, gateway recovery and report intervals. Six demos showed brief CPU peaks near 90%. Establish sustainable capacity with longer monitoring. Trade attribution and actual execution were outside this test.

## 16 December · Phase 3 and 8.6g · Five-demo load and recovery

- [x] Verify five connected read-only demos through repeated login checks and a controlled gateway restart. All 64 snapshots matched, with no accounting gaps. All 31 account selections passed. The bounded 125-read run and the corrected two-minute 125-operation run passed. See the handoff for the initial mixed test's position-list assertion failure.
- [x] Verify rejection at the full limit and recheck all five assignments and reports after opening one more slot. Occupancy is 5/6. Windows CPU briefly approached 85% and then dropped. The measurement window was about 13 minutes.
- [ ] Add one sixth demo. Repeat reporting, resource and recovery checks. Monitor CPU burst duration, reporting delays and headroom before testing more slots. The production ceiling, performance during trading and attribution remain unverified.

## 16 December · Phase 3 and 8.6g · Four-demo load and recovery

- [x] Confirm four authenticated read-only owner demos for about 15 minutes. All passed two or more scheduled verification cycles and sent fresh reports after the gateway restart and after resizing. All 57 snapshots reconciled. All 100 concurrent-batch report reads and all 15 account selections passed.
- [x] Verify the full host rejects overflow, then open the fifth test slot only. Current occupancy is 4/5 with one concurrent check. Four distinct processes showed Running in Details despite one conflicting Processes label.
- [ ] Add a fifth distinct demo and repeat sustained observations, reporting and host checks. Monitor MT5 process status and report delays as load rises. A longer soak and representative broker activity are still needed before establishing a production limit. No trading permissions changed.

## 16 December · Phase 3 and 8.6g · Three-demo overnight observation

- [x] Check nearly 12 hours with three connected read-only owner demos on worker 1.4. All 410 scheduled checks succeeded. All 2,046 snapshots reconciled. No report coverage gaps were detected. Confirm all three identities on Windows and fresh reports afterward.
- [ ] Add one distinct fourth demo without changing the four-slot limit. Repeat sustained checks before increasing load. No results for four or more terminals, execution, or trade attribution follow from these flat accounts.

## 16 December · Phase 3 and 8.6g · Returning operator

- [x] Add and locally test a dedicated owner-only guide for restoring Linux and Windows operator access without pairing again.
- [ ] Publish the guide with the verified host references on the live installation. Check the three existing demo histories, worker health and free capacity after reconnecting. Proceed with the fourth demo only if these checks pass. No new capacity result or trading approval follows from the guide tests.

## 16 December · Phase 3 and 8.6g · Three-terminal acceptance

- [x] Confirm three distinct read-only Exness demos on worker 1.4 with two successful scheduled rechecks each and subsequent snapshots. Match coverage, cash flows, individual and combined reports, and in-memory CSV output. Actual trade history remains untested.
- [x] Verify automatic recovery across a controlled gateway restart. Check bounded parallel reads, Windows process count, resource samples, full-capacity refusal and rollback of a fourth reservation. Raise the actual test limit to four while retaining one concurrent check.
- [ ] Add a fourth distinct owner demo and repeat these checks. Establish sustained production capacity with connected accounts in increments. Do not extrapolate a maximum from three quiet terminals. Test cleanup separately with a designated disposable demo. Keep trading disabled.

## 16 December · Phase 3 and 8.6g · Two-terminal acceptance

- [x] Confirm the paired Windows host ran 1.3. Preserve both demo identities. Check pause and resume on the failed attempt, rebuild the previously unverified partial installation, and distinguish first login from continued observations.
- [x] Reconcile the first demo's read-only snapshots against stored deals, sums and coverage. The second demo verified once on unchanged credentials but subsequent checks failed. Treat both open processes as inventory evidence only.
- [x] Deploy Linux support for bounded health diagnostics and publish 1.4. Verify the host-specific update archive and prove desktop handoff on Windows in isolation.
- [x] Confirm the running 1.4 release, both signed observations, two scheduled logins per demo, continuing report coverage and recovery after restarting the gateway. Verify both filtered histories in Chrome.
- [x] Reject overflow at two and roll back a successful third reservation. Increase the actual test limit to three with one concurrent check and trading disabled.
- [ ] Add a third distinct owner demo, verify automatic placement, resource use, recovery and continued reports for all three. Test cleanup only with a designated disposable demo. Higher connected loads and a safe production ceiling remain unverified.

## 16 December · Phase 3 / 8.6g two-demo acceptance

Keep the production Windows host at two slots with one simultaneous verification. The first demo has fresh read-only observations. The second previously stopped at terminal startup. Confirm separate running terminals and broker snapshots on the updated worker before testing a restart, isolated test-account removal or additional load. Keep order execution, payments and customer messages out of the test. Allocation contention measurements exercise PostgreSQL capacity only. This work supplies no strategy or trading performance evidence.

## 16 December · Phase 3 / 8.6g production preparation

**Local PC** · Tested Windows bootstrap and recovery with fixtures and a disposable portable MT5 terminal. The authenticated production worker is a separate acceptance check.

**Live server** · Phase 3 enrollment and first owner demo verification passed. The connected terminal kept its assignment through a Linux gateway restart. Phase 8.6g has two slots configured for the [second connected demo](project_commands.md#second-connected-demo), with one concurrent check. Keep execution and live signals off. Next verify two independent terminals, deletion of an isolated running test terminal, removal of its private files and continuity of the first terminal. Remote broker report collection is open. Verify capture and import before sizing for production workloads. [Current evidence](current_project_handoff.md) covers only one connected idle demo and cannot establish a 10–12 slot limit.

**Payment + email** · Verified the existing partner and sandbox configuration through read-only provider requests. No charge, order or customer communication is needed for pairing.

## 15 December · Phase 3 / 8.6g capacity evidence

**Local PC** · The portable [Windows measurement kit](project_commands.md) separates simultaneous synthetic XAUUSD entry handling from the cost of opening MT5 terminals. No account is authenticated by this kit.

**Live server** · Both standalone Windows runs passed 1 and 3 terminals. The first skipped 4 and stopped at 5 on CPU p95 of 95.9%. The repeat stopped at 4 on CPU p95 of 84.3%. Most CPU in high samples came from processes outside the measured MT5 and simulated account groups. No connected limit is known. The Linux website and seven Celery jobs passed read-only checks. The gateway is disabled and its service and release are absent. The next step requires an approved gateway installation and isolated worker pairing. Validate one demo login with trading disabled, then measure persistent workloads with active quotes, separate process counters and disk latency before increasing capacity.

**Payment + email** · No real payment, delivery or account entitlement changes are part of the sizing experiment.

## 15 December · Phase 3 terminal storage

**Local PC** · The Windows cleanup job also removes the verified private roaming profile when a managed terminal is removed. Disposable MT5 and remote protocol checks passed. No research data or old profiles were purged.

**Live server** · Use the updated worker release for the next Windows VPS test. Verify the worker identity creates and removes its own MT5 profile and that capacity returns after confirmation. This server test is open.

**Payment + email** · Unchanged. No effect on signal, research or execution rules.

## 14 December · Phase 3 account registration display

**Local PC** · Verify the open registration result, Accounts card and connection details against the same login evidence, including the interval before a remote check starts. Keep Exness affiliation and broker trading restrictions separate. See the [test commands](project_commands.md) and [handoff](current_project_handoff.md) for the results.

**Live server** · At the next authorized deployment, check the updated assets and follow an existing or newly authorized registration. A green login result alone cannot establish permission to trade. No order is needed for this check.

**Payment + email** · No change to checkout, notifications or paid access. This display fix does not change research, execution or approval gates.

## 14 December · Phase 3 connection evidence

The owner connection guide now fills the available workspace and highlights the current section and step. The Phase 3 verification scope is unchanged.

The Windows hosting guide now separates an unpaired server, a missing heartbeat, admission controls, placement, MT5 login, partner affiliation and trading access. The local test worker reported an open terminal, a verified login and a matching approved template. MT5 reported account trading disabled and Expert Advisor access enabled. Treat this as connection evidence only. Keep the unresolved intermittent verification failures and broker access reason open. No research, execution or risk gate was changed. See [operator steps](project_commands.md) and [handoff](current_project_handoff.md).

## 14 December · Deployment Phase 3 · PC2 local verification

**Local PC**. A fresh account-specific terminal accepted the same protected login. Both queued and available-capacity sandbox scenarios verified the Exness partner and read-only MT5 login on PC2. The recovery handshake retained its slot, and final deletion reached zero terminals, reservations and cleanup holds. The waiting panel and signup notification are fixed. The previous installation's internal MT5 failure remains undiagnosed. The next operator check is the [two-pass customer retest](project_commands.md#14-december--pc2-repeatable-customer-test). No trade or strategy experiment was run.

**Live server**. No rollout. Test the target Windows task identity, network, gateway, matching template, new release, exact login and final partner decision separately. Keep trading disabled during connection tests.

**Payment + email**. Registration, email verification, sandbox tester enrollment and simulated payment were observed. One administrator capacity notification was unconfirmed. No real payment or strategy acceptance is implied.

## 14 December · Sandbox retesting

Local work covers registered tester identity, late enrollment, checkout feedback and owner queue counts. Re-register the removed test profile, enroll it from Customer access and test one unpaid sandbox checkout. PC2 deployment acceptance and production payment testing remain separate. No trading strategy or broker configuration changes.

## 13 December · Windows account continuity

Main PC work covers native terminal discovery, Windows scheduling, diagnostic timings, heartbeat writes, bounded retries and shorter report transactions during lease renewal. Validate on the sandbox customer next. Deployment Phase 3 still needs the updated Windows release on a second physical machine. Confirm normal startup, stable observations, recovery after a real connection loss and signal timing in a separately authorized session. Do not infer order latency from authentication traffic. [Local measurements](current_project_handoff.md#13-december--windows-account-interruptions).

## 13 December · Account verification and automation display

The local Accounts directory, detail and connection screens now track verification and activation independently. See [the change map](project_file_map.md) and [verification commands](project_commands.md#13-december--live-account-status-checks). This is a display change. Broker execution and live-server acceptance remain separate, including the planned PC2 retest.

## 13 December · MT5 observation recovery

**Local PC** · The [diagnosis and test results](current_project_handoff.md#13-december--mt5-recovery-on-the-main-computer) cover short observation failures and lease expiry. Check recovery time at the next genuine broker reconnect. Physical PC2 acceptance remains open under Deployment Phase 3.

**Live server** · No deployment. Verify the matched gateway and Windows worker release with a demo before live acceptance.

**Payment + email** · No change. Research and risk gates remain unchanged.

## 13 December · Main PC Linux startup

**Local PC** · The main site and LAN gateway run in Linux Compose with RabbitMQ and Celery. The isolated startup check covered the web pages, gateway TLS, installer and all seven scheduled jobs. Windows retains PostgreSQL and native MT5. Use [startup and diagnostics](project_commands.md#13-december--start-the-main-site-or-the-docker-lab). Deployment Phase 3 still needs the physical PC2 reinstall and an account lifecycle test.

**Live server** · No production deployment or broker orders in this change. Production acceptance and load measurement remain separate.

**Payment + email** · The maintenance jobs ran against a disposable database. Real payment and delivery evidence remain separate. Research gates are unchanged.

## 13 December · Windows account placement

### Local PC · FIX-4.1a–c, FIX-4.2 and FIX-5.1–5.3

The [main PC Compose command](project_commands.md#13-december--start-the-main-site-or-the-docker-lab) now targets port 8000. Foreground startup, HTTP, all seven background jobs and shutdown passed on a disposable project. Use the main site for the outstanding physical PC2 test. The separate lab on 18080 remains optional.

The [fleet register](windows_fleet_fix_register.md) records the plan and [operator instructions](project_commands.md) cover the two reviews and registration. Existing capacity is protected. New groups wait for a single eligible server in registration order. An owner may approve one specific multi-server layout when no single machine fits. Active installations stay in place until an authorized transfer. The 93-test local run passed, including the CLI, Chromium, a 26-machine synthetic trial and database contention. See the [handoff](current_project_handoff.md) for wider test and rollout status.

### Live server · Deployment Phases 3–5

Next verify the worker software and cleanup on PC2. Then check real two-machine placement, transfer and release in a controlled test, first with one full-fit server and then with one spare place on each. Review historic host order on a staging copy before production migration. The database benchmark provides no MT5 startup or signal-to-order timing. Production rollout and target VPS load testing remain separate.

### Payment + email · P1–P3

Recheck actual email and Telegram receipt after a test approval. Use test subscriptions for waiting, expiry and upgrade, with replay of a payment notification. Real provider checkout and delivery remain open. No change to the broker execution or research gates. MetaApi, Android and ML remain separate.

## 13 December · Deployment Phase 3, remote account deletion

**Local PC** · The local gateway was refreshed. Cleanup holds, reservations and usage are shown separately. The host-specific package was exported and validated. The physical PC2 acceptance remains open. Confirm the updated worker reports its release, removes the deleted account’s private runtime, acknowledges the held slot and leaves the shared worker running. Verify admission afterward without assuming an unused slot stays free if a queue exists.

**Live server** · No deployment performed. During rollout verify the gateway and workers support the same cleanup protocol. Check an isolated deletion on a test host before approving remote cleanup.

**Payment + email** · No change to payments, subscriptions, notices or email delivery.

## 12 December · Deployment Phase 3 remains open

**Local PC** · Correct MT5 company search at startup, verify the activation gate and distribute an update for existing Windows workers. Physical acceptance still requires checking the reported release, heartbeat and login result on PC2 with automation off.

**Live server** · No rollout. Upgrade the web application, gateway and Windows worker together in a separately authorized deployment.

**Payment + email** · No configuration or payment change. Neither research nor trading strategy milestones change.

## 12 December · Page finder

The shared navigation update is confined to the web interface. Research, trading, terminal capacity and deployment milestones are unchanged.

## 12 December · Confirmed account removal

Local PC testing covers permanent registration removal independently of broker availability, stopping account workers and releasing slots. Production and Deployment Phase 3 still need an authorized rollout with disposable remote verification. Payment and email policy is unchanged. No changes to price calculations, entries, exits or signal handling. Once removed, TradeHum stops managing that account. Existing orders and positions remain at the broker.

## 12 December · Accounts presentation

The empty Accounts directory now guides first registration and keeps search recovery separate. This is a portal change only. Research, execution and broker acceptance gates remain unchanged.

## 12 December · Fresh deployment checks

Central Celery startup now has an automatic first-migration path for a new broker-configured database. Verify seven successful job timestamps on Ubuntu. This deployment check does not involve signal routing, trade placement or research data.

## 12 December · Central storage deployment check

The Linux media check passed in Docker. Confirm ownership and private access on the native VPS during deployment. This change does not affect trading or research inputs.

## 12 December · Django 6.1.4 compatibility

The central platform targets Django 6.1.4 pending release and independent qualification of 6.2 LTS. This framework change has no effect on the native research environment, signal policy or lot sizing. The separate multi-host latency and MT5 execution checks remain open.

## 12 December · Deployment dependency for central background work

The [Celery rollout](deployment_and_multiuser_plan.md#celery-migration-for-central-background-jobs) isolates central allocation and billing from reporting and notification delays. Its load fixtures measure central placement and enrollment. Signal timing and live MT5 fill measurements still belong to the separate Windows and VPS acceptance phases.

## 11 December · PDF hypotheses reviewed, not approved models

[Five-PDF review](p1_strategy_pdf_review.md): SNIPER and HUNT/PIN offer reasonably
specifiable continuation/rejection hypotheses; TRAP overlaps existing retest
components, and BOX's Indian-session clock is not a gold rule. Proposed next
screen: two families with/without tick activity, prediction-first development
evaluation, no parameter sweep. It is a recommendation, not a frozen or executed
experiment. Existing Phase 2/S2, budget and final-test reservations remain intact.
No change to P2, live-server or payment/email work.

## 11 December · P1 reel ideas — separate from active experiments

See the [preliminary strategy notebook](p1_instagram_strategy_ideas.md) for seven
owner-supplied reel sources. Captions and selected frames were reviewed, not the
complete narration. Resolve missing definitions before proposing a test; do not
treat a component-feature test as a faithful test of a creator's complete setup.
This adds an evidence catalogue only. Existing Phase 2/S2, training-budget limits,
reserved outcomes and P2 boundaries are unchanged; no new experiment was run.

## 11 December · Deployment checkpoint

Local fleet implementation and PC2 acceptance are tracked in the [Windows fleet fix register](windows_fleet_fix_register.md). Phase 3 requires a second physical host and read-only broker reconciliation during transfer. VPS terminal and signal-load measurements follow in the deployment phases. This work concerns infrastructure for existing strategies.

## 11 December · Hosting acceptance dependency

The Windows release rollout and lifecycle checks are tracked in the [fleet register](windows_fleet_fix_register.md). Measure the time from a shared signal arriving to each terminal submission on the actual VPS fleet. Report the slowest account separately from the median. The PostgreSQL allocation benchmark measures a different operation.

## 10 December · Windows execution infrastructure

Capacity changes affect which machine can accept an account and how an expired trial releases a terminal. The allocator benchmark excludes signal delivery and broker execution. Physical PC2 acceptance and trading latency under load remain open. See [Windows fleet implementation and verification](windows_fleet_fix_register.md).

## December 11 · Trial approvals and signal repairs

Owner trial requests and capacity decisions live in `web/billing/trials.py`. The queue is available under Customer management → Free trials. Shared parser, fallback, broker binding and collector changes are documented in the [December signal audit](signal_audit_20261210_11.md#december-11-repairs). See [verification commands](project_commands.md#free-trial-review-and-december-signal-verification) and the [fleet acceptance checklist](windows_fleet_fix_register.md#free-trial-requests-and-owner-approval).

## December 9 | Windows fleet capacity audit

Windows hosting and subscription capacity follow the [fleet fix register](windows_fleet_fix_register.md). The next fleet implementation is submit-once account registration and dispatch to an eligible worker. The first lifecycle repair is unconditional free-trial release. See the [fleet implementation plan](windows_fleet_fix_register.md#implementation-plan). Two-machine broker verification and peak-load acceptance remain open.

## December 8 | Windows worker rollout

Deployment Phase 3 now uses the same release and owner enrollment commands intended for Phase 4 native staging. Physical second-host terminal login and reboot remain outstanding. This deployment test is independent of strategy performance. See the [worker rollout runbook](lan_worker_phase3.md).

## December 7 | Close here around entry

December 8 operational acceptance: the [retained receipt replay and worker tests](signal_audit_20261207_08.md#december-8-repair) cover the missed instructions. Naturally occurring broker outcomes on future instances remain to be observed.

Operational acceptance for “Close here around entry” covers the actual new-call, details and unthreaded close sequence in the simulated broker. The next naturally occurring matching instruction can supply broker execution evidence.

## December 7 | Verified MT5 terminal updates

Operations follow-up: verify a connected recovery on an opted-in managed demo account after a vendor update. The executable check passed against the installed files. No broker action was taken in that test.

## December 7 | Phase 3 LAN gateway address

The next Phase 3 deployment check is PC2 enrollment against the reserved address followed by a controlled demo terminal test. See the [LAN test runbook](lan_worker_phase3.md).

## December 7 | Channel management and flat-account recovery

The [December management review](signal_loss_review_20261203_04.md#december-7-fixes-and-verification) separates historical realized outcomes, offline interpretation and connected demo verification. The changes apply to operational channel management.

## December 7 | Local gateway renewal

Gateway availability affects the Windows execution host. Certificate lifecycle acceptance is recorded in the [local TLS runbook](product_platform_commands.md#local-gateway-certificate-renewal).

## December 7 | XAUUSD channel interpretation

The [fallback runbook](openai_signal_fallback_plan.md#december-7--open-session-routing-and-measured-cost) records the weekly session rule, interpretation results and API cost for December 3–4.

## December 5 | P1 missing chart-concept screen

The active P1 prediction plan now includes bounded M1–M3 concept research,
causal extraction and seven fixed forecasting comparisons. Definitions, sources,
tests, result and stop rules are in [p1_chart_concept_screen.md](p1_chart_concept_screen.md).
M1–M3 now completed:315 real fits; no feature family supported on the primary
60-minute development comparison. Close this screen without retuning.24 focused
tests pass; broad legacy tests have unresolved intermittent rename errors.
This does not modify P2 plans or the frozen S2 sequence experiment. Actual orders,
reserved test outcomes and Telegram-derived training inputs remain outside scope.

## December 5 | Remote Windows worker

The [deployment acceptance record](remote_windows_phase2.md#verification-record) records the two demo broker tickets and the close reply.

## December 4 | Signal and worker audit

The [December 4 signal audit](signal_audit_20261204.md) records demo P&L, group outcomes, protection evidence and the two measured latency exceptions.

## December 3 | XAUUSD execution acceptance

Local PC: benchmark identical fresh entries at increasing native history sizes and measure from capture through the last required native order call. A connected three-leg demo run on a fresh ledger measured 1.336 seconds. A natural group took 5.094 seconds on an intermediate build. A second intermediate native entry measured 4.358 seconds on the last leg. The final worker and collector started at 21:28 Dhaka. Record post-reload real-channel samples and amendment outcomes separately from simulated results. A full production-fleet latency guarantee remains unverified. Live-server capacity and payment/email rollout are outside this change.

## December 3 | OPEN EXTRA GOLD BUYS and the 3767 follow-up

The confirmed independent EXTRA no-send case now routes a later, independently complete signal through normal entry checks. Compare next eligible live-capture entry timings against the recorded 19:38:53 call. Never replay it to measure latency.

## December 3 | Missed OPEN GOLD BUYS at 19:35 Dhaka

Check the next fresh eligible signal on the loaded worker for receipt-to-dispatch latency. Compare the new preparation-stage timings with incident 22702. Offline matching and broker-fixture tests cannot establish live latency or execution price.

## December 3 | Global two- or three-trade signal groups

The owner's selection applies the same rules to demo and live workers. Simulated matching, allocation, concurrent submission and stop management have been exercised. Connected three-leg acceptance, two-target amendments, closure, and shared-service recovery passed. Broker-triggered TP1 protection of two survivors was verified in simulation. See [the handoff](current_project_handoff.md) for evidence.

## December 3 | Missed short call and fresh 3679 signal

The December 3 15:51 short-call incident exposed repeated stale quote checks and fresh details attached to an empty group. Check natural forward dispatch after the paired snapshot change. Use native timestamps for each allocation and distinguish preflight rejection from fill or rejection by the broker.

## December 3 | Native worker acceptance

Product market and limit pairs now share a coordinated dispatch decision for demo and real accounts. Validate actual broker timing from the next eligible natural pair, using both call timestamps and both tickets. A broker can process the orders at different times. Local adapter tests use injected MT5 responses.

## Deployment Phase 1 · December 3

The [local Linux central-service rehearsal](linux_central_phase1.md) exercises billing and signal processing against isolated databases on Windows PostgreSQL. Remote demo worker acceptance and terminal capacity measurement remain in the deployment plan.

## Channel language pilot · December 3

The [channel interpreter](openai_signal_fallback_plan.md) uses one execution policy for eligible demo and real accounts. Compare future natural instructions with broker outcomes and use the worker poll timings to measure delivery under load.

## Shorter package cards · November 30

The local package catalogue now uses short, owner-editable feature lists and four desktop columns. Remaining copy is available in docs/packages.md for future publication.

## Catalogue maintenance · v4

The discounted-package visual reference is now the owner-supplied tradehum-package-cards-v4 folder. The pricing and customer panels render its six scenes. The change is confined to package presentation.

## Catalogue presentation · November 29

Active discounts now use the supplied six-occasion artwork across public and panel package listings. Price and eligibility continue to come from the existing billing quote. This is a web presentation change.

## Customer access maintenance

The web identity flow now has dedicated inbox and link-recovery screens, password confirmation, branded email and optional customer email codes at sign-in. A real mailbox delivery and spam-placement check remains external to the local browser and SMTP tests.

## Owner automation maintenance

Owner accounts have ongoing trading permission while their approval is enabled. Worker credentials and per-order grants remain time-limited. Live acceptance across a renewal boundary requires the managed services to have loaded the current release.

## Hosted checkout acceptance

Customer checkout results and registration capacity have isolated browser coverage. A new externally hosted invoice is needed to confirm the redirect on the deployed HTTPS site. This is a web acceptance step and does not require a broker order.

## Product billing verification

The customer renewal window is ten days. Isolated billing and browser evidence is recorded in the [project handoff](current_project_handoff.md). The two-account listener acceptance still requires a second eligible broker account.

## Owner package removal

The local catalogue deletion regression and owner browser workflow passed. Trading acceptance and the separate two-account listener test retain their previous status.

## Billing acceptance · November 27

The [November 27 billing verification](billing_acceptance_20261127.md) records local role and subscription checks, a discounted external callback, owner simulation and expiry. The real two-account listener check remains open for an eligible second broker account.

## Local billing acceptance · November 26

Package promotion coverage belongs to the [billing change map](billing_change_impact.md#package-discounts). The external sandbox subscription journey and the two-account listener acceptance remain separate from the pricing tests.

Subscription phases 1–8 passed local release verification. Billing migrations 0029–0030 are applied locally. The final full product run had 1,218 passes and one opt-in native terminal cleanup skip. Next: the customer/owner billing permissions review, followed by external sandbox acceptance with an enrolled tester. The [handoff](current_project_handoff.md) records the receipt reconciliation, browser evidence and remaining deployment checks.

Local subscription phases 1–8 cover monthly upgrade calculation, saved invoice terms, renewal reminders, prepaid cycles and account eligibility. The independent user-role security review, deployment acceptance and real two-account listening test remain separate. See the [billing change map](billing_change_impact.md#monthly-upgrade-invoice).

During the package-copy rollout, three Add account retries hit the new description column before local billing migration 0028 completed. Check the target schema before exposing the next release. The registration receipt and interrupted-response regression are documented in [project commands](project_commands.md#check-a-disputed-add-account-result). Live two-account payment acceptance remains a separate open test.

Package descriptions and copy for all nine offers are ready for owner entry. The local catalogue uses billing migration 0028. Apply that migration with the web release on the deployment server.

The owner can re-enrol the two requested customers from the registered-customer picker. Their local sandbox memberships were removed after the desktop, mobile and subscription tests passed. Testing checkout with those selected customers remains open.

Track pilot invitation, signup, simulated settlement, expiry and complimentary access in the [subscription pilot plan](billing_customer_access_pilot.md). The open live two-account worker acceptance is independent of this billing test.

The [sandbox checkout rerun](current_project_handoff.md) verified provider delivery through ngrok and zero credit for a zero-value receipt. A separate full-value fixture passed the subscription activation and duplicate delivery checks. Production settlement and the two-account live listener test remain open.

Track the [trading, recovery and billing audit](trading_billing_audit_20261126.md) for changes to close attribution, partial receipts, trial dates and cross-package daily debt. Keep real two-account payment acceptance and deployed gateway/email delivery separate from local fixtures.

The cancelled early-renewal correction and [billing change impact map](billing_change_impact.md) cover local subscription lifecycle and worker billing gates. The two-account worker activation acceptance still requires a second eligible customer account.

Local checkout now shows the renewal calculation and identifies the sandbox before payment. The local two-account manual activation test still requires two eligible accounts. Payment acceptance still requires a fully funded provider receipt; deployment needs live credentials and a verified production callback.

USDT payment networks and minimum checks are implemented. External sandbox acceptance and the separate two-worker manual payment test remain open. [Billing rollout](product_nowpayments_billing_20261114.md)

## Local panel maintenance — report navigation

Trades & reports now has measured spacing checks for all three views. See the report navigation entry in the project command reference.

## Local UI review

Checkbox caption alignment is covered by the local panel design tests, including the Lot rules editor. The reproduction and test command are recorded in the handoff and project command references.

## Local panel maintenance

The lot-rule editor layout check covers one-line Remove labels across its table and stacked mobile layouts. See the Lot-rule button layout entry in `project_commands.md`.

## Product UI — shared checkboxes

Checkbox presentation and interaction checks are documented under “Verify checkbox styling and behaviour” in `project_commands.md`. This change is confined to the web interface.

## Local panel visual review

This product UI review covers responsive billing notices, focused billing and account forms, and destructive actions. See `project_commands.md` for the reproducible browser inventory and the focused checks. Broker and strategy validation are tracked separately.

## November 25 — Phase 8.4f customer guidance

Completed the editable referral guide and linked it before signup and package selection, during real-account onboarding and on missing-affiliation feedback. Verified receipt of an unlisted report result keeps activation blocked and exposes the setup link. The local UI checks used desktop and mobile widths. External approval of partner changes remains Exness's responsibility.

## November 16 — zero-margin and recovery repair (existing 8.6c / 8.6e–f / 8.8c)

Product execution repair only; no research/ML changes. See [implementation, tests and remaining deployment limits](product_zero_margin_recovery_20261116.md). No new research phase or changed risk rules.

## November 16 — product billing only

The [billing-access implementation and test report](product_billing_access_completion_20261116.md) records customer payment navigation and isolated access-restoration tests under existing product phases. No research phase, ML code/data, trading process or risk rule changed. Payment-provider deployment remains separate from research and broker acceptance.

## November 16 — account expiry and payment notices (existing 8.2b–c / 8.4f / 8.6e–f / 8.8c)

Account cards now distinguish expired app permission, expired trial/subscription, overdue payment, payment review and inactive customer access, with readable UTC deadlines and role-appropriate actions. Explicit **Renew permission & resume** preserves the exact approved risk policy and queues reconciliation; it cannot renew revoked permission or bypass billing. Existing automatic-renewal opt-ins remain unchanged (both saved broker presets currently have renewal off). No operational account activation, orders, payment mutation, worker restart, risk or ML changes.

128 final combined isolated tests passed (earlier focused follow-ups overlap), including Chromium owner/customer Demo/Real at desktop/tablet/mobile sizes and inline recovery-error feedback. [Implementation, verification, UI steps, commands and remaining categories](product_account_expiry_ui_20261116.md). Actual demo permission recovery/trial restoration remain explicit operator actions, not claimed complete by UI tests. No migration or new environment variables.

## November 15 - crypto provider portability (existing 8.4b-d/g, 8.8a,c)

NOWPayments remains selected; Cryptomus is a future candidate awaiting confirmation; Whop is deferred. Shared crypto checkout/settlement now uses provider adapters. Existing checkouts retain their provider/environment, external IDs are scoped by both, old receipts keep working after new-checkout routing changes, and cross-provider callbacks are rejected. Only NOWPayments is implemented. Optional new `WEB_CRYPTO_PROVIDER=nowpayments` is documented in `web/.env.example`; no actual `.env` change required.

Full isolated billing suite: 135 passed; final 7 focused provider/backfill tests passed (overlap). Django checks clean. Billing migration 0016 applied after a 104-table database backup. Trading processes, risk settings and ML unchanged; no external payment was sent. [Implementation, tests, commands and remaining categories](product_crypto_provider_portability_20261115.md). Local provider-separation code is complete; provider credentials/domain and external acceptance remain. Cryptomus implementation is not claimed complete.

## November 14 — NOWPayments and local billing completion

Owner priority: **NOWPayments now; Whop/cards deferred**. Existing phases 8.3b–g / 8.4b–d,f,g / 8.5d–e / 8.2b–c / 8.8a,c. Implemented crypto checkout and independently verified callbacks, duplicate/timeout handling, daily billing catch-up, statement corrections, refund evidence, package changes/lifetime rejoining, billing scheduler and email controls, and explicit paid-account activation. Trading processes, risk settings and ML unchanged. See [implementation, screens, commands and configuration](product_nowpayments_billing_20261114.md).

Final isolated regression: **211 tests passed in 116.653 seconds**, including PostgreSQL concurrency and Chromium desktop/tablet/mobile flows. Django checks and migration consistency passed. Billing migrations 0011-0015 were applied after a database backup. The separate windowless Windows task `SignalDesk-Product-Billing` is installed/enabled and verified with LastTaskResult 0; no orders, payment transfers or emails were sent in actual acceptance. External NOWPayments testing is blocked by missing merchant keys and public HTTPS origin; Whop is deferred. This entry supersedes older billing “planning only” or “Whop first” statuses below, not historical test evidence.

## November 14 — product billing status (separate from ML/research)

Existing 8.3a,c / 8.4a package/trial core and parts of 8.3b–g / 8.4c / 8.5b,d–e / 8.3f now implemented with owner/customer screens and 162 passing regressions. [Billing plan/status](product_billing_profit_sharing_plan.md), [implementation/results](product_billing_core_20261114.md). This does not mark all parent phases complete or change any research acceptance.

**Local PC left:** package transitions/lifetime rejoining/paid refund adjustments; automatic daily billing/catch-up and corrected-history adjustments; integrated concurrent activation and billing-to-worker acceptance. **Live server:** 8.7c–f / 8.8d–e deployment/jobs/recovery. **Payment + email:** 8.4b–d / 8.4g / 8.8b Whop cards, NOWPayments crypto and billing notifications. No risk, worker restart, actual payment/order or ML changes; no new environment variables.

## November 13 — billing requirements approved for planning, not implemented

[Trial, monthly, profit-sharing and manual-payment plan](product_billing_profit_sharing_plan.md). Owner confirmed the minimum daily profit is a configurable money amount (example USD 10), not a percentage. New scope: one activated trial account, dynamic monthly packages, one profit-sharing package with a lifetime joining fee, global/customer share rates, customer-wide daily net closed-position profit, 06:00 UTC dues and manual payment for every charge. Existing monthly grace/date rules and admin subscription exemptions remain.

**Local PC:** planned extensions within 8.3a–g / 8.4a,c,f / 8.5b,d–e, screens in 8.2b–c and acceptance in 8.8a,c. Next: 8.3a / 8.3c / 8.4a package and trial configuration. **Live server:** 8.7c–f / 8.8d–e deployment and scheduled billing acceptance. **Payment + email:** 8.4b–d / 8.4g / 8.8b real payment and billing-email acceptance, with commercial exceptions finalized in 8.3g. These are new requested extensions, not a new phase series or a claim that existing work disappeared.

Planning only: no application implementation, migrations, runtime tests, payment collection, trading/risk/ML changes or new environment variables. This amendment takes precedence over conflicting older billing descriptions below.

## November 13 — product activation repair; research unchanged

[Real-account activation recovery repair](product_real_activation_recovery_20261113.md). Existing Local PC 8.6c / 8.6e–f / 8.8c: recovery now shares entry-mode validation; first activation with positively identified manual exposure and an empty bot ledger is supported. Missing bot history/foreign exposure still block. Activation errors are readable. Actual real-account read-only recovery passed with one position preserved, zero orders sent, unchanged risk digest and no activation. No ML or worker restart. No new environment variables.

# XAUUSD research plan

The December 11 [fallback Phase 5 follow-up](openai_signal_fallback_plan.md#december-11--phase-5-follow-up-for-missed-stop-loss-instructions) calls for replay of unfamiliar basket stop amendments and broker confirmation per eligible leg. Current evidence includes a local spelling comparison.

December 10–11 operational findings. Gaps remain in channel capture, management instruction handling and completion of protection updates across all legs. [Signal audit](signal_audit_20261210_11.md)

<!-- live-message-transport-20261103-start -->
## November 3 continuation — authenticated live receipt transport

Continued Local PC8.6c.3b after db68688: separate PostgreSQL live receipt/routes/
claims/acknowledgements, immutable channel binding, route audit, scoped HMAC/TLS
publisher/consumer endpoints, account MessageClient and processing bridge to
AccountSession. Imports/replay queues cannot become live orders. Receipt times
are preserved; a lost processing acknowledgement cannot duplicate a native send.
Owner submission-recovery screen exposes queue counts with matching read-only
product_live_signals status command. Collector registration creates no key/process.

Tests:421 full product tests passed291.290s;45 root account component tests passed
41.294s. Final41 focused security/concurrency/fan-out/browser tests passed33.320s.
63-table website backup restored and verified. Additive operations0011/0012 and
worker_gateway0002 migrations applied to product5432. Actual checks: both live
transport/native grant flags False;0 live routes,0 receipts,0 execution approvals.
No installed MT5/Telegram connection, demo restart, risk setting change, real orders,
actual .env edit, SMTP send or ML work. Only web/.env.example adds a disabled flag.

Details, file purposes, test/run instructions and expected failure meanings:
[product_live_message_transport.md](product_live_message_transport.md).
Next Local PC8.6c.3b/8.4f: real collector/worker launcher wiring and explicit policy
activation;8.6d.2/e/f actual lifecycle/close-all/recovery controls;8.5e attribution;
8.6c.3c/8.8c real multi-account acceptance;8.6g measured terminal capacity.
The300-account synthetic fan-out check is not measured MT5 host capacity.
Live server8.7c–f/8.8d–e awaits hosting/domain. Payment + email8.4d/g Whop/crypto
await setup;8.1/8.7 email delivery remains unverified. MetaApi/Android deferred;
ML separate. Later MFA/managed-terminal acceptance does not block next coding.
<!-- live-message-transport-20261103-end -->

<!-- account-controller-20261103-start -->
## November 3 continuation — account controller and exclusive session

Local PC8.6c.3b: AccountController now reuses the Telegram OPEN/EXTRA/details/close/
SL/TP workflow with AccountNativeBroker and fresh product grants. Added approved
AccountFeatures digest binding and AccountSession account/terminal OS locks, private
paths and serialized receipts. Legacy owner settings/risk formulas remain unchanged.
Fixed legacy-consent and missing preview-context integration failures found by tests.
No product live feed/launcher or activation was enabled; no installed MT5, demo
controller, risk settings, broker orders, actual .env or ML work was touched.

Tests:236 selected trading regressions passed136.849s; expanded14 controller tests
passed22.331s;45 product authorization/gateway/browser tests passed25.590s.
Final40 component tests passed23.861s. Suites overlap. Tests use injected broker effects;
existing product5432 data was not changed. No claim of real-broker acceptance.

Implementation, files, exact test/run commands, expected errors and remaining work:
[product_account_controller.md](product_account_controller.md).
Next Local PC8.6c.3b/8.4f: authenticated live receipts/fan-out, worker launch and
explicit policy activation; then8.6d.2/e/f actual lifecycle/close-all/recovery,
8.5e attribution,8.6c.3c/8.8c real acceptance and8.6g measured capacity.
Live server8.7c–f/8.8d–e awaits hosting/domain. Payment + email8.4d/g Whop/crypto
await setup;8.1/8.7 mail delivery remains unverified. MFA/new managed-terminal
acceptance is still needed later, but does not block the next coding step.
Do not stop merely to request another implementation instruction.
<!-- account-controller-20261103-end -->

<!-- account-adapter-20261103-start -->
## November 3 continuation — account adapter, send authorization and HMAC transport

Local PC8.6c.3b/8.4f: implemented the Exness/ICMarkets AccountNativeBroker with
private account ledgers, terminal/fingerprint/policy binding, fresh request-bound
grants and operation serialization. Product bootstrap accepts verified balances;
legacy owner-demo $100 bootstrap, saved settings/digests and risk formulas remain.
Native injected tests cover entry pairs, pending cancel/restart, TP1 close → entry
SL → TP2 update/close, lost acknowledgements, partial/rejected/unprotected fills,
account isolation and revocation between allocations. No MT5 initialized or orders.

Continued into shared entry/management prerequisites, explicit durable approval
bindings and grant/denial audit, owner status screen/CLI, and a separately disabled
HMAC/TLS native-grant endpoint plus root-venv GrantClient. Credentials bind worker
and account; no caller-selected identity/clock, reused nonce, wrong scope or stale
lease can authorize. Native TLS required even locally; no automatic grant retry.
Subscription expiry blocks entries without itself preventing owned-trade protection.
No real approval/keys were created. Actual DB counts:0 approvals,0 grant events.

Tests:180 trading regression tests passed102.082s; final15 adapter tests passed
4.603s including wrong-target management;4 grant-client tests passed0.010s.
Final409 product tests passed248.287s, followed by46 focused grant, prerequisite
and browser tests passed25.691s after preserving sanitized denial reasons.
Counts overlap and must not be summed. Browser390/768/1440px included.
A pre-existing test blanket-rejecting valid fresh edits was corrected to match
existing delivery chronology; runtime edit behavior was not changed.
61-table product backup and disposable restore passed; migration0010 applied to
product5432. Schema/system checks passed. Test DB55438 restarted after PC shutdown;
no trading process/task, root .env, risk configuration, Telegram session or ML
changed. web/.env.example adds only disabled WEB_NATIVE_GRANTS_ENABLED=0.

Guide:docs/product_account_adapter.md. Next remains account worker/coordinator
wiring: live arrival → interpretation → exact policy approval → native intent →
fill/management mapping, followed by8.6d.2/e lifecycle/close-all controls and
8.6c.3c/8.8c real multi-account acceptance. The private authorization transport is
implemented/tested but not connected to a running customer execution worker.
Do not label8.6c.3b or full8.4f complete. MFA phone enrollment, fresh managed
terminal login and Gmail delivery remain external local acceptance; hosting/
payments remain deferred. These dependencies do not block further local coding.
<!-- account-adapter-20261103-end -->


<!-- submission-recovery-20261103-start -->
## November 3 continuation — per-allocation submission recovery foundation

Continued Local PC8.6c.3b after committing the interpreter as377dbfe. Added
account/source/allocation-scoped rehearsal intents, request and semantic-effect
deduplication, exact-ticket management references, atomic attempts, worker/epoch
fencing, bounded definitive-no-send retries, expiry without account blockage,
unknown-outcome preservation and exact-evidence simulated reconciliation.
One account's uncertainty does not block another account. Root read-only screen
and product_order_intents status CLI expose transition history. Actual broker
execution remains deliberately disconnected and fails closed in this contract;
rehearsal records do not certify fills or change customer P/L.
Validation: full390 product tests passed in276.101s; final21 focused tests
passed in12.848s after semantic-effect and partial-pair recovery hardening.
Includes PostgreSQL concurrency and Chromium390/768/1440px.59-table backup and
disposable restore passed; additive migration0009 applied to product5432.
No real intent records, signals, routes, orders or credentials were created.
No risk, legacy demo controller, Telegram session, native MT5 or ML changed.
Code: web/operations/order_intents.py, models.py, migration0009,
management/commands/product_order_intents.py, test_order_intents.py, portal
order_intents view/template/route and browser test.
Guide: docs/product_submission_recovery.md. Still left: actual account execution
adapter/policy/approval/ticket binding,8.4f send-time checks,8.6d.2/e controls and
real8.6c.3c/8.8c acceptance. These code/integration items remain distinct from
external MFA-phone, fresh-login, SMTP, hosting and payment acceptance blockers.
<!-- submission-recovery-20261103-end -->


<!-- interpretation-20261103-start -->
## November 3 — account interpretation and email readiness

Implemented the language-context subset of Local PC 8.6c.3b: account/stream
checkpoints and results commit atomically, reuse the existing interpreter in a
bounded broker-free root-venv subprocess, preserve reply/revision evidence,
fence competing workers, back off failures, and process waiting accounts fairly.
Owner screen/CLI support binding, step, tick, status and retry. No Telegram
session, execution adapter, filled-ticket binding or order sending is attached.
Import receipt time is not original Telegram receipt time; historical links are
review proposals. 8.6c.3b overall remains incomplete, not trading-ready.

Earlier prerequisites checked rather than skipped: actual platformowner MFA is
NOT_ENROLLED; real fresh managed-terminal login acceptance has no prepared
credential enrollment. New root_mfa --status exposes no secret. Email config has
a 16-character password with no formatting spaces, but SMTP authentication
connection closes (SMTPServerDisconnected). Zero emails sent. Added owner SMTP
check page/CLI and Gmail App Password instructions in web/.env.example.
No root .env, IC/Exness presets, risk settings, demo controller or ML touched.

Validation: 382 full product tests passed in 257.940s; final focused18 passed in
5.301s. Real Chromium navigation passed390/768/1440px after fixing email-page
overflow. SMTP greeting/TLS/secure EHLO passed250/220/250; environment-file
password matches loaded settings, but authentication still disconnects. Zero
emails/orders.55-table backup and temporary restore passed; additive operations
0007/0008 applied on product5432. No real routes/messages were seeded.
Details: docs/product_account_interpretation.md.
Next: the execution side of 8.6c.3b, then real per-send8.4f, trading controls and
multi-account demo acceptance; see categorized Local PC/Live server/Payment +
email checklist there. Do not treat an interpreted idea as a broker fill.
<!-- interpretation-20261103-end -->


<!-- signal-inbox-20261103-start -->
## November3 product message transport only

8.6c.3a local replay inbox implemented with account isolation and message revision
preservation. No Telegram collector, market data, models, risk policy or actual
execution changed. Tests exercise transport, not predictive performance or trading
acceptance. Next8.6c.3b actual account adapter; ML remains with the other chat.
<!-- signal-inbox-20261103-end -->

<!-- enrollment-20261103-start -->
## November3 product-only continuation

8.4e.2 secure local enrollment and8.4f prerequisites implemented; real fresh login
and actual-send integration remain.8.5d multi-account read-only report collection
verified on Exness/IC;351 product+4 launcher tests passed. No research conclusion,
ML change, risk change or trading action. Next product work8.6c.3; ML stays in the
other chat. Details in product_secure_enrollment.md/product_multi_account_reporting.md.
<!-- enrollment-20261103-end -->

<!-- terminal-preparation-20261103-start -->
November3 product-only update:8.4e.1 terminal file preparation is implemented,
with disabled slots and no login/order capability. This adds no market research,
strategy, trading-day acceptance or ML evidence. Next product step8.4e.2 is secure
login/ownership/portable startup before8.4f/8.6c.3 customer Telegram dispatch.
ML remains with the other chat; existing research artifacts and risk policy unchanged.
<!-- terminal-preparation-20261103-end -->

November3 operational evidence: actual Exness and IC Markets owner demo observers
passed in one tick; swapped-terminal identity checks rejected both targets.
Exness incremental reporting recovered after verified executable relocation.
42 focused product tests passed. This completes two-account read-only verification
in8.6c.2; not live execution or an ML research result. Local next8.4e then8.4f/
8.6c.3; server/payment/email work retains its existing deferred dependencies.


November3 product-only checkpoint:8.6d.1 owner observer controls/server CLI and
8.5d missing-terminal diagnostics implemented.302 full product tests passed,
including17 browser journeys; final12 focused tests passed separately (overlap).
Local PC work next: real two-terminal verification and8.4e provisioning then
8.4f/8.6c.3 trading integration. Live server acceptance remains8.7/8.8d.
Payment+email: Whop/crypto deferred to domain/hosting; secondary-email setup pending.
No ML/research conclusion, risk change, trading order or controller restart.


November 2, 21:35 Dhaka: product reporting/fleet task launchers changed to pythonw
plus CREATE_NO_WINDOW. Three launcher tests passed; installed fleet task exited
0 and reporting exited 1 (invalid reporting configuration still unresolved).
This is an operational UI-disruption fix, not research/ML or trading acceptance.
Confirm subsequent silent cycles and diagnose reporting configuration separately.


November 2, 21:24 Dhaka: operational console-flash diagnosis only. Minute-based
product reporting/fleet task launches correlated with Windows Terminal starts.
Reporting task exit failure also observed; cause unresolved. Next operational
step is a windowless launcher and separate failure diagnosis. No research
conclusion, model/data/risk changes, trading action, or new automated test result.
See `docs/current_project_handoff.md` for observed evidence and limits.

<!-- product-reporting-final-20261102-start -->
Separate product8.5d/e reporting implementation only: read-only scheduled broker/history/diagnostics collection and owner-demo attribution.294captured accounting rows,282verified bot links,12unknown; no ML/model/dataset or trading-risk modifications.262product tests and107+275simulated controller tests passed. Read-only restart check passed; controller remains stopped. Research and ML work remain owned by the other chat. See docs/product_reporting_automation_20261102.md.
<!-- product-reporting-final-20261102-end -->

<!-- whop-plan-20261102-start -->
Separate product payment-plan decision only: Whop preferred for monthly subscriptions; merchant approval and integration pending under 8.4g.1–g.5/8.8b. See docs/product_whop_payment_plan.md. No ML/research, dataset, demo-controller or risk changes; no new research conclusion or runtime test result.
<!-- whop-plan-20261102-end -->

<!-- product-controller-reports-20261102-start -->
Separate product 8.5c checkpoint only: saved controller reporting imported 1,421 owner-workspace records with duplicate-safe replay and unchanged source files. No ML/model/dataset/risk/controller behavior changes or research conclusions. Diagnostics do not measure crashes or verified uptime. Next product 8.5d collection automation, independent of ML work. See docs/product_controller_reporting_20261102.md.
Final product regression: 239 tests passed in 164.608 seconds, including 14 browser journeys.
<!-- product-controller-reports-20261102-end -->

<!-- product-broker-reports-20261102-start -->
Separate product 8.5b reporting checkpoint: read-only owner Exness history capture/import/UI verified (177 rows; duplicate-safe; captured totals match).222 product tests passed. This is reporting, not ML training or demo order execution. No research dataset/model/risk/controller changes. Next product 8.5c controller-log ingestion; details docs/product_broker_reporting_20261102.md.
<!-- product-broker-reports-20261102-end -->


<!-- native-android-roadmap-20261102-start -->
Separate product-roadmap update only: Django website plus future native Android Studio app replaces Capacitor direction. Full lettered statuses in docs/p2_product_platform_plan.md section10. Next product work is read-only reporting integration8.5b; no research/ML/risk/controller changes.196product tests remain prior evidence, no new test claim.
<!-- native-android-roadmap-20261102-end -->


<!-- product-django-final-20261102-start -->
## Separate product-interface checkpoint — 2026-11-02

Phase8 product website migrated from React to Django templates; optional private HMAC FastAPI simulation boundary tested.196 product tests passed, including12browser journeys; local5432 backup/restore verified. Product remains disconnected from execution. This changes no XAUUSD dataset, ML model, research gate, demo controller or risk setting. Current product plan/commands/evidence are docs/p2_product_platform_plan.md, docs/product_platform_commands.md and docs/product_django_migration_20261102.md. ML implementation continues in the other chat.
<!-- product-django-final-20261102-end -->


<!-- django-pages-20261101-start -->
Django customer/owner template migration passed43 tests, including11 browser journeys with no Vite server. All previous real product workflows are available: accounts, reports/CSV, trials/extensions, manual Binance/USDT receipts, MFA/recovery and incident/command history. Deleted tracked React source and obsolete Vite-only tests after parity. Application PostgreSQL5432 schema check passed; settings untouched. Next: HMAC private FastAPI contract, cumulative acceptance and new command guide. Trading/risk/ML untouched. Files: web/portal/forms.py, views.py, templates and test_workspace.py/test_browser.py. Run website with web/manage.py runserver; no npm.
<!-- django-pages-20261101-end -->

<!-- django-migration-20261101-start -->
Django-template replacement is authorized. Phase8.2a homepage, published pricing, navigation and identity forms are implemented; five isolated PostgreSQL/unit/browser checks passed, including390/768/1440 widths. Phone screenshot inspected. Existing React remains temporarily until all screens have parity. User configuration5432 is preserved; test_product.py uses isolated55438/test_product_templates without editing web/.env. Next: customer and owner template screens, then internal HMAC interface. No trading/risk/ML changes.
Commands: product database start as documented, then `.\web\.venv\Scripts\python.exe web/manage.py runserver 127.0.0.1:8018 --noreload`; homepage at http://localhost:8018/. Test: `.\web\.venv\Scripts\python.exe web/scripts/test_product.py portal.test_home`. New files: web/portal views/urls/templates/static/test_home.py and web/scripts/test_product.py. Schema/data unchanged.
<!-- django-migration-20261101-end -->

<!-- product-payments-20261101-start -->
## Manual Binance Pay / USDT checkpoint (November 1)

Phase 8.4 now includes owner-verified Binance Pay and USDT wallet payments: immutable receiving routes and expiring quotes, customer reference claims, root receipt review, atomic invoice settlement and duplicate-receipt protection. Native USDT packages are supported; old USD terms stay unchanged and require an explicit USDT quote. TEC20 is interpreted as TRC20. Six network presets are available, but none is activated without owner-confirmed receiving details.

The local checkpoint includes 167 tests (150 backend/integration and 17 browser journeys), five frontend tests, production build and Android asset sync. Final rerun details are in docs/product_platform_acceptance_20261101.md. A fresh isolated backup/restore matched 31 tables and 31 migrations. Phone customer/owner payment screenshots were inspected after fixing a long selector overflow. Synthetic tests are not real Binance payment or wallet-scan acceptance.

See docs/product_manual_payments.md for setup, review and limitations; docs/product_platform_commands.md for start/stop/test commands. No real routes/payments, automatic chain verification, provider credentials or production deployment were configured. Broker worker enforcement remains disconnected. Demo trading, risk settings and ML were untouched. Next: owner receiving-details/QR/receipt acceptance, SMTP delivery and production worker/deployment integration; automated card/provider integration is deferred to the later business setup.

This product billing work makes no market/research conclusion and does not change datasets, models, trading risk or research phase status.
<!-- product-payments-20261101-end -->

<!-- product-final-20261101-start -->
## Final Phase 8 local checkpoint (November 1)

Final local product checkpoint: 147 tests passed in 198.762 seconds (131 backend/integration + 16 Chromium journeys); five frontend tests, build, dependency checks and Capacitor asset sync passed. Fresh backup/restore matched 28 tables and 29 migrations. Renewal command completed with zero due records/payments/orders. Fixed admin referrer/CSRF regression found by full browser coverage, then reran all tests. Full Phase 8 release remains incomplete: real payment, mail, broker workers, hosting/alerts and native acceptance are open. Demo trading, risk settings and ML were untouched.

Current phase statuses/results: docs/product_platform_acceptance_20261101.md and docs/p2_product_platform_plan.md. All product start/stop/owner/MFA/test/backup/renewal commands: docs/product_platform_commands.md. Product code lives only under web/ and frontend/; web/config/settings.py preserves Django admin CSRF-compatible same-origin referrers, while the frontend suppresses token-page referrers. Next dependent implementation: verified payment adapter after merchant country/currency/provider selection; mail and hosting setup remain external gates. No actual owner was enrolled, no email sent, and no paid resource or broker connection was activated.
Product web/frontend servers and its isolated PostgreSQL cluster are left stopped after tests. Use product_platform_commands.md to start them; this does not concern the demo controller.
<!-- product-final-20261101-end -->


<!-- product-renewals-20261101-start -->
## Product renewal maintenance (November 1)

Added bounded, repeatable billing_tick renewal processing, with subscription locks and payment-period rechecks. Fixed delayed invoice creation retroactively consuming grace days that were never available. All 41 billing/backend/browser checks passed, including concurrent jobs, late payment accounting and customer invoice display. Five frontend tests, production build and Android asset sync also passed. No payment, message or order is sent; no scheduler was installed. Browser identity pages now explicitly suppress referrers.

Files: web/billing/maintenance.py, management/commands/billing_tick.py, test_maintenance.py; services.py grace chronology. Commands: docs/product_platform_commands.md. Next: final cumulative local acceptance; payment/provider and production integration remain open.
<!-- product-renewals-20261101-end -->


<!-- product-identity-20261101-start -->
## Product identity checkpoint (November 1)

Customer registration, email verification/resend and password recovery now work locally with CSRF, expiry, single-use tokens, throttling and fixed-origin links. Verification requires the registration password; reset invalidates old sessions. Neither flow grants a subscription or trading access. Sixteen backend tests and one complete Chromium registration/recovery journey passed (17 total). Real email delivery remains disabled pending SMTP setup and delivery acceptance. Demo trading, risk settings and ML were not changed.

Files: web/accounts/identity.py, test_identity.py, migration0003; frontend/src/IdentityFlow.tsx. Commands and SMTP setup: docs/product_platform_commands.md. Next: bounded invoice maintenance and cumulative product acceptance.
<!-- product-identity-20261101-end -->


<!-- product-mfa-20261101-start -->
## November 1: owner MFA hardening verified

Encrypted owner TOTP, replay prevention, persistent throttling, version-bound
sessions and audited local reset are implemented in web/accounts/mfa.py and
admin_throttle.py. Both web login and Django admin require owner MFA by default;
production cannot disable it. No real owner authenticator has been enrolled.
121 cumulative tests passed, including 14 browser journeys; build and five
frontend tests passed. Fresh restore matched 28 tables and 28 migration records.
See product_platform_commands.md for createsuperuser/root_mfa setup and recovery.
Keep WEB_MFA_ENCRYPTION_KEY private/stable. New identity files, migrations and
root_mfa command are separate from trading. Customer email verification/recovery
and all real payment/worker/native/deployment gates remain open.
Demo trading, risk settings and ML remain untouched.
<!-- product-mfa-20261101-end -->


<!-- product-acceptance-20261101-start -->
## November 1: local product acceptance checkpoint

107 PostgreSQL-backed tests passed (94 backend/integration + 13 browser journeys),
plus five frontend tests, production build, npm audit (zero), pip check, migration
drift check and Capacitor asset sync. Actual local restore verified 26 tables and
27 migrations. Readiness correctly remains false. Full report:
product_platform_acceptance_20261101.md; commands: product_platform_commands.md.
Implemented foundations across 8.1-8.7 and a local 8.8 checkpoint. Real payments,
identity hardening, broker workers/acceptance, native devices and production
hosting/security remain open. No demo controller, risk, ledger or ML changes.
New files include web/tests/test_product_acceptance.py and the acceptance report;
frontend test screenshots/traces are synthetic and ignored.
<!-- product-acceptance-20261101-end -->


<!-- product-recovery-20261101-start -->
## November 1: Phase 8.7 local recovery drill verified

Implemented web/operations/backup.py, readiness.py and product_backup /
product_readiness management commands; frontend ReleaseReadiness owner page.
Actual local restore drill matched 26 table counts and 27 migration records;
only its disposable restore database was removed. Nine targeted tests passed,
including root browser navigation. Frontend build and five unit tests passed.
Private signed backup remains ignored under data/product_platform/backups.
No production deployment/off-site backup claim. Payments, native testing, identity
security and actual execution integration remain blockers. See product_platform_
progress.md and product_platform_commands.md for exact evidence and commands.
Demo trading, risk settings and ML remain untouched.
<!-- product-recovery-20261101-end -->


<!-- product-operations-20261101-start -->
## November 1: Phase 8.6 operation contracts tested in isolation

web/operations implements durable root simulation batches, per-account leases,
fencing epochs, dispatch/acknowledgement history and uncertain-result handling.
Fake close-all covers manual/bot positions plus pending orders. No actual adapter,
public command submission or existing-controller connection is enabled.
14 operation tests passed; owner-history browser check passed after narrowing a
locator to one expanded account. Frontend build and five unit tests passed.
See product_platform_progress.md, product_platform_api.md and commands.md.
Next: independent product DB backup/restore and readiness diagnostics (8.7).
Demo trading, risk settings and ML remain untouched.
<!-- product-operations-20261101-end -->


<!-- product-reports-20261101-start -->
## November 1: Phase 8.5 reports and diagnostics

web/reporting provides typed immutable service records, deduplicated ingestion,
private filtered totals/CSV and chronological controller observations. Frontend
ReportingWorkspace shows accounting records and marks stale state unknown.
81 PostgreSQL-backed tests passed, including ten browser journeys; frontend build
and five unit tests passed. All evidence was synthetic, in the isolated product
DB. No broker/ledger ingestion, production reconciliation or operations enabled.
See product_platform_api.md, product_platform_commands.md and progress.md for
contracts, commands and limits. Next: Phase 8.6 fake-adapter command/lease contracts.
Demo trading, risk settings and ML remain untouched.
<!-- product-reports-20261101-end -->


<!-- product-capacity-20261101-start -->
## November 1: Phase 8.4 account capacity verified

Draft account registration now checks own active entitlement and subscription
slots, serializes concurrent requests and deduplicates request/account identity.
No credentials/raw account numbers are stored; broker connection is still absent.
Implemented in web/trading/services.py and frontend/src/AccountSetup.tsx.
Full regression: 63 tests passed, including nine browser journeys; frontend build,
five unit tests and npm audit passed. Read product_platform_progress.md and
product_platform_commands.md for evidence and commands. Real payments and worker
entitlement integration remain open. Next independent step: Phase 8.5 reports and
incidents, using synthetic ingestion only. Demo, risk settings and ML untouched.
<!-- product-capacity-20261101-end -->


<!-- product-layout-20261101-start -->
## November 1: Phase 8.2 web layout refinements verified

Completed phone trade-filter sheet (focus/Escape/return handling) and tablet
account list/detail panes in frontend/src/TradeFilters.tsx and AccountDetail.tsx.
Build and7Chromium workspace journeys passed, including360/390/768/1024/1440px,
no horizontal overflow, real billing/root workflows and customer isolation.
Overview screenshots saved under frontend/test-results (fictional data, ignored).
Remaining8.2 gate: actual native execution/auth/back/keyboard/device checks;
Android SDK/JDK and macOS/iOS tooling are unavailable. Next independent step8.4
account-slot/entitlement enforcement; external payments remain unconfigured.
No demo trading, risk or ML changes. Commands remain in product_platform_commands.md.
<!-- product-layout-20261101-end -->

<!-- product-billing-20261101-start -->
## November 1: Phase 8.3 billing core and browser workflows

Implemented web/billing(models, calendar dates, transactional services, tenant API,
root-only admin); frontend/BillingWorkspace and RootCustomers. Versioned prices,
trials, grace intervals, exact calendar renewals, remaining-service late payment,
owner approvals/direct extensions with retry protection and audit records.
Final combined suite52tests passed, including8Chromium journeys; frontend build
and5unit tests passed. No external payments, invoice scheduler, trading/ML or risk
changes. Root MFA/email/reset remain release blockers; no production-ready claim.
Evidence/commands/contracts: docs/product_platform_progress.md,
product_platform_commands.md, product_platform_api.md. manage.py now scopes test
execution to web/ to avoid repository test discovery. Framework admin is root-only.
Next finish8.2 web layout refinements, then independent8.4 account-capacity tests;
payment-provider integration and native-device acceptance remain blocked.
<!-- product-billing-20261101-end -->

<!-- product-ui-20261101-start -->
## November 1: Phase 8.2 responsive web shell

Implemented frontend/ React/TypeScript/Vite/Tailwind customer/root views, mobile
bottom navigation/tablet rail/desktop sidebar, real session + scoped metadata,
explicit fictional previews, account details/trade filters/pricing calculator.
5unit tests and4Chromium journeys across5widths passed; integrated browser verified
navigation and5slots=$200. Fixed tablet accessible labels. Build and dependency
audit(0findings) passed. Android scaffold/sync passed, but no SDK/JDK/emulator:
native checks, native auth and remaining adaptive layout refinements stay open.
Phase8.2 PARTIAL. Independent8.3 billing can proceed. No trading/risk/ML changes.
Commands/evidence: docs/product_platform_commands.md and product_platform_progress.md.
New files: frontend/src(App/UI, domain fixtures/calculation/tests, API client, CSS),
frontend/capacitor.config.ts, package lock; web/tests/test_browser_workspace.py.
<!-- product-ui-20261101-end -->

<!-- product-foundation-20261101-start -->
## November 1: Phase 8.1 local foundation

Implemented isolated `web/` Django/PostgreSQL app with custom `accounts.User`,
session/CSRF/login throttle and tenant-scoped read-only account API. No broker or
ML imports, controller operations or risk changes. Separate web/.env/environment;
existing ICMarkets/Exness root presets unchanged. 12 PostgreSQL tests and1 actual
Chromium login/navigation/denial test passed; migrations/checks passed. First
browser attempt preceded browser installation completion; rerun passed.
Details/status: `docs/product_platform_progress.md`. Exact setup/start/stop/test:
`docs/product_platform_commands.md`. Files: web/config (settings/URLs), accounts
(identity/API), trading (metadata only), scripts/local_postgres.py (isolated DB),
web/tests (browser journeys). Next8.2 responsive React UI. Root MFA, signup/reset,
payments and execution are not implemented or production-ready.
<!-- product-foundation-20261101-end -->

<!-- product-mobile-20261101-start -->
## November 1: app-style responsive UI and Capacitor plan

Updated `docs/p2_product_platform_plan.md` sections 2, 9–11 for the owner's
phone/tablet app requirement. Shared React/TypeScript/Vite frontend with Tailwind
supersedes the earlier Django-template/HTMX customer UI proposal; Django API,
custom `User` and PostgreSQL remain. Defined navy/teal/light color tokens, phone
bottom navigation, tablet rail/list-detail, desktop sidebar, accessibility,
safe areas, offline/stale states and native lifecycle/security checks.

Next: Phase 8.1 backend/API foundation, then 8.2 adaptive UI and early Capacitor
fixture smoke test; 8.8 browser plus native acceptance, Phase 9 distribution.
The existing HTML concept remains a desktop-oriented reference, not verified
mobile/native UI. No new runtime files, runnable commands, dependencies or tests
were added; no controller, trading, risk or ML changes. Documentation consistency
checks only. Proposed `frontend/` paths are listed in the product plan, not created.
<!-- product-mobile-20261101-end -->

<!-- product-decisions-20261101-start -->
## November 1: confirmed billing and stop-all decisions

Owner confirmed: post-suspension payment resumes unused service time. Fifteen
remaining days resumed Dec1 08:00 end Dec16 08:00. Payment during active grace
keeps the existing calendar anchor. No repeated trial or double grant from
payment retries. The product plan proposes the resumed expiry as the subsequent
renewal anchor and labels that follow-on detail as a planning default.

Root STOP ALL TRADES closes all open positions across connected accounts,
including manual positions in the displayed emergency scope; cancel pending
entries and block new entries until root re-enables them. Routine signal
management still does not touch manual trades. Show broker-confirmed completion
or explicit partial/failure states. Customer cannot invoke the control.
Subscription expiry is separate and does not automatically invoke liquidation.

Updated docs/p2_product_platform_plan.md and its static UI button. This is a
specification update only: no actual closes, orders, risk changes, runtime edits,
controller operations or billing implementation. Previous pending-question text
is historical and superseded here. Next implementation remains Phase8.1.
<!-- product-decisions-20261101-end -->

<!-- product-platform-20261101-start -->
## November 1: P2 commercial-product planning track

See docs/p2_product_platform_plan.md for Phase8.1–8.8: Django/accounts.User,
PostgreSQL, tenant dashboards, configurable pricing/trials/grace, root operations,
incidents and browser testing. Planning only. Preserve P1/ML work in the other
chat and current P2 execution/risk. Nine days/profit are owner-reported, not a new
audit or acceptance pass. Phase2 operational work and remaining defects continue;
MetaApi Phase7 migration and Phase9 live release retain separate gates. Next
product implementation is8.1; billing ambiguity remains flagged, not guessed.
<!-- product-platform-20261101-end -->

## October 30: S2 implementation complete; experiment incomplete on compute, not forecasts

S2.1 fixedlinear/TCN/shared-control runner implemented and tested, no newmodel
selection. See `p1_sequence_forecast_training.md` and active
`p1_market_prediction_plan.md`. S1 frozen inputs/spec and older results preserved.
CPU Torch installed as pinned additions; existing package versions unchanged.
363targetedP1tests pass(18new),pipcheck clean; synthetic gradients/learning and
fake nine-run/72-cell orchestration pass. These are engineering results only.

S2.2 actual attempted run `icmarkets-xauusd-sequence-forecast-20261030-01` stopped
at preflight: projected9448.43seconds >7200cap. Median0.478656s/batch; no real
targetpayloads/marketfits/epochs/validationresults. Savedstate andpreflight only,
not report.json. `INCOMPLETE_NO_SELECTION`, not another failed forecasting model.
No task backgroundprocess, sealedoutcomes or P2 operational access.

Next: propose one explicit budget-only2->3hour amendment/newID to execute exactly
the same experiment; do not apply silently or reduce epochs/architecture. Faster
approvedcompute with oldcap is alternative. Still S2.2 then S3, not a newhypothesis
or extra preparation phase. S3 pending; Phase3final/4rolling/5tradingconditional.
No automatic retries, finaltest opening, liveforecasts, P&L or orders. Current
P1forecasting remains unapproved; this attempt did not measure accuracy at all.

## October 30: new bounded S experiment — S1 inputs built, no model trained yet

Owner approved the proposed ordered-candle alternative after C3 closed negative.
Active phases are in `p1_market_prediction_plan.md`; full S specification,
results/functions/commands in `p1_sequence_forecast_experiment.md`. This is a new
representation hypothesis, not more indicator columns or a new trading rule.

S1.1/S1.2DONE:96observedM5+48observedH1, OHLC/age/gap/mask, causal immutable banks
and frozen experiment. Real artifact `icmarkets-xauusd-candle-sequences-20261030-01`
under `data/features/xauusd/candle_sequences`:199,353aligned rows,35months,4.82MB.
M5full199,258/partial95;H1full190,275/partial564/unavailable8,514;no row dropping.
345targeted P1 tests pass(31new),pipcheck clean;101,808window scalars/156source
prices,35parent hashes andalltimestamps independently checked. No labels opened.

NextS2.1runner/tests/runtimepreflight+S2.2actual fitting:linear sequence baseline
andone70,988parameterTCN, matchedtree/simple references,15/60/240horizons,primary60,
threechronologicalfolds,threefixedseeds,ninejoint neural runs,20epochs,2CPUthreads,
7200s,no revisions. One20ksharedFITpoolperfold with horizon-validity masks; refit
controls fairly. Original chronology/calibration/gates retained. CurrentTorch
absent;CPU dryrun resolved additions without existing replacements, no install.

S3development decision then eitherclose S (unsupported) orproceedconditionallyto
Phase3genuinelyuntouchedtest;Phase4rollingforecasts/5executiontestingremainlater.
S2/S3notimplemented/run. S1success means correct inputs, NOT better accuracy;
C3stillnegative, no P1trading approval. No P2/runtime/settings/sealed outcome
access; no neworders,env edits,packagechanges or backgroundtask. Scope preserves
graph-first independentdirection goals; no compulsory upwardH1/D1 condition.

## October 30: P1 C3 comparison complete — small mixed gains, no supported model

Active plan remains `p1_market_prediction_plan.md`. Implemented its explicitC3
paired TREE_GRAPH with/without34observed-context fields. Actual90fits/63cells,
262.76seconds; identical training/evaluation rows, original settings/gates and
three chronological folds/horizons. Old control forecasts reproduced exactly.

Primary60m15,823rows: endpoint error5.9916 ->5.9853, still worse than ZERO5.9820.
Accuracy51.94% ->51.80%, CAL-only reference52.26%; Brier0.249861 marginally beats
50/50's0.25 but not the1%gain gate. AUC0.5338 and interval calibration are modest
positive observations, not an approved model. Endpoint beats ZERO in only1of3
months; the15week-block interval spans negative/positive improvement. Fiveof7
gates fail.240m accuracy52.50% is not grounds to switch primary horizon: endpoint
error worsened there. No execution costs were applied to these forecasting scores.

Conclusion **CONTEXT_HYPOTHESIS_CLOSED_NO_SUPPORTED_MODEL**. C1 confirmed missing
context, C2 improved availability, C3 showed that this particular addition did not
resolve the predictive weakness. Not proof that all approaches fail, not grounds
for another automatic rescue search. Phase1 and2.1–2.5 complete, C1–C3 complete;
3final-test,4rolling forecast and5trading layers remain conditional/unstarted.
Current next action is documented closeout with no nominee (done); no eligible
Phase3implementation. Any distinct future hypothesis needs an explicit bounded
plan, not reused final-test outcomes or an unannounced extra revision.

314distinct targeted P1 tests pass, pipcheck clean; independent saved-score,
162payload-hash and9paired FIT/control checks pass. All research ran here; operator
only needs inspect. Previously inspected DEVELOPMENT labels were used; sealed
test/holdout/prospective and P2 data stayed closed. MT5/P2 execution/collector and
broker presets unchanged. Full results/functions/commands in
`p1_context_forecast_comparison.md`; shared handoff updated for later P2 resumption.

## October 30: P1 C2 complete — context availability improved, accuracy untested

Built the bounded observed-complete M30/H1 feature sidecar described in C2 of
`p1_market_prediction_plan.md`:199,353aligned checkpoints,35months,34additional
columns. Separate immutable artifact; no parent features, labels, admission or
experiment changes. H1 EMA60 availability0->95.37%, M30 0->97.86%; H1 EMA20-distance
8.16->95.61%. Actual prices are used across observed buckets with seven explicit
gap/time metadata fields per frame. No candle filling or closure classification;
missing CURRENT expected buckets still suppress context output.

Implemented/tested/built/inspected are all complete for C2.30new+260regression
tests=290pass; pipcheck clean. Independent alignment, unchanged parent-feature
hashes and4,311sampled numerical checks pass. No predictive improvement is claimed;
no new model training or target/admission/final-test/holdout/prospective opening.
See `p1_observed_context_dataset.md` for results, commands and caveats.

Next C3 is from the same bounded plan: ONE fixed paired TREE_GRAPH forecast
comparison, with/without new context, same parent folds/purge/cap/primary60/gates
and15/60/240horizons, simple forecasting baselines. No tuning loop or automatic
revision if unsupported. Original Phase2 remains closed negative. C1/C2 complete;
Phase3final-test/4rolling forecasts/5trading conditional. No P2 runtime or settings
access; no automatic Telegram/P1 data join. `.env.example` unchanged.

## October 29: eight-day Telegram message audit and reviewed-language repairs

Audited the eight UTC activity dates October 20–23 and 26–29 from frozen local
records (refreshed snapshot 17:41:24 UTC; today partial): 1,464 retained
messages/2,020 revisions, 518 actionable-or-review messages; 248 have live receipts,
270 history-only. Native saved evidence records 109 filled allocations/56 groups.
Four filled groups lack a retained source in the selected set. These are not
8 accepted uninterrupted days. Current grammar recognition is not historical
execution. Complete Telegram server history/atomic cross-ledger coverage is not
certified; do not silently score missing records as successful trades.

Implemented grammar 11 / parser 1.4.4 reviewed OPEN/EXTRA/hedge, stop/close/TP variants,
short-entry dependency boundary repair, and explicitly replied SELL LIMIT removal
with side-conflict protection. A TP claim/size annotation no longer makes an
otherwise confirmed management action report PARTIAL_OR_BLOCKED; real rejects
and unresolved executable operations remain blocked. 75 actionable/review wordings newly recognized
(42 had live receipts); this is not 75 executed/recovered trades. Private per-message
notes, broker evidence and HTML stay in ignored data/p2/reports/eight_day_audit/.
See [full findings, limits and reproducible commands](p2_eight_day_message_audit.md).

Phase 2.3a/b/c/f repairs; Phase 2.1–2.2 acceptance remains open. Remaining 15 reviewed
cases include pending contract replacement, compound SL+entry, priced/ordinal
references, ambiguous fragments and invalid provider geometry. Next engineering:
guarded pending replacement and compound operation sequencing with exact targeting.
No blanket completion claim. ML stays with the other chat; MetaApi follows acceptance.

Controller kept running; no stop/start/restart/resume, no real test orders, no
risk/approval changes. Confirmed same session and settings digest on read-only
status. Running process remains grammar 10 / parser 1.4.3 until owner-authorized
restart. Do not deploy/restart automatically. No .env.example changes required.

Validation: 466 distinct automated tests passed (463 broad plus 115 affected
rerun including 3 new tests). All 1,464 retained messages processed in fake daily
streams: 6 without halts, 2 with expected negative-synthetic-equity order pauses;
subsequent messages still recorded. Zero real test orders. Detailed evidence and
limits are in the audit document; these are not 8 operational passes.

<!-- eight-day-audit-update-end -->

## October 29: P1 C1 audit quantifies absent longer context; C2 next

Active prediction roadmap remains `p1_market_prediction_plan.md`. Phase1 and
Phase2.1–2.5 are complete; bounded model family closed with no supported forecast.
This is the distinct, explicitly bounded C1 input-context follow-up, not a new
accuracy result or another automatic recency search. Real audit reconciled199,353
checkpoints/969columns against their bound historical chart snapshots. M30/H1
maximum uninterrupted runs45/22candles;60-candle EMA and60-interval returns always
missing; H1 EMA20-distance available8.16%.154 all-missing columns include136SETUP
fields which may be inapplicable; do not blame all missingness on one defect.

C1 code/tests/real artifact inspected,260targeted P1 tests pass, pipcheck clean;
independent matrix/reset/count checks pass. See `p1_chart_context_audit.md` for
evidence, limits and commands. No new training, target/test/holdout opening, MT5
access, P2 operation or environment edits. Missing context is not proof of why
models failed and no predictive improvement has yet been demonstrated.

C2 next: one parallel observed-complete M30/H1 context version with explicit
elapsed time/gap information; no fabricated bars or assumed scheduled closures;
retain strict original columns and label admission. C3 afterwards: one fixed paired
forecast experiment with/without this context, original primary60 and gates,
no parameter search or further revision. Failure closes this hypothesis. Original
Phase3final evaluation/4rolling forecasts/5trading layer remain conditional.
No automatic Telegram/P1 data join; P2's separate progress below is preserved.

## October 29: recent demo trading-day count checked

Read saved native execution ledger and acceptance reports only. Confirmed fills
occurred on eight UTC session dates in the current recent trial: October 20, 21,
22, 23, 26, 27, 28 and 29. This is seven earlier dates plus today as the eighth
activity date, not eight accepted uninterrupted/full trading days. Keep UTC session
dates consistent with the previous five-date audit; overnight Dhaka fills must
not be counted as a separate extra session. Older September/October fills exist
but are outside this recent trial count.

The acceptance_current report is stale: generated October 20 and has one sampled
date. It does not substantiate a current formal pass count. Two more activity dates
reach ten, but final acceptance still requires reviewing failures, gaps and fixes;
previous failure days remain valid test evidence rather than disappearing/resetting.
No MT5 connection, order, controller control, settings edit or code/test change.

## October 29: Telegram reliability repair, Phase 2.3e/f

The current implementation fixes TP-only mismatch handling, preserves collection
during execution uncertainty, and accepts valid first NEW-with-edit snapshots.
This is repair work within existing Phase 2.3e/f, not a new phase or completion of
operational acceptance. Risk/sizing/approval settings remain unchanged. ML work is
assigned to the other chat and was not changed by this repair.

Validation: 559 distinct tests passed across the broad regression and targeted reruns;
latest-outcome manifest: data/p2/reports/execution_isolation_test_results.json.
The broad run initially had one temp-log-path test assertion failure; the corrected
recorder/boundary rerun passed 59/59. Final delivery suite 183/183, acceptance suite
57/57. Full-stream fake MT5/Telegram tests are not native order-execution trials.
Operator command: read-only p2_demo_run resume PASSED at 2026-10-29 15:31:29 UTC
(21:31:29 Dhaka). Saved halt cleared, two open positions preserved, zero pending,
zero orders sent; trading left stopped. Balance 503.27 USD, equity 493.25 USD are
that snapshot only. Owner may use normal run then status; no second resume needed
unless another halt occurs.
Next: owner-controlled deployment, observe fresh Telegram sequences and record
healthy trading days. Phase 2.1–2.2 operational acceptance still needs its ten-day
record and review; paused intervals do not count as healthy readiness. MetaApi is
after that gate with separate migration validation. See [repair](p2_execution_isolation.md).

<!-- execution-isolation-update-end -->

## October 29 21:00 Dhaka: new halt diagnosed as unexplained TP mismatch

Inspected current saved failure, error log, execution/management ledgers, relevant
channel journal sequence, and native MT5 position/order/deal history (read only).
Controller started 09:46:59 Dhaka and halted 20:14:31 (last heartbeat20:14:32)
with P2_DEMO_POSITION_PROTECTION_MISMATCH. A SELL TP1 allocation originally
requested TP4016.488; original native order history agrees. The current native
position has TP4015.923, with SL4041.488 unchanged and volume0.02 unchanged.
No management action for that allocation and no matching modification in the
local terminal log. Origin of TP change is NOT established; do not blame owner,
broker or another program without evidence. This is not a failed SL modification.
Another runner's SL-to-entry was confirmed20:12:41 with native10009 before the halt.
Read-only native check20:59:08 found2openpositions and0pendingorders. No recovery,
restart, orders, protection edits, risk/config edits or runtime code changes.

Private evidence: data/p2/reports/protection_mismatch_20261029_audit.json and
protection_mismatch_20261029_native.json (latter includes local terminal evidence;
keep ignored/local). Global reconciliation currently halts on unexplained SL or TP
drift. Next design decision: handling owner/external edits to bot-owned protection
without stopping message ingestion, while retaining exact ownership and risk checks.
Do not silently adopt unexplained TP values or overwrite current broker targets.
Prior145tests cover the rejected-SLTP repair, not native provenance for this mismatch.


## October 29 09:45 Dhaka: saved management halt reconciled, trading left stopped

Owner reported startup blocked by the previous P2_MANAGEMENT_UNCONFIRMED halt.
Ran the existing read-only p2_demo_run resume command with the configured MT5
terminal. It returned P2_DEMO_RESTART_CHECK_PASSED at 03:45:53 UTC (09:45:53 Dhaka):
balance/equity 448.19 USD, zero open positions, zero pending orders, reservations
RECONCILED, zero orders sent. The old halt was cleared after flat reconciliation.
No controller start/restart, native order, risk change, runtime edit or new tests.
The next operator action is the normal run command, followed by status in another
terminal. The prior retry patch remains backed by its 145 fake-broker tests; this
recovery does not establish live retry effectiveness or completed operational acceptance.


## October 29: rejected SLTP retry repair (Phase 2.3e/f)

Implemented exact-position proof for rejected SLTP changes, bounded three-send dispatches,
persisted RETRY_PENDING/backoff, fresh preflight on every retry, runner heartbeat recovery
and same-session channel retry within the original deadline. Newer actions supersede
old retries; uncertainty/close behavior remains conservative. Risk settings, current
halt, trading process and ML untouched. See [repair and tests](p2_management_retry.md).

Final validation: 145 fake-broker/controller regression tests passed (0 failures/errors);
log data/p2/management_retry_final.log. Native behavior after deployment is not yet observed.
The saved incident halt remains untouched; no claim of complete operational acceptance.


## October 29: hedge missed because controller halted before publication

Read saved status/journal/native-management and fetched latest100VIP messages using
existing Telegram adapter under exclusive process.lock. Private separate history
only; no writes into live execution journal, no orders/recovery/restart/risk change.
Found exact OPEN GOLD SELLS LETS HEDGE at00:04:45Dhaka October29, KEEP GOLD BUYS
OPEN AND SELLS00:04:54, SELL4038 details00:05:39. Further OPEN AGAIN GOLD SELLS
00:15:50 and SELL4031 details00:16:31. All occurred after controller halt00:00:06.971.
Last saved live observation23:58:30October28; these new hedge instructions were
not received/processed by the controller. Do not describe this incident as a parser
rejection or group-cap rejection. Other historic parser gaps remain separate.

Fatal action: automatic runner MOVE_SL_TO_ENTRY at00:00:03, TP2 BUY entry4041.861,
targetSL4041.861/TP4060. MT5 returned10011 (installed SDK TRADE_RETCODE_ERROR).
Managed action stayed ATTEMPTED after bounded verification; _manage raised
P2_MANAGEMENT_UNCONFIRMED and persisted stop. Earlier group reconciliation diagnostic
was caught. Native server protection after halt not independently inspected here.

Next repair: management error outcome/confirmation handling and read-only recovery,
with no blind resubmission of uncertain changes; sequence tests must include SL
amendment failure followed by hedge messages, preservation of original BUY and correct
opposite-entry lineage. This analysis did not implement a fix or verify that exact
hedge wording would otherwise pass. Existing grammar/timeliness fixes remain pending.
Evidence:data/p2/reports/hedge_audit_20261029.json and hedge_history_20261029.json.
ML work untouched. Ten-day acceptance remains operational, not automatic pass.

## October 28: reconciliation halt recovered, controller left stopped

Owner reported startup P2_DEMO_RECONCILIATION_REQUIRED. Saved fatal event at
October27 20:32:16UTC/October28 02:32Dhaka originated in native_broker._snapshot_once
on UNKNOWN evidence; a subsequent AccountInfoUnavailable was logged. Original
exception did not preserve affected client/reason, so precise initial cause remains
unproven. Two previously filled SELL allocations became UNKNOWN during recovery.

First sandbox recovery timed out; desktop-access recovery connected but was blocked
by UNKNOWN evidence. Direct read-only exact-position broker history then verified
both affected0.02SELL allocations closed byTP: gross1.74 and35.71, no current
positions for either. A repeat native recovery succeeded09:57:16UTC/15:57Dhaka:
P2_DEMO_RESTART_CHECK_PASSED, balance/equity467.00,0positions,0pending,0orders sent,
reservations reconciled, saved halt cleared. No startup, liquidation or risk change.
This is successful recovery, NOT a code fix or proof the intermittent history
problem is eliminated. Possible availability/snapshot race needs reproduction;
do not assert order=0 on closing deals caused this. Preserve ledgers.

Private broker evidence:data/p2/reports/reconciliation_20261028_native.json;
recovery:data/p2/reports/demo_restart.json. No new automated tests or runtime edits.
Next Telegram maintenance: retain specific UNKNOWN reasons and test transient
history/position races with bounded read-only retries while never resending unknown
orders. Previously found message grammar/timeliness/pending amendments remain.
ML remains owned by other chat. Owner starts trading using existing run command.

## October 27 03:04 Dhaka: five recent execution dates; latest session stopped cleanly

Saved ledger confirms fills on UTC October20,21,22,23,26 in the current recent
trial: five trading dates with activity, not five accepted fault-free/full-day
observations. Overnight Dhaka October24/27 fills belong to those preceding UTC
sessions. Earlier September/October fills also exist. Acceptance_current report
is stale (generatedOctober20, old settings); do not claim formal5/10 acceptance.

Read-only status:STOPPED, stop_requested=true, last_error=null, engine halted=false.
Stop request20:58:06UTC October26 followed by final heartbeat20:58:07UTC
(02:58AM Dhaka October27). Latest start15:13UTC; earlier session09:05UTC. No saved
fatal crash found for the reviewed day; cannot identify who issued stop from this
record. Orders disabled.24 filled allocations/12 signal groups onUTC October26,
21 closed and3 still open in last saved reconciliation, not a fresh MT5 position check.

Six diagnostic events: one caught group exposure-change reconciliation error and
five exit-comparison report refresh failures. These were non-fatal; execution
continued. Day was not clean: earlier parser/timeliness misses plus later unparsed
Close around4020-4021 and Change sell limit to this... wording, and removed-context
entry blocking remain. Do not conflate commentary with actionable missed orders or
PARTIAL_OR_BLOCKED labels with failure of every contained amendment.

Evidence: data/p2/reports/session_check_20261027.json. No trading control, native
MT5 connection, settings change, ML work, code fix or tests performed. Next remains
Phase2.3e/f exact-sequence parser/admission/timeliness repairs and reporting diagnosis;
Phase2.1-2.2 acceptance evidence must be refreshed separately.

## October 26: running Telegram controller audit

Read-only status and saved journal/native/management ledgers inspected; no MT5
connection, process control, trading action, risk change or ML change. Session
started09:05UTC/15:05Dhaka; fresh connected heartbeat, orders enabled, no last_error.
Snapshot around14:09-14:14UTC records7 signal groups/14 allocations today,13 closed
and1 open. This is saved broker reconciliation evidence, not a separate broker query.

Not all instructions acted: OPEN NEW GOLD BUYS NOW, OPEN GOLD BUYS AGAIN NOW,
OPEN ALSO EXTRA GOLD BUYS NOW, CLOSE AT ENTRY in surrounding text, CLOSE FOR NOW
AND STAY READY, Close entry and Move sl to3984 one last time fell through as
MISSING_SIGNAL_ENVELOPE. BUY4009 at17:21Dhaka rejected distance2.174>2.00.
Several live messages received about1-2seconds after publication nevertheless
received NOT_FRESH_LIVE_MESSAGE; root cause needs tracing before calling them stale.
Deleted-context details also blocked. Do not treat all skips as deliberate or all
past tests as complete grammar coverage. Next: reproduce these exact new sequences,
trace grammar/admission/timeliness and targeting, repair confirmed defects without
replaying old commands or restarting the controller. Current request is an audit.

Automatic runner protection exists and worked: four MOVE_SL_TO_ENTRY actions
confirmed today. Latest runner entry3990.58 protected20:00:07Dhaka, before channel
reminder20:00:22; reminder returned ALREADY_PROTECTED. Trigger requires native TP1
closure or bot-confirmed early TP1 close, not a mere channel TP1 claim. Broker
preflight/confirmation still matters. No new tests run in this diagnostic turn.
Private snapshot: data/p2/reports/signal_audit_20261026/report.json.
Phase2.3e/f defects now evidenced; ten-day acceptance remains. ML stays other chat.

## October 25: P1 recency hypothesis tested; this family closed

Phase2.5 is implemented, actually trained, inspected and closed. Four fixed
TREE configurations use BASIC/GRAPH x trailing6/12-month FIT with unchanged
model parameters and CAL/VAL boundaries.180 fits,126 cells,295.59s.21 new+213
regression tests pass; pip check clean. Original artifact/code preserved.
Independent score recomputation, actual FIT-window selections and matching
original VAL samples passed. See `p1_market_prediction_recency.md`.

Best new direction52.54% versus original best52.15%, but a CAL-only frequency
reference achieves52.26% without chart inputs. Best new endpoint MAE5.9844 still
loses to zero-change5.9820; all probability errors exceed50/50's0.25. Some range
and interval results are useful descriptions, not reliable endpoint prediction.
No configuration passes. The failure is price-prediction evidence, not costs.

Decision: BOUNDED_FORECAST_FAMILY_CLOSED_NO_SUPPORTED_MODEL. Phase1 and2.1–2.5
complete; sole revision consumed. Phases3–5 have no eligible candidate and remain
pending, not approved. No automatic third revision, TEST opening or trade layer.
Closeout is delivered here. Continuing research would require a new explicit
bounded hypothesis; session-aware longer chart context is a possible separate
question given Phase1 missingness, not evidence of a rescue or the next approved
experiment. Existing P2/collector reservations and ownership remain separate.

## October 25: P1 primary forecasting result and bounded next step

Phase2.1–2.4 of `p1_market_prediction_plan.md` is implemented, trained, tested and
inspected, not just proposed. Artifact `icmarkets-xauusd-price-forecast-research-20261025-01`
under `data/research/xauusd/market_prediction`:216 completed estimator fits,
81 cells,three preselected development validation months,three horizons andsix
candidate configurations. FIT capped20k; complete CAL/VAL retained.213 relevant
tests pass and pip check clean; independent saved-score recomputation matched.

No configuration passes declared primary60m criteria. Direction accuracy peaks
52.15%, but every model endpoint MAE exceeds zero-change5.9820 (best model5.9906).
Uncertainty coverage near80% is adequate marginally, with wide~19.5-unit bands;
small range/secondary240m improvements do not establish reliable direction/size.
This is price-only prediction: rejection is not due to spread or commission.
No untouched final-test result, P&L result or tradable model is claimed.

Next Phase2.5 is ONE proposed bounded revision: TREE BASIC/GRAPH x trailing6/12
months of FIT, same hyperparameters/cap/CAL/VAL/horizons/primary criteria; freeze
details/budget before running. Compare window-matched baselines and original
artifacts; add50/50 and CAL-prevalence probability references. Time variation
motivates testing recency, not claiming it will work. No post-result session
selection or automatic hyperparameter sweep. If unsupported, close this bounded
family; if supported, proceed to Phase3.1 genuinely untouched-test provenance.
Phases3–5 are still pending. P2/collector/reserved data remain separate.
Details/results/functions/commands: `p1_market_prediction_research.md`.

## October 25: P1 continuous prediction takes priority

Owner clarified the objective: predict market direction, movement/range and
uncertainty first; trade management is a later, separately tested layer.
Active plan: `p1_market_prediction_plan.md`. This supersedes the old requirement
to finish full lifecycle assembly before running any forecasting experiment.
Existing graph/setup/price-only components and frozen artifacts are preserved.

New Phase1 assembles price-only development data at5m checkpoints, horizons
15/60/240 (primary60), with BASIC/GRAPH/SETUP input groups and chronological roles.
Missing tick/H4/D1 data does not erase valid candle examples. No TP/SL or close/HOLD
labels are used. Dataset readiness is not predictive success or trading approval.

Actual Phase1 build and hash verification passed:199,353 checkpoints,35 monthly
partitions,20 folds. Complete15/60/240m targets197,037/190,190/163,172 before
fold admission. 36 new and152 related tests pass; independent whole-matrix checks
and raw-candle examples pass. 154 all-missing descriptor columns remain explicitly
unavailable; FIT-only handling is required. No accuracy/improvement claim yet.

Next Phase2: freeze numerical experiment criteria, then run simple forecasting
baselines and six fixed linear/tree x input-family configurations. Report all
results, calibration, errors, sample coverage and chronological stability. At
most one justified revision with four extra configurations; no endless tuning.
The inherited history is inspected development only. Untouched final-test source
provenance must be established separately; keep P2 collector/experiment outcomes
reserved. No new model fitting, broker interaction or P2 changes in this delivery.

## October 25: Telegram ownership and next verification work

Owner assigns Telegram signal execution/reliability to this chat and ML market
prediction to another chat. Do not edit ML experiments, collectors or scheduled
tasks here without an explicit request. Preserve concurrent P1/ML changes.

Documentation review only: latest notes report fixes for explicit EXTRA after a
skipped parent, stale pre-send quote retries, verified partial-group admission,
deleted-source ownership and explicit SL-to-entry. Do not repeat superseded
incident notes as current confirmed defects. No current runtime/native account
check or new tests were performed in this review.

Remaining evidence gaps: ambiguous/missing references cannot safely be guessed;
the documented 780-message replay has only 160 reviewed expectations (620 are
unlabelled); several repaired sequences and manual/bot coexistence have synthetic
rather than actual broker acceptance evidence. Unknown sends require reconciliation,
not blind retry. Current owner capacity is THREE groups, not unlimited.

Next Telegram implementation: complete the message-to-broker outcome audit and
regression coverage using saved full sequences. Classify each actionable message
as recognized, correctly linked, attempted, broker-confirmed or blocked with an
exact reason; distinguish deliberate restrictions from defects. Independently
review expected actions/targets, including the unlabelled actionable messages;
fix reproducible defects found and test consecutive/overlapping OPEN/EXTRA,
later details, TP1 close -> entry stop -> TP2 close, pending orders, deletion,
duplicates, partial fills and disconnect/recovery. Preserve manual positions,
existing risk settings and ledgers. No controller start/restart or real orders
are authorized by this planning response. This is Phase 2.3e/f maintenance;
Phase 2.1-2.2 ten-day operational acceptance remains. MetaApi migration follows
that acceptance with separate tests. ML phases belong to the other chat.

## October 24: Windows Task Scheduler replaces Codex collection

Deleted the Codex heartbeat collect-mt5-ml-holdout-data. Installed and verified
Windows task TradeAI-ML-Holdout-aecf4c165c27 for the current Windows login, every
15 minutes and at login. Runs this project's pythonw.exe in its project directory,
InteractiveToken / LeastPrivilege, no password, no wake request, IgnoreNew for
parallel runs. Codex can be closed; collection uses no AI/API/Codex quota.
Windows must be signed in and awake, and MT5 connected for data reads.

Implemented p2_exit_holdout_task install/status/run/disable/enable/remove/work.
Task ownership checks prevent modifying unexpected actions. Worker keeps latest
and previous local logs, invokes the existing bounded tick, and disables this
research task on FINISHED/DISABLED. No training/evaluation or trading action added.
Research metadata and HTML now identify WINDOWS_TASK_SCHEDULER, not Codex.
.env.example and both broker presets are unchanged.

194 offline tests passed, including 14 new Windows task tests. Actual OS task
installation, start-on-demand run, disable and enable all succeeded. Task result 0;
first Windows-run collection added six empty intervals, 215 total through October
24 17:55 UTC / 23:55 Dhaka, zero ticks, no read error. Empty records are not ML
samples. All 29 captured trading/configuration files were byte-unchanged; saved
demo remains STOPPED / READY_TO_START, orders disabled, same settings digest.
Task left Ready/enabled. No demo controller start/restart or risk change occurred.

This remains Phase 4.2 acquisition. Next: automatic collection over the frozen
window, then one-time evaluation after November 7 06:00 Dhaka and acquisition
completion. Ten-day demo acceptance and later conditional ML shadow remain
separate. See p2_exit_holdout_auto.md for the Windows commands and limitations.

## October 24: automatic Phase 4.2 collection enabled

Implemented `p2_exit_holdout_auto` with tick/status/enable/disable commands.
A Codex chat schedule named Collect MT5 ML holdout data (id
collect-mt5-ml-holdout-data) is ACTIVE at 15-minute intervals. This is local
Codex scheduling, not a Windows service; the computer must be awake and Codex
running. Scheduled agent runs use Codex account usage. No trading start/restart,
risk changes, model training/evaluation or automatic halt clearing is authorized.

Each tick verifies the configured terminal executable is running, uses the
bounded collector with a repeated pre-initialize process check, and resumes its
existing checkpoint. Separate tick/download locks prevent duplicate collection.
MT5 absent -> WAITING_FOR_MT5; controller health failure -> BLOCKED; completed
window/budget -> disable collection, report once and pause the schedule. No future
labels are opened. Operator disable prevents later ticks from collecting; an
already-running bounded collection may finish. Models remain disabled in trading.

Verification: 180 research tests passed (14 new automatic-collection tests).
A real automatic tick completed successfully: four additional empty weekend pages,
209 total through October 24 17:25 UTC / 23:25 Dhaka, zero ticks, no errors.
Demo status remained STOPPED / READY_TO_START, orders disabled, one open position;
saved settings digest unchanged. Updated HTML explains the configured schedule
without changing the sealed evaluator/source hash. No broker orders were sent.

This is Phase 4.2 acquisition automation. Next remains collection over the reserved
window and one-time evaluation after November 7 06:00 Dhaka. Phase 5 ML shadow
remains conditional on results; ten-day operational demo acceptance is separate.
See [p2_exit_holdout_auto.md](p2_exit_holdout_auto.md) for controls and limitations.

## October 24 23:09 Dhaka: approved reconciliation and collection succeeded

Owner approved read-only reconciliation and collection, leaving demo trading stopped.
`p2_demo_run resume` returned P2_DEMO_RESTART_CHECK_PASSED at 17:09 UTC;
owned open exposure was reconciled and preserved, saved halt cleared, zero orders.
`p2_exit_holdout collect --batches 24` completed successfully with no read error.
205 checkpointed five-minute intervals cover October 24 00:00–17:05 UTC
(06:00–23:05 Dhaka). All 205 contain zero ticks and zero M1 candles, consistent
with the weekend closure; these are empty retrieval records, not ML samples.
Manifest/page integrity inspection passed. Collection state WAITING_FOR_CLOSED_PAGE,
no backlog at completion, last attempt FINISHED, no blocker. No new fits or evaluation.

Post-run saved demo state: STOPPED / READY_TO_START, orders disabled, last_error null,
one owned position preserved, no pending orders at reconciliation. Settings digest
matches the pre-run digest; risk settings were not changed. No controller start,
restart or trade modification was performed. Native MT5 connection and training
source identity were verified during collection; the status-only field
native_connection_verified=false describes that status call, not a failed download.

Next action remains periodic Phase 4.2 collection when new closed pages exist,
especially after gold trading resumes. No scheduler installed. The one-time
frozen evaluation remains pending until November 7 06:00 Dhaka and completed
collection; no profitable-model or readiness conclusion follows from empty pages.
No code changes or new automated tests in this operational run.

## October 24: Phase 4.2 collection operations and diagnostics

Implemented collector preflight and persistent attempt diagnostics in the CLI,
without changing frozen models, protocol, source bindings or evaluator code.
Status now shows closed pages due, readiness/blocker, last attempt, and whether
the evaluation window has ended. No scheduler is installed. Failure, interruption
and timeout preserve committed pages; only the collector's own child is stopped.
Worker failures retain their specific sanitized cause rather than only WORKER_FAILED.
Budget exhaustion returns without launching another worker.

Verification: 166 research tests passed, including 13 new orchestration tests.
Actual collect was attempted and blocked by P2_EXIT_EXTENSION_DEMO_NOT_HEALTHY.
At 09:42 UTC the saved report had zero pages/rows and 116 closed calendar pages
due (not 116 trade samples; the interval includes the weekend). Evaluation has
not started. MT5 was not visible; saved demo status was FAILED with
P2_MT5_ACCOUNT_INFO_UNAVAILABLE, heartbeat 03:44 UTC and one recorded open position.
This is not a current broker position check or proof of the underlying failure's
cause. Three-group capacity was present in that saved runtime status.
All 30 captured runtime/configuration files were unchanged after the commands.
No trading, native connection, restart, halt clearance or risk change occurred.

Phase 4.2 remains incomplete pending actual collection and its one-time evaluation
after November 7 06:00 Dhaka. Phase 3.1-3.2 and 4.1 remain complete for the bounded
experiment; 2.1-2.2 operational acceptance remains separate. Next action: restore
MT5 connectivity, owner-run read-only resume if needed, then collect while trading
can remain stopped. Do not bypass the existing health gate or open holdout labels
early. See [p2_exit_holdout_operations.md](p2_exit_holdout_operations.md).

## October 23: latest owner instruction sets THREE signal groups

This supersedes the immediately preceding unlimited-group request. Saved signed
capacity policy now has max_groups=3, effective NEXT_SESSION. Three groups normally
mean six automated trades (TP1 + TP2 per signal); partial/pending groups occupy slots.
A fourth group is rejected until capacity frees, never queued/replayed automatically.
Other sizing, equity90/SL32, funding, ownership and manual-trade rules are unchanged.
Repeated explicit linked children share the same total three-group capacity.

Implemented finite staged capacity, truthful status and protection against replacing
an already-adopted policy under a running controller. Existing active ledgers and
base approvals are untouched. No controller stop/restart and no orders sent.
Actual staging returned P2_GROUP_COUNT_LIMIT_STAGED / max_groups=3; settings and
base-approval hashes unchanged. Private audit: data/p2/reports/three_groups_staged.json.
68 offline tests passed, including three pairs/fourth rejection, close then new entry,
partial counting, repeated EXTRA, funding rejection, stage replacement and regressions.
Log: data/p2/three_group_tests.log. Phase 2.3e/f maintenance; ML/acceptance plan unchanged.

Stage command (already run): python -m trading_app.services.p2_group_capacity --max-groups 3
After the owner's next restart, status should show max_active_groups=3 and COUNT_LIMITED.
Focused test: python -m unittest discover -s tests -p test_p2_three_groups.py -v
See p2_project_start_commands.md and p2_group_capacity_deleted_linking.md.


## October 23: remove group count cap and repair deleted-source management

Owner authorized no numerical group cap, with existing equity/risk checks retained.
Implemented EQUITY_RISK_GROUP_CAPACITY_V1: staged signed policy, adopted only on the
next session into a new reservation generation preserving every exposure and ledger.
Repeated explicit linked children are risk-checked rather than count-limited; exact
parent/direction rules remain. Status reports max_active_groups=null and
EQUITY_AND_RISK_ONLY once adopted. Existing settings and approval hashes unchanged.

Deleted-source ownership now uses exact native requests plus Telegram tombstones,
without restoring text. Unrelated later details, explicit replies/reply chains and
side/basket close/SL/TP commands can manage verified owned allocations. Deleted
latest entries remain chronology barriers; ambiguous context cannot target older
survivors. Deleted executed rehearsal proof remains valid only with matching
signed account/settings proof and verified native fill/history. Manual trades
remain observation-only and count toward funding.

Verification: 315 combined offline tests passed (zero failures/errors), plus the
separate persisted staging-isolation test. Full receive-loop test kept four groups
(eight allocations) open, processed management and then accepted the next entry.
Includes pending orders, duplicate/wrong-target cases and failure recovery. These
use synthetic broker responses and incident wording/topology, not exact historical
fill replay or real test orders. Logs: data/p2/capacity_deleted_complete.log and
capacity_staging_test.log. No real orders or process restart were performed.

Operator action performed: saved P2_GROUP_COUNT_REMOVAL_STAGED, effective NEXT_SESSION.
Read-only saved status still showed the original CONNECTED_IDLE session and max2;
the current process has NOT loaded these fixes. Existing approval/settings hashes
were unchanged. Private staging audit: data/p2/reports/group_capacity_staged.json.
Owner-controlled restart is still required. Do not replay old missed signals.

Phase 2.3e/f reliability maintenance. Ten-day acceptance remains operational work;
Phase 3 ML stays offline; MetaApi follows acceptance with separate migration tests.
Ambiguous/removed entry contracts, unknown ownership, stale prices, broker rejects
and insufficient funding remain blockers. See p2_group_capacity_deleted_linking.md
and p2_project_start_commands.md for limitations and exact commands.


## October 23: consecutive entry after a verified partial group

The latest OPEN NEW message was recognized but rejected as
P2_GROUP_RECONCILIATION_REQUIRED because a prior known one-fill/one-unsent group
was OPEN_PARTIAL. Engine admission incorrectly treated all partials as unknown.
Added verified_unsent_partial: exact known skip proof, one matching FILLED native
attempt and current protected fill are required. Native risk/margin/group-slot
checks still run; no missing second allocation is backfilled. 132 regression tests
passed, followed by all five focused cases after the final uncertainty guard.

The inspected account already had two active groups, matching its saved maximum
of two. This repair does not make a third group eligible or change risk settings.
The later basket SL message was separately blocked by deleted-source binding,
which remains unresolved. The controller was not stopped/restarted, no real order
was sent by this work, and running code needs an owner-controlled restart.
Phase 2.3e/f maintenance; acceptance/ML plans unchanged. See
[p2_partial_admission.md](p2_partial_admission.md). Private evidence is in
`data/p2/reports/partial_admission_20261023.json`.


## October 23: remove first-fill slippage cancellation

Owner explicitly requested removal of the 0.10 post-fill rule that skipped TP2.
Engine.execute now logs confirmed adverse slippage and continues to the ordinary
second-allocation checks: actual first-fill protection/risk, fresh quote, original
deadline, entry distance and account funding. Numeric settings and approvals are
unchanged. Unknown sends are never retried, and legacy partial records are not
backfilled on restart. 120 offline regressions passed, including observed 0.119
slippage, OPEN NEW/EXTRA/details/closes, funding loss and second-order lost ack.

Code changed; running controller was NOT stopped or restarted and still needs an
owner-controlled restart to load it. No real orders sent by this work. Phase
2.3e/f maintenance; missing/deleted-source isolation remains a separate unresolved
binding issue. Ten-day acceptance and ML work are unchanged. See
[p2_slippage_continuation.md](p2_slippage_continuation.md).


## October 23: latest OPEN NEW SELL investigation

Read-only journal/native/engine inspection confirmed this wording was recognized
and one allocation filled. The second allocation was deliberately left unsent
because actual adverse slippage exceeded the unchanged saved 0.10 threshold.
This was partial execution, not a parser miss or controller crash. The separate
2.00 entry-distance limit was not the rejection here.

The later details message was blocked by P2_BINDING_SOURCE_UNAVAILABLE: an earlier
still-open idea's source had a Telegram deletion notice, and global binding
requires source rows for every open idea. This source-isolation limitation remains
unfixed; do not claim all management is ready from a healthy heartbeat alone.
Controller remained connected with no last_error at inspection. No settings,
orders, process state or runtime code were changed. Next repair: isolate unrelated
missing/deleted-source context for explicitly linked management without recreating
deleted content or guessing targets; retain strict handling for ambiguous baskets.
Private incident evidence: data/p2/reports/open_new_sell_20261023.json.


## October 23: manual and automated demo coexistence

Owner confirmed the manual positions were opened after the earlier crash and
explicitly authorized observation-only coexistence. Implemented account-bound
manual exposure accounting, exact bot-only management, manual P/L reconciliation,
and recovery preserving verified owned/manual positions and pending orders.
Manual risk participates in existing funding and equity90/SL32 calculations;
lot tiers, risk settings and automated group limits are unchanged. Unknown manual
risk blocks new entry while owned closes/tightening remain available.

Verification: 225 regression tests passed, followed by 28 focused tests after
stronger same-symbol and between-allocation assertions. No real test orders sent.
Authorized observation policy saved; actual read-only resume returned
P2_DEMO_RESTART_CHECK_PASSED and cleared the halt. Controller remains STOPPED /
READY_TO_START, orders disabled. MT5 was already flat before this recovery and
remained flat afterward; no positions were closed or modified by this work.
Existing settings/approval file hashes are unchanged. Actual open-manual-position
preservation was tested with fake brokers, not demonstrated on today's now-flat
account. Private evidence stays under data/p2.

Phase 2.3e/f maintenance; ten-day operational acceptance and Phase 3 ML/holdout
work remain separate. Next: owner starts the controller and verifies its heartbeat;
observe manual/bot coexistence during demo operation. No automatic restart.
See [p2_manual_trade_coexistence.md](p2_manual_trade_coexistence.md) and
[p2_project_start_commands.md](p2_project_start_commands.md).


## October 23: resume with verified owned exposure

Fixed the startup deadlock where run refused a saved halt and resume required a
flat account. Recovery now preserves verified bot-owned positions and pending
orders while checking exact engine/native ownership, protection, coverage and
reservations. Uncertain submissions, unowned exposure and unfinished replacement
transactions still block. No automatic startup, risk change or liquidation.

157 recovery/account/pending/concurrency regressions passed, followed by all 10
focused recovery tests after the final adjustment. Actual no-order resume was
attempted; it is still blocked by P2_DEMO_RECOVERY_UNOWNED_EXPOSURE. The broker
contains positions outside this controller's ledger; ownership clarification is
pending. Do not describe the controller as ready or the halt as cleared.
See [p2_open_position_recovery.md](p2_open_position_recovery.md) and the updated
[p2_project_start_commands.md](p2_project_start_commands.md). This is Phase 2.3e/f
maintenance; ten-day acceptance and ML/holdout plans remain unchanged.


## October 23: stale-quote preflight recovery (Phase 2.3e/f)

OPEN/EXTRA now refresh after parent resolution and retry stale read-only checks
before entry intent. Unsent allocation checks also retry without repeating a
confirmed fill. Original deadlines and all approved risk settings remain in force;
unknown send outcomes still require reconciliation. See
[p2_stale_quote_retry.md](p2_stale_quote_retry.md) for tests, limits and commands.

No controller stop/restart or broker order was performed. The fix is on disk,
not loaded into the existing process. A read-only status check found a separate
saved ACCOUNT_MOVEMENTS_REQUIRE_RESUME halt with an old heartbeat; recovery was
not run. Phase 2.1-2.2 ten-day acceptance and Phase 3/4 research remain unchanged.

Verification: 320 tests passed across 17 suites, including 16 new stale-preflight
tests. Fake external adapters only; final log: data/p2/stale_verified_regression.log.


## October 23: explicit EXTRA independent-entry repair (Phase 2.3b/c/f)

Standalone OPEN EXTRA BUY/SELL can proceed through ordinary independent-group
admission when the latest previous signal did not open. Valid parents retain
ADDON lineage. Later details and management remain bound to the new allocations;
unknown explicit replies, ownership/approval faults and hedge-without-parent
cases do not inherit this fallback. Risk settings and running controller unchanged.
See [p2_extra_independent_entry.md](p2_extra_independent_entry.md) for behaviour,
regressions, commands and operator-controlled activation. The old process must
be deliberately restarted later to load this code; no restart was performed.
Ten-day acceptance and the Phase 3/4 research/holdout plan remain unchanged.

Verification: 243 passing regression tests plus a private 16-message sequence
replay with simulated external adapters. No real/demo broker orders were sent.


## October 23: Phase 4.2 collection/evaluation tooling implemented

Built and tested isolated read-only collection and single-use frozen-model
holdout evaluation. Registered the existing October 24 00:00 UTC to November 7
00:00 UTC interval (Dhaka 06:00 endpoints). Actual register passed; collect
returned before native connection because the window is future; early evaluate
correctly returned P2_EXIT_HOLDOUT_WINDOW_NOT_FINISHED without consuming a look.
Zero actual pages, new fits or orders. No controller stop/restart or risk changes.

Collection uses five-minute checkpointed pages, training broker/symbol identity,
4,032-page / 10-million-tick / 512-million-byte limits and a bounded read-only
worker. No scheduler installed: run collect periodically, preserve checkpoints,
then finish retrieval after the interval. This is not an always-running collector.
Evaluation is unavailable until the interval and acquisition finish, consumes
one look before labels, and reuses hashed results. Insufficient coverage yields
INCONCLUSIVE; failed criteria NO_PROMOTION; even gross success stays deployment
blocked by unverified net costs, broker/capital and live receipt parity.

153 research/collector tests passed (23 new); controller acceptance 202/202;
saved-week fake replay 160/160 reviewed expectations over 780 messages with zero
halts, 620 unlabelled. Source-matched validation passed. Read-only controller
status remained healthy; no universal recognition/uptime/profit claim is made.

3.1-3.2 and 4.1 remain complete for this bounded broker experiment. 4.2 tooling
is complete but actual collection and one-time result remain pending; next action
is that fixed acquisition/evaluation, not additional fits. 2.1-2.2 ten-day demo
acceptance continues independently; supported 2.3a-f is unchanged. 5-6 conditional,
7 MetaApi/Linux after the ten-day trial with migration tests, 8-9 pending.
See [p2_exit_holdout.md](p2_exit_holdout.md) for commands, limits and phase map.
.env.example and both broker presets are unchanged. Private artifacts stay local.

## October 23: Phase 4.1 bounded training completed

Actual new experiment run completed12/12 fixed fits and saved sealed validation
choices before development scoring: PRE_TP1 tree depth4/minleaf8; POST_TP1 Ridge
alpha10. Repeating run/status verifies cached artifacts; no extra fits. Earlier
four-fit exploratory run remains separate. Frozen Phase3.2 protocol unchanged.

Development combined mean gross ATR advantage: selected ML -0.161072, reference
HOLD0, first-close -0.028113, first-post-TP1 close +0.060880 on48shared resolved
setups. Post-TP1 alone: ML +0.067397 versus simple close +0.097408 on30setups.
These broker-only reconstructed setups are not VIP trades or dollar account P&L.
Conclusion DEVELOPMENT_ONLY_NO_PROMOTION; no evidence to enable these models.
No outcome-based retuning or new search. Future evaluation remains reserved,
not collected, October24 00:00 UTC through November7 00:00 UTC exclusive.

Implemented durable STARTED-before-fit accounting, consumed failed/interrupted
slots, cached JSON model state, train-only scaling, validation selection, sealed
choices, first-close replay, shared-cohort censor handling, cost stress and paired
date-cluster intervals.99research tests passed (18new); saved-week fake replay
160/160reviewed expectations passed over780messages,0halts,620unlabelled.
Controller acceptance202/202 and source-matched verification also passed.
No actual orders, risk/settings change or controller stop/start/restart. Read-only
status showed continued execution readiness; this is a snapshot, not a guarantee.

Phase4.1 complete; next4.2 bounded acquisition/evaluator for the reserved future
window, then one evaluation of sealed models with no refits. Missing net costs,
broker acceptance/capital and live receipt parity remain deployment blockers.
Phase2.1/2.2 operational ten-day evidence continues separately; supported2.3a-f
implementation stays unchanged.3.1/3.2 complete for this experiment;5/6conditional,
7MetaApi/Linux after ten-day trial with separate migration tests,8/9pending.
See [p2_exit_training.md](p2_exit_training.md) for results, commands and phase map.
Use exit_training status for current fits; exit_experiment remains the historical
zero-fit registration receipt. No .env changes; both broker presets preserved.

## October 23: Phase 3.2 exit experiment frozen; Phase 4.1 next

Implemented and actually ran the new offline exit-experiment registration and
verification. It preserves source hashes, chronological splits/purges, the twelve
fixed fit slots and a later untouched evaluation reservation. No model trained:
zero fits in this new experiment; earlier four-fit exploration was not promoted.
582 included rows:175 training,70 validation,337 previously inspected development
rows;544 resolved,38 censored,23 boundary-purged rows excluded. These are independent
broker setup decision histories, not VIP signals or actual account profits.

The reserved interval is October24 00:00 UTC through November7 00:00 UTC exclusive.
It is RESERVED_NOT_COLLECTED; no collection/scheduler started. Next is Phase4.1's
bounded Ridge/small-tree training (two families,12 fits maximum) and separate
holdout acquisition, then4.2 one-time evaluation. Do not call development data
untouched, and do not enable models on gross proxy results. Costs/fill/capital
validation, Phase5 shadow and later approval remain separate requirements.

81 research tests passed, controller acceptance202/202 passed, saved-week replay
160/160 reviewed expectations passed among780 messages with0halts (620unlabelled).
These are offline fake-execution checks, not profitability or universal recognition
claims. Source-matched acceptance validation passed. No controller stop/start,
orders, risk/settings or broker-presets change. Phase2.1/2.2 ten-day observation
continues; MetaApi follows it with separate migration validation. Phase2.3a-f
supported implementation is tested, not a claim of fault-free future operation.

See [p2_exit_experiment.md](p2_exit_experiment.md) for precise results, limitations,
all phase/subphase statuses and reproducible commands. Phases5-9 remain conditional
or pending; this closes the current Phase3.2 registration package.

## October 23: balance/history snapshot race repair (Phase 2.3 reliability)

The native adapter now retries an inconsistent full read-only account snapshot
up to three times and compares balance plus structural position/pending state
before returning. This covers TP/SL/break-even closures and pending fills between
reads; it never retries order submission. Persistent discrepancies, uncertain
execution and account identity faults remain blocked. Local numeric mismatch
records are saved in ignored native.snapshot-check.json; diagnostic write failure
does not halt a recovered read. Signed risk settings and broker presets are unchanged.

Implementation, tests, file responsibilities and exact owner-controlled recovery/
restart commands: [p2_balance_snapshot_recovery.md](p2_balance_snapshot_recovery.md).
No trading was started/stopped/restarted and no actual orders or ledger recovery
were performed. Existing saved halts are not automatically removed. A running
process needs an owner-controlled reload. Ten-day Phase 2.1-2.2 acceptance remains;
Phase 3.2 ML protocol work is still next, with MetaApi after the agreed observation
period and separate migration tests. This repair does not reset collected days.


Validation completed: 14/14 snapshot-race tests, 16/16 full controller-stream
checks, 104/104 related broker/accounting/pending/recovery/report-tooling checks,
and 202/202 fixed acceptance cases (workflow-acceptance-13). Final-source saved
week replay: 780 messages, 160/160 reviewed expectations passed, 620 unlabelled,
zero halts. The replay uses synthetic quotes/fills and is not profit evidence.
Startup acceptance/source-digest validation passed. All orders were simulated.
Operational acceptance and real runtime observation remain pending.


## October 22: executable-quote refresh and contextual re-entry repair (Phase 2.3b/c/f)

New market entries validate the refreshed executable quote against the original
channel entry bounds (existing 2-unit limit), protection, sizing and funding.
The 0.10 intermediate-quote movement rejection no longer blocks these requests;
the signed broker execution/slippage tolerance remains unchanged. Persisted
submitted prices distinguish pre-send movement from actual fill slippage.
Proven-unsent quote refreshes use the existing receipt/publication deadline,
not a three-attempt cutoff; uncertain sends are never repeated. Exact ENTER AGAIN
uses a unique recent complete source and its own trade identity, with reply-bound
management and duplicate protection. Missing, changed, old or wrong-channel
context is blocked explicitly. No risk setting, approval, ledger migration or
.env broker preset change is needed. No trading was stopped, started or restarted.

See [p2_entry_refresh.md](p2_entry_refresh.md) for implementation, tests, limitations
and exact owner-controlled reload/status/recovery commands. The running process
must be deliberately reloaded by its owner to use this code; old skipped messages
are not replayed. Private incident wording and reports remain under ignored data/p2.

This is Phase 2.3b/c/f maintenance. Phase 2.1-2.2 ten-trading-day acceptance remains.
Phase 3.2 ML experiment protocol and later bounded Phase 4 fitting remain next;
no predictive model is enabled. MetaApi follows the ten-day run with separate
migration validation. Do not label the complete product or all possible failures
as verified by these regression tests.


Final-source acceptance: 187/187 matrix cases passed (workflow-acceptance-12),
780-message week replay passed all 160 reviewed expectations with zero halts.
The startup acceptance/source-digest check passed. Operational acceptance remains
pending; this is not an assertion that the owner-run process has loaded the fix.


## October 22: explicit entry-stop repair (Phase 2.3b/c/f)

An explicit move-SL-to-entry command following a TP1 claim now protects the linked
still-open allocations without inventing a TP1-closed prerequisite. An actual
close-TP1-then-protect command still requires confirmed closure first. Missing
reply references and rejected newer entries cannot retarget an older open trade;
frozen operations now retain the precise source_reason diagnostic.

See [p2_explicit_entry_stop.md](p2_explicit_entry_stop.md) for behavior, source/test
files, verification results, private replay command and owner-controlled reload
instructions. Risk policy, sizing, approvals and broker presets are unchanged.
No trading stop/start/restart or real orders were performed. The existing running
process is not claimed to have loaded this repair; a deliberate owner reload is
needed. No old instruction is replayed on open positions.

Phase 2.1-2.2 ten-day operational acceptance remains; next research is Phase 3.2's
frozen ML protocol, then bounded Phase 4 fits. MetaApi stays after the ten-day run
with separate migration validation. This repair is not an ML implementation.

Verification:225 distinct selected tests passed across the main run and focused
rerun. The 165-message saved-day fake replay had zero halts and five repaired
explicit entry-stop messages with confirmed amendments. Two source-reference
blocks were retained deliberately; see the focused document for their causes.

## October 22: approved equity90 / cap32 stop policy (Phase 2.3c/f)

The owner approved `EQUITY90_SL32_V1`: keep provider SL when projected loss
across the signal's two allocations is at most 90% of current equity; otherwise
cap loss-side distance to 32 price units. No skip at30. Existing equity lot tiers,
two-group limit, provisional SL20/TP1 5/TP2 10, and funding/ownership checks stay.
This explicitly supersedes older SL20/skip30 instructions for the migrated demo
configuration. It is not an ML policy or proof of profitability.

Numeric SL and later-details amendments use the same policy. Unchanged SL/TP
instructions complete without native sends. A rejected invalid-price signal now
blocks an unscoped close from falling back to an older trade. Exact behavior,
files, test commands, one-time configuration and daily start/status/stop/recovery:
[p2_equity_stop_policy.md](p2_equity_stop_policy.md).

The owner authorized stopping, applying settings without orders, and leaving
stopped. Do not restart trading on their behalf. Private deployment evidence and
channel text stay local. Phase2.1-2.2 ten-day acceptance remains; next ML work is
Phase3.2's frozen protocol, then bounded Phase4 fits. MetaApi follows the ten-day
acceptance with separate migration tests. No .env or broker presets changed.

Validation and activation completed:229 focused regression tests passed;
source-matched acceptance170/170 passed (overlaps with focused tests, not an
additional170 unique tests). Saved-week replay processed780 messages with0halts;
160/160 reviewed expectations passed,620 remain unlabelled. All test orders were
fake. Approved no-order migration returned P2_SETTINGS_APPLIED. Exactly one
Settings field changed:the stop-policy marker. Signed approval/concurrency
bindings match; sizing and maxgroups are unchanged. Controller left STOPPED,
orders disabled, no saved halt, and read-only broker inspection found no open
positions/pending orders at that check. No restart or actual orders performed.


## October 22: owner-approved order of work; documentation only

This notice supersedes earlier deployment sequencing. No runtime implementation,
repair, training, data collection, risk-setting change or trading start/restart is
authorized by this planning turn. The owner will explicitly say when to fix next.

1. Next authorized repair (Phase 2.3b/c/f): investigate unresolved trade references
   and TP1-confirmation-dependent entry-stop instructions against complete message
   sequences. Bind explicit replies/context to the correct owned allocation;
   distinguish an explicit move-SL-to-entry command from an instruction conditional
   on TP1 actually closing. Test overlap, wrong targets, duplicates and restart
   behavior. Preserve the owner's risk settings. Do not implement until requested.
2. Finish Phase 2.1-2.2: the agreed ten active trading days and broker/message
   reconciliation on the existing local MT5 route. Keep evidence of defects and
   corrections; do not label an unverified or failed session an acceptance pass.
3. Then Phase 7.1: integrate MetaApi as the Linux-hosted broker route. Preserve the
   existing interpreter, linking and risk semantics; verify the exact demo server,
   required broker operations and service costs before deployment. No purchase or
   credential transfer is authorized by this plan update.
4. Phase 7.2: test migration separately with automated adapter tests, controlled
   demo orders and disconnect/restart/duplicate/reconciliation drills, followed
   by an initial target of 2-3 active trading days covering required scenarios.
   This is coverage-based acceptance, not an automatic time-based pass. Retain
   the original ten-day evidence; do not automatically restart ten days. Material
   behavior changes or critical failures require extending affected checks.
5. Phase 8 multi-user/accounting and Phase 9 real-money release remain later gates.

ML is a parallel research track, not required to enable MetaApi hosting. Phase
3.1 causal-data tooling exists. Phase 3.2's bounded extension is complete and
READY_FOR_PROTOCOL (all six exploratory sample floors pass); its development
sample is not an untouched final test. Next ML implementation: freeze costs,
features, decisions, baselines, chronological splits, acceptance criteria and a
later untouched evaluation interval. Then Phase 4 performs a bounded comparison
(maximum two model families/12 fits). An earlier four-fit Ridge/tree exit cycle
already ran and closed without promotion; no ML model controls demo orders.
Phases 5 shadow and 6 ML-assisted demo remain conditional on evidence and approval.
Do not confuse predictive exit research with language interpretation of provider
instructions. Explicit applicable instructions do not wait for model agreement.

Commands and file/function inventory are unchanged. There is no implemented
MetaApi start command yet. Supporting ML evidence: `docs/p2_exit_extension.md`
and `docs/p2_exit_baselines.md`. Current workflow repair details remain in
`docs/p2_management_precision_fix.md`. No runtime tests were needed or run for
this documentation-only update; validate the scoped documentation diff.


## October 21: approved conditional-close deadline implemented (Phase 2.3f)

Supersedes the earlier pending-decision notice below. The owner approved waiting
up to five minutes after publication for an accepted conditional close. Binding
now stores each operation's immutable deadline using the existing 300-second
signal window. Initial processing validation remains 10 seconds; immediate closes
and SL/TP amendments retain their short deadlines. Duplicates do not extend time,
old frozen plans are not revived, and restart/source-change cancellation remains.
No risk setting, .env broker preset, approval, actual position or halt was changed.
No trading was started or restarted.

141 distinct selected tests passed across the main run and focused reruns.
Final private full-day replay: 165 messages, 22 simulated allocations, 30 management
requests, zero halts andzero actual orders. The early entry-or-better close now
completed. The unchanged group cap still rejects entries; some later instructions
have no owned target. These are workflow tests, not a profit/readiness guarantee.
The earlier replay inherited a 10-second fixture window and is superseded by the
final replay using 300 seconds. See `docs/p2_management_precision_fix.md` for
scope, verification details, limitations, file roles and exact no-order commands.
Private artifacts stay local: `data/p2/reports/conditional_exit_day_final/`.
Next: owner-authorized reconciliation/restart, then operational evidence for
Phases 2.1-2.2. Phase 3 ML remains separate; this turn adds no predictive model.


## October 21: management precision repair (Phase 2.3f)

Native price representation is normalized to the broker tick grid only within
binary floating-point residue; genuine off-grid channel prices remain rejected.
TP1 runner protection, native confirmation and management binding now share that
representation. Typed preflight proof keeps an unsent validation rejection from
terminating later management; uncertain sends still halt without resubmission.
331 distinct tests pass across the main run and focused reruns, including9 new
precision regressions. Full saved-day replay:165 messages,
24 fake allocations,32 fake management requests,zero halts; no real orders.
Around-entry recognition works, but its current10-second conditional lifetime
expired before a later price return. Extension to the existing5-minute signal
window is awaiting the owner's answer; no settings changed. Runtime repair is
not a claim of completed ten-day operational acceptance or resolution of every
blocked message. No controller restart, recovery, trade or risk-setting change.
Private audit/account/message artifacts remain local and excluded from commits.
Details and commands: [p2_management_precision_fix.md](p2_management_precision_fix.md).
Read-only status: `python -m trading_app.services.p2_demo_run status`.
Focused tests: `python -m unittest discover -s tests -p test_p2_management_precision.py -v`.


## October 21: actual-trade/message audit — new operational blocker

Read-only broker snapshot23:14 Dhaka: two TP2 SELL allocations remain open,
both SLs not at entry. Ten closed allocations today:5wins/2losses/3flat;
realized-$16.76. Pair17610 lost-$54.24 after17611 AROUND ENTRY was blocked by
old grammar7. Price opportunities at actual entry existed later; fills hypothetical.
At18:15:25 auto-runner protection crashed with P2_MANAGEMENT_PRICE_STEP:
4139.4890000000005 was rejected against0.001 tick step. Confirmed stack and
Decimal reproduction. No controller process; fresh history165messages includes
128after live journal stopped, including explicit TP2close17624 at18:25:50.
Phase2.3f operational blocker reopened; fix normalization/unsent-error continuity
before claiming readiness. Existing39f628f changes were not loaded by this run.
No code/risk changes, orders, recovery or restart in this audit.
See [p2_trade_message_audit_20261021.md](p2_trade_message_audit_20261021.md).
Report: data/p2/reports/trade_message_audit_20261021/index.html.
View: `Start-Process ".\data\p2\reports\trade_message_audit_20261021\index.html"`.


## P2 October21: execution verification; research scope unchanged

Phase2.3f repaired pending quote-race halts, current fill ownership and management
binding/replies.252distinct tests and full780-message replay passed with zero
halts;128fake allocations,100message-time management requests. This is workflow
evidence, not P&L or ML evidence. Ambiguous parents/conditional messages remain
listed in [the investigation](p2_remaining_workflow_fixes.md).2.1-2.2 operational
acceptance remains;3.2 causal protocol/data and later4model evaluation unchanged.
No real trading, restart, risk change or P1 implementation change.


## October 21: saved-week controller testing (Phase 2.3f)

Completed 780 saved VIP messages from October 12-16 with 1,228,458 loaded broker
ticks: 114 simulated allocations, 94 message-time management requests, zero
halted message rows. The 35-message October 20 incident completed normally and
with four injected final no-send rejections: 8 allocations/no halt in both.
Five harness tests passed; fixed nested quote reads replaying older test ticks.
Continuity is demonstrated, NOT complete instruction acceptance: 91 reviewed
management messages partial/blocked; 10 missing/ambiguous parents; one OPEN
unfilled after quote checks. Pending activation is excluded. Bulk monitoring
is event-driven; receipts/fills assumed. No real P&L or ML conclusion.
No real orders, controller start/stop/restart, risk or .env changes this task.
Retry repair deab2bf still needs owner-approved process reload. Next execution
work: inspect unresolved references/conditions against trade state and test
pending-enabled sequences. 2.1-2.2 ten-day acceptance remains; research next is
3.2 fixed protocol, then conditional Phase 4 model comparison.

Changed test helpers: tests/replay_p2_channel_sequence.py (chronology/monitoring),
tests/replay_p2_week_sequence.py (saved sources, native rejection injection),
tests/test_p2_saved_sequence_replay.py (five regressions). No runtime code changed.
Commands (VS Code terminal with venv/Scripts/python.exe):
```powershell
python -m unittest discover -s tests -p test_p2_saved_sequence_replay.py -v
python tests/replay_p2_week_sequence.py --fast-storage
python tests/replay_p2_week_sequence.py --incident
python tests/replay_p2_week_sequence.py --incident --inject-no-send
Start-Process ".\data\p2\reports\quote_retry_week\index.html"
```
Private source data must be present. Fast-storage omits healthy no-op polls and
fsync only inside temporary fixtures; normal incident runs retain both.
Detailed results, unresolved cases, file purposes and failure meanings:
[p2_saved_week_execution_test.md](p2_saved_week_execution_test.md).


## October 21: first-order quote retry repaired (Phase 2.3e/f)

Fixed the 01:43 Dhaka OPEN/late-details incident: a proven-unsent first order now
uses the existing three-attempt quote-refresh bound instead of abandoning the
pair immediately. Both unused reservations can be atomically rebound; original
sizing, deadlines, targets/lineage and risk limits remain enforced. Normal retry
ineligibility skips without a halt; ambiguous sends still stop, never blindly
resend. Explicit flat-account recovery handles an interrupted unsent refresh.
Controller decisions now expose the actual skip reason instead of SETTLED alone.
240 distinct automated tests passed (13 new; fake transport/native boundaries).
Incident wording/prices, consecutive/overlapping OPEN/EXTRA/details, SL/TP updates,
closes, duplicate delivery, exhaustion, uncertain acknowledgements and recovery
were exercised. No real orders, restart, stop, recovery command or risk/.env
changes were performed. The running controller has NOT loaded this fix; ask the
owner before stopping/restarting it. Do not replay the old missed signal.
Modified functions: Engine.execute, NativeGroups.refresh_unsent,
recover_halt, DemoController.execute_entry; new tests/test_p2_quote_retry.py.
Test: python -m unittest discover -s tests -p test_p2_quote_retry.py -v
Read-only status: python -m trading_app.services.p2_demo_run status
Details, exact operator commands and limitations: [p2_first_quote_retry.md](p2_first_quote_retry.md).
Next: owner-approved reload and observation. 2.1-2.2 ten-day acceptance remains;
research next stays Phase 3.2 fixed protocol/later untouched evaluation, then
conditional Phase 4 model fitting. No claim that every future signal will fill.


## October 21: Phase 3.2 extension completed - READY_FOR_PROTOCOL

Built a separate, bounded broker-data extension for October 14 at 00:10 through
October 20 at 00:10 Dhaka (exclusive end). Its read-only worker, API allowlist,
checkpoints and passive demo-health guard do not modify trading behavior.
Actually queried all 1,728 intervals: 1,060,600 ticks, 5,691 distinct candles,
15,772,975 compressed bytes; 42 new broker-only setups, 293 decision rows,
284 resolved and nine censored gross proxy labels. These are not account profits.
All six exploratory sample floors pass. Training pre/post-TP1 counts remain
30/17 and validation 11/6. Development evaluation now has 41/30 resolved setups;
post-TP1 rose from five to 30. Original hashes, boundaries and exclusions were
preserved. This inspected extension is not an untouched model test.
82 distinct tests passed: 80-test regression plus final 18-test suite containing
two additional tests; overlap counted once. Initial sandbox fixture access failed;
actual offline test runs passed outside the sandbox. No model fits or research orders.
The demo remained healthy at 01:42 Dhaka, with one open position, enabled orders,
no last_error and unchanged settings digest. No demo start/stop/recovery, risk or
.env changes. Both broker alternatives and unrelated P1 work/next step preserved.
This completes the bounded Phase 3.2 extension. NEXT: finish Phase 3.2's fixed
model/cost/evaluation protocol and later untouched interval, then Phase 4 fitting
(maximum two families/12 fits). No automatic extra data extension. Operational
2.1-2.2 acceptance and conditional Phases 5-9 remain separate.
New functions: p2/exit_extension.py register, inspect, BudgetSource, collect,
build and merge_capacity; services/p2_exit_extension.py CLI, ReadOnlyMT5 and
passive demo_health. Protocol and 18 focused tests are new.
Full phase table, results and exact research/demo commands:
[p2_exit_extension.md](p2_exit_extension.md).
Report: data/p2/reports/exit_extension/index.html.
Saved-data commands: python -m trading_app.services.p2_exit_extension status
and python -m trading_app.services.p2_exit_extension build.
The bounded collection uses collect --batches 144 with the documented terminal
path. Existing demo commands are unchanged; do not start a second controller.


## October 20: EXTRA/latest-details linking repaired and verified

Implemented causal same-channel entry anchors (entry_context.latest), latest
owned-original selection for unscoped EXTRA, and latest-short-call detail binding
in provisional.parent/detail_target. Explicit replies/detail aliases win. A
rejected newer call never redirects details to an older trade; closed targets
never reopen. Existing two-group/lot/SL policy and settings stay unchanged.

491 distinct tests passed (489 broad,16 final focused; overlaps counted once).
Full35-message real-text/broker-tick replay:8 simulated allocations,0halts;17522
now resolves but reaches the existing group cap,17525 is CALL_NOT_EXECUTED.
Separate capacity-available9-message replay:4 allocations,2 EXTRA amendments,
0halts. No actual orders or controller start. Saved status remains historical
STOPPED/READY_TO_START. Phase2.3b/c/f linking repair;2.1-2.2 acceptance remains.
Next: owner-started operational observation; Phase3 research stays separate.
Unknown/conflicting/stale ambiguous references still cannot authorize guessing.
Functions, commands, exact limitations and results:
[p2_extra_detail_linking.md](p2_extra_detail_linking.md).
Report:data/p2/reports/entry_linking/index.html.


## October 20: supervised receive-loop verification and stale-close repair

474 distinct execution tests passed, including14 new scenarios through the
production supervisor, recorder receive loop, controller, workflow, engine and
native adapter, with simulated Telegram/MT5 APIs. Found/fixed a stale dependency:
an unsent pre-fill close no longer blocks new entry after a later full close of
the same allocations is verified in broker history. Partial/unrelated closes
still block. Ten-cycle/40-allocation lifecycle also passed. No actual orders,
controller start, risk/settings changes or additional recovery in this turn.
Read-only status retained the earlier STOPPED/READY_TO_START snapshot.

Remaining: ambiguous EXTRA-parent/details links; queued pre-fill closes are not
retroactive; uncertain sends and disk failures still stop execution. Existing
two-group cap unchanged. Phase2.3c/e/f maintenance;2.1-2.2 operational acceptance
and separate Phase3 research remain. Test functions, commands and evidence:
[p2_controller_stream_verification.md](p2_controller_stream_verification.md).
Report:data/p2/reports/controller_stream/index.html.


## October 20: real message bursts and actual DEMO broker test

Fixed bounded message variants and proven-before-send quote changes after a first
fill. Replayed 35 saved VIP messages against 17,664 broker ticks: eight simulated
allocations, no halt; capacity and ambiguous EXTRA/details skips remain explicit.
251 distinct automated tests passed. Actual separately tagged DEMO smoke test:
two 0.02-lot entries, two SL/TP amendments and two closes confirmed; balance
398.92 to398.20 USD (-0.72), no positions afterward. Read-only resume PASSED at
21:03Dhaka; continuous controller LEFT STOPPED. Settings unchanged; no migration
or repeat recovery needed. These are historical snapshots, not current status.

Phase2.3b/c/e/f maintenance;2.1-2.2 operational acceptance remains. Next execution
work: EXTRA/details association when several groups exist, with wrong-target
regressions. Phase3.2 bounded research extension stays separate. Exact commands,
changed functions, inspected artifacts, remaining skips and test limitations:
[p2_burst_sequence_verification.md](p2_burst_sequence_verification.md).


## October 20: second-allocation quote-refresh halt fixed

The 20:12 Dhaka OPEN GOLD SELLS filled allocation 1, then SL20 recalculation
changed allocation 2's reservation contract and raised P2_GROUP_REQUEST_CHANGED.
Fixed NativeGroups.refresh_unsent / NativeBroker.prepare_pair to rebind only a
verified never-attempted second leg under locks; sent requests and settings stay
unchanged. New moving-quote reproduction failed before the repair; 207 regression
tests passed afterward. Real read-only inspection and resume passed at20:42Dhaka:
21 historical attempts, zero open/pending, equity398.92, no orders sent. Latest
first allocation closed for-39.63; this is not today's total. Halt cleared;
controller LEFT STOPPED/READY_TO_START. Resume already run; owner can start ONE
controller with the standard run command. Do not repeat migrations.

Phase2.3e/f repair;2.1-2.2 operational acceptance and the separate3.2 bounded
research extension remain. Cause, exact commands, changed functions and test
coverage: [p2_group_quote_refresh_fix.md](p2_group_quote_refresh_fix.md).

## October 20: Phase 3.2 tied-quote invariance study completed

Implemented and ran `python -m trading_app.services.p2_exit_ties` on the same72
broker-only setups. New separate dataset:312 decisions,281 resolved/31 censored
labels versus124/56/68 previously. All56 original resolved labels and features
preserved exactly. No sorting or guessed sequence:3,292 of5,815 conflicting groups
certified order invariant;2,523 conservatively blocked (full-window counts, not
trade losses). Original datasets/reports and saved demo settings hashes unchanged.

63 distinct tests passed (14 new,49 adjacent); real saved-data report inspected.
No MT5, Telegram, controller, orders, settings changes, fitting or P1 work.
Capacity:train pre/post30/17, validation11/6, evaluation10/5. Five of six floors
pass; post-TP1 evaluation remains5 short of10. NOT_READY is not a trading result.
Report:data/p2/reports/exit_ties/index.html. Details/commands/full phase status:
[p2_exit_ties.md](p2_exit_ties.md).

Next finite3.2 implementation: freeze one additional separate development block,
October14 00:10 toOctober20 00:10Dhaka, exclusive end; max1,728 five-minute pages,
5million ticks,100MiB. Keep prior splits and thresholds; no claim of untouched
final test. Count capacity once, then protocol/fitting if ready or INCONCLUSIVE
without automatic extension.2.1-2.2 operational acceptance remains independent.

## October 20: Phase 2.3f full P2 reliability verification

Owner requested thorough crash/continuation tests before demo observation.
Added five mixed lifecycle/fault tests: ten cycles /40 fake allocations, short
OPEN/details/EXTRA, targeted SL changes, TP1/runner/TP2 closes, restart/dedup and
subsequent entry; transient post-fill history failure, ticket-history fallback,
monitor outage recovery, and uncertain-second-fill halt without resend.

ACTUALLY RUN:1,512 distinct P2 tests passed after bounded/resumed execution and
targeted reruns; discovery cross-check found zero missing/unresolved cases.
Fixed one stale test assertion (acceptance version5 ->10). A test-temp location
caused a diagnostic-path assertion failure; isolated rerun passed all51 recorder
tests. No production execution defect was demonstrated; no runtime behavior,
risk setting or controller state changed. Saved settings hash unchanged.

Details/limits/commands: [p2_reliability_verification.md](p2_reliability_verification.md).
Evidence: data/p2/reliability_verified_summary.json and its five test logs.
Initial test folders nested under data/p2 routed injected error diagnostics into
application logs; preserve them but do not mistake test-time faults for orders.
Use normal system temp or data/reliability_test_temp for future test isolation.

2.3f gained regression evidence;2.1-2.2 actual ten-day acceptance still remains.
Unknown fills still intentionally halt rather than resend. Zero-crash/all-wording
coverage is not promised. Next research implementation remains3.2 tied-quote
ordering/outcome ambiguity; no new strategy or ML activation in this task.

## October 20: Phase 3.2 activity split and path-censor diagnosis

Implemented and ran the separate saved-file audit `python -m
trading_app.services.p2_exit_activity`. Details, full phase status and commands:
[p2_exit_activity.md](p2_exit_activity.md). Report:
`data/p2/reports/exit_activity/index.html`.

Actual result: 72 broker-only setups / 124 decision rows, NOT_READY. Availability
split increases validation nonempty pages from 34 to 380. Resolved independent
pre/post-TP1 setups: train9/6, validation3/4, evaluation3/1; floors remain10/5/10
per stage. Among56 CENSORED_PREFIX episodes, first defects were53 differing quotes
at the same millisecond and3 gaps over5seconds. These are not losing-trade counts
and do not establish bad broker data. No labels were changed.

31 tests passed (8 new plus adjacent capacity/dataset suites). Original v1 report,
source dataset report and saved demo settings hashes unchanged. Zero fits/orders;
no controller command or MT5 call. This is previously inspected development data,
not an untouched test. Next finite Phase3.2 package: investigate tied-quote order
and outcome invariance, test ambiguous entry/exit sequences, then publish a
separate versioned label/capacity result. Do not relax criteria to obtain a pass.
Phase2 operational acceptance continues separately; this does not enable ML.

## October 20: SL20/skip30 policy and expired-limit source repair

Owner confirmed: keep SL distances up to20, cap greater-than20/below30 to20,
and skip30 or more. New signed policy SL20_SKIP30_V1 replaces the old USD50
cap through the existing stopped/flat migration; equity tiers remain unchanged.
Market plans use executable quotes, LIMIT plans their limit price, later details
actual fills. TP targets remain unchanged. Oversized later details preserve the
already-open trade's protection. No automatic replay of today's rejected signals.

Phase2.3b/c/e/f: repaired verified expired/cancelled LIMIT source binding and
implemented/tested the distance policy. Three historical expired allocations in
two groups had no retained source; they must not block unrelated new messages.
Unknown history still blocks. 2.1-2.2 operational acceptance remains, and Phase3
causal dataset/protocol work remains separate. P1 is unchanged.

See [p2_stop_distance_policy.md](p2_stop_distance_policy.md) for exact boundaries,
changed files, commands and the final executed verification/activation result.
No .env changes. Do not mistake compiled code for the policy loaded by a running
process. Owner explicitly authorized stopping, migrating, then leaving stopped.

ACTUALLY RUN:166 regression tests passed;161/161 acceptance cases;780-message
replay160/160 reviewed,620unlabelled,0halts. Counts overlap; no profitability proof.
Owner-authorized stop and no-order migration completed18:36Dhaka:SL20_SKIP30_V1
and EQUITY_TIERS_V1 are now SAVED/APPLIED. Broker checkedUSD438.55 equity,0open,
0pending.20 historical requests unchanged; signed bindings verified. No halt
present, no orders sent, controller LEFT STOPPED. Account report refreshed.
Owner can run p2_demo_run run with the documented terminal path; do not repeat
migration. Status fields from the last stopped run remain historical until start.

## October 20: explicit provisional hedges (Phase 2.3b/e/f)

The retained October12 sequence contained an explicit SELL hedge while keeping
BUY positions open. Two implementation gaps are repaired: the opposite HOLD no
longer conflicts with the new hedge direction, and a directional OPEN + HEDGE
message can enter using the approved provisional protection before details arrive.
It requires a unique owned opposite original group (or an exact applicable reply).
Later details/TP1/TP2 closes stay bound to the hedge; original exposure is retained.
HOLD cancels its older unsent conditional close, but not an uncertain/failed send.
No direction is inferred from a hedge announcement alone. Sizing, group capacity,
funding and risk policy are unchanged; no production migration/start/stop/orders.

Next remaining2.3 work: reviewed two-week sequence coverage and demonstrated gaps;
this fixes a specific native execution case, not universal language coverage.
2.1-2.2 actual operational acceptance remains separate. Phase3 data/protocol work
can proceed alongside it;4 bounded ML,5shadow,6model demo,7hosting/API,8multi-user,
9real-money release remain as recorded. Phase1 implementation is complete.
See p2_provisional_entries.md for behavior, executed tests and limits, and
p2_demo_operator_guide.md for start/status/stop/recovery commands.

ACTUALLY RUN:122 affected regression tests passed; workflow-acceptance-9
153/153 passed; saved-week780messages,160/160 reviewed expectations,620unlabelled,
0halt rows. Source-bound acceptance gate and diff checks passed. Counts overlap;
no actual orders/profitability result. Fingerprint:
6cfda4aacbc79c73a62ba249299859e8ddda952ec33ac9317e796082b4a94f26.
Status inspected12:09:15UTC:CONNECTED_IDLE,heartbeat0.6s,no error,0positions/
0pending,legacy0.02/USD50,no hedge-policy field. Historical snapshot; owner restart
is needed to load this code, and equity migration remains separate. No production
start/stop/resume/configure command was run. Logs: data/p2/hedge_*.log (ignored).


## October 20: reviewed short-call wording repaired (Phase 2.3a/b/f)

Inspected the saved October12-16 source and surrounding messages for32 rejected
rows containing action terms. Four explicit opening instructions were missed:
NOW OPEN GOLD SELLS, Open again gold sells, and OPEN calls preceded by the exact
reviewed lead-ins Anyways / New scalp. Grammar channel-workflow-6 now supports
these variants (both directions). Unknown conditions/negations remain whole-message
rejections. AGAIN means a new independent idea, not an implicit close or hedge;
existing two-group and broker checks still apply. Nine malformed/invalid contracts
and19 commentary/retrospective/unsupported claims remain non-executable.

The latest private expectation manifest is
`data/p2/reports/week_workflow_expectations_short_calls_20261020.json`:160 reviewed
messages,620 unlabelled out of780. This targeted review is NOT complete two-week
coverage. No source message bodies were added to Git. Tests verify short call ->
same-position details -> TP1 close/runner protection -> TP2 close, duplicate
receipts, next opposite entry, AGAIN while a group remains open, and capacity.

No trading start/stop, orders, configuration migration, risk, .env or P1 changes.
Saved status inspected11:52:36UTC:CONNECTED_IDLE,heartbeat age0.2s,no error,
0positions/0pending,old grammar5 and legacy0.02/USD50 settings. This is a snapshot.
The running process must be restarted by the owner to load grammar6; the approved
equity policy separately requires the stopped/flat migration in p2_equity_sizing.md.
Do not run a second controller. Operational commands: p2_demo_operator_guide.md.

Implemented now:2.3a interpretation repair,2.3b existing detail/reply linkage used,
2.3f regression coverage. Existing2.3c/d/e protection/management/concurrency remain.
Remaining2.3:available two-week reviewed sequence coverage and demonstrated gaps;
no claim of universal comprehension or full Phase2 completion.2.1-2.2 actual
10-active-day acceptance remains separate. Phase3.1/3.2 causal-data capacity and
protocol work can continue alongside observation; Phase4 bounded experiments,
5model shadow,6model demo,7hosting/API,8multi-user,9real-money release remain.
Phase1 pending-entry implementation is complete. No new ML fits or profit result.

ACTUALLY RUN:87 affected regression tests passed; final workflow-acceptance-8
143/143 passed; saved-week replay780messages,160/160 reviewed expectations,
620unlabelled,0halt rows. Matching source digest
`d8800a0f9ee86459a18bb5f06520591401a19f441d440bb248f3bef05a9d59c4`.
Source-bound acceptance gate and git diff --check passed. Counts overlap.
Week fake execution sent6 entry calls/4 management calls; many rows were blocked
by fixture capacity/risk. This is not a simulation of every signal's P&L or proof
that all780 messages were understood. No actual orders were sent.


## October 20: owner equity tiers and provider-stop update (implementation; migration not applied)

Implemented the approved inclusive equity tiers: per TP allocation0.01 below100;
0.02 from100;0.03 from600;0.04 from800;0.05 from1000;0.06 from1500;
0.08 from2000;0.10 from3000;0.12 from5000;0.15 from6000;0.18 from8000;
0.25 from10000USD. Two equal allocations per signal. Freeze selection for both
legs; future signals can downgrade; existing positions/history are unchanged.
New signed policy removes fixed USD50 stop cap and historical starting-equity
margin ceiling, retaining current broker funding/risk calculations, volume,
ownership, stop/freeze, freshness and two-group constraints. DOUBLE messages do
not multiply the tier. Owner explicitly chose temporary SL20/TP1 5/TP2 10 price
units for short OPEN calls; later details replace those same positions' levels.

Corrected blanket provisional-stop widening veto: validate the frozen detail
batch against all current/reserved/pending exposure and broker funding, repeat
after native preflight, and serialize amendment submission with entry admission.
Legacy signed settings still enforce their USD50 cap until migration. New
configure-approved EQUITY_TIERS_V1 path requires stopped/flat reconciliation,
preserves historical requests/halt and has signed crash rollback. No production
migration, resume, start/stop, real orders, .env edits, ML or P1 work occurred.
Observed saved controller heartbeat at11:23:15UTC was fresh, legacy0.02/USD50,
no error,0positions/0pending. This is a snapshot, not a guarantee of current state.

ACTUALLY RUN:197 affected regression tests; final139/139 fixed acceptance
cases;780 saved-week messages,128/128 reviewed expectations,652unlabelled,
0halts. Matching final source digests. New race/full dynamic sequence tests
passed; counts overlap. No measured profit or real-order conclusion.

Commands, changed functions, exact results and limitations:
[p2_equity_sizing.md](p2_equity_sizing.md). New offline command:
`python -m trading_app.services.p2_equity_sizing --equity 600`.
Full operator instructions: [p2_demo_operator_guide.md](p2_demo_operator_guide.md).

Phase2.3c/e/f sizing/protection slice implemented; full2.3 completion is NOT
claimed. Next remains full available two-week reviewed message expectations and
repairs for demonstrated interpretation/linking gaps. Current saved-week replay
has128 labelled expectations, not universal coverage of780messages or two weeks.
2.1-2.2 actual10-active-day operational review is separate; Phase3 data/protocol
work can run alongside it. No LLM is required for the known deterministic scope.
P1 dirty work and its latest recorded next step remain untouched.


## October 20: Phase 2.3 short-call provisional entries implemented

Owner requested immediate OPEN GOLD BUY/SELL, later detail amendments, and EXTRA
entries; no trading start or risk changes. Implemented PROVISIONAL_ENTRY_1 before
the full-envelope startup gate. Frozen provisional SL budget is approved total
risk / allowed groups less existing buffers; TP1/TP2 distances1R/2R. Approved
0.02 per target, two groups and USD50 cap unchanged. Later details bind to the
same owned group, exact replies first or unique non-intervened context; no second
entry or entry-distance test on an amendment. EXTRA requires an owned parent and
normal aggregate reservations. Stop widening remains rejected. Missing details
retain server protection; no invented timeout exit. Aliases preserve later close/
SL/TP replies. Durable source contract, detail mapping, per-leg native results,
duplicate/restart protection; uncertain sends still require reconciliation.

Code: demo/provisional.py (envelope,handle,detail_target,amend_details,restore_context),
controller routing/proof/status,engine provenance,workflow context/binding and
management_execution atomic SLTP amendment. Tests:test_p2_provisional.py. Fixed
acceptance matrix now126 cases/version6. Exact scope/commands/limits:
[p2_provisional_entries.md](p2_provisional_entries.md).

ACTUALLY RUN:178 affected regression tests passed; final21 provisional tests pass
(including two additional full-sequence/0.02 sizing cases);126/126 fixed offline
acceptance checks passed. Counts overlap. No actual orders, no profitability or
ML conclusion. Saved15:55Dhaka status CONNECTED_IDLE,no error,0 open/pending;
old process has no provisional_entry_policy field. Owner must stop/restart once
when ready to load changes. No agent start/stop/resume/settings/.env/P1 change.

Phases: this extends2.3a–f;2.1–2.2 operational observation must exercise it.
Next demo check is fresh short call -> protected fills -> linked details ->
management/EXTRA reconciliation.3 data quality/bounded4 ML remain separate;
5–6 conditional;7hosting/API,8multi-user,9real-money remain pending. Existing
current observation window/history is not reset by this implementation.

Final after context-read optimisation:56/56 focused tests pass;126/126 matrix
passes. Retained Oct12–16 replay:780 messages,128/128 reviewed expectations pass,
652 unlabelled,0 halted rows,4 fake entry calls and1 fake management call. Both
acceptance reports match source digest94dacdd6ec19b9ff94815541cea8f37226fd8d7b31ddf74cd4891e622afe7d00.
Many fake sequence entries remain capacity-blocked because the replay has no
market path/automatic TP hits; this is not a trading performance comparison.
The first slow replay was interrupted by the agent; a completed replay replaced
it after caching ledger snapshots once per context reconstruction. The initial
sandbox test invocation had temp-directory permission errors; tests were rerun
using an ignored workspace temporary directory. No broker actions were taken.

## October 20: Phase3.1–3.2 source catch-up and exit capacity

Completed the original Oct4–14 Dhaka registered window:2880pages,1601715ticks,
25007562bytes,WINDOW_QUERIED. Added805290ticks; no date extension or re-registration.
Sandbox MT5 connection failed; bounded host read-only catch-up succeeded. No
trading stop/start/order/risk/.env/P1 change; no background collector left running.
Actual assembly:72 broker-only setups,124decisions,56resolved/68censored labels.
Capacity NOT_READY:resolved pre/post setups train10/7,validation0/1,evaluation4/2.
Fixed calendar validation is mostly weekend (34/576 nonempty pages);56 paths have
CENSORED_PREFIX. These are not VIP trade counts or account profits. No new fits.
Frozen capacity checks count independent episodes,not repeated rows; hash/causality
checks,full-horizon splits/embargoes and unknown labels preserved.23/23 tests pass.

Next existing3.2:market-activity-aware chronological protocol from availability
metadata plus censored-path diagnosis,without rewriting this v1 conclusion or
claiming untouched evaluation.4 fitting stays bounded and conditional on data;
previous four-fit run remains closed/no deployable edge.2.3a–f implemented;
2.1–2.2 actual demo observation continues;5–6 conditional,7hosting/API,8multi-user,
9real-money pending. Full commands/results: [p2_exit_capacity.md](p2_exit_capacity.md).

Final source-bound evidence:119/119 fixed cases,128/128 reviewed week expectations
(780total,652unlabelled,0halts),fingerprints matched. Final15:20Dhaka demo status
fresh/CONNECTED_IDLE/noerror;0.02allocation,2groups,USD50 cap unchanged.

## October 20: current-release observation window registered (Phase 2.1–2.2)

Implemented a separate signed prospective window in acceptance_current. Actual
registration: 2026-10-20 08:57:33.187234 UTC /14:57:33 Dhaka. Repeating begin and
normal controller restarts preserve the start/samples; no backdating/reset option.
Settings/policy/account changes require review; old release statuses earn no
health credit. Earlier results stay in acceptance_dynamic. Legacy open exposure
and account-wide integrity faults still block acceptance; no old fault was cleared.

Actual refresh14:59Dhaka: controller healthy and waiting for inline validation,
one sampled date (not a full day),0 new attempts/closed pairs,$0 new-window net,
no detected integrity issues,INSUFFICIENT_OBSERVATIONS. Repeated begin verified
old report files and signed window byte-for-byte unchanged. No MT5 inquiry,
trading start/stop, orders, risk/settings/.env/P1 changes. Watcher not left running.

Next: owner runs acceptance reporter with --current --watch beside the existing
controller; observe/reconcile10 active trading days and review rather than assume
success. 2.3a–f supported implementation complete;2.1–2.2 acceptance remains.
3 dataset quality, bounded4 follow-up, conditional5–6,7hosting/API,8multi-user,
9real-money release remain. No new prerequisites to start supported demo trading.
Commands/results: [p2_current_observation_window.md](p2_current_observation_window.md).

ACTUALLY RUN:56/56 focused tests,119/119 fixed workflow checks,128/128 reviewed
week expectations (780total/652unlabelled,0halts). Fake execution only.

## October 20: Phase 2.1–2.2 observation readiness corrected

The owner-started signal-risk-5 controller has a fresh heartbeat, connected
Telegram, good quotes and no error in the inspected saved status. No agent start,
stop, resume, broker call, order or risk/settings change occurred. Acceptance
reporting now recognizes READY_FOR_SIGNAL_VALIDATION while preserving
orders_enabled=false: the next eligible receipt can validate and execute in one
cycle. Old controller versions and stale/mismatched settings cannot earn that credit.

Actual refreshed report: one sampled date (not a complete test day); overall FAIL
still reflects the September30 window's DECISION_SETTINGS_MISMATCH and other
missing/legacy evidence. Five old completed pairs are not new-release results.
Do not clear old evidence or infer acceptance from a current healthy heartbeat.
Next remains actual 2.1–2.2 observation/reconciliation over 10 active trading days,
with release/settings-window separation before certification. 2.3a–f supported
implementation complete; 3 data quality, bounded 4 follow-up, conditional 5–6,
7 hosting, 8 multi-user and 9 real-money gates remain as documented.

Details, commands and test results: [p2_observation_readiness_20261020.md](p2_observation_readiness_20261020.md).

ACTUALLY RUN: 41/41 focused tests;119/119 fixed workflow cases;128/128 reviewed
week expectations (780 total,652 unlabelled),0 halt rows. Fake execution only.
Saved acceptance page refreshed; no trading/runtime policy changed.

## October 19: first-signal correction — Phase 2.3f

**READY TO START DEMO TRADING for the supported signal workflow — Phase 2.3f is complete.**
Start only after saved-fault recovery returns P2_DEMO_RESTART_CHECK_PASSED.
The first eligible signal now validates and can execute in the same cycle.
Actual demo observation (2.1–2.2) remains; this is not a profitability claim.

ACTUALLY RUN: 463/463 affected regression tests passed (98.516s); fixed acceptance
119/119 passed; retained Oct12–16 replay processed780 messages,128/128 reviewed
expectations passed,652 unlabelled,0 halt rows. Counts overlap. Fake brokers and
invented quotes/receipts only; no actual orders or new trading-outcome conclusion.

The deliberate rehearsal-only first-signal return has been removed. The first
eligible fresh signal is validated and can execute in the same cycle, through
normal account, risk, quote, freshness and idempotency checks. Failed validation
sends nothing; later success does not replay an earlier rejected receipt.

Approved 0.02 per target, two-group capacity and USD50 aggregate gross-risk cap
are unchanged. No trading start, production resume, halt clearing, real orders,
MT5 connection, .env change or P1 work occurred in this correction.

Current commands and startup meaning: [p2_demo_operator_guide.md](p2_demo_operator_guide.md).
Implementation, final test evidence and phase table:
[p2_first_signal_completion_20261019.md](p2_first_signal_completion_20261019.md).
Earlier notices saying the first signal is deliberately sacrificed are superseded.

## October 19: approved workflow configured; owner start remains

**2.3e–2.3f supported-workflow implementation, offline checks and account
configuration are complete. No trading started or orders sent.** Owner approval
of overlap and 0.02 per target is already given; do not ask for it again.

Saved: 0.02 TP1 + 0.02 TP2 = 0.04 per signal; maximum 2 simultaneous groups; one
explicit linked child per original; unchanged USD50 account-wide gross-risk cap.
Close-before-entry verifies every required close target before the next complete
entry, including a recognized close prefix + full signal in one message. Failed
replacement does not poison later unrelated ideas. Unknown wording/references stay
blocked; no universal message-understanding or profitability claim.

ACTUALLY RUN: 432 affected regression tests passed (before the final dependency
scope refinement); final 110/110 fixed acceptance checks passed on current source,
including 16 dependency and 8 migration tests. Full retained Oct12–16 sequence:
780 messages, 128/128 reviewed expectations passed, 652 unlabelled, 0 halt rows.
Invented quotes/receipts, 4 fake entries and 2 fake management calls: plumbing evidence,
not historical profits, eligibility or complete comprehension. Counts overlap.

`configure-approved --lots-per-allocation 0.02 --max-groups 2` APPLIED at
22:35:34 Dhaka; post-migration read-only recovery PASSED 22:35:45 (16:35:45UTC).
Balance/equity 438.55, 0 positions / 0 pending. All 20 original order requests and account
anchors verified preserved. Signed local migration backup is ignored runtime data.
Original halt retained; no original resume/clear/start, broker order or .env edits.
The initial sandbox regression run hit an asyncio socketpair timeout; the bounded
outside-sandbox fake suite passed. P1 dirty work and recorded next step preserved.

NEXT 2.1–2.2: owner runs `resume`, waits for P2_DEMO_RESTART_CHECK_PASSED, then ONE
continuous `run`. The first qualifying fresh signal after sizing changes remains
no-order rehearsal; later eligible signals execute. Do not run the old 0.01-lot
adoption/digest or repeat completed configuration. Instructions and all commands:
[p2_demo_operator_guide.md](p2_demo_operator_guide.md). Details, files and tests:
[p2_workflow_completion_20261019.md](p2_workflow_completion_20261019.md).

Remaining roadmap: 3.1–3.2 causal exit data/experiment quality;4.1–4.2 prior bounded
ML run found no deployable edge;5–6 conditional recommendation/shadow/model-demo;
7 hosting;8 multi-user;9 separately approved real-money readiness. These are not
new prerequisites for beginning the supported signal-driven demo observation.
Older conflicting notices below are historical.

## October 19: concurrent workflow implemented through 2.3f; activation pending

**Code/offline acceptance for the supported concurrent workflow is complete.
NOT YET ACTIVATED on the owner's account: the proposed two-group policy awaits
approval. No trading started, orders sent, original halt cleared or risk/size changed.**

2.3e now links explicit hedge/add-on context to a uniquely owned original parent,
retains that parent and persists both allocations' lineage/reservations. A bounded
prepare/adopt command preserves old journals and publishes a signed policy last.
2.3f: 86/86 fixed acceptance checks passed; all780 saved October12–16 messages
received fake execution decisions without halt/duplicate side effects;128/128
reviewed expectations passed,652 unlabelled. This is engineering evidence, not
market replay/profitability or guaranteed channel comprehension. The weekly harness
used invented quotes/receipts; it opened two fake pairs, with54 risk-limit skips.
408 affected regression tests passed; final linked14 and activation9 tests passed
(overlapping counts). No ML/P1 changes or new strategy conclusion.

Read-only MT5 preparation passed12:55:29UTC (18:55:29Dhaka): equity/balance438.55,
0positions/0pending,20tracked attempts. Original journals/halt unchanged; four
partial historical pairs settled only in copies. Existing management/pending policies
present. Proposed activation: max2groups,0.01lot per allocation,existing USD50
aggregate risk unchanged,one explicit child per original. Owner approval pending.

NEXT: owner approves/adopts the concrete policy, then current resume reconciliation
and one continuous demo start by the owner. Phase2.1–2.2 actual observation follows;
no further abstract build phase is inserted. Full results, limits, phase table and
file/function explanations: [p2_workflow_completion_20261019.md](p2_workflow_completion_20261019.md).
Clear single operating guide: [p2_demo_operator_guide.md](p2_demo_operator_guide.md).
Earlier notices below are historical and superseded where inconsistent.


## October 19: independent concurrent groups implemented, NOT activated

**NOT READY FOR THE FULL INTENDED DEMO WORKFLOW. Keep the controller stopped.**
Phase2.3e now supports independent concurrent market and LIMIT groups through the
real engine/native adapter, with account-wide reservations and existing risk cap.
2.3b–d management is tested across groups: older/newer replies, SL/TP changes,
runner protection and explicit baskets. Unknown/foreign exposure blocks entry.
Capacity rejection does not halt existing management; duplicates/restart do not
resend. Default remains one group; no owner settings/approvals/journals changed.

ACTUALLY RUN:345 affected fake-broker tests passed; the final new concurrency suite
passed18 tests (overlapping, not additive). No real broker/Telegram access, orders,
resume/start/stop, halt clearing, .env changes, ML fits or P1 work this turn.
NEXT2.3e: explicit hedge/add-on parent linkage/execution and safe signed-policy
adoption/migration. Then2.3f full overlapping-week acceptance;2.1–2.2 actual
operation only after readiness and explicit start authorization. No generic report
or further ML experiment substitutes for those remaining execution requirements.
Files/functions, exact commands, evidence and full subphase status:
[p2_concurrent_groups_20261019.md](p2_concurrent_groups_20261019.md).


## October 19 plan correction: overlapping workflow comes before restart

**NOT READY FOR THE OWNER'S INTENDED DEMO WORKFLOW. Keep the controller stopped.**
Next is Phase2.3e concurrent trade groups/hedge-add-on support with2.3b–d targeted
management integration, followed by2.3f full overlapping-sequence acceptance.
The prior46-case checkpoint covered supported single-pair behavior only. It does
not justify moving directly to operational acceptance of the intended workflow.
Existing risk/size/approval settings remain unchanged; identify and explicitly
resolve any single-group configuration blocker before claiming concurrency ready.
After readiness and explicit start authorization: current broker reconciliation,
then Phase2.1–2.2 observed operation. Full ordered scope and completion criteria:
[p2_delivery_roadmap.md](p2_delivery_roadmap.md). Documentation-only correction;
no runtime changes, tests, orders, halt clearing or P1 work.


## October 19, 17:55 Dhaka: actual recovery inspection PASSED

After the owner opened MT5, the bounded read-only check passed outside the sandbox
(the sandboxed attempt timed out). Broker snapshot: balance/equity USD438.55,
0 positions, 0 pending orders, 20 tracked attempts. Four historical partial pairs
were retired ONLY in temporary copies. Original journals unchanged, saved halt
still present, zero orders. `recovery-status` and the saved JSON were inspected;
no scratch directories remained. This is timestamped evidence, not live monitoring.

Phase 2.1–2.2 broker inspection is complete; production resume/start and observed
operational acceptance remain. Next, after explicit restart authorization: fresh
`p2_demo_run resume`, then a separate run only after recovery passes. No risk,
size, approval or .env changes. Earlier notes saying MT5 was unavailable describe
initial state, superseded by this check. Details/commands/phases:
[p2_recovery_inspection_20261019.md](p2_recovery_inspection_20261019.md).


## October 19: non-mutating recovery inspection implemented

Phase 2.1–2.2 now includes `p2_demo_account recovery-check` / `recovery-status`.
The existing recovery checks run on temporary ledger/approval copies; original
halts and journals remain unchanged. Native submission is forbidden. This is a
point-in-time diagnostic, not restart authorization. The existing `resume` can
still clear a halt after its own successful reconciliation.

ACTUALLY RUN: 79 affected fake-broker regression tests passed; new inspection
suite passed 12 tests including timeout cleanup (overlapping, not additive).
Saved controller status was inspected: October16 FAILED/HALTED, not current facts.
No MT5 process visible; real recovery-check awaits the owner's connected terminal.
No trading start, orders, halt clearing, risk/approval/.env change, ML fits or P1 work.
NEXT remains 2.1–2.2: actual read-only broker check, then observed operation after
explicit restart authorization. Full commands, failures, files and phase table:
[p2_recovery_inspection_20261019.md](p2_recovery_inspection_20261019.md).


## October 19: supported workflow acceptance checkpoint complete

Phase 2.3f now has a repeatable 46-case offline acceptance matrix: 46 passed.
Three new combined sequences expose 17 expected/actual steps across correction,
SL/TP amendment, early close, waiting, restart and duplicate handling. Three
unsupported-instruction guard cases are explicitly distinguished from implemented
features. The focused acceptance/report suite also passed 15 tests (four new);
these overlap the matrix and are not 61 distinct tests.

No trading behavior, risk, size, approval or .env changes; no MT5/Telegram access,
orders, start/stop, halt reset, ML fit or P1 changes. Saved broker discrepancy is
still unreconciled; current exposure unknown. Weekly replay was not rerun.
NEXT: read-only broker reconciliation, then observed 2.1–2.2 operational acceptance
following an explicit start instruction. Offline completion is not broker acceptance.
Commands, changed functions, limits and full phase/subphase status:
[p2_sequence_acceptance_20261019.md](p2_sequence_acceptance_20261019.md).


## October 19: actual-entry exit triggers implemented

Phase 2.3c-d (plus interpretation/testing): explicit CLOSE AT ENTRY now uses each
allocation's actual confirmed fill. BUY requires bid >= fill; SELL requires ask
<= fill. Check before/after preflight; poll only unsent triggers until the ORIGINAL
deadline. Duplicate/restart/revision/stop safeguards remain. AROUND ENTRY still has
no inferred tolerance; no longer lifetime, concurrent hedge or risk change.
Grammar channel-workflow-4. Native broker is still the only order sender.

ACTUALLY RUN: 361 affected fake-broker tests passed in 56.691s (18 new); all 780
saved posts replayed, 128 reviewed checks passed. Five inspected AT-entry labels
were versioned separately; old labels/source preserved. Conditions: 5 AT, 5 AROUND,
1 explicit band. These are messages, not filled trades or profits. No MT5/Telegram
connection, orders, start/stop/recovery, .env/approval/risk change, ML fits or P1 work.
Saved partial-fill/missing-stop discrepancy remains unreconciled; current exposure
not queried. Dynamic operational acceptance still pending.

NEXT Phase 2.3f: integrated supported-sequence execution acceptance with explicit
unsupported-instruction inventory. Vague tolerance/extended-lifetime choices stay
separate; actual broker reconciliation is required before operational restart.
Full functions, tests, commands and phase table:
[p2_entry_exits_20261019.md](p2_entry_exits_20261019.md).

## October 19 follow-up: corrected entry and ownership implemented

Phase2.3a-d: a uniquely replied SL correction to a rejected geometry signal can
now use the ordinary entry path, preserving original signal identity, publication
AND receipt deadlines. Both sources must be fresh unedited NEW receipts in the
same healthy session; rehearsal/outage/halt/backfill originals cannot be revived.
The engine persists both source revisions/contract digest before sending. Later
management links to the original/correction; duplicates never create another pair.
A newer skipped corrected idea cannot redirect its close onto an older owned trade.
The previous correction-review-only limitation now applies to OFFLINE historical
replay, not this guarded runtime path. No new timeout/tolerance/risk setting.

ACTUALLY RUN:343 affected fake-broker tests passed in53.508s, including26 new tests;
saved780-message week replay:128/128 reviewed checks,0 failures,1 historical
correction proposal,0 orders. No MT5/Telegram connection, controller start/stop,
halt clearing, risk/approval/.env changes, ML fits or P1 changes. Current account
exposure not queried; saved partial-fill/missing-stop discrepancy remains unreconciled.
No new trading outcome/profitability conclusion. Dynamic operational acceptance pending.

NEXT Phase2.3c-f: resolve conditional-exit lifetime/entry-relative tolerance semantics
and full-sequence execution acceptance; reconcile broker fault separately before
restart. All files/functions, tests, commands and full phase/subphase status:
[p2_corrected_entries_20261019.md](p2_corrected_entries_20261019.md).

## October 19 P2 update: exact-range exits and correction proposals

Phase 2.3a-d continues; this is not a new research phase. Explicit numeric close
ranges now wait for the executable bid/ask within the ORIGINAL instruction deadline,
recheck after native preflight and use frozen owned targets. Restart, expiry,
changed source or a superseding instruction cancels unsent waits. No new timeout,
price tolerance, risk limit or lot size was chosen. Vague entry-relative exits,
simultaneous hedges/add-ons and corrected initial-entry execution remain unfinished.
Exact-reply SL corrections now produce fully reparsed, provenance-preserving
REVIEW-ONLY contracts; they do not become fresh entries. Grammar: channel-workflow-3.

ACTUALLY RUN: 317 affected fake-broker tests passed (21 new), plus all 780 saved
Oct12-16 posts replayed with 128/128 reviewed checks passing. One correction proposal
(16993 replying to 16991, SL4163) was inspected; original source time preserved.
No MT5/Telegram connection, orders, controller start/stop, halt clearing, ML fits,
.env/approval/risk changes or P1 work. The saved partial-fill/missing-stop discrepancy
is still unreconciled; current broker exposure was not queried. This is no trading
or profitability result. Monitoring/reporting operational acceptance remains pending.

NEXT Phase2.3: integrate uniquely corrected entries through normal age/dedup/risk
and ownership checks, finish conditional-exit tolerance/lifetime semantics, then
sequence execution acceptance. Broker reconciliation is separate before restart.
Full files/functions, tests, commands, limitations and ALL phase/subphase statuses:
[p2_conditional_exits_20261019.md](p2_conditional_exits_20261019.md).

## October 18 weekly-sequence repairs — implementation, no trading

See [p2_weekly_sequence_repairs_20261018.md](p2_weekly_sequence_repairs_20261018.md).
Implemented channel-workflow-2 grammar, conditional-exit blockers, explicit entry
references, guarded Close-here/TP allocation fragments, safer SL correction
continuations, and persisted missing-stop/protection confirmation reasons.
Replayed all 780 posts with 128 reviewed expectations: 128 passed, 0 failed.
This is known-case interpretation/link checking, not 128 executed trades. Full
sequence still has ambiguous/unresolved references and invalid initial contracts.
296 affected fake-broker tests passed in 38.304s, including 17 new sequence tests.
No real broker connection, orders, controller stop/start, saved halt clearing,
risk/approval/.env changes or ML. Prior saved partial fill/protection remains
unreconciled; specific diagnosis is not stop repair. Concurrent entries/hedges
remain disabled. Conditional entry/range exits are recognized but not executed.
Phase 2.3a–d corrective slice; 2.1–2.2 operational acceptance and 2.3e/f remain.
Next: causal correction-to-rejected-entry linkage and conditional-exit semantics,
then guarded recovery/sequence execution acceptance. P1 next step unchanged.
Private updated replay: data/p2/reports/workflow_replay/index.html.

## October 18 review of the full October 12–16 VIP week

Read [p2_weekly_workflow_review_20261018.md](p2_weekly_workflow_review_20261018.md).
Retrieved and reviewed 780 accessible posts: 79 initial signal posts and 128
identified management posts; 40 of those management posts are unsupported by
current offline workflow interpretation. Multiple concurrent ideas, separate
allocation closes, SL corrections/widening and an explicit keep-BUY/SELL hedge
are evidenced. These are message findings, not a verified profitability result.
Last saved controller FAILED Friday19:19:53 Dhaka; one partial position then,
with cached SL0 versus requested4147. Current exposure/protection not queried.
No runtime/settings change, orders, restart or ML. Next: Phase2.3a–d correction,
owned-allocation management and reconciliation;2.3e/f bounded concurrent/hedge
sequence acceptance. Operational2.1–2.2 remains unproven; P1 unchanged.
Private report: data/p2/reports/week_workflow_20261012_16/index.html.

## October 16 P2 correction-handling gap

Received SL correction "I mean 4153 sl" was not linked to the initially rejected
BUY4168–4169/SL4253. Runtime remained armed; this is missing correction handling,
not a new strategy result. See current_project_handoff.md. Next corrective work:
unique causal linkage and full current entry revalidation without historical
replay. No runtime change/tests/orders; P1 and ML plan unchanged.

## P2 operational finding — 16 October 2026

Latest received BUY4184/SL4270 rejected for invalid stop geometry; earlier SELL
LIMIT used for no-order rehearsal. Updated controller is armed and healthy in
the inspected15:39 Dhaka snapshot, not blocked by the removed cumulative limit.
No runtime or research change, tests or orders. See current_project_handoff.md.
P1/ML plan unchanged; do not infer a corrected stop or claim provider outcomes
as verified broker outcomes.

## P2 risk-policy correction — 15 October 2026

Owner removed indefinite cumulative-loss restriction from demo execution and
recovery. Historical loss accounting remains; no daily substitute, lot increase
or P1 change. Pair risk/margin/exposure checks remain. Phase 2.3 and 2.1–2.2 update;
next observed fresh demo acceptance after restart. This is not strategy evidence
or new ML work. Historical funded-study budget scenarios remain historical and
must not be mistaken for the changed runtime. See p2_loss_gate_removal_20261015.md.

## P2 operational finding — 15 October 2026

Connected demo controller rejected four received signals because USD11.06 remained
of its persistent USD100 gross-loss budget. No runtime/strategy change or research
test performed. See current_project_handoff.md for receipt times and reconstructed
risk. Next operational issue is clear remaining-budget diagnostics and an explicit
owner decision before any loss-budget policy change. P1/ML plan unchanged.

## P2 operational repair — 9 October 2026

Two observed controller shutdown causes were repaired; 387 affected software tests
passed. These are Phase 2.3 execution/2.1–2.2 monitoring fixes, not new strategy
results. No broker trading or research run was performed; P1's recorded work and
next step remain unchanged. P2's next operational check is continuity across
fresh signals/management after operator restart. Prospective collection and ML
remain in the existing plan. See `p2_shutdown_repairs_20261009.md`.

## Message rejection fix — 8 October 2026

Phase2.3a/b/c message/execution integration repair and2.1/2.2 status visibility:
parser gold-explicit-1.4.2 accepts the reviewed disclaimer with/without its final
period (including known size suffixes); unknown clauses and incomplete fields
remain rejected. demo/delivery.py permits only live first-observed EDIT snapshots
with valid publication/edit/receipt chronology and publication during this session.
Prior versions, duplicate deliveries, backfill and stale messages stay blocked;
source kind/times are preserved. Existing original-publication age, risk, quote,
account approval and durable signal-key idempotence remain enforced. Supported
close/SL/TP management can use that same first-edit path and causal edit context.
Controller message-delivery-2 reports per-run message outcomes, exact parse reason
and latest message decision; account HTML displays them and running code version.

Verification:261 focused offline tests passed (parser/controller/engine/rehearsal,
fake native/pending/management,workflow binding/execution,report,controlled cases,
acceptance sequences/matrix). First focused run found one obsolete blanket-edit
expectation; subsequent run exposed stale fake quote, corrected in fixture. Broad
P2 discovery was interrupted before results; no full-P2-suite pass claimed.
Actual six retained live initial signal snapshots from Oct8 now parse and pass
first-delivery gates in offline chronology replay (4NEW,2firstEDIT). No historical
orders sent, no claim all six would pass risk/fill checks. Saved private artifact:
data/p2/reports/parser_fix_replay_20261008.json. Earlier today controller was
connected but rejected messages; runtime connection alone was not trading success.

No real broker/order/start/stop/recovery command run for this fix. Owner must stop
old foreground controller, wait for prompt, then start ONE controller and check
controller_version=message-delivery-2 / parser_version=gold-explicit-1.4.2.
No new consent, .env changes, LLM/API installation, sizing or risk changes.
Both ICMarkets and Exness example blocks preserved. Detailed restart/test commands
and changed functions:docs/p2_message_delivery_fix_20261008.md; daily guide:
docs/p2_demo_operator_guide.md. Next: observed fresh-signal and management acceptance
under existing2.1/2.2. Phase3 prospective data and later ML plan remain unchanged;
this repair is not ML delivery or a declaration of operational acceptance.

## Actual prospective broker data verified — 8 October 2026

Phase3.2 actual read-only acquisition/assembly now run successfully after owner
opened MT5. Saved1291 pages,796425ticks,4598 assembled M1bars,12230946bytes;
370empty pages include closures. Actual ticks Oct5 04:01:30.476–Oct8 11:44:58.904
Asia/Dhaka. Checkpoint Oct8 11:45; original Oct4–14 registration unchanged.
Relative alignment2756/2756 minutes matched atzero offset; absoluteUTC unverified.
35independent setups:20with decisions,14none,1pending;59decision points,
18resolved comparisons across8setups,41censored. PRE48rows/12resolved/6setups;
POST11rows/6resolved/5setups(overlap). Hindsight gross labels,not dollars/winrate.
No deployable ML conclusion,new fits,orders or demo policy changes.
CLI fixes: safe saved cause/checkpoint/recovery printed on failure;constructor
failure persisted;collect --batches supports bounded catch-up without watch sleeps.
19collector tests pass (6new). Sandbox temp-directory/MT5 access failed; fake tests
and actual read-only collection succeeded outside sandbox. Not a requirement for
owner administrator rights. All output hashes,59IDs and chronology inspected.
ALREADY RUN: collect --pages12 --batches120 --hours0.166667 (exact syntax in guide),
p2_prospective_dataset and p2_prospective_market status. State caught-up
WAITING_FOR_CLOSED_PAGE,error null. This task left no background collector running.
NEW owner ongoing action:existing watch --hours8 in separate terminal;registered
window ends Oct14 00:10 Dhaka. No re-registration/re-download of saved pages needed.
Full results,all commands,functions,failure meanings and phase/subphase table:
[p2_prospective_verification_20261008.md](p2_prospective_verification_20261008.md).
Changed:services/p2_prospective_market.py failure_code/failure_summary/worker/main;
tests/test_p2_prospective_market.py. Saved report:data/p2/reports/prospective_dataset/
index.html;inspection_20261008.json;source under data/p2/market/prospective_exit_v1/.
No .env/dependency/risk/sizing/approval/P1 changes. Both broker blocks preserved.
NEXT existing3.2:continue registered window,refresh/review resolved coverage at end,
not another prep module or model search on8setups. 2.1/2.2 operational demo evidence
continues independently;4.1/4.2 old bounded experiment done;5–9 conditional/pending.

## Prospective exit dataset assembler — 7 October 2026

Phase3.2 assembler implemented: committed page-prefix snapshots,earliest candle
versions without retroactive warmup gap repair,registered-window-only causal
setups,fixed120-minute reservations,relative alignment gate,full-horizon maturity,
existing pre/post-TP1 close/HOLD labels with cross-page censoring. Decisions and
outcomes separate; actual retrieval timestamps preserved; no live-receipt claim.
Immutable content-addressed snapshots append with source growth; old snapshots
preserved. No new splits/training/ML promotion or changes to frozen exit rules.
ACTUALLY RUN: python -m trading_app.services.p2_prospective_dataset
Real source status REGISTERED,zero pages/ticks; report WAITING_FOR_SOURCE_DATA,
zero decisions/labels/orders/fits. Report/cache/output hashes verified. This is
not a new financial result; previous four-fit conclusion unchanged.
56 tests passed:12 new assembler+18 dynamic exit+13 collector+13 market features.
Separate synthetic27 pages/8100ticks produced27 decisions (7pre,20post),27resolved;
alignment stubbed only in this synthetic integration fixture,not broker evidence.
No fake data joined real source. No MT5/Telegram calls,controller restart/orders,
.env/risk/sizing/approval changes. P1 work and recorded next step preserved.
Report:data/p2/reports/prospective_dataset/index.html; immutable snapshots beneath.
Functions/files: p2/prospective_dataset.py load_pages/select_registered/assemble/
build/render;services/p2_prospective_dataset.py;test_p2_prospective_dataset.py;
docs/p2_prospective_dataset_protocol.json. Exact commands,tests,failures and full
phase/subphase table: [p2_prospective_dataset.md](p2_prospective_dataset.md).
ALREADY RUN saved status: python -m trading_app.services.p2_prospective_market status
NEW owner action (not run here): existing read-only collector watch --hours8 with
MT5 connected; see guide for exact syntax. No re-registration required.
NEXT Phase3.2 actual-source verification: collect then assemble,inspect alignment/
coverage/resolved episode counts. No further generic prep module before real data.
2.1/2.2 operational acceptance remains;4.1/4.2 old bounded experiment complete;
5–9 conditional/pending. Collection/assembler code complete; real evidence pending.

## Prospective exit market collector — 4 October 2026

Phase3.2 prospective acquisition implemented: fixed future ten-calendar-day window,
closed5-minute tick+M1 pages,180-minute bar warmup,hash/checkpoint verification,
resume,retry,coverage flags,resource caps and bounded read-only watch process.
Reuses BrokerHistory/BarSource; no Telegram/P1 joins or trading functions.
Actual local registration: October4 00:10 to October14 00:10 Asia/Dhaka,
2026 (UTC Oct3 18:10 to Oct13 18:10,end exclusive). Real status REGISTERED,
zero pages/ticks: no MT5 connection or actual collection started this turn.
20 unique tests passed (13 new collector +7 bar source);13 rerun after worker
error handling change. Synthetic save/outage/resume verified3 pages/900 ticks
and archive hashes; synthetic evidence is separate, not broker/training data.
No new research fits or orders; prior four-fit result unchanged. No .env/risk/
sizing/approval changes, controller restart or current-health claim. P1 preserved.
ALREADY RUN: python -m trading_app.services.p2_prospective_market register
and python -m trading_app.services.p2_prospective_market status
NEW owner command, separate terminal, read-only NOT demo trading:
python -m trading_app.services.p2_prospective_market watch --hours 8 --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
Ctrl+C stops only collector;restart same command resumes. One watch owner only.
Registration is idempotent,does not slide dates. Eight-hour default watch/24h max;
ends at fixed window/budget. PC/MT5/internet required;no auto-start/background task.
Source/receipt times separate;retrieval not invented live receipt;empty/gappy paths
are unknown. Complete page is not complete exit episode or training readiness.
Files: p2/prospective_market.py register/inspect/collect/compact;
services/p2_prospective_market.py bounded worker/watch;test_p2_prospective_market.py.
Runtime:data/p2/market/prospective_exit_v1/plan.json,manifest.json,pageNPZs.
Full explanation,commands,test results,failures and phase table:
[p2_prospective_market.md](p2_prospective_market.md).
NEXT development3.2: prospective exit assembler using registered archive and frozen
setup/feature/label rules,alignment and cross-page validation,causal decision/label
separation. Can build offline while data accumulates. Operational2.1/2.2 observed
demo acceptance remains;4.1/4.2 prior bounded run complete;5–9 conditional/pending.
No ML promotion or repeat tuning on the old12 evaluation setups.

## Bounded dynamic-exit ML experiment — 3 October 2026

Phase3.1/3.2 saved-data reconciliation and first Phase4.1/4.2 dynamic-exit
experiment completed: four actual fits, Ridge and depth-two tree per pre/post-TP1
stage. Independent broker-only 855 decisions/317 setups; no VIP or P1 joins.
Training uses known labels only, equal episode weights and train-only scaling;
validation selects Ridge beforeTP1/tree afterTP1. Sequential first-close replay
avoids repeated-row profit counting. All policies share resolved comparison sets.
Evaluation12/71 setups usable (59 unknown): selected mean gross advantage vs HOLD
+0.5536 ATR per original allocation; close-first baseline+0.5444. Selected better7,
worse2, tied3 versus HOLD; these are NOT profitable/losing trade counts. No dollars,
net account result or deployable ML edge established. Previously inspected history.
Fixed four-fit experiment closed without promotion or further parameter search.
31 tests passed (13 new +18 dataset). Build actually run;855 unique predictions,
1902 episode-policy records and hashes inspected; repeat cache verified, no new fits.
No MT5/Telegram calls, trading start/stop/orders, .env/risk/sizing/approval changes.
Both broker .env.example blocks and unrelated P1 changes/next step preserved.
ALREADY RUN: python -m trading_app.services.p2_exit_baselines
Report:data/p2/reports/exit_baselines/index.html. Repeats use verified cache.
Tests: python -m unittest discover -s tests -p test_p2_exit_baselines.py -q
and python -m unittest discover -s tests -p test_p2_dynamic_exit_dataset.py -q
Files/functions: p2/exit_baselines.py validate/weights/metrics/fit_candidates/replay/
build/render; services/p2_exit_baselines.py; test_p2_exit_baselines.py;
docs/p2_exit_baseline_protocol.json. Full explanation, limitations, commands,
failures and all phase/subphase statuses: [p2_exit_baselines.md](p2_exit_baselines.md).
NEXT operational2.1/2.2: observed provider-management demo reconciliation with
existing reports. Next development3.2 prospective component: bounded independent
broker-only exit-decision/quote coverage using existing collectors; no new tuning
on the same12 evaluation setups. 5.1/5.2 not activated;6–9 pending/conditional.
No need to restart a running controller for this isolated research implementation.

## Offline workflow acceptance matrix — 3 October 2026

Phase2.3f finite offline package implemented and run:33/33 fixed scenarios pass,
including3 new full message-entry-management-restart sequences;8/8 report tests
also pass (41 unique checks this turn). Two UNSUPPORTED cases verify rejection,
not implementation: explicit simultaneous hedge and future-price continuation.
One repeatable report command, isolated fake-broker worker, blocked native clients/
network, source fingerprint and failure/skip/stale-success protection. Saved JSON
inspected against current source. OFFLINE_ACCEPTANCE_PASSED; actual orders0;
operational_acceptance=PENDING. Existing513-signal financial results unchanged.
ALREADY RUN: python -m trading_app.services.p2_workflow_acceptance
Report:data/p2/reports/workflow_acceptance/index.html. Optional integrity tests:
python -m unittest discover -s tests -p test_p2_acceptance_matrix.py -q
Files/functions: p2/demo/acceptance_matrix.py (fixed cases/summary/render),
services/p2_workflow_acceptance.py (isolated runner/fingerprint/report),
tests/test_p2_acceptance_sequences.py and test_p2_acceptance_matrix.py.
Full results, commands, failure meanings and phase/subphase accounting:
[p2_workflow_acceptance.md](p2_workflow_acceptance.md).
No production execution changes, broker/Telegram connection, controller restart,
orders, .env, sizing/risk/approval changes or model training. P1 preserved.
NEXT operational2.1/2.2: observed dynamic-demo reconciliation with existing reports;
33 fake cases do not replace10 active-market-date/target10 completed-pair evidence.
Next development3.1/3.2: reconcile causal dynamic-exit dataset/readiness from eligible
saved data while observation accumulates. Phase4 remains bounded/conditional;
5–9 pending. Supported-policy offline package complete; no broad claim that all
channel workflows are supported. Current runtime health was not inspected.

## Native group admission connected — 3 October 2026

Phase2.3e: native_groups.py now joins verified native/engine ownership evidence,
calculates monetary risk/margin through broker APIs and reserves both allocations
before a native send intent. Single-pair limit and signed settings preserved.
Controller reconciliation/status exposes group_reservations. Accounting errors
block entry readiness without independently disabling valid close/SL management.
Price refresh between allocations preserved; protected contract fields stay bound.
Read-only resume can retire reservation-backed NOT_SENT allocations, never an
unknown persisted native attempt. It reconciles groups before clearing the halt.
Legacy exposure without a group store remains on existing ownership/management
checks; the next admitted new pair creates the store. No migration/start performed.
209 unique targeted tests passed (14 new adapter tests); relevant recovery suites
rerun after final changes. Includes pending/replacement/continuous/recovery cases,
pre-send disk failure, partial pairs, repricing and close/runner protection.
No actual MT5/Telegram connection, orders, downloads, controller restart, model fit,
.env or size/risk/approval edits. Historical results unchanged. P1 preserved.
ALREADY RUN: python -m unittest discover -s tests -p test_p2_native_groups.py -q
Full ten-module test command, functions/files, start/status/stop/report commands,
failures and phase accounting: [p2_native_group_admission.md](p2_native_group_admission.md).
Code: p2/demo/native_groups.py; hooks in native_broker.py/controller.py; reservation
state support in group_reservations.py; read-only recovery in engine.py/run_control.py.
NEXT existing2.3f: complete approved-policy sequence/fault acceptance matrix with
explicit unsupported hedge/conditional cases.2.1/2.2 observed dynamic acceptance
still pending;3.1/3.2 preserved;4 bounded ML and5–9 remain pending/conditional.
Simultaneous hedge/add-on execution remains disabled. Next operator controller
start loads this code; do not start a duplicate process. No current health claim.

## Durable group reservations — 3 October 2026

Phase2.3e: durable original/hedge/add-on reservation component implemented, with
account/settings/request binding, two-allocation atomic reservation, gross risk/
margin/equity gates, UNKNOWN retention and verified per-leg release. Single-group
default; explicit synthetic two-group experiment only. No controller wiring or
extra demo execution enabled. Stop tightening retains original risk until closure.
20 new tests +14 management regression tests passed. Native fake integration:
TP1 close + runner SL to entry, ledger reload, TP2 lost acknowledgement and verified
history recovery without resend. Selftest eight invented steps PASS, no orders.
ALREADY RUN: python -m trading_app.services.p2_group_reservations_selftest
Report:data/p2/reports/group_reservations/index.html (SYNTHETIC ONLY).
Tests: python -m unittest discover -s tests -p test_p2_group_reservations.py -q
and test_p2_workflow_execution.py via the same unittest command.
Functions/files: p2/demo/group_reservations.py (reserve/reconcile/exposure),
services/p2_group_reservations_selftest.py, tests/test_p2_group_reservations.py.
Full results, limitations, commands and phase accounting:
[p2_group_reservations.md](p2_group_reservations.md).
No MT5/Telegram connection, actual orders, controller start/stop, training, .env,
size/risk/approval changes. Historical study results unchanged. P1 work preserved.
NEXT existing2.3e: native evidence/admission adapter with broker-calculated risk/
margin, then2.3f full controller sequences. Production must validate normalized
proofs; this component is not a complete broker adapter or an order authorization.
2.1/2.2 observed dynamic acceptance remains;3.1/3.2 preserved;4 bounded ML pending;
5–9 pending/conditional. Extra exposure remains disabled.

## Controlled overlap scenario comparison — 3 October 2026

Phase2.3e research slice implemented: five rules at10/60/120s across all513 VIP
signals /4,008 messages /19,218,796 saved ticks, June26–September24 UTC (90days).
New service p2_controlled_scenarios, two controlled portfolio policies, shared gross
risk reservations and report. 26 tests passed (12 new,14 existing). All15 runs have
one decision per signal and peak reserve <=$50. No ML, downloads, broker connection,
orders, controller restart, .env, sizing, approvals or demo-policy changes.
Losing-only replacement net: $390.06/$365.62/$257.20; opposite replacement:
$375.84/$293.61/$291.89. Hedge/add-on gains are small/inconsistent; only1–3 extras
per run under shared cap. These are capital-unconstrained FIXED-exit comparisons,
not funded returns or tests of the new contextual close/SL workflow.28–35 accepted
paths/run retain coverage uncertainty; no conservative automatic-promotion candidate.
ALREADY RUN: python -m trading_app.services.p2_controlled_scenarios
Report:data/p2/reports/controlled_scenarios/index.html; no need to rerun unchanged.
Tests: python -m unittest discover -s tests -p test_p2_controlled_scenarios.py -q
Full changed functions, results, exact run/status/stop/report commands, failures and
phase/subphase accounting: [p2_controlled_scenarios.md](p2_controlled_scenarios.md).
Protocol: [p2_controlled_scenarios_protocol.md](p2_controlled_scenarios_protocol.md).
NEXT remains planned2.3e: durable original/hedge/add-on reservations and integrated
fake-broker replay of close/SL updates, partial failures and recovery; do not enable
extra execution from historical ranking.2.3f full sequence acceptance and2.1/2.2
observed dynamic acceptance remain.3.1/3.2 preserved;4 bounded ML still pending;
5–9 conditional/pending. P1 latest state and all unrelated edits preserved.

## Expanded direct management connected — 3 October 2026

Phase2.3c/d implementation: controller now routes supported expanded close/SL/TP
instructions through owned-allocation binding and frozen per-target actions.
Unambiguous numeric SL corrections use the new receipt; TP1 runner protection
requires actual verified TP/bot closure. Existing native approval, risk, quote,
geometry and no-widening checks remain. Explicit hedges are blocked pending2.3e;
conditional future-price continuations remain context-only, not enabled.
142 targeted tests passed, including14 new end-to-end fake-broker cases. Fault
checks cover partial close/crash, lost acknowledgement, no duplicate sends and
frozen ticket changes. Actual saved audit regenerated:122 interpreted receipts,
1 historical journal-confirmed action,0 corroborated by current saved evidence;
this is manual-review availability, NOT acceptance or a new trading outcome.
No MT5/Telegram connection, controller restart, actual orders, model fit, .env,
size/risk/approval changes. Both broker blocks and unrelated P1 work preserved.
Functions, files, exact commands and full phase accounting:
[p2_context_execution.md](p2_context_execution.md).
ALREADY RUN: `python -m trading_app.services.p2_management_audit`; report:
data/p2/reports/management_audit/index.html (now includes per-allocation outcomes).
Existing approved management policy uses new code on NEXT controller process;
no duplicate controller and no automatic restart by agent. Status exposes
management_workflow_version=CONTEXT_MANAGEMENT_1 when enabled. Existing halt
reconciliation instructions still apply. See p2_demo_operator_guide.md.
NEXT planned2.3e: hedge/add-on groups and aggregate risk policy before activation;
then2.3f full sequence acceptance and2.1/2.2 observed demo acceptance. Conditional
price triggers remain an explicit acceptance gap. Phase3 preserved; bounded
Phase4 ML follows operational repair; Phases5–9 pending/conditional. P1 unchanged.

## Owned-allocation binding implemented — 3 October 2026

Phase 2.3b: read-only ownership adapter, per-allocation selector and durable frozen
instruction targets implemented in p2/demo/workflow_binding.py. workflow.py now
retains edit time. New p2_workflow_binding_selftest command/report and 21 tests.
Full functions, commands, limitations and phase/subphase accounting:
[p2_workflow_binding.md](p2_workflow_binding.md).
Validation actually run: 72 targeted tests passed (21 new + 25 workflow + 26
management execution); six invented report examples passed; saved 227-message
replay still matches 227 reviewed expectations, including unresolved cases.
No real account inspection, MT5/Telegram connection, orders, ML or trading restart.
The adapter is NOT wired into the controller yet. Bound targets require fresh
execution preflight; no changed size/risk/approval/.env settings or broker blocks.
Command ALREADY RUN: `python -m trading_app.services.p2_workflow_binding_selftest`.
Report: data/p2/reports/workflow_binding/index.html (SYNTHETIC ONLY, not P/L).
NEXT within plan: 2.3c/d expanded controller close/amend integration, per-target
outcomes and restart reconciliation; then 2.3e hedge/add-on portfolio limits,
2.3f integrated sequence acceptance and 2.1/2.2 observed operational acceptance.
Phase3 preserved; bounded Phase4 ML deferred behind these repairs; Phases5–9
pending/conditional. P1 and unrelated changes preserved. Existing demo command
continues the narrower policy; no current running/account state was inspected.

## Contextual workflow replay implemented — 2 October 2026

Revised Phase 2.3a/b offline slice implemented: typed intent grammar, durable
channel-idea ledger, explicit replies/side baskets, hedge context, conditions and
later corrections. New files: p2/signals/workflow.py, services/p2_workflow_replay.py,
tests/test_p2_workflow.py. Full functions, commands and phase accounting:
[p2_context_workflow.md](p2_context_workflow.md).
Actual saved Oct1–2 replay: 227 messages / 32 complete ideas; 227 reviewed expected
checks pass, including unresolved cases. 28 operations need unambiguous trade
context; 10 side/basket operations need actual owned-position evidence. No broker
links, orders, new downloads or model fits. 99 targeted tests passed (25 new).
Known-case replay is not unseen-language accuracy, live acceptance or profit proof.
Source edit chronology is preserved; receipt times are not invented.
Command ALREADY RUN (no need to repeat):
`python -m trading_app.services.p2_workflow_replay --input data/p2/reports/message_review_20261002.json --expectations data/p2/reports/workflow_expected_20261002.json`
Report: data/p2/reports/workflow_replay/index.html. Private exports stay ignored.
No controller integration/restart, risk/size/approval/.env change; both broker
blocks preserved. Existing demo command still runs the narrower existing policy.
NEXT within plan: finish 2.3b actual owned-allocation binding/frozen baskets, then
2.3c/d guarded close/amend integration and reconciliation. 2.3e hedge/add-on risk,
2.3f execution sequence acceptance, 2.1/2.2 observed operation remain pending.
Phase3 preserved, Phase4 bounded ML deferred; Phases5–9 pending/conditional.
P1 and all unrelated dirty work preserved. See linked document for exact tests,
limitations, retention/deletion handling and start/status/stop instructions.

## VIP workflow review and revised next implementation - 2 October 2026

Reviewed all227 accessible text/caption posts for Oct1-2 through18:18:30 Dhaka
(retrieved18:20:43;3pages reached start boundary):160 yesterday,67 today. Three
non-text media bodies not inspected.32 complete signals,17 recognised management,
16 claims,162 other/unsupported; not an accuracy score or162 missed commands.
Actual sequences require side/basket management, reply-specific closes, conditional
multi-message instructions, later corrections and explicit simultaneous hedges.
Existing one-pair/opposite-replacement semantics cannot reproduce this workflow.
Owner approved stop; confirmedSTOPPED18:20:10, no positions/pending at that snapshot.
No trades/settings/runtime changes, ML or restart by agent. Remains stopped.
Full findings, finite deliverables and commands:
[p2_channel_workflow_review_20261002.md](p2_channel_workflow_review_20261002.md).
Private all-message report:data/p2/reports/channel_workflow_review/index.html.
NEXT:2.3a/b typed context/intent ledger and reviewed full-sequence replay;then2.3c/d
management execution, new2.3e hedge/basket risk and2.3f sequence acceptance before
2.1/2.2 operational completion. Existing Phase3 preserved;Phase4 research deferred
behind these operational gaps. Phases5-9 pending;P1 preserved. Constrained language
model interpretation is an evaluation candidate, not activated/trained/assumed
accurate; explicit commands never wait for predictive ML. Existing limits unchanged.

## Filled pending-order history repair - 1 October 2026, 00:54 Dhaka

Latest failure was P2_DEMO_RECONCILIATION_REQUIRED at September30 17:09:39 Dhaka,
after owner had restarted at15:08:56. Distinct from the identical-edit repair.
Two BUY LIMIT4181 orders filled; Exness history changed magic/SL/TP/expiry to0 and
type_time toGTC. Old verification incorrectly required resting-order fields after
fill. Exact opening deals retained strategy magic26091801 and confirmed ownership.
Those two trades later hit broker TP4185/4195: +$4/+14, actual read-only deal evidence.

Implemented pending.verify_filled_limit_order and state-specific native limit_evidence:
filled headers permit observed cleared metadata only; exact order/deal/position,
side, volume and live SL/TP validation remain. Resting and canceled orders retain
strict original contract checks. Added five broker-shaped regression tests including
no-deal/wrong-magic/missing-live-stop/changed-contract rejection.134 targeted tests
passed in17.398s. Before repair the real-shaped fill test failed reconciliation.

Actually ran read-only resume after repair: P2_DEMO_RESTART_CHECK_PASSED at
2026-09-30T18:54:06Z;12attempts reconciled, balance/equity449.08, zero open/pending,
halt cleared,0orders sent. Controller not started. Existing approvals/risk/P1 work
preserved. No .env change. Run only the regular p2_demo_run run command; recovery
already done. Full instructions: p2_pending_expiry_recovery.md (latest notice).
This is Phase1.2 pending-lifecycle repair; dynamic acceptance2.1-2.2 remains pending,
Phase4 research next unchanged. Tests do not establish error-free broker operation.

## TP2 follow-up - 30 September 2026, 14:59 Dhaka

Inspected actual saved VIP TP2 close receipt at 14:56:03.945 Dhaka. Wording was
understood as CLOSE allocation 2, but decision P2_MANAGEMENT_PRE_SESSION_OR_REVISED
blocked it because an identical EDIT arrived 32 microseconds later. Controller
status still showed started_at 08:31:35 UTC: the existing process had not loaded
repair 11a5441. This is the same revision-guard defect, not language ambiguity.
At the 08:59:33 UTC snapshot one runner was open, SL at entry4201.969, TP4186.
No close or restart was issued by the agent; no claim about subsequent exposure.
Added a specific TP2-after-confirmed-TP1 fake regression with NEW+identical EDIT
and repeat delivery: all26 management execution tests passed in7.464s. Earlier
100-test repair result remains separate. No additional runtime change needed.
Owner must restart once to load11a5441; restart does not replay the old TP2 close.
That existing position requires an explicit owner decision/manual close if an
immediate exit is wanted. Do not silently reroute stale messages into orders.
Phase2 dynamic operational acceptance remains pending. Research plan unchanged.

## Missed TP1 instruction repaired — 30 September 2026

Actual live close-TP1 receipt at 14:42:19 Dhaka parsed correctly but was blocked by
an identical-content EDIT arriving in the same batch. Separate 14:42:36 "Move SL
back to entry" wording was unsupported. Repaired management-only revision check
and wording; changed content/link/removal still blocks, EDIT alone never executes.
The broker later closed TP1 at 14:51:01 for +$4.97 and the existing controller
confirmed runner SL moved to actual entry 4201.969, TP2 4186; one runner remained
at inspection. Agent sent no orders and did not stop/start the running controller.
Restart once to load code; old instructions are not replayed or redirected to TP2.
Full evidence, functions, test command and start/status/report instructions:
[Management receipt repair](p2_management_receipt_fix_20260930.md).
100 targeted offline tests passed in 15.823s, including five new tests.
This is Phase2.3b/c repair;2.1–2.2 dynamic acceptance remains pending. Phase4 research
next step unchanged. No .env/sizing/risk changes; unrelated P1 work preserved.

## Restart recovery passed — 30 September 2026, 13:36 Dhaka

Agent actually ran read-only `p2_demo_run resume` with the existing terminal path.
Result: P2_DEMO_RESTART_CHECK_PASSED, saved halt cleared, zero open positions and
pending orders; balance/equity $404 at 07:36:12 UTC. Six tracked attempts reconciled,
two partial pairs recovered; existing loss budget preserved. No orders sent.
This supersedes the previous blocked snapshot; it does not establish permanent
Windows clock health. Owner starts the controller separately.

Previously requested dynamic management was not activated locally. Agent ran
`python -m trading_app.services.p2_demo_run adopt-management` and received
P2_MANAGEMENT_POLICY_SAVED (zero orders, existing sizing/risk unchanged).
No need to repeat either successful command. From the activated VS Code terminal:
`python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
Use another terminal for `python -m trading_app.services.p2_demo_run status`.
No controller started by agent. No runtime code changes or tests; operational
recovery and policy-saving commands verified. Phase4 bounded exit research remains
next; dynamic operational acceptance still requires observed demo operation.

## Restart blocker changed — 30 September 2026, 13:02 Dhaka

After terminal restart, actual read-only recovery connected to MT5 but returned
P2_DEMO_SOURCE_TIME_FUTURE at quote_guard.py:38. Three read-only quote probes showed
broker timestamps0.504–0.680seconds ahead; two Cloudflare clock probes showed the
PC1.073/1.073seconds behind (third probe failed). Windows Time is STOPPED.
Start-Service W32Time failed for lack of Windows administrator rights, not Codex
approval rejection. Owner asked to run in Administrator PowerShell:
`Set-Service W32Time -StartupType Automatic`, `Start-Service W32Time`, then
`w32tm /resync /rediscover`. Await result, verify clock and retry read-only resume.
Do not weaken quote clock checks or claim recovery/current account health. No
orders, controller start, code/risk change or tests. Saved halt remains. Phase4
bounded research stays next after resolving this operational blocker.

## Restart diagnosis — 30 September 2026, 12:51 Dhaka

Owner's12:44 startup log points to p2_demo_run.py's existing durable-halt check;
no new order submission occurred. Agent actually ran read-only `p2_demo_run resume`
with the saved MT5 terminal path, inside and outside the sandbox: both returned
P2_MT5_CONNECTION_FAILED at quote_capture.py:62. Windows reports terminal64.exe
running/responding at the expected path, but this does not prove API connectivity.
Halt remains; no current exposure/balance conclusion, no recovery success, no
controller start or orders. Asked owner to restart MT5 and confirm the Exness demo
connection before one more read-only recovery. See data/p2/reports/demo_restart.json.
No code/settings/plan change or tests needed. Phase4 bounded exit experiment remains
the saved development next step; this operational blocker takes priority meanwhile.

## Dynamic exit dataset — 30 September 2026 (latest)

Phase3.1/3.2 protocol/builder completed and run:855 rows,258 resolved gross proxy
labels,597 unknown,from2708 audited independent broker setups.47 tests passed.
Guide/results/commands/function map/full phase table:
[p2_dynamic_exit_dataset.md](p2_dynamic_exit_dataset.md).
Next4.1/4.2 bounded baseline/ML comparison; no trading or training was run here.
No .env or P1 changes. An existing demo does not need restarting for this change.

## Dynamic management audit — 29 September 2026 (latest)

Phase2.1/2.2 saved instruction/action/lifecycle report and optional 60-second
watcher implemented;88 targeted tests passed. Actual report:119 supported receipts,
zero dynamic actions, policy not adopted; operational acceptance remains.
Commands/functions/results/full phase table: [p2_management_audit.md](p2_management_audit.md).
One-shot audit and account report were run; no trading/recovery/activation/ML/.env
change. Next implementation:3.1/3.2 causal exit decision/outcome dataset. P1 preserved.

## Dynamic channel management — 29 September 2026 (latest)

2.3b/c/d are implemented with 243 passing targeted tests; actual dynamic demo
acceptance remains. No orders/start/recovery or policy activation were run.
Use [p2_management_execution.md](p2_management_execution.md) for the exact current
commands, functions, fresh 222-message review, halt diagnosis and full phase table.
`adopt-management` is the one-time local policy save for the next run; `resume`
must pass for the existing halt before starting ONE trading controller.
Next: operational 2.1/2.2 lifecycle review and causal exit data under 3.1/3.2.
No .env/P1/sizing/risk changes. Historical instructions below remain historical.

## Management interpretation/linking slice completed — 29 September 2026

Revised approved direction: first allocation closes at TP1 or applicable early
TP1-close instruction; after confirmed close move runner SL to actual entry.
Runner closes at TP2/stop/applicable close and follows validated amendments.
This supersedes keeping the original SL after TP1; 0.08 lot was an example,
not sizing approval. Costs deferred; no sizing/risk/.env/P1 change.

Implemented Phase2 management extension 2.3a (reviewed full-message grammar) and
2.3b linking core (exact reply or unique validated account/trade context).
These are newly named subdivisions, not previously completed unnamed packages.
`signals/management.py`: interpret, TradeContext, link. New offline service:
`services/p2_management_review.py`. Existing parser/controller behavior unchanged;
no broker execution integration, arbitrary language model or predictive ML.

Actually run: 17 new management tests +29 existing parser tests passed. Replayed
90 saved observations:12 management,10 initial signals,1 claim-only,67 other or
unsupported. All six previously identified management forms interpreted. Three
direct original-signal references; zero validated broker-position links because
historical messages do not supply active-position evidence. Saved JSON checked
for six scopes, compound close dependency, exact TP2 reply and no executable rows.
No new Telegram/MT5 connection, training, orders, controller start/stop/recovery.
Later execution halt remains to investigate; earlier recovery is not current health.

Already run: `python -m trading_app.services.p2_management_review`.
Report: data/p2/reports/management_review/index.html (JSON beside it).
Full function map, exact tests/start/status/report/stop commands, limits and all
phase/subphase states: [p2_management_interpretation.md](p2_management_interpretation.md).
No .env keys/dependencies added; ICMarkets and commented Exness blocks preserved.

Next: finish2.3b live context/audit integration,2.3c guarded persistent close/SL/TP
execution and2.3d confirmed TP1-to-runner transition. Historical/ambiguous/edited
instructions are not executable; uncertain broker actions must not be resent.
Then expanded Phase3 causal exit data and Phase4 bounded pre/post-TP1 baseline/ML
comparison. Explicit applicable provider closes never await predictive approval.
Old market-direction experiment deferred, not rewritten; phases5–9 conditional
and pending. P1 Phase1.4 assembly/context/whole-episode admission remains preserved.

## Channel management / early-exit ML review — 29 September 2026

Reviewed 90 available messages for 28 September and early 29 September Dhaka.
Confirmed early-close, partial-close, stop and target-management instructions.
Live message 14693 arrived in ~2.54 seconds but was skipped as
NOT_PARSED_INITIAL_SIGNAL. Current controller does not execute CLOSE/SL/TP
updates even when parsed. Six reviewed forms are unparsed. Proposed priority:
message interpretation + validated position/allocation linkage + deterministic
management execution, followed by separately evaluated pre-TP1 and post-TP1 ML.
User-reported two profits / $100 avoided loss are not verified; returned price
sequences do not show both examined ideas hitting original SL before TP1.
No runtime/lot changes, model training, orders, start/stop or recovery this turn.
Preserve earlier frozen ML experiment; this is a separately proposed expansion.
Full evidence, limitations, plan and file map:
[p2_dynamic_exit_message_review_20260929.md](p2_dynamic_exit_message_review_20260929.md).
Private reviewed files: data/p2/reports/message_review_20260928.json and
 early_exit_price_review_20260928.json. Next: management-event handling and replay
tests, then causal exit data and shadow comparisons. Existing runtime commands
unchanged; historical management messages must never be replayed into live orders.


## Owner-requested demo position closed — 28 September 2026

The owner explicitly requested closing the remaining open trade. Verified the
configured Exness demo account and its HMAC ledger binding, then sent one FOK
position-close request for the sole XAUUSDm SELL position, 0.01 lot. Broker
retcode 10009; closing deal 3531682202, original position 3899639926, close price
4136.502, reported closing profit $10.08, zero closing commission/swap/fee.
Broker history confirmed the exit and a subsequent query returned zero open
positions. No controller start/stop, risk-setting change, ledger reset or order
retry. This is a point-in-time exposure check, not a guarantee the controller
cannot open a later trade. No runtime code changes or tests in this operation.


## Pending expiry-rounding fix and recovery completed — 28 September 2026

A new pending order was incorrectly UNKNOWN because the broker floored expiry
from 17:03:58 to 17:03:00 Dhaka. Fixed exact-or-minute-floor validation while
preserving all other checks. Four regression tests reproduce the issue; 141
focused tests passed. Actual resume passed at 14:40:19 UTC, zero orders sent,
zero positions/pending, four tracked attempts. Status is READY_TO_START / STOPPED;
owner may start the controller normally. No controller started; no missed signals
replayed. Research priorities unchanged. Full cause, files, tests and commands:
[p2_pending_expiry_recovery.md](p2_pending_expiry_recovery.md).


## Account movement restart fix completed — 28 September 2026

Supersedes the earlier diagnosis-only notice. Added broker-evidenced, account-bound
cashflow/external-deal reconciliation in `p2/demo/account_movements.py`, used by
`NativeBroker.snapshot`; explicit read-only `recover_halt` admits new movements.
Sidecar `data/p2/demo/owner_demo/native.movements.json` preserves original ledger,
approvals and anchors. Deposits never reset gross losses; external negative deals
count. Unknown/controller-owned/changed/missing evidence still blocks. No automatic
recovery/order restart. Halt output now includes the saved cause and recovery step.

Actually run: 137 focused tests passed (12 new) across movements, native broker,
broker recovery, pending, controller, continuous and replacement tests. Real
read-only resume PASSED at 2026-09-28 04:25:32 UTC, with $390.46 balance/equity,
+$341.16 external cashflow, -$9.54 outside trading result, -$41.16 controller net,
$54.10 gross loss budget used, zero positions/pending/orders sent. Then status
returned READY_TO_START / STOPPED / last_error null. No controller started.

Owner can now run the original single start command; do NOT repeat recovery
unless a new fault requires it. VS Code existing venv, no .env changes:
`python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
Check with `python -m trading_app.services.p2_demo_run status` in another terminal.
Detailed functions, tests, actual results, start/recovery/stop instructions:
[p2_account_movement_recovery.md](p2_account_movement_recovery.md).

Operational Phase 2 repair; research next remains Phase 4.1/4.2 bounded ML.
No P1, strategy, risk/lot, ICMarkets/Exness configuration or profitability change.

## Demo startup balance mismatch diagnosed — 28 September 2026

Owner's run command blocked on a durable halt. Actually ran local status and a
read-only MT5 demo account/history inspection; no orders, resume, controller
start/stop, halt clearing or settings edits. Fault is
P2_DEMO_UNRECONCILED_BALANCE_CHANGE at NativeBroker.snapshot, not a command typo.
Saved ledger starts at $100 and has three CLOSED attempts totaling -$41.16.
MT5 currently reports $390.46 balance/equity. Broker history outside this ledger
contains a +$341.16 balance adjustment and an additional trade result of -$9.54:
100 - 41.16 + 341.16 - 9.54 = 390.46. Do not infer who placed that trade.
Private, account-number-free inspection: data/p2/reports/restart_balance_inspection.json.

Cause: snapshot requires starting balance + controller-owned realized results to
match current balance within $0.02; it does not account for these external events.
Repeated run/resume cannot resolve that unsupported accounting by itself. Do not
delete/reset ledger or loss anchors. Runtime correction remains to implement:
account-bound, uniquely identified broker cashflow/external-deal reconciliation,
with explicit loss-budget treatment and tests; explain the real saved cause at
startup. No correction or test run claimed this diagnosis turn. No ML/P1 change;
Phase4.1/4.2 research remains queued behind this operational issue.

## Independent market setup/outcome dataset built — 27 September 2026

Phase 3.2 component completed: 2,708 broker-only breakout setups from saved
353,448 Exness M1 bars; fixed 120-minute reservations, chronological 60/20/20
partitions, recursive-feature interval purging and embargo. These are independent
of Telegram signals, not statistically independent samples. 2,654 valid
15-minute price targets: train 1,577, validation 532, historical evaluation 545.
Ten setups boundary-purged and 44 missing-minute targets censored. Price movement
is not net trading profit; inspected history is not an untouched final holdout.

Tick reconstruction has 66 fully resolved pairs and only 21 usable gross TP1
runner comparisons; no resolved tick pairs in the training partition. Net runner
labels remain null. Missing/ambiguous paths are unknown, not assumed losses.
This does not establish VIP profitability or train a TP1/TP2 exit selector.

Actually completed: 46 focused market tests passed (16 new); offline build;
saved artifact inspection reproducing 7,895 price labels, 40 tick-leg calculations,
all feature rows and reserved/split intervals. Zero fits/orders/live connections.
No controller start/stop, .env, demo policy or P1 changes. Runtime data stays local.

New protocol: `docs/p2_market_outcomes_protocol.json`. Implementation:
`src/trading_app/p2/market_outcomes.py` (`select_setups`, `partition`, `price_labels`,
`tick_path`, `TickStore`, `build`, `render`), service `p2_market_outcomes.py`, and
`tests/test_p2_market_outcomes.py`. Full results, function map, phase table,
failure meanings and commands: [p2_market_outcomes.md](p2_market_outcomes.md).

Already run (no need to repeat):
`python -m trading_app.services.p2_market_outcomes` and
`python -m unittest discover -s tests -p 'test_p2_market*.py' -q`.
Open `data/p2/reports/market_outcomes/index.html`; JSONL, binding, report and
inspection are beside it. Do not regenerate upstream sources or delete bindings
to evade a mismatch. ICMarkets and commented Exness example settings unchanged.

Next is Phase 4.1/4.2 bounded two-family exploratory 15-minute price-continuation
training/evaluation against baselines, not another generic readiness package.
Six candidate fits plus one selected refit, absolute cap 12; no automatic demo
promotion. TP1 runner learning still needs suitable tick/forward and cost labels.
Phase 2 prospective demo/acceptance proceeds independently; phases 5–9 remain
conditional/unstarted. Old closed protocols remain closed; no automatic P1 join.
P1's latest M1/tick outcome work and recorded Phase 1.4 assembly/context/whole-
episode chronological admission next step are preserved, not rerun.

## P1 Phase1.3 tick outcome component — 27 September 2026

Implemented the recorded next step: quote-supported two-sided paths, geometry,
waiting and stop-bounded supervision. M1 labels/features/protocol untouched.
29 new tests and152 related P1 tests passed; pip check passed; clean import has
no MT5/P2/config. Full build and separate hash inspection completed:40,117,559
quotes/64 chunks,17,207 tick-range checkpoints,34,414 two-sided path records,
2,776 hourly side seeds and7,081 surviving supervision snapshots.16 gzip shards,
about20.55MiB.40 independent raw-quote numeric/timing checks passed.
Complete paths per side:2m4,901;5m2,625;60m435;240m33. These are COVERAGE, not wins.
The report combines unsafe gap/quote/timestamp-order causes; first-day diagnostic
found287 gaps>5s and8 conflicting-timestamp rows (not a full-archive breakdown).
Waiting triggers: LONG pullback9,177/continuation9,259; SHORT9,207/9,236.
Long tick paths are sparse; retain broad199,353 M1 checkpoints rather than
requiring tick completeness for every learning row. No model/P&L conclusion.

Guide, commands and file/function map: [p1_tick_outcome_component.md](p1_tick_outcome_component.md).
Output ID: icmarkets-xauusd-tick-outcomes-v1-20260927-01.
Build finished; use inspect, do NOT rerun this ID. Tick gaps and conflicting equal-time quotes
remain censored, not losses. TICK_VERIFIED is quote support, not guaranteed fills.
No models/orders/terminal connection, sealed outcomes or P2 runtime access.
Phase1.3 M1/tick component builds are complete for bound evidence. Next coding
delivery is Phase1.4 assembly/context/whole-episode chronological admission.
Phases2–6 remain; no research plan detour. All our build processes ended.

## P1 Phase1.3 M1 outcome component — 27 September 2026

Implemented separate price-only and two-sided M1-proxy labels, stop/zone geometry,
waiting probes (established-open paths or explicit intrabar censor), and hourly
hard-stop-bounded supervision. Frozen graph protocol/features/setups unchanged.
38 new tests and123 related P1 tests passed; pip check passed. No MT5/P2/config
import in a clean CLI import. Full historical build completed:999,527 M1 bars,
199,353 broad checkpoints,398,706 side-path rows,31,920 hourly side seeds and
1,639,924 surviving supervision snapshots. All175 monthly gzip shards verified;
14 independent source-candle checks passed. Artifact approximately601MiB:
data/normalized/mt5/xauusd/decision_episode_outcomes/
icmarkets-xauusd-m1-outcomes-v1-20260927-01. Use inspect, do NOT rebuild this ID.
5m proxy complete198,544 per side;240m163,144. Missing/ambiguous labels are
censored, not losses. Waiting is mostly intrabar-censored, motivating the tick
tier without invalidating the price-only labels. All our build processes ended.

Guide, file/function map, commands and precise limitations:
[p1_m1_outcome_component.md](p1_m1_outcome_component.md).
New CLI: services.decision_episode_outcome_dataset (build/inspect).
Phase1.3 is PARTIAL: M1 code implemented; tick-verified outcomes still next within
the SAME phase. Phase1.4 assembly/fold admission and Phases2–6 remain. No model
trained or approved; no predictive/profitability conclusion. No automatic P2
data join, .env change, account switch or execution/runtime change.

Price-only targets do not require commission data. Investigating other accessible
MT5 histories is a supporting workstream, not a new prerequisite or permission
to modify P2's terminal; no additional broker source acquired in this delivery.

## Independent market features built — 27 September 2026

Phase3.1/3.2 actual build:353,448 year-span Exness M1 rows,15 causal inputs,
337,731 complete rows,274 gap resets. Not independent trades or labeled examples.
Calendar-selected8 tick pages:2,247/2,247 comparable BID OHLC minutes matched
zero relative offset across8 dates in June–September. Earlier months/absolute UTC
and complete market sessions remain unverified; raw epochs are not shifted.

Actually run:30 focused market tests passed (13 new). Offline build and saved
feature/report files inspected; hash,353448x15 shape, RSI bounds, availability
+60s and independent first300-row reproduction passed. Full trading suite not
rerun. Zero models/orders, no MT5/Telegram calls, settings/.env or P1 changes.

New protocol `docs/p2_market_features_protocol.json`; implementation
`src/trading_app/p2/market_features.py`; CLI `services/p2_market_features.py`.
Already run: `python -m trading_app.services.p2_market_features`; optional rebuild.
Report: `data/p2/reports/market_features/index.html`; features/binding/JSON beside it.
Guide, commands, function map, results and phase table:
[p2_market_features.md](p2_market_features.md).

Next research implementation: Phase3.2 explicitly versioned independent setup/
outcome dataset, using tick-covered periods for intrabar labels. No guessed
SL/TP ordering from M1-only dates, VIP/P1 join or reused inspected final holdout.
Phase2 Monday demo unchanged;4–9 remain conditional/unstarted. No new profitability
or model-readiness claim; P1 next step preserved.

## Exness year-span M1 acquisition succeeded — 27 September 2026

After owner restored MT5, actually ran the read-only market-bar collector with
--retry-failed. Saved353,448 M1 bars /6,921,694bytes. API epoch timestamps interpreted
as UTC span2025-09-26 00:00 to2026-09-25 20:57; broker clock alignment remains
unverified.312 distinct source dates, not certified market sessions. Reopened
bars.npz, verified SHA256 and reproduced manifest quality:0 invalid OHLC rows,
0 duplicate/regressing timestamps,0 outside request,274 gaps over1minute.
Gaps may include closures; no completeness claim. Inspection saved beside manifest.

Files: `data/p2/market/exness_m1_extension_v1/{bars.npz,manifest.json,inspection.json}`.
No new tests/code this turn; prior7 collector tests passed. No orders/models,
controller start/stop, .env or P1 changes. Data stays ignored, not pushed.
Do not rerun collection: existing successful archive is protected. Command actually
run: `python -m trading_app.services.p2_market_bar_extension --retry-failed --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.

This extends independent market-feature history; it does not supply old VIP
signals or tick-level exit ordering. Earlier CLOSED_NOT_READY referred to older
known sources under the frozen experiment, not impossibility of more history.
Next Phase3: verify broker timestamp/session alignment and usable coverage, then
bind an explicitly revised exploratory feature protocol; do not relabel old
inspected periods untouched test or merge P1 sealed outcomes. Phase2 Monday demo
continues separately; no new training readiness/profitability conclusion.

## Additional market-data request / P1 indicators — 27 September 2026

Owner authorized more data for eventual ML and asked what P1 already tested.
P1 EMA20/60, SMA20/60, RSI14 and causal divergence exist in the real historical
chart component; this does not establish ML benefit. MACD is explicitly deferred;
no options/gamma/GEX/chain implementation or evaluation found in searched code/docs.
No P1 training, dataset/sealed-outcome access or next-step change.

Added independent Exness M1 calendar collector with guarded demo identity,
receipt provenance, quality/hash output and original-window failed retry. Seven
tests passed. Actual initial and outside-sandbox retry both failed MT5 connection;
zero new bars/models/orders. Single Dukascopy probe returned HTTP429, not retried.
Owner asked to connect MT5. No paid API, Telegram training join or .env change.

Full evidence, file/function map and exact retry command:
[p2_additional_market_data.md](p2_additional_market_data.md). New service:
`python -m trading_app.services.p2_market_bar_extension --retry-failed --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
Manifest: `data/p2/market/exness_m1_extension_v1/manifest.json`; window fixed
2025-09-26 to2026-09-26 UTC exclusive. Phase3 acquisition pending connection;
old frozen experiments remain unchanged. Phase2 demo collection remains next
operational work; no controller start/stop or settings change was made.

## Runner-exit source attempt closed NOT_READY — 26 September 2026

Phase3.1 saved-source audit implemented and run. All1,460 independent broker
archive hashes matched (189,915,953bytes;21,214,949 declared rows reconciled).
Returned June19–September22 envelope96days yields at most20 test calendar days;
VIP June26–September24 requested envelope91days yields at most19. Frozen requirement
is30 actual test market dates. No suitable known source; no outcome replay,
feature/label extraction, model fits, date changes, downloads or trading changes.

40 focused TP-exit tests passed, including11 new source-audit cases. Full P2 suite
not rerun. Hash integrity is not tick-value/cost validation. Saved audit/report JSON
inspected; protocol unchanged. P1 work, .env broker blocks and demo preserved.
Command already run: `python -m trading_app.services.p2_tp_exit_preparation --audit-data`.
Existing page: `data/p2/reports/tp_exit_preparation/index.html`; new evidence:
`source_audit.json` beside it. Functions/commands/results/full phases:
[p2_tp_exit_source_audit.md](p2_tp_exit_source_audit.md).

Phase3 current-source attempt is CLOSED_NOT_READY;3.2 dataset and4–6 ML remain
unstarted/conditional. Do not add more readiness packages or repeat this archive
without changed evidence. Next is Phase2.1/2.2 Monday demo collection/review under
existing settings and acceptance criteria. Phase7 hosting is independent of ML
success;8 multi-user and9 live release remain later. P1 next step unchanged.

## Runner-exit ML preparation registered — 26 September 2026

Phase 3.1/3.2 bounded preparation: one frozen TP1-runner CLOSE-versus-HOLD
experiment, seven causal inputs, chronological 60/20/20 splits with purge/embargo,
fixed baselines, sample/cost/promotion criteria and at most two families / 12 fits.
New protocol and chronology helpers implemented; audited features/labels and
independent dataset audit are NOT complete. Existing hold/replace v1/v2 unchanged.

Actually run: 26 preparation tests passed; offline readiness command and saved
JSON inspected. PROTOCOL_REGISTERED / NOT_READY: 18 metadata files, complete
bounded inventory, zero verified training datasets, no dataset binding or fits.
No trading changes, broker/Telegram connection, new outcome replay, controller
start/stop or .env changes. Full P2 suite not rerun for this isolated service.

Guide, commands, function map, full phase/subphase table and remaining work:
[p2_tp_exit_preparation.md](p2_tp_exit_preparation.md). New command:
`python -m trading_app.services.p2_tp_exit_preparation`; saved page:
`data/p2/reports/tp_exit_preparation/index.html`. Already run; optional to repeat.
Protocol: `docs/p2_tp_exit_ml_protocol.json`; helpers: `p2/tp_exit_preparation.py`;
CLI: `services/p2_tp_exit_preparation.py` under `src/trading_app/`.

Monday demo remains TP1/TP2 with the TP1-only observer. Immediate next Phase2.1/2.2
collection/review needs no new feature or ML readiness. Phase3 research next needs
eligible source + untouched window binding, then audited causal episodes; stop
this attempt if unavailable. Phase4-9 unstarted/conditional; Phase7 can follow
Phase2 independently of ML. P1 and its recorded next step remain unchanged.

## Automatic daily exit review completed - 26 September 2026

Phase2.2 reporting now adds a daily review to the existing prospective exit page:
Bangladesh receipt-day totals; actual net wins/losses/flat; matched actual versus
TP1-only gross; better/worse/tied pairs; signal cohorts, saved decisions and unknown
reasons. Actual closed pairs missing shadow evidence remain visible in separate
actual totals, including losses. Missing results display Unavailable, not $0 or a
winning strategy. A stale/future/invalid heartbeat cannot verify current monitoring.
This is descriptive evidence, not a new acceptance gate or automatic policy change.

Actually run:35 focused exit/comparison/review tests passed; report and account
page rebuilt and inspected. Current artifact:SCHEDULED,0signals,0matches,
NO_MATCHED_RESULTS, saved controller STALE_STATUS. No native connection, trading
start/stop/order, policy/.env changes, model fit or new trading outcome. Full P2
suite was not rerun for this reporting-only change (prior turn880 passed).

Files: `p2/demo/exit_review.py` groups days/cohorts and renders review; existing
`services/p2_exit_comparison.py` includes it and rejects future receipts; paths
under `src/trading_app/`. New `tests/test_p2_exit_review.py` plus the comparison
regression cover totals, missing data, date boundaries, stale status and escaping.

Instructions and phases: [p2_live_exit_comparison.md](p2_live_exit_comparison.md).
Same demo start command, same automatic report refresh; no second process or .env
edits. Next remains Phase2.1/2.2 actual Monday collection/review. No additional
feature prerequisite before that session. Existing10market-date/10complete-pair
acceptance remains; phases1implemented,2ongoing,3NOT_READY,4-9unstarted. P1 preserved.

## Monday prospective exit comparison - 26 September 2026

Actual VIP demo remains TP1/TP2 (0.01 + 0.01 lots), with existing signed risk,
pending, cap and losing-opposite replacement policies. Normal demo start now
attaches a read-only TP1-only observer for Monday28 September, 00:00 Bangladesh
(27 September18:00UTC) onward. No extra trades: compare the same two confirmed
native fills, all volume at TP1 in simulation. It does not independently admit
extra signals after an earlier hypothetical exit. Actual profit/charges/net are
separate from shadow gross; unknown shadow charges never become zero net costs.

Persist native fill/close chronology; collect short recent broker tick windows
outside the incoming-order path. Missing/gapped/ambiguous chronology and open
simulations across restart become UNKNOWN, never retrospective wins. Derived
records stay attached to source for deletion/retention. Comparison read failures
are visible/logged without themselves halting demo orders; shared journal faults
remain recorder failures. Page refresh is automatic every~15s with the controller.

Actually run:24 new targeted tests passed;880 full P2 tests passed. Refreshed and
inspected comparison: SCHEDULED,0 observed signals,0 matched pairs,0 orders.
Read saved demo status: STALE_PROCESS. No fresh MT5 inquiry, native order,
Telegram connection, demo start/stop, ML fit, .env edit or P1 change this turn.

Guide, commands, function map, limits and all phase/subphase states:
[p2_live_exit_comparison.md](p2_live_exit_comparison.md). New page:
`data/p2/reports/exit_comparison/index.html` (linked from account report).
Current Phase2.1 monitoring /2.2 reporting slice implemented; native prospective
comparison and existing acceptance evidence remain. Next: Monday normal demo
session, inspect first matched comparisons/replacement; no forced trade or new
historical rerun. Phases1.1/1.2 implemented;2in progress;3preparation NOT_READY;
4-9 conditional/unstarted. P1's saved next step preserved.

## TP1-only evidence rechecked - 26 September 2026

Owner requested a TP1-only comparison. Existing `both_tp1` study already closes
all 0.02 lots at TP1; no TP2 runner. Rechecked four detailed 10s ledgers against
summary counts/P&L and verified both TP1-only allocations share target/exit.
Cancelled/unfilled pending reservations are excluded from executed counts.
32 targeted tests passed (17 TP-exit + 15 timeline); no full replay or live changes.
With capped SL and losing-only opposite replacement at10s: split296 entered,
244W/52L,+$390.063; TP1-only325 entered,281W/44L,+$280.914. TP1-only wins more
frequently but nets less in all six matched stop/delay comparisons (10/60/120s,
original/capped). Funding/lifetime-risk gates excluded; zero commission/swap
assumptions. Not a current account-profit forecast or a new native outcome.

Focused report, limits, code-purpose references and exact commands:
[p2_tp1_only_comparison.md](p2_tp1_only_comparison.md). Open the existing full report
with `Start-Process '.\data\p2\reports\vip_timeline\index.html'`; choose
`cap/fixed/both_tp1/opposite_if_losing`. No need to rerun or restart demo.
No runtime/.env/approval changes; P1 preserved. Phase2.1/2.2 comparison evidence;
next remains actual demo verification, no acceptance PASS or ML readiness change.

## Guarded opposite-signal replacement implemented — 25 September 2026

Phase **2.1** now implements `LOSING_OPPOSITE_V1`: with one verified demo pair,
a fresh qualifying opposite MARKET signal can close its losing remaining
allocation(s), confirm all closures from broker history, then recheck and attempt
the normal TP1/TP2 pair. Same-direction, profitable/flat-floating and LIMIT
signals do not trigger reversal. Duplicate, partial, uncertain or interrupted
closes cannot blindly resend or open overlapping replacement exposure.

Signed `EXECUTE` policy was saved with `adopt-replacement` for the next normal
start; this command was actually run and need not be repeated. No MT5/Telegram
connection, controller start/stop, position closure or order was made this task.
Existing 0.01+0.01 lots, stop cap, risk/loss budget, price/age limits and pending
policy are preserved. No `.env`/`.env.example` or P1 changes, no ML fitting.

Tests actually run: **27 replacement tests passed; 856 full P2 tests passed**.
Cases include both sides, remaining TP2 only, risk rejection, lost/partial close,
account switch, stop, expiry, server exit race and restart/flat recovery. These
are fake-native software tests; an actual demo replacement remains unverified.
Refreshed saved acceptance: `INSUFFICIENT_OBSERVATIONS`, two observed dates,
zero complete closed pairs, no audit issues. Saved +$3.40 phase and -$20.47 legacy
realized amounts predate this change; they are not replacement results. Inspected
heartbeat was stale; its saved position count is not a fresh broker inquiry.

Full behavior, file/function map, commands, recovery and phase table:
[p2_replacement_demo.md](p2_replacement_demo.md).
**Next: Phase 2.1 actual eligible replacement verification / 2.2 acceptance**;
inspect closes, new fills or rejection, charges and chronology. Existing acceptance
sample remains 10 observed market dates / 10 complete closed pairs. No PASS yet.
Phases 1.1/1.2 implemented; 2.1/2.2 in progress; 3.1/3.2 preparation remains
NOT_READY for fitting; 4–9 conditional/unstarted. P1's saved next step is preserved.

## VIP joint chronology report completed — 25 September 2026

Reran all 513 recognized VIP snapshots / 4,008 messages / 19,218,796 ticks in
144 combinations of stops, linked management, exits, overlap and arrival delay.
At10s original-stop split HOLD: 269 pairs,227W/42L,+222.261; losing-only opposite
replacement:295 pairs,245W/50L,+444.296 (15 switches), drawdown195.478. Capped
losing-only +390.063 reproduces. TP1-only +333.796 and reactive1s +345.402 with
original-stop losing-only replacement. These exclude funding/lifetime-loss gates;
not actual account profit or a deposit recommendation. Best rule changes by delay.

18 independent TP2 winners finish after a later opposite signal;9 take >24hours.
154 explicitly linked update messages;242 missing reply,11 unparsed parent.
Supported management changes12 paths:283 bothTP,49 SLfirst,32 TP1thenSL,1unknown.
Eight10s linked split comparisons INCOMPLETE_DO_NOT_RANK because a missing
management quote cannot be cured by a later replacement. No guessed global updates.

Full report: `data/p2/reports/vip_timeline/index.html` (513 inspectable timelines,
48 detailed10s ledgers, UTC/local times, sampled quote and realized-P&L graphs).
Guide/actual results/commands/phase table: [p2_vip_timeline_analysis.md](p2_vip_timeline_analysis.md).
102 targeted tests passed;144 count/P&L/monthly identities inspected; report JS
syntax and DOM-stub interactions passed, rendered browser inspection unavailable.
No broker/session calls, orders, ML, controller stop/restart or .env changes.
Phase2.1/2.2 evidence/reporting complete for this slice, no acceptance PASS or new
phase. Next remains guarded losing-only replacement/prospective comparison in2.1;
Phase3 NOT_READY,4–9 conditional/unstarted. P1 and its saved next step preserved.

## Full-cohort TP1/TP2 decision study — 25 September 2026

Completed all 513 recognized VIP snapshots with NO cumulative account/funding/
overlap cutoff; original provider SL. At 10s, 365 filled: 295 both TP, 49 SL first,
21 TP1 then SL. Split net -30.523; both at TP1 -120.670; reactive close after 1s
-108.160. Fixed far-distance/momentum rules fail to improve. 74 TP2 winners revisit
entry after TP1; four original TP2 winners lose under capped-stop diagnostic.
No filled original SL distance >=50; supplied 113-distance case not represented.

30 comparisons across 10/60/120s entry and 1/5s reaction; 17 new +55 existing VIP
tests passed, saved report counts/P&L inspected. New exit-v1 causal preparation:
252 quality/feature-complete rows, only 11 close-better, 233 interval clusters;
NOT_READY for ML (eligibility, untouched evaluation and exit-specific criteria
missing), zero fits/orders. Running demo, approval, risk, .env and P1 unchanged.
Guide/results/commands/full phase table: [p2_tp_exit_analysis.md](p2_tp_exit_analysis.md).
Report `data/p2/reports/tp_exit/index.html`. This is 2.1/2.2 policy evidence plus
3.1/3.2 exit preparation, not Phase4 training or an operational acceptance PASS.
Next execution proposal remains guarded opposite replacement in2.1; selective TP1
exit stays inactive. ML next requires eligible unexamined data/frozen protocol,
not fitting an apparently untouched test from this already-inspected period.

## VIP account-funded comparison completed — 25 September 2026

Owner-requested Phase 2.1 policy/funding refinement; 2.2 evidence update, no new
numbered phase. Six rules x balances $100/$400/$500 x delays 10/60/120s plus cost/
margin stresses: 90 offline cases, all 513 VIP snapshots classified per case.
10s current hold and losing-opposite tie: $100/$400 eight pairs (5W/3L), -$57.474;
$500 three (1W/2L), -$82.178. No funded opposite replacements qualify. $100 lifetime
loss budget stays fixed; $100/$400 consume $95.995 gross allowance, leaving $4.005.
Original-SL TP1-only is worse; two $100/5x-margin stress cases breach equity and
are explicitly INVALID. No larger-deposit recommendation or strategy promotion.

Built offline runner/report and 20 new tests; 55 VIP tests passed. Real report run,
JSON counts/pair/balance reconciliation inspected. No MT5/Telegram calls, orders,
controller stop/restart, real ledger reset, .env/dependency/P1 changes. Supplied
4257/4370 signal not in frozen cohort; its market path was not evaluated.
Guide/results/commands and ALL phase statuses: [p2_vip_funded_analysis.md](p2_vip_funded_analysis.md).
Report `data/p2/reports/vip_funded/index.html`. Next proposed code: guarded demo
losing-only opposite replacement in 2.1 (still inactive), retaining approved limits;
no claim funded benefit was proven. 2.2 release remains incomplete, 3 readiness
attempts closed NOT_READY, 4–9 conditional/unstarted. P1 next remains preserved.

## Corrected full-cohort VIP overlap analysis — 25 September 2026

The previous eight-pair funding replay did not establish overlap equivalence.
Completed all 513 recognized VIP snapshots, June 26–September 24, using 19,218,796
saved Exness ticks. At 10s: hold 231 winning/47 losing pairs, +$167.26; every qualified
signal 291/74, -$68.81; two shared-risk pairs +$244.16; three +$233.87; opposite
replacement +$375.84; opposite only while losing 244/52, +$390.06. Opportunity totals
remove funding depletion OFFLINE; minimum path -$199.22 prevents a $100-fundability
claim. No rule passes the full predeclared robustness criterion; no execution change.
12 losing-only switches cut nine eventual losers and three eventual winners.
Full independent capped SL is $38.29 worse than original SL; owner cap unchanged.

Details, limits, files and commands: [p2_vip_complete_analysis.md](p2_vip_complete_analysis.md).
Aggregate report `data/p2/reports/vip_complete/index.html`; private row publication
skipped while controller owns lock. Analysis actually run, JSON inspected; 17 targeted
tests passed (including 30 seeded reference price-path comparisons). No MT5/Telegram
connection, order, ML, .env edit or controller stop/restart. Existing nine phases and
P1 next step preserved. Next recommendation: one actual-account-constrained,
read-only HOLD/opposite-if-losing counterfactual within Phase 2; equity LOT tiers
remain pending. Old monetary wallet replay is separate, not a full-cohort ranking.

## VIP stop cap and 90-day comparison — 24 September 2026

Owner approved CAP_BELOW_500_V1 and authorized controller stop. Implemented and
saved the signed account-bound policy; next normal run loads it. Below $500 equity,
clip an over-$50 pair-risk SL toward entry, tick-safe, freeze for both legs; at
$500+ keep provider SL and existing caps. No lot-tier activation, risk-budget reset,
existing-position modification or live overlap change. Current lots 0.01 + 0.01.
Controller STOPPED at 14:22:51 UTC, flat then; owner restarts, not a second instance.

Completed requested 90-day VIP backfill (June 26–September 24): 4,008 observations,
513 parsed signal snapshots; reused broker archive plus recent quotes, 19,218,796
bid/ask ticks. Hypothetical $100 portfolio with persistent $100 loss budget:
original SL 3 pairs / -$82.178; capped SL 8 pairs / -$57.474 (5 profitable, 3 losing).
Two/three-pair and opposite-market alternatives all tie capped one-pair; no actual
overlap survives shared risk/funding checks. Capped gross losses $95.995 leave only
$4.005 budget, explaining many later rejections. Not profitable or an all-signals
execution claim. Quote gaps, edited snapshots, current specs and zero-cost scenario
limit evidence. No ML/order submissions. Retain one-pair execution.

Full P2 regression 758 passed; final targeted study/history/account report checks
7/2/6 passed. New guide docs/p2_vip_stop_overlap.md contains commands, code purpose,
results and limits. data/p2/reports/vip_study/index.html has all decisions/leg outcomes;
source mutation invalidates detailed reports. No .env changes; both broker blocks
preserved. Next: capped VIP demo observation, then requested equity LOT schedule;
nine phases unchanged, P1 next preserved. Do not repeat completed history download.

## P2 equity-tier request — 24 September 2026

Owner schedule recorded in p2_equity_sizing_plan.md; current fixed lots unchanged.
VIP USE DOUBLE LOTSIZE parser support added as metadata; 59 focused tests passed.
No trading outcome or ML result. Deterministic sizing is the next scoped Phase 2
implementation; ML/data-readiness limits remain, no new research phase or P1 join.
P1 next remains 1.3 supervision then 1.4 assembly/quality.

## P2 bounded VIP/free comparison — 24 September 2026

In matched onboarding window VIP17signals produced5simulated entered pairs,
+41.388closed/+11.961floatingUSD before unknown costs; free2signals both exceeded
risk cap and did not enter. This is conditional replay, not account profit or
channel-ranking proof. A3751.044s quote gap crosses1VIP pair.39focused tests passed;
no ML/P1 data join or P1 change. Report: p2_provider_comparison.md. Current-rule
VIP demo observation/Phase2 acceptance remains next; no new research phase.

## P2 VIP source enabled — 24 September 2026

VIP-only source configuration and reviewed deterministic profile implemented.
100 recent backfill observations,17 complete signal snapshots(11 market/6 LIMIT),
all17 source price sets verified;734 P2 tests passed. No historical price replay,
win-rate/profitability claim, ML or P1 join. Free-channel findings cannot be called
VIP findings. Keep provider identities separate in Phase2 review. Account balance
79.53/prior-20.47 preserved. Next: owner starts VIP demo and observes actual results;
Phase2 acceptance remains finite. P1 next unchanged(1.3 then1.4).

## P2 operational health evidence — 24 September 2026

Existing Phase2 reporter now saves unhealthy observations and recovery transitions,
with unobserved intervals explicitly unknown.8 new plus28 existing reporting tests
passed. Real report:2 sampled dates,0 Phase2 completed pairs/attempts, prior-20.47
separate. No new trading or strategy conclusion. Phase2 remains insufficient;
continue finite observation/acceptance, not an extra research/model package.
No P1 changes; Phase1.3 then1.4 remains next. MLv2 NOT_READY remains closed.

## P2 monitoring recovery maintenance — 24 September 2026

Missing MT5 account responses now pause entries and retry established monitoring;
full reconciliation restores readiness. Real identity changes and uncertain sends
still halt; outage signals remain recorded skips.717 offline P2 tests passed.
Owner resume reconciled old loss20.47 (balance79.53); dated08:30:04 UTC status
showed running DEMO_EXECUTION, no new attempts beyond the old one. No new strategy
outcome, ML work, P1 data inspection or P1 plan change. P2 next remains Phase2
observation/reconciliation/acceptance. P1 next remains Phase1.3 then1.4.

## Saved restart halt diagnosed — 24 September 2026

Read-only status/log inspection: controller FAILED/HALTED since 23 September
20:55:41 UTC (24 September 02:55:41 Dhaka), P2_MT5_IDENTITY_MISMATCH from
quote_capture.py check_identity(), called during native reconciliation. Repeated
run commands hit this same persistent halt; no evidence each is a new fault.
Current implementation conflates account_info() unavailable with identity mismatch;
logs cannot establish whether the account/server changed or account info was absent.
No broker connection, resume, halt clearing or controller startup was performed.
Owner recovery: verify original approved Exness USD demo is connected in MT5,
then `python -m trading_app.services.p2_demo_run resume --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"`.
Only after READY_TO_START use the usual run command. Resume reconciles saved
attempts and requires a flat account; it sends no orders and never starts trading.
No code change/tests in this diagnostic task. No VIP migration or settings change.
P1 next unchanged; Phase 2 remains observation/reconciliation after safe recovery.

## P2 per-signal acceptance timeline — 24 September 2026

Implemented saved-evidence timeline in the existing acceptance JSON/page; see
[p2_signal_decision_timeline.md](p2_signal_decision_timeline.md). Publication,
receipt/delay, decision time/explanation and native allocation states are separate;
intents/pending are not fills, unknown fees are not zero, backfill has no original
live latency. No message/account/channel/broker-ticket identifiers are exposed.
28 acceptance tests passed (1.033 s); real page/JSON regenerated and inspected.
Two retained Phase 2 signals: 22 Sep 14:58:13 Dhaka SELL received +9.092 s,
ENTRY_DISTANCE; 19:49:40 BUY +3.650 s, STALE_QUOTE. No recorded attempt for either.
Acceptance still insufficient: one sampled date, zero Phase 2 attempts/complete
pairs, earlier -20.47 USD separate. No new trading outcome or profitability finding.
At status inspection controller heartbeat was fresh, CONNECTED_IDLE/PENDING_V1,
no last error; quote stale and entries disabled. No claim about subsequent status.
No demo restart/settings/broker calls/ML/P1/.env changes. Reporter-only update;
restart only an old report watcher if present. No watcher left running by this task.
Next: Phase 2 actual observation/reconciliation and scheduled acceptance; no new
phase or extra code needed just to await signals. P1 next preserved (1.3 then 1.4).

## P2 causal-input v2 closeout — 24 September 2026

Implemented separate `p2_ml_protocol_v2.json` and offline causal inputs; v1 unchanged.
See [p2_causal_inputs.md](p2_causal_inputs.md) for definitions, commands and results.
Dates frozen before generation: train 19 Jun–29 Jul, validation 29 Jul–12 Aug,
test 12 Aug–23 Sep (UTC, exclusive ends). No new acquisition or lower sample floors.
Real build: 21,214,949 source ticks -> 93,054 minute rows / 68,941 feature rows.
Original candidate upper bounds: 248 train, 91 validation, 267 test; frozen minima
300/100/185 RESOLVED decisions. Train/validation fail even this optimistic bound.
V2 closes NOT_READY. Stop before full paired replay/labels/model fitting; do not
spend more work proving the same shortfall or silently lower requirements.
15 focused tests passed in 0.775 s. Real build/inspect and all 93,054 saved rows
verified; null labels/position fields and >=120-minute candidate spacing confirmed.
No trading outcomes, labels, model fits, broker calls, demo changes/restarts,
.env/dependency edits or P1 changes. Both broker example blocks preserved.
Next project work returns to Phase 2 demo observation/reconciliation and finite
acceptance/P1 findings. ML continuation is not automatic; it needs a specifically
agreed new data/hypothesis plan. Phases 4–6 conditional; hosting after Phase 2 need
not wait for ML. P1 next remains Phase 1.3 supervision, then 1.4 assembly/quality.

## P2 independent Exness history result — 23 September 2026

Built and ran the single frozen calendar acquisition; see
[p2_independent_history.md](p2_independent_history.md). QUERY_COMPLETE in 132.193 s:
21,214,949 saved ticks, 19 June 2026 00:00:00.138 UTC through 22 September 2026
23:59:58.238 UTC, 189,915,953 compressed payload bytes. Requested the full frozen
23 September 2025–23 September 2026 interval; earlier windows returned no ticks.
All 1,460 page hashes verified; independently opened every array and checked rows
and prices. Zero invalid prices/regressing timestamps/out-of-window rows; 153,971
conflicting same-time quotes, 2,977 adjacent gaps over five seconds, 1,176 empty
pages. Gaps/empty responses are not automatically outages or market closures.
Frozen split counts: train 0, validation 3,103,388, test 18,111,561 ticks, not
independent decisions. ML v1 remains NOT_READY: no automatic date shift, repeat
job, labels, training, model selection or P1 join. Acquisition is now complete.
15 focused history tests passed (0.441 s); 14 preparation tests passed (0.245 s).
Related history suite earlier passed 53 tests (overlaps focused tests); no full
execution-suite rerun. Read-only MT5 connection used; zero orders sent. No demo
restart/settings/allowlist/.env/P1 changes. Both broker example blocks preserved.
Next operational work: Phase 2 observation and finite acceptance/P1 findings.
ML continuation requires an explicit new protocol version using available coverage
before causal labels/outcomes, or a separately chosen eligible source. Do not build
v1 training on an empty train split. No new acquisition/model budget is implied.
P1 next remains Phase 1.3 supervision, then 1.4 assembly/quality.

## P2 Phase 3 preparation — 23 September 2026

Implemented the bounded ML protocol registration and offline metadata inventory;
see [p2_ml_preparation.md](p2_ml_preparation.md) and `p2_ml_protocol.json`.
Real command completed NOT_READY: 17 known P2 metadata files, 29,669 bytes,
7 signal-selected history manifests, 1 stop study, 1 daily audit, 8 quote captures
with unverified selection; 0 verified independent training datasets. Counts are
files, not unique signals. Daily metadata declares 110,269 ticks over 21 September
08:48:13–17:00:32.300436 UTC; tick arrays/outcomes were not opened or verified here.
Independent decision frequency, causal paired episodes, split counts and historical
cost/constraint completeness remain unknown. No new strategy or profitability result.
Frozen broker-only fallback has causal independent setups, fixed dates/costs/splits,
minimum samples, two families and maximum 12 fits; it cannot establish performance
on Telegram-selected trades. Existing provider-data eligibility boundaries remain.
12 focused tests passed in 0.253 seconds; no execution-suite rerun. No broker calls,
downloads, training, orders, .env edits, controller restart or P1 work in this task.
Phase 3 preparation closes NOT_READY; Phase 4 cannot start. Phase 2 observation
continues independently. Next research prerequisite is one bounded independent
Exness calendar acquisition/quality job under frozen limits, then causal dataset
checks if adequate; no automatic acquisition/extension or P1 data/outcome reuse.
P1 next remains Phase 1.3 path/geometry/wait supervision, then 1.4 assembly/quality.

## P2 Phase 2 observation and acceptance page — 23 September 2026

Owner returned editing work to P2. Implemented isolated read-only evidence summary
and optional 60 s watcher: `python -m trading_app.services.p2_demo_acceptance --watch`.
See [p2_demo_acceptance.md](p2_demo_acceptance.md). No execution code/settings,
.env, Telegram channels, MT5 connection or running controller changed/restarted.
Samples record only observed recent healthy heartbeats; no invented overnight
uptime, historical receipt promotion, or blanket whole-day coverage claim.
Report validates engine/native mapping, duplicate tickets, terminal evidence and
cost totals; counts complete CLOSED/CLOSED allocation pairs separately from
pending/open/partial/expired pairs and separates pre-phase broker results.
Status is FAIL, INSUFFICIENT_OBSERVATIONS or READY_FOR_ACCEPTANCE_REVIEW; never
automatic operational PASS, trading approval or profitability. Final gap/lifecycle/
restart/stop evidence still needs Phase 2.2 review at the fixed observation target.
21 focused tests passed 0.833 s. Existing execution suite not rerun: no executor
changed. Real report generated and JSON/HTML inspected: 1 sampled market date,
0 Phase 2 attempts/complete pairs,0 Phase 2 realized USD; legacy -20.47 USD separate.
Two retained live initial signals both have recorded rejection decisions; no
ledger integrity issue detected. No new trade outcome or hypothetical win claimed.
Controller was running with PENDING_V1; one later status sample was quote-stale
while still connected, so not counted healthy. Reporter can start without restart.
The page is data/p2/reports/acceptance/index.html; samples/report are ignored files.
Next remains Phase 2 observation/reconciliation and final acceptance/P1 findings;
no new phase. ML preparation remains separately bounded and can later overlap.
Preserve latest P1 next: Phase 1.3 path/geometry/wait and stop-bounded supervision,
then 1.4 dataset assembly/quality. Do not revert to its already-completed protocol lock.

## Repeated levels/third touch and setup machines delivered — 22 September 2026

See `docs/p1_setup_component.md` for implementation and saved-data evidence.
Six specified families now run independently for LONG/SHORT at k2/k5 on complete
M5/M15/M30/H1. Repeated zone touches require separation/departure; causal line/
zone history is reconstructed at the current checkpoint without rewriting past
rows. Third rejection can trigger before that third peak is confirmed. No
mandatory higher-timeframe agreement. All patterns remain descriptive inputs.

34 new/85 related tests passed. No new model, selected strategy, probability,
P&L or trading approval. Counts of triggers/third-touch snapshots are not trades
and overlap across frames/scales/families. H4/D1 remain unavailable without bound
calendar; unknown-gap resets and longer-frame warmup limitations remain explicit.
Real build/report inspected:999527 candles,313826 complete-frame snapshots,
7531824 states,103346 trigger transitions,0 invariant failures; hashes verified.
All six families have both LONG/SHORT triggers. This establishes runtime coverage,
not a ranking of profitable patterns or evidence of improved accuracy.

Next is Phase1.3 path/geometry/wait and stop-bounded position supervision, followed
by1.4 full assembly, chronology admission and remaining context/quality. The six
finite phases and candidate/revision limits in `p1_delivery_roadmap.md` are
unchanged. No extra capacity-audit stage, P2 changes, Telegram joins, paid data,
sealed outcomes or MT5 runtime access. User-facing commands use activated `python`.

## Graph runtime component delivered; Phase1 still open — 22 September 2026

The agreed finite plan is now in `docs/p1_delivery_roadmap.md` (six phases,
subphases, at most12 initial candidate configurations, one revision round with
at most4 additional configurations, fixed10-active-day shadow review). No model
grid was selected or trained in this task. This records the agreed plan, not a
replacement hypothesis or authorization to open sealed outcomes.

Phase1.1 now has a runnable, source-bound chart feature component: see
`docs/p1_chart_component.md`. Real build:999,527 candles/199,353 broad M5 snapshots,
35 monthly shards, all hashes checked, invariant failures0.24 new/51 related
tests passed; no predictive results. M5 k2 UP51,928/DOWN46,886/MIXED84,019 describe
structures, not returns. H4/D1 lack calendar support; longer-frame warmup is
substantial because unknown gaps reset history. Artifact is explicitly partial,
model_ready=False; raw source is reconstructed history, not recorded arrival parity.

Next: repeated levels, separated touches/third-touch and six LONG/SHORT setup
state machines; then label/geometry/wait/supervision, calendar context and complete
episode fold admission. These complete the same dataset-build step, not a new
capacity/profitability gate. No P1 trading approval, MT5/P2/settings changes,
Telegram joins or sealed outcomes. Broker example blocks remain unchanged.

## P1 development-build protocol completed — 22 September 2026

The graph-first hypothesis now has a source-bound builder specification:
`icmarkets-xauusd-decision-episode-build-v1-20260922-01`.
Details: [p1_decision_episode_build_protocol.md](p1_decision_episode_build_protocol.md).
Frozen: causal pivots/developing turns, repeated zones/third-touch, channels,
breakout/retest and six setup families; both sides at broad M5 checkpoints and
M1 supervision; separate M1/tick fidelity;2-240m targets;20 chronological folds.
1440m targets and unbound event checkpoints are explicitly deferred; D1 historical
context remains allowed. Preserve conservative1440m purge/embargo and sealed outcomes.
This was metadata-only protocol work. No new model metrics, P&L or trading approval.
Next: `BUILD_DECISION_EPISODE_DEVELOPMENT_DATASET`, with synthetic hand-calculation
fixtures followed by the bound development build and quality report. No extra
capacity gate is planned. P2's approved Exness demo observation remains independent;
its data/settings/runtime were not touched and no Telegram training join is allowed.

## Missed-signal diagnosis and quote refresh repair — 22 September 2026

Inspected the running controller, read-only journal/ledger and two bounded broker
history windows. Controller remained CONNECTED_IDLE/DEMO_EXECUTION; both initial
signals were received, no new submission attempted. At14:58:13 Dhaka SELL was
rejected ENTRY_DISTANCE; at19:49:40 BUY was rejected STALE_QUOTE. Original quote
prices/ages were not saved, so exact terminal-cache cause is unproven. Retrieved
history (85 ticks total) had a fresh quote at each decision; both corresponding
entries would exceed the unchanged2.00 distance limit (with buffer:3.813/3.061).
History is NOT original runtime quote evidence or proof that retry would fill.
Repair: execution quotes use approved2s age independent of general recorder300s;
up to10 current-quote re-reads with0.1s waits for staleness only; late snapshot
refresh after account/deal work; signal deadline rechecked before durable intent.
Structured quote age/price/threshold/refresh evidence is saved in source-bound
journal demo_decision. No order-send retry, age/risk relaxation or historical entry.
636 P2 tests passed39.996s, including8 new regressions. Running terminal was left
untouched; owner must Ctrl+C, wait for exit, then run the normal continuous command
ONCE to load this code. Existing pending policy persists. No .env or P1 changes.
Details: [p2_quote_refresh_repair.md](p2_quote_refresh_repair.md).
Next remains Phase2 operational observation/acceptance, not a new roadmap phase.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Native pending demo support — 22 September 2026

Phase 1.2 implemented; see [p2_native_pending.md](p2_native_pending.md).
Fresh explicit BUY/SELL LIMIT instructions can create two protected 0.01-lot
pending orders under the signed PENDING_V1 addendum: near endpoint, one-hour
server expiry (provider expiry can shorten), original SL, TP1/TP2 and existing
risk/loss limits. Unfilled pairs reserve the slot. Eligible replacements and exact
fresh linked CANCEL use durable cancellation intents and broker confirmation;
fills/uncertainty prevent replacement. Partial volumes halt for review, never resize
or resend. Native order/deal evidence supports restart and expired/cancelled records.
Status/account page expose pending policy/count. Existing market consent, anchor,
proof and attempts are preserved. Running processes were not restarted or stopped.
Owner activates with p2_demo_run run --pending-policy PENDING_V1; no .env change.
624 P2 tests passed in 36.310s; final 31 focused pending tests passed in 5.112s.
Real read-only probe at 2026-09-21T20:01:24Z passed both order_check calls (retcode0),
combined hypothetical risk11.00 USD and margin4.34 USD. Orders sent:0.
Saved controller status inspected: STOPPED/READY_TO_START, not active collection.
No new trading P&L or actual pending-fill evidence. Next Phase2: 10 active market
days, target10 reconciled pairs; acceptance PASS/FAIL/INSUFFICIENT, then P1 findings.
No hidden Phase1.3; demonstrated defects would be named repairs. ML remains bounded
Phases3–6; hosting7, multi-user8, live-release9. P1 next step is unchanged:
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Pending-entry replay and policy proposal — 22 September 2026

Phase1/package1 delivered; see [p2_pending_entry_plan.md](p2_pending_entry_plan.md).
Optional pending replay now covers reserved one-pair exposure, near/far range
entry,1h/4h expiry, exact linked cancellation, qualifying unfilled replacement,
activation and original SL/TP chronology. Default market-only execution unchanged.
Current retention10 days: of139 frozen revisions,12 eligible,97 outside window,
30 unavailable; eligible older cohort has no LIMIT. Three21 September LIMITs
replayed with110,269 saved ticks through23:00:32 Dhaka; no new collection/orders.
With first rehearsal skipped: baseline-$34.004 closed; pending-$30.104 closed plus
$4.268 floating, equity improvement$8.168; max drawdown rises48.594 to59.420.
All four pending variants tie in the portfolio. Sample cannot establish best expiry.
597 P2 tests passed39.984s; final16 pending regressions passed0.008s; saved-data command and separate temporary HTTP page
verified10 portfolio/12 independent cases. Existing processes untouched.
Proposal: near endpoint,1h owner timeout, cancel unfilled only for qualifying new
signal or exact linked cancellation; filled exposure is not reversed. Proposal is
not enabled/approved by this change. Next: Phase1/package2 native pending adapter,
ledger/reconciliation and broker feasibility. No .env or P1 change; P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. ML phases remain bounded/later.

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

## Automatic daily report — 21 September 2026

Implemented separate local reporting process; see [p2_automatic_report.md](p2_automatic_report.md).
`python -m trading_app.services.p2_day_report` serves http://127.0.0.1:8766/,
rebuilds every five minutes, refreshes the browser every30s and follows Bangladesh
date rollover. Uses incremental read-only MT5 history plus saved Telegram messages;
no AI usage, trading commands, duplicate Telegram client or execution-process lock.
Source/settings changes, deletion and retention expiry hide outdated derived content.
Reports remain in memory, broker ticks on disk; raw exception text is never displayed.
26 focused tests passed0.756s. Actual temporary HTTP server/chart/JSON check passed;
real MT5 refresh reached110,269 ticks through23:00:32 Dhaka. Same recorded eight
signal paths:4 both-target,3 original-stop,1 unresolved. No new Telegram backfill.
Actual executed result remains distinct from these hypothetical signal outcomes.
No continuous reporter was left running; owner starts it beside the demo terminal.
No .env, trading settings, controller start/stop or P1 change. Next trading work:
pending-entry comparison and supported cancellation/expiry/exposure handling.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Daily signal audit — 21 September 2026

Built a read-only daily portfolio/timeline audit; see [p2_daily_audit.md](p2_daily_audit.md).
Inspected 94 accessible messages, eight initial gold signals (five immediate,
three SELL LIMIT) and 105,394 Exness bid/ask ticks through 22:26:07 Bangladesh time.
Actual recorded result remains one allocation, -$20.47; no order sent in this audit.
Conditional two-allocation replay with first signal skipped for rehearsal:
current rule -$34.004; opposite-only replacement -$34.004; replace on any eligible
new immediate signal -$38.208; overlapping immediate signals -$59.088.
Including the first BUY, current rule is -$74.052. That BUY hit original SL before
TP1/TP2; intervening immediate signals included both a winner and a loser.
Two unsupported SELL LIMIT paths reached both targets; one remains unresolved at
the cutoff. Later signals all SELL; no evidence of provider foreknowledge.
Six signal snapshots are backfilled, so original delivery/revisions are unknown.
Totals assume fills, current margin/specifications and costs described in the audit;
no stop-out simulation, no claim of final-day performance or strategy profitability.
570 P2 tests passed in 29.437s; real read-only tick download, replay and chart checked.
Controller observed STOPPED/READY_TO_START; owner controls startup. No controller,
.env, approval or risk-policy change; no ML training. Keep demo development and
research parallel. Next: verify a real complete pair, then compare pending-entry
handling over the retained broader sample before implementing that capability.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Fill confirmation repaired and closed partial pair recovered — 21 September 2026

Fixed NativeBroker.evidence: when order-ticket history is unavailable/empty,
query a bounded10-minute UTC window around submission and match the EXACT saved
order; then validate opening deal, position history, volume/side/symbol/magic and
protection. Verified position mapping is reused. No nearest-trade matching or
blind order retry. submit retries UNKNOWN evidence reads for0.1/0.2/0.4s only,
and saves initial lookup/error diagnostics plus response deal ticket.

Checked resume now retires a closed one-allocation pair only with flat approved
account, every native attempt CLOSED, and exact one-to-one engine/native mapping.
It retains PARTIAL_PAIR_CLOSED, original attempts, loss budget and duplicate keys;
never submits the missing allocation. Engine reconciliation preserves this reviewed
outcome across restart. Recovery status now includes actual balance/P&L/loss;
halted-start console output explains checked resume instead of generic failure.

Tests:555 P2 tests passed37.444s; after final partial-state persistence adjustment,
9 targeted failure regressions passed0.845s and72 demo tests passed7.778s.
Regressions cover ticket query None/error-2 with large synthetic tickets, two
protected fake fills, delayed history/read-only retries, wrong/duplicate opening
records, missing protection, closed-partial restart, open-partial/missing mappings.
Real read-only resume PASSED15:34:11 UTC: actual saved order verified CLOSED via
ORDER_TIME_WINDOW; balance/equity79.53, realized/loss-20.47/20.47 USD, positions0,
pending0, recovered partial pairs1. Retained rehearsal evidence still valid.
Controller LEFT STOPPED/READY_TO_START; owner alone starts it from VS Code.
No new native order submitted, no .env/approval/lot/risk change. No profitability
or error-free claim. A new real two-allocation execution remains unverified.
Next: owner starts normal continuous run; inspect first eligible actual pair.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## 21 September halt: first actual demo order filled, confirmation failed

Read-only incident analysis: controller halted09:43:36 UTC with FILL_UNCONFIRMED,
then RECONCILIATION_REQUIRED. Native ledger contains one attempt, retcode10009,
order ticket present but evidence UNKNOWN. Actual MT5 inspection confirms demo
account/server; ticket-based history_deals_get returns None/error-2 (invalid
parameters). Bounded same-day history found the matching opening deal; position
history also succeeds. Thus saved UNKNOWN did not mean no fill.
Broker evidence: one0.01-lot SELL filled09:43:36 UTC; closed by original SL at
11:44:20 UTC. Broker profit-20.47 USD, commission/swap/fee0 on these two deals;
current balance/equity79.53, positions0. Second allocation was never submitted.
Controller's saved100 balance was stale. No claim about later missed signal time.
No restart/stop/approval/ledger changes or order calls during investigation.
Fix needed: robust confirmed-order history lookup and terminal rejection/closed
single-leg reconciliation, with offline regressions and actual read-only checks.
Do not clear halt blindly or resend old signal. Owner controls all startup.
This is one actual demo loss, not a conclusion about overall profitability.
P1 next step unchanged. No software tests run for this read-only investigation.

## 21 September 14:49 signal: rehearsal passed, no order

Read-only inspection of retained journal and running status: signal published
08:49:13 UTC (14:49:13 Dhaka), LIVE NEW receipt08:49:16.154360, parsed NEW_SIGNAL.
Check08:49:16.617184 PASSED_REQUEST_CHECKS, blockers empty, orders_sent0.
Decision REHEARSAL_PASSED_REQUEST_CHECKS08:49:16.643536. Existing first-rehearsal
branch deliberately returns without submission; no latency/parser/risk rejection.
Status09:37:25 UTC: CONNECTED_IDLE, DEMO_EXECUTION, fresh proof true, orders enabled,
quote OK, zero attempts/open positions, no error. Next eligible fresh signal may
execute under existing limits. No restart/stop/config/code changes or tests run.
Owner controls startup. No profitability conclusion; P1 next step unchanged.

## Monday startup halt recovered — 21 September 2026

Owner's run command refused P2_DEMO_HALTED. Inspected prior status/error history:
last session failed at2026-09-18 20:06:07 UTC with P2_MT5_IDENTITY_MISMATCH.
The check combines missing account_info and invalid demo/server/currency fields;
old evidence does not establish an account switch versus unavailable information.
Read-only resume actually passed2026-09-20 21:03:19 UTC (Monday03:03 Dhaka):
approved account/consent matched, zero attempts, open/pending positions and loss.
Existing halt cleared through recovery checks; no files manually deleted.
ONE continuous background run started21:03:52 UTC. Status21:04:27 UTC
confirmed CONNECTED_IDLE, heartbeat0.5s, no error, zero attempts; STALE_QUOTE
and fresh rehearsal pending keep orders disabled. No runtime code/settings or
.env changes; no software tests rerun for this operational recovery. Saved status
and actual native reconciliation were checked. Historical trades not replayed.
Use status before starting another instance. Future P2_DEMO_HALTED requires the
checked resume command first; it does not mean the run command is unsupported.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Signal suffix, error history and continuous recovery fixed — 18 September 2026

The 16:33:45 UTC historical signal's extra line was DOUBLE LOTSIZE. Parser 1.3.0
now accepts exactly this reviewed suffix after the known footer and records
provider_size_instruction=DOUBLE_LOTSIZE_OWNER_SIZE_UNCHANGED. Owner-approved
0.01+0.01 lots remain authoritative; unknown/duplicate extra directives reject.
Read-only inspection confirmed PARSED/NEW_SIGNAL; one corrected source-attached
parse saved under process lock. It remains HISTORICAL_BACKFILL and cannot trade.

A second real shutdown at16:56:59 UTC was P2_RECONNECT_LIMIT_REACHED (six failures),
not another proven file lock. The underlying network cause was not retained.
Continuous demo now retries recoverable source errors indefinitely with bounded
backoff (Telegram flood waits honored); successful recovery resets consecutive
attempts/error. Bounded runs retain retry limits. Authentication/access/privacy,
ledger and uncertain execution faults still stop; no blind order retry added.

New content-free error history: data/p2/logs/errors-<PID>.jsonl (per-process,
2MB rotation to .previous.jsonl). Records UTC, operation, source error code,
exception/cause types, code locations, OS/Windows codes and runtime target file
for atomic writes. No exception text, locals, credentials or message bodies.
Append+fsync is independent of status replacement; stderr fallback if log fails.
Status-only PermissionError after bounded retries skips that snapshot; financial
commits still fail. Persistent stale controller status still triggers45s watchdog.

Validation:546 P2 tests passed in36.812s, including approved lots despite sizing
suffix, >5 reconnects, error-file persistence/redaction, status vs ledger failures,
real Windows file lock and existing regression. First test run had one Windows
OSError-subclass expectation failure; corrected test, final full run passed.
Real read-only resume17:06:11 UTC confirmed flat account/zero attempts and loss.
ONE background continuous controller restarted17:06:31 UTC; connected fresh
heartbeat/quote OK, zero orders, waiting for fresh rehearsal. Do not duplicate.
No .env/settings/approval/P1 changes. Tests establish behavior, not profitability.
Next: inspect first fresh rehearsal and later eligible actual demo execution;
review persistent logs if a fault occurs. No live-money/multi-user enablement.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Windows status-write failure fixed; missed message inspected — 18 September 2026

Continuous worker failed15:05:31 UTC (21:05 Dhaka). New diagnostics identified
PermissionError in DemoController.status -> atomic_json -> os.replace; no orders
had been attempted. A brief Windows rename/delete-sharing denial can occur during
status reads/scanning; the exact process holding the file was not identified.
Added bounded retry of atomic replacement only: eight attempts, under1s total,
no target deletion/truncation; permanent/non-permission disk errors still fail.
Diagnostic code paths now use the final trading_app segment; numeric errno and
winerror retained, message text/locals remain excluded. Four dedicated tests passed,
including actual Win32 reader lock; full P2 regression539 passed in34.831s.
Read-only resume confirmed flat bound demo, zero attempts/positions/pending/loss.
Started ONE background continuous worker16:50:09 UTC (22:50 Dhaka). Connected,
fresh heartbeat, quote OK, zero orders/$100, waiting for fresh rehearsal; no expiry.
Do not start a duplicate. Verified seven post-failure retained snapshots recovered
as HISTORICAL_BACKFILL. Post16:33:45 UTC (22:33:45 Dhaka), edited16:33:46, has
reviewed NEW TRADE IDEA heading and known footer but one extra trailing line;
strict parser returns UNPARSED/UNRECOGNIZED_SIGNAL_FOOTER. No original live version
was captured. A16:37:41 reply parses as COMPOUND_UPDATE, not a new order or proof
of broker TP execution. No stale post was traded; parser grammar not broadened.
Next: review the unsupported suffix before any parser extension; continue waiting
for an eligible fresh rehearsal/actual demo pair. No trading settings/.env change.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## P2 operating status — 18 September 2026

Generic startup exception investigated; root cause not established because original
exception details were redacted. Safe type/code-location diagnostics added, twenty
controller tests passed. Actual flat-demo recovery, short run and graceful stop
verified. One continuous background session started14:17:03 UTC, awaiting fresh
rehearsal with no orders at initial inspection. This is operational evidence only;
no historical outcome/model/ML/P1 result changed. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Opposite-signal review — 18 September 2026

Owner asked whether to close/reverse an open pair on a new opposite signal,
implementing only if better. Targeted saved-data analysis: 127/139 retained;
16 adjacent opposite pairs within5h; seven old signals never entered, five
already closed, four still open under $2/60s/original-SL scenario. One replacement
failed entry distance. Three eligible comparisons: switch improved one/worsened
two; hold gross -13.3200 versus switch -7.4930, delta +5.8270 normalized units.
Conditional pair results only, not account dollars or full sequential portfolio;
closure/reentry assumed, unknown commission and account risk/margin not applied.
No basis to declare unconditional reversal better. CURRENT EXECUTION UNCHANGED:
one active pair, original SL/TP; no new close/reverse native call, settings/.env or
approval change. Created local opposite_signals report; privacy/source invalidation
added with two focused passing tests (0.030s). No full regression repeated.
Status inspected STOPPED/READY_TO_START; no session start/stop/order/ML/download.
Next remains first eligible actual demo pair; reversal review adds no demo gate.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
[Full review and commands](p2_opposite_signal_review.md).

## Continuous demo operation implemented — 18 September 2026

Normal `p2_demo_run run` now has NO scheduled expiry; optional --seconds retains
bounded checks. stop/Ctrl+C requests cooperative shutdown; a 45s watchdog/hung
native call or partial/uncertain pair preserves a hard halt. New read-only resume
checks the bound demo account is flat and all attempts reconciled before clearing
a halt; preserves settings, identity, loss anchor and duplicate records. Run must
be started separately. Native permits stay short-lived; stale weekend quotes may
be monitored but cannot authorize entries. Existing 300s publication/10s processing,
$2 deviation, original SL, .01+.01 and all approved risk settings unchanged.
Execution/rejection decisions attach to retained revisions (privacy expiry applies).
Report rebuilds about every15s while running, with continuous mode, fresh/stale
status and order eligibility; browser refresh still required. No auto OS startup.
531 P2 tests passed in28.051s; final16 focused continuous tests in3.637s. Read-only
actual Exness resume/reconciliation succeeded twice (including ready-status check):
zero attempts/positions/pending orders/loss. Old Ctrl+C halt cleared; application
LEFT STOPPED, READY_TO_START. No orders, ML, new historical replay or .env edits.
Next: owner starts continuous session; inspect first eligible actual demo pair and
broker-confirmed closure/costs. Historical findings unchanged. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
[Start/stop/Monday instructions](p2_demo_operator_guide.md).

## Entry-distance comparison completed — 18 September 2026

Implemented and ran flat $2/$3/$4 plus 0.05%/0.10%/0.15% of provider entry
midpoint at the SAME 60-second source-time delay and original SL/TP1/TP2.
127/139 frozen sources retained; 12 unavailable, no replacements or downloads.
Both-target counts: 67/83/93/70/93/94 respectively; SL-before-TP1:
6/10/12/7/12/12. $3 adds 23 entries (16 both targets, four initial SL,
one TP1 then SL, two open); $4 adds 36 (26/six/two/two).
Completed additional gross totals are negative for every alternative; more
entries did not improve this scenario's completed gross result. Unresolved,
earlier target touches and ambiguous prices remain explicit. Not an account
backtest or proof of optimality. 21 focused entry tests passed in 0.584s;
saved JSON/HTML inspected. Demo entry cap remains $2; no orders or .env edits.
Details and commands: [comparison guide](p2_entry_distance_comparison.md).
Next operational milestone remains continuous demo controller/health and first
inspected eligible demo pair. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Delivery-delay and identical-edit correction — 18 September 2026

Owner challenged unsupported ten-second publication cutoff. Fixed audit ran six
additional delays (1/10/30/60/120/300s) on 127 of the frozen 139 sources; 12 are no
longer retained and were not restored. At 60s: 67 TP1/TP2, six SL-before-TP1,
49 fixed-entry-distance rejections and five unsupported/unresolved. Conditional
price-path evidence only, not live receipt distribution/account backtest. Two
30s common-outcome paths have ambiguous fill prices, excluded from exact P&L.
Actual prior two rejection observations were ONE NEW+EDIT signal with identical
parsed instructions, received ~9.88s after publication. Equivalent edits now do
not block or double-count; changed/unparseable instructions still block.
Saved publication allowance corrected to 300s, processing after receipt remains
10s; same lot/SL/risk/spread/entry limits. Five minutes is tested experiment boundary,
not optimal expiry. Guarded unused-account migration preserves approval/binding/
loss anchor; new digest 168d4eab131e67aad7b8e37a0decc3675b67936cba04e57821dde47bfac77896.
Reconnect backlog now stays historical. Full P2 505 passed, followed by focused
50 recorder, 55 demo and seven final delay tests. Saved sources/report/config
inspected. No orders/restart/.env changes. Continuous operation still pending;
next is continuous controller/health and first inspected eligible demo pair.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
[Results, code, limits and commands](p2_entry_delay_correction.md).

## Demo session ended without orders — 18 September 2026

Status inspected at 11:02 UTC: the bounded controller stopped normally at
09:20:12 UTC (15:20 Bangladesh). Two parsed initial-signal observations were
rejected as P2_DEMO_REVISED_SIGNAL; 13 observations were not initial signals.
Fresh rehearsal did not pass, submission attempts/fills were zero, no positions,
and last observed balance/equity were $100. No runtime error. These are counts
of observations, not a verified count of distinct tradable signals. Approval
remains saved; controller is not running. Next: inspect the revised-signal
chronology before deciding whether handling needs refinement, then resume a
bounded session when requested. P1 next step remains unchanged. No tests rerun.

## Approved demo controller and connected run — 18 September 2026

Owner explicitly approved the recorded settings and requested autonomous continuation.
Approval is saved for $100 start, .01+.01 lots, original SL, $50 combined estimated
risk/$100 persistent loss budget, spread .50, entry distance 2, slippage .10,
cost buffer $1, signal age 10s and quote age 2s. No repeat approval is needed for
these values. Native controller/consent/rehearsal/reconciliation now implemented;
first qualifying fresh signal is shadow only, later eligible signals may execute.
494 P2 tests passed. Actual Exness inspection confirmed $100, demo/hedging,
permissions, no exposure. First run hit slightly future quote time; bounded actual
waiting now preserves timestamps and requires nonnegative age (larger skew blocks).
Clean real run 08:17:03–08:18:04 UTC: connected Telegram+MT5, zero initial signals,
zero attempts, $100 unchanged. Signed consent/account binding, empty execution
ledger and generated approved-state HTML inspected. One-hour run started at
08:20:11 UTC (14:20:11 Dhaka), expires 09:20:11 UTC (15:20:11 Dhaka); latest inspected
08:20:28 UTC connected/idle, no attempts, waiting for fresh rehearsal. This is a
snapshot, not a claim of ongoing health; use p2_demo_run status. Do not start a
second writer. No strategy result/ML/live-money trade. P1 next preserved:
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. No .env changes.
Next: fresh rehearsal and first inspected eligible demo pair under saved approval.
[Commands, files, tests and limits](p2_demo_controller.md). Older notices below are historical.

## Native demo adapter implemented, still disarmed - 18 September 2026

Owner settled $100 starting balance and TWO separate 0.01-lot trades (.02 total),
TP1/TP2, original provider SL retained. Dollar risk/loss limits remain unapproved;
saved $50/$100 draft unchanged, so a $30 stop distance would still be rejected.
NativeBroker now implements guarded demo send, durable per-account attempts,
order/position/deal evidence and restart-persistent loss accounting. No submission
CLI/activation issuer yet; only fake-native tests exercised sends. Actual read-only
account inspection failed twice with MT5 connection failure (also outside sandbox).
No orders or new strategy outcomes. Page rebuilt with inspection/cost fields.
Full suite 475 passed; final scoped-inspection integration/regression: 21 native
tests passed. [Details, commands, limitations](p2_native_demo.md).
Next: foreground execution/approval controller, fresh eligible shadow signal,
final loss-limit approval, first inspected demo order. No additional history gate.
P1 next stays LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. No .env changes.

## Owner report page and multi-account intent - 18 September 2026

Built local `p2_account_report` page from saved shadow status and demo proposal.
Four focused tests passed; generated HTML inspected for expected sections and
opened via the app browser request. No broker/Telegram connection or order run.
Actual earnings/costs are unavailable; service charge is unconfigured. Existing
historical findings and P1 next step are unchanged. Settings remain unapproved.
Future product: shared signals, independent user/account execution and private
profit/commission/service-charge reporting. Immediate milestone remains one demo
account. Detailed boundaries: deployment_and_multiuser_plan.md. Commands and page:
[p2_account_report.md](p2_account_report.md). No .env changes.

## Fresh-signal demo rehearsal implemented - 18 September 2026

New p2_demo_shadow foreground workflow links persisted live Telegram revisions to
the existing candidate/risk gates and native Exness two-allocation request checks.
Combined broker margin and modeled SL loss are checked; no native submission.
Decisions remain inside source journal rows for deletion/retention. Backfills,
edits, duplicates, stale signals/quotes and existing exposure cannot pass.
The short real check and test evidence are in [p2_demo_shadow.md](p2_demo_shadow.md).
Next: one fresh eligible signal through this workflow, native demo submission and
persistent broker reconciliation/loss accounting, exact-settings approval, then
first inspected demo order. No additional bulk-history gate, P1 run or ML.
P1 next stays LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

Actual verification: full P2 suite 449 passed; final status fix/regression 33
focused tests passed (18 new total). After MT5 restart, 60s and final 15s connected
runs completed without reconnects. Saved report/journal inspected: 6,875 retained
revisions, zero fresh initial signals/checks/orders. Fresh-signal gate still open.
No foreground collector remains running. Commands need no .env edits.

## Exness real preflight passed - 18 September 2026 local time

Saved report inspected: September 17 22:08:47 UTC, P2_DEMO_PREFLIGHT_READY,
no blockers, fresh XAUUSDm quote and all four hypothetical native order_check
requests passed (BUY/SELL, allocations 1/2). Zero orders sent. This resolves
terminal permissions and stale-quote blockers from the preceding checks; it does
not prove fills or enable execution. Next: native demo adapter/live coordinator,
fresh-signal shadow, exact-settings approval, then first approved demo order.
No runtime changes or tests rerun; last full P2 suite remains 432 passed.
Historical study and P1 next step remain unchanged.

## P2 demo implementation started — 17 September 2026

432 P2 tests pass for execution core/fake failures and read-only preflight. Actual
MT5 connection failed twice; no native order submission/live coordinator exists.
No new market outcome or change to the 139-signal study. Owner accepts the
recognized subset for controlled demo; no extra bulk-history gate. Next is native
integration, fresh shadow and approved settings. [Guide](p2_demo_core.md).
P1 next stays LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; no P1/ML run.

## P2 fixed Exness historical comparison — 17 September 2026

The recognized-format cohort has 139 initial signals, selected before prices.
655 Exness batches were saved; paired stop-policy comparison and timing reports
are implemented. 417 P2 tests pass. See [results/limits](p2_stop_study.md); this
is conditional historical evidence, not original live receipts or account profit.
No ML or P1 rerun. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
Final 99 usable completed pairs favor original SL in gross price units; 12 moved
stops missed later TP2, nine original stops occurred before TP1. Proposed demo
policy: keep original SL. Stage 3 execution/settings/shadow approval remains.

## P2 Stage 1 access complete — 16 September 2026

3,000 verified Exness ticks at June 19/August 17/September 15 establish sampled
history access. They do not establish full coverage or signal profitability.
406 P2 tests pass; timestamp conflicts remain explicit. Next: fixed Stage 2
original-SL/moved-SL comparison, then Stage 3 demo execution. No ML/P1 rerun.
[Evidence](p2_exness_history.md). P1 next unchanged:
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Exness Stage 1 progress — 16 September 2026

Actual Exness paired capture passed with 15 distinct quotes; 399 P2 tests pass.
History request timed out: three-month coverage remains unverified. Telegram
inventory: 846 messages/850 backfill revisions, Sep 4–16 publications, not signal
counts. No new strategy outcome. Resolve bounded history retrieval for the fixed
SL comparison, then verified demo execution. [Evidence](p2_exness_setup.md).
P1 unchanged: LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## P2 priority change — 16 September 2026

Follow [p2_plan.md](p2_plan.md): Exness connection/history, one fixed <=3-month,
<=500-signal comparison, then verified demo execution and first approved order.
Compare original SL retained after TP1 against moving the remainder to actual
entry, holding other assumptions constant. Distinguish original-SL failures from
self-imposed moved-stop exits; no new results claimed. No ML/P1 work or profitability
requirement is added to this bounded path. Prior ICMarkets findings cannot certify
Exness performance. This update is documentation only; P1's next step remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## P2 quote readiness — 15 September 2026

389 tests pass for quote-readiness reporting and stop-on-bad-quotes rotation.
MT5 connection timeout blocked the new short capture; prior saved segment has
three quotes about 52 minutes old. No new strategy result. Restore connectivity,
verify fresh quotes, finish shadow settings, then forward collection. No ML/P1 run;
P1 next stays LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.
[Commands and evidence](p2_capture_loop.md).

## P2 operational update — 15 September 2026

Automatic bounded capture rotation and explicit resume now pass 384 P2 tests.
Real paired smoke produced six stale snapshots across two segments, excluded
from shadow quotes; no new strategy evidence or change to historical findings.
Next: fresh short capture, explicit shadow assumptions, then an extended forward
trial and combined receipt-based evaluation. Rotation gaps must remain visible.
Details: [p2_capture_loop.md](p2_capture_loop.md). P1 was not run; its next step
remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. Historical-context
research remains parallel; no automatic Telegram-derived ML/P1 training join.

## P2 receipt-based market-entry integration — 15 September 2026

Prospective captured-live-data replay now accepts explicit market-on-availability
with a slipped-fill distance cap; receipt+latency, freshness, spread, cancellation,
broker geometry and combined-risk checks remain. Rejection never waits for a better
quote. Legacy plans keep strict-zone; new fields freeze in the pre-capture binding.
378 P2 tests passed (nine new). Actual local scenario check found the same nine
unset operating values; file unchanged. No new market outcome, connection, orders,
ML, P1 run or .env edit. Continuous capture/inline decisions are not implemented.
Guide, exact already-run and future commands, files and limits:
[p2_shadow_market_entry.md](p2_shadow_market_entry.md).
Next: explicit settings plus capture rotation/recovery, then extended local shadow.
Historical-context research remains parallel. P1 next stays
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.


## Latest P2 bounded market-entry comparison (15 September 2026)

Implemented historical market-on-availability and compare-market with mandatory,
repeatable max-entry-deviation-price-units. One first actionable quote attempt;
BUY ask/SELL bid plus declared slippage, absolute distance from entry zone on both
sides, terminal rejection if beyond cap. No waiting for a nicer price. Existing
exact-touch policies remain; same-timestamp alternatives and SL/TP rules retained.
Owner delegated exploratory cap selection; compared 1.00 and 2.00, not live defaults.
Reused Sep 9 five-signal run 20260913T150809Z-2ce3bb73, fixed windows/delay/slippage.
Strict: zero entries. Touch benchmark: two both-TP, two open, one no entry. Cap 1:
one both-TP, one open, three rejected. Cap 2: two both-TP, one TP1-then-SL, two open.
New stop on 17:00:58 BUY: entry +2.014s, TP1 +77.913s, SL-to-entry +78.951s,
STOP +105.563s; later TP2 +284.569s is uncredited. No SL before TP1 observed here.
This qualifies earlier no-stop findings; it is not a full losing signal before
fees (TP1 gained 2.25 price units; remaining leg lost .10). Account net unknown.
Three completed cap-2 paths are NOT three both-target completions. Same historical
signals, no new independent sample. Two old-policy benchmark counts reproduced.
369 P2 tests passed in 18.232s (ten new). Offline replay/build/check succeeded;
saved JSON/HTML/five PNGs inspected, new stopped case visually checked. No MT5 or
Telegram connection/download, new dollar calculation, orders, ML, P1 run or .env
changes. Current signal_paths shows scenario 4, cap 2, without a money section.
Guide with exact commands, tests, interpretation, changed functions and limits:
[p2_market_entry.md](p2_market_entry.md). No optimal/live cap has been selected.
Next: prospective shadow integration of explicit bounded entry policy and complete
operating settings, then continuous capture/recovery trial. Historical pre-signal
context research proceeds alongside that operational milestone, with no automatic
Telegram-derived P1 training join. P1 next stays
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. Shared dirty work preserved.


## Latest P2 September 9 sample and entry explanation (13 September 2026)

Evaluated all six recognized September 9 initial signals in five-plus-one batches,
keeping 5-minute pre/115-minute post windows, archive bid/ask, 1s delay and .10
adverse slippage. A=20260913T150809Z-2ce3bb73 (five); B=20260913T151031Z-7988b630
(one, skip 5). 720 pages, 384048 raw rows, 345917 globally unique timestamp/bid/ask
tuples across overlapping windows. Both-policy replays and chart/money checks ran.
Touch-market: two TP1/TP2 completions, three open at cutoff, one no-entry, zero
stops. Two completed paths subtotal $17.20 gross / $16.92 published Raw commission
only at .01 lot EACH leg; whole-day and account net unknown. Three morning signals
overlap the original five-hour study, which documented later completion: do not
count them twice or call shorter-window unknowns losses. Three afternoon signals
are additional publications. The 17:00:58 BUY has no exact 4409 ask touch among
43763 post-edit-plus-delay quotes despite range 4405.20–4421.60. Entry semantics
matter; price bracketing is not proof of a recorded touch or an execution.
Implemented entry_quote_summary and human-readable report explanation, version
1.2.0. Quotes use BUY ask/SELL bid, scenario widening and edit+latency. Full-window
counts do not imply permission after cancel/expiry/exit. Five new tests; 359 P2
tests passed in 15.880s. Agent inspected saved JSON/HTML and all six PNGs; three
charts visually checked. Latest verified managed report holds A's five cases;
B's earlier chart was checked then replaced; no combined six-case HTML yet.
History latest pointer remains B: use explicit run IDs. Raw pages are preserved.
Full chronology, overlap, files, exact already-run/view/rebuild/test commands:
[p2_september09_evidence.md](p2_september09_evidence.md).
Next: explicit bounded market-on-availability entry-policy comparison on the same
sample, preserving this exact-touch benchmark, then prospective receipt shadow.
No orders, new Telegram collection, deal search, ML, P1 run, .env or dependency
changes. P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.


## Latest P2 date-selected evidence (13 September 2026)

Implemented UTC publication-date selection, persisted through resume/extension,
replay and charts; eight new tests, 354 P2 tests passed in 22.285s. Evaluated ALL
five retained initial signals dated September 10 (four SELL, one BUY), fixed
5-minute pre/115-minute post windows, 1s delay, 0.10 adverse slippage. Real run
20260913T135915Z-df01da8f: 600 pages, 488981 raw rows, 488962 globally unique
source-time/bid/ask tuples across five separate two-hour windows. Actual retrieval
September 13 13:59:17.398614–14:01:08.924129 UTC. This adds a different date.
Touch-market: five TP1/TP2 completions, zero stop exits; TP2 54.418–3494.424s after
publication. Three stop amendments; two TP2 exits occurred before an amendment.
Strict-zone: five slipped entry rejections, not losses. Same illustrative .01 lot
EACH leg (.02 total/signal): $43 gross / $42.30 published Raw commission-only;
actual account net unknown. All messages are backfill, not live entry receipts.
Agent ran download/resume, offline replay, read-only money/chart build and offline
check; saved_report_verified=true. Actual JSON/HTML and five PNGs inspected; BUY
case 5 and SELL case 3 visually checked. Software tests are not trading evidence.
Exact results, timestamps, changed functions, commands already run, viewing/test
commands and failure meanings: [p2_date_cohort.md](p2_date_cohort.md).
Managed signal_paths now shows this run; earlier derived charts are replaced,
raw pages preserved. New source data can still invalidate source-bound runs.
No orders, ML, P1 rerun, deal search, new Telegram collection or .env edits.
Next: September 9 fixed-window evidence, all six signals in bounded five-plus-one
batches, then explicit-policy live receipt shadow comparison. No demo execution.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.


## Latest P2 expanded real signal evidence (13 September 2026)

Priority shifted to more actual signal/price evidence following the owner's feedback.
Downloaded/evaluated five newer SELL signals from 11 September 14:16:10–14:52:12 UTC,
selected by recency before outcomes, with fixed 5-minute pre/115-minute post windows.
Run 20260913T131639Z-63269a25: 600 pages, 550651 raw rows; 148792 unique timestamp/
bid/ask tuples across overlapping windows, spanning 14:11:10–16:47:12 UTC that day.
Touch-market, 1s delay, 0.10 adverse slippage: all five entry -> TP1 -> SL-to-entry
-> TP2. TP1 120.608–1501.258s; TP2 129.278–1561.610s after publication. No stops.
Strict-zone comparison: five quote touches but no entries due to slippage outside
allowed entry geometry; policy rejections, not losses. Both results retained.
Read-only broker money at 0.01 lot EACH leg (0.02 total/signal): $43 gross and
$42.30 Raw published commission-only total; actual net unknown. Five correlated
SELL messages from one afternoon, not independent regimes or a general win rate.
Code: corrected multi-signal row budget within existing 1.25M absolute ceiling;
added persisted elapsed-time summaries and all-signal HTML overview. 346 tests
passed in 21.091s (five new). Initial run hit old ceiling after 274 pages; same
selection/horizon resumed with 326 new pages. No outcome-based horizon extension.
Agent ran real download, offline two-policy replay, money/chart build and offline
check; actual JSON/HTML/all five PNGs verified, cases 1/2 visually inspected.
Full chronology, exact commands, files and interpretation:
[p2_expanded_signal_evidence.md](p2_expanded_signal_evidence.md).
No new Telegram collection, orders, deal searches, ML, P1 runs or .env changes.
Next prioritize fixed-cohort evidence on other dates, then actual live receipt
shadow comparisons with an explicit entry policy. Rotation is a supporting task.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

## Latest P2 multi-capture continuity (13 September 2026)

Implemented BUILD_P2_MULTI_CAPTURE_CONTINUITY: repeated --run-id selects an
ordered series; full retained-input replay carries TP1/TP2/SL/pending operations
and existing risk reservations across runs without re-entering a signal. Frozen
settings and broker facts must match; missing windows/gaps remain explicit.
341 P2 tests passed in 19.398s, including 15 new chronology/privacy/bounds tests.
Agent ran build/check on saved runs 20260909T173019Z-78f0b0f6 and
20260912T035949Z-4426957a; saved JSON/HTML and raw/combined hashes inspected.
346 snapshots across only 90.01156 recorded seconds; 210516.426906 seconds of
unrecorded downtime between them. 47 historical signals excluded, zero live
signals/outcomes, stale second run, unknown dollars. No new market evidence.
No new connection, orders, history queries, ML, P1 runs or .env changes. Guide:
[p2_capture_series.md](p2_capture_series.md). Same managed live_shadow output
now holds this series; raw data and unrelated dirty work remain preserved.
Existing risk-reservation behavior was confirmed and its field documentation
corrected; full account equity/margin/execution policy is still not implemented.
Operational next: explicit settings and fresh paired captures. Next code:
automatic bounded capture rotation in one foreground paired collector, then
account-margin/equity checks. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. No demo execution approved.

## Latest P2 settings fixed before capture (12 September 2026)

Implemented BUILD_P2_PRE_CAPTURE_SCENARIO_BINDING: explicit local draft/check,
paired recorder --scenario, settings snapshot fsynced in START before quotes,
provider/current symbol-fact checks and automatic snapshot reuse in reports.
Later draft edits cannot rewrite a capture; report overrides are rejected.
326 P2 tests passed in 12.635s (14 new tests). Agent created/reopened the actual
ignored shadow_scenario.json from the saved measured broker facts; nine explicit
risk/lot/cost/timing choices remain null. This is an incomplete draft, not an
approved scenario or a precommit. No new connection, prices, orders or ML.
Rebuilt/checked existing run 20260912T035949Z-4426957a successfully: 47 historical
initial signals excluded, zero live signals/outcomes, stale quotes and unknown
money. That old capture remains scenario_precommitted=false. No new market result.
Guide with every field/function, exact commands and failures: [p2_scenario.md](p2_scenario.md).
.env/example and both broker blocks unchanged. Pre-existing P1/dirty work preserved.
Next operationally: complete settings and collect fresh paired data. Next code:
multi-capture continuity for open allocations, followed by portfolio exposure/
margin and approved risk policy. No demo execution approval. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; no sealed outcomes opened.

## Latest P2 live-capture shadow reporting (12 September 2026)

Implemented BUILD_P2_CAPTURE_BOUND_LIVE_SHADOW_REPORT: verified capture-window
selection of original live first receipts, optional explicit receipt replay,
source/capture/scenario-bound JSON/HTML and separate TP1/TP2/TOTAL lot labels.
312 P2 tests passed in 12.357s (ten new tests). Real paired 30-second run
20260912T035949Z-4426957a finished 03:59:55-04:00:25 UTC: 116 stale snapshots,
zero replay-ready quotes; 197 backfill revisions, zero live revisions in window.
First quote source was Friday 11 September 20:56:57 UTC. New report build/check
both verified successfully: all 47 recognized historical signals excluded from
live selection; zero selected live signals/outcomes and null dollar results.
No win/loss conclusion, orders, trade-history queries, ML, P1 runs or config changes.
Actual JSON/HTML/hash chain/timestamps inspected; clients STOPPED. New observations
invalidated the prior historical derived chart via its existing source rules;
prior five-signal findings remain documented, not overturned. Unrelated work kept.
Guide/functions/commands/limits: [p2_live_report.md](p2_live_report.md).
Scenario choices are NOT precommitted; no full real-data risk/timing scenario was
supplied. Next agree/save explicit settings before longer fresh-price collection,
then multi-capture continuity and portfolio exposure/margin/risk controls. P1 next
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL is unchanged.

## Latest P2 money attached to historical signals (12 September 2026)

Implemented BUILD_P2_REPLAY_MONEY_REPORT, the historical slice of the planned
replay/shadow binding. Existing source-bound HTML/JSON now accepts explicit lots
and values simulated leg exits with read-only current ICMarkets broker calls.
302 P2 tests passed in 11.854s (nine new tests). Real build on the same five-signal
run 20260910T103112Z-598a3155 scenario 4 at 0.01 lot per allocation succeeded.
All five still complete TP1/TP2: $8.60 gross / $8.46 after Raw published commission
alone each; $43.00 / $42.30 total. Standard commission-only total $43.00. No actual
account net, tariff confirmation or risk-budget approval. Original-SL gross-loss
diagnostics range $46.20-$54.20, excluding additional adverse SL fill/gaps.
Agent reopened JSON and verified all legs, five HTML money tables and five PNGs.
Money is in the existing managed report so source deletion/expiry/replay changes
invalidate it. Ambiguous/partial totals remain unknown; later target touches never
resurrect a stopped allocation. No deal history, new signals/prices, orders or ML.
Details, commands and limits: [p2_replay_money.md](p2_replay_money.md).
.env/example and dependencies unchanged, both broker blocks preserved. P1 next
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL unchanged; pre-existing work kept.
Remaining next: prospective paired shadow money reporting and portfolio exposure,
margin reserve and explicit risk-policy integration. This is not yet completed.

## Latest P2 published tariffs and broker feasibility (11 September 2026)

Implemented BUILD_P2_BROKER_LOT_RISK_FEASIBILITY: explicit two-allocation
hypothetical geometry, lot/tick/min-distance checks, read-only MT5 profit/margin
calculations and conditional published Standard/Raw tariff comparison. No orders.
Owner thinks account may be Raw Spread but is unsure; .env says STANDARD, so
confirmed_pricing_type remains null. No more deal-history search for missed signals.
Agent ran a real hypothetical BUY calculation and saved-file check successfully;
293 P2 tests passed in 10.290s (11 new tests). Two 0.01-lot allocations, entry 3000,
SL 2990, TP1 3005, TP2 3010: $20 gross SL exposure, $15 gross TP proceeds and $6
standalone margin estimate. Raw published/prorated commission $0.14 total before
broker rounding/other costs. HEDGING mode observed; pricing tier still unconfirmed.
No declared risk budget; no execution approval, signal replay change or new sample.
Full functions, commands actually run, saved findings and limits:
[p2_broker_feasibility.md](p2_broker_feasibility.md). .env unchanged; example only
adds clarifying comments and preserves both broker blocks. No ML/P1 reruns/orders.
Next P2 BIND_P2_BROKER_FEASIBILITY_TO_REPLAY_AND_SHADOW, including source/privacy
binding and remaining exposure/margin/risk inputs. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. Existing dirty work preserved.

## Latest P2 account cost evidence (10 September 2026)

Implemented BUILD_P2_ACCOUNT_COST_EVIDENCE: bounded read-only ICMarkets demo
history, sanitized commission/fee/swap observations, entry-type summaries and
atomic verified snapshot. 282 P2 tests passed in 11.919s (15 new tests).
Agent ran seven-day and then 31-day real queries with the existing explicit P2
terminal/server overrides. Both succeeded with zero deals. Latest requested
window: 10 August 2026 17:55:10 UTC to 10 September 2026 17:55:10 UTC;
31 successful empty pages. This is an account-history query, not new signal/price
coverage. Reopened JSON, verified checksums/summary/specification and no identifiers.
Current contract size 100; min/step 0.01; maximum 100; zero reported stop/freeze
levels. These do not establish actual order acceptance or an approved lot size.
Actual fees remain unknown, not zero; five prior TP1/TP2 paths are unchanged.
No orders, ML, P1 runs or .env/example changes. Existing dirty work preserved.
Details, functions, commands actually run, failures and limits: [p2_account_costs.md](p2_account_costs.md).
Next P2: BUILD_P2_BROKER_LOT_RISK_FEASIBILITY, then prospective paired shadow.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

Latest P2, 10 September: automatic signal-path report implemented; 267 tests pass.
Real build/check independently reproduced the same five completed TP1/TP2 paths,
with timestamp ledger, charts and source-bound report invalidation. No new price
sample, actual execution or profitability finding. Full evidence/commands:
p2_signal_report.md. Next BUILD_P2_ACCOUNT_COST_EVIDENCE, then broker/risk/lot
binding and prospective shadow. The six-month research plan remains separate;
no Telegram-derived training/P1 join. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. No .env changes or P1 reruns.

Owner's separate long-term proposal is now documented in
[p1_p2_six_month_research_plan.md](p1_p2_six_month_research_plan.md): at least six
months of chronological evidence toward an independent gold model, with explicit
data provenance, permitted-use boundaries and later evaluation. This is a proposed
program, not a collection/training launch. Immediate P2 next stays
BUILD_P2_AUTOMATED_SIGNAL_PATH_REPORT; P1 next stays
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. No new code/tests/data this turn.

Latest P2 clarification, 10 September: verified and plotted five saved signal
paths; all show entry -> TP1 -> moved SL -> TP2. Positive gross sample results do
not establish account profitability; full initial-SL payoff asymmetry is recorded
in p2_chronology_review.md. User prioritizes timestamped path/SL/TP visual analysis;
TP3/4 later. Next: BUILD_P2_AUTOMATED_SIGNAL_PATH_REPORT with privacy invalidation,
then actual cost evidence and prospective shadow. No Telegram-derived AI/ML/P1
training join; premium onboarding reuses code but requires its own profile/evidence.
No new runtime code or suite run; previous 251 tests remain. P1 next unchanged:
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

Latest P2, 10 September: same five-signal history extended to five hours in a
new bounded/resumable run; strict-zone vs touch-market entry policies now explicit.
251 tests pass. Real 1525-page/535466-quote dataset independently verified, with
175 original pages preserved byte-for-byte. All five show initial entry/TP1/TP2
observations; gaps/ambiguities and incomplete historical evidence remain explicit.
Managed touch-market replay with 0.10 extra slippage completes TP1/TP2 for all
five; net remains unknown. Empty pages are outside the simulated holding periods.
Full managed results, commands and limits: p2_extended_history.md. The horizon
was chosen after observing later claims; this is exploratory, not untouched
profitability evidence. Next cost evidence/broker mechanics/prospective coverage.
P1 next LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; no ML/orders/P1 rerun.

Latest P2, 10 September: chronological batch offsets and bounded cost-scenario
comparison implemented; 241 tests pass. Five more signals downloaded and eight
archive scenarios inspected: four paths still open after 30 minutes, one no-entry
at zero extra slippage. Linked target claims on four occur 38-244 minutes after
publication; outside our window, not price-verified. Single-price entries explain
why the unchanged strict fill-zone policy rejects positive slippage. No loss or
profitability conclusion. Next: longer bounded coverage, explicit entry semantics,
measured account costs and broker/risk rules. Full evidence: p2_sensitivity.md.
No P1 runs/ML/orders; P1 next LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

Latest P2, 10 September: managed historical source-time replay implemented and
233 tests passed. Two equal allocations, delayed entry stop after TP1, provider
updates, explicit spread/latency/slippage/cost choices and timestamp alternatives.
Actual 3-signal sample with 1-second delay/zero extra slippage: both archive and
reference-widened scenarios complete TP1/TP2 for 2 signals; 1 lacks entry. Gross
9.0 equal-weight price units summed across completed cases, not dollars; unknown
fees mean net remains null. This small conditional sample is not verified trading
performance. Full evidence p2_historical_replay.md. Next costs/broader coverage/
sensitivity and historical broker mechanics. P1 unchanged; next
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL. No model approval/ML/orders.

Latest P2 result, 10 September: bounded history review implemented, 210 tests pass.
Real latest-three-signal run saved 105 pages/74,383 ticks. All 3 now have preceding
context (2 UP/1 DOWN); 2 show entry then TP1/TP2 observations before any later
initial SL; 1 has no observed entry in 30 minutes, not a loss. No provider win rate.
Reference minute: 172 timestamps/midpoints match live data, but live bid is 0.05
lower and ask 0.05 higher than archive. Do not equate archive outcomes to account
execution or assume the difference held historically. No adjustment/cost invented.
Next: evidence-bounded spread/cost scenarios and update-aware historical two-leg
reconstruction, then wider coverage. Full evidence/commands: p2_history.md.
No P1 research/outcomes/ML/orders touched. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

Latest P2, 10 September: descriptive pre-publication quote context implemented:
direction/range/sampled volatility/spread/path efficiency and causally confirmed
local extrema. Not P1 graph/setup semantics or an automatic signal-selection rule.
190 software tests pass; real saved report examines 30 historical signals/173
quotes, all with no matching pre-signal prices. Linked TP1 and TP2 claims each
exist on 22 signals; these are channel claims, not independently verified hits.
No win rate or P&L measured; unknown coverage is not treated as losses. Next is
matching bounded broker history or longer prospective overlap, then broader
context/TP chronology and pending explicit costs. See p2_context.md for evidence,
commands and limits. No ML/P1 training join, P1 data/outcome access or orders.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

Latest owner refinement (9 September 2026): extend the pending capture-bound
cost/scenario replay with deterministic analysis of market movement preceding
each signal. Explain TP1/TP2/SL chronology and distinguish software/input/coverage
problems from simulated losses; unknown cases are neither wins nor losses.
Do not automatically reject the provider or add context filters before evaluating
its baseline, and do not force positive results. Separately labelled historical
reconstruction remains possible with suitable broker data, without fresh-order
eligibility or invented original receipts. Details: p2_plan.md, "Owner refinement".
ML remains conditional future research under the existing independent/licensed
data boundary; no Telegram-derived training or P1 join. This turn is documentation
only: no new code, tests, collection or measured hit rate. Existing commands and
171-test result are unchanged. P1 next remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

Latest P2 result (9 September 2026, 23:32 Asia/Dhaka): bounded paired Telegram and
read-only ICMarkets quote collection implemented; 171 P2 tests pass. After the
owner fixed Windows Time, agent ran and inspected a clean minute: 230 snapshots,
173 distinct quotes, 57 duplicates, spread 0.17-0.19, ages 0.170-0.423 seconds.
No live signal revision in that clean interval. Saved-journal audit excludes all
30 historical signals, with no P&L measured. Earlier clock-invalid runs preserved;
27 journal keys are unavailable-or-deleted with unknown deletion time, not proven
ID-gap deletions. Full evidence/commands: p2_quote_capture.md and p2_handoff.md.
Next P2: COMPLETE_P2_CAPTURE_BOUND_COST_SCENARIO_AND_REPLAY, with actual cost
evidence, declared assumptions and enough new signal/quote overlap. Software
checks and sampled spreads do not establish provider profitability. No ML/orders.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; its graph/setup,
causal swings, repeated levels/third-touch, channels, breakout/retest, independent
LONG/SHORT and dynamic lifecycle plan are preserved. No P1 research rerun or
sealed outcomes opened. Earlier P2 statuses below are historical.

Latest 9 September P2: offline bid/ask replay slice implemented, 151 P2 tests
passed (3.548s). Invented two-allocation cost accounting reconciles to 27.46 USD;
this is not a strategy result. Agent ran and inspected actual saved replay:
12 historical signals excluded as not fresh, zero quote inputs, no measured P&L.
Source hashes/references/cursor preserved; derived replay shares source privacy
invalidation. No P1 data/outcomes, MT5, ML, deployment or orders opened/run.
Full instructions: p2_shadow_replay.md. Next P2:
BUILD_P2_PAIRED_READ_ONLY_QUOTE_CAPTURE plus measured scenario assumptions.
P1 next remains LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; no approved model.
Older price-replay-pending notices are historical.

9 September latest P2 result: causal provider lifecycle implemented; 110 software
tests pass. Agent replayed 200 saved historical revisions, linking 9 updates to
12 signals. TP claims and symbolic actual-entry stop requests remain provider
instructions, not verified broker outcomes. Ambiguous/unlinked messages retain
reasons. Durable source/reference/chronology checks pass and repeat writes zero.
No new collection, P1 artifact/outcome opening, MT5, ML or orders. Next P2:
BUILD_P2_BID_ASK_SHADOW_REPLAY with bid/ask availability/costs and unresolved cases
visible. Profitability remains unknown. P1 next stays
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

Latest 8 September P2 correction: explicit owner-requested review of representative
signal bodies enabled exact heading/footer and SL @ support. Parser 1.1.0 extracts
12 distinct saved signals; one SELL has SL below entry and is rejected. 83 software
tests pass, repeat writes zero, three saved outputs checked against sources.
This is sample extraction evidence, not full-channel accuracy/profitability.
No runtime LLM/parser fallback, ML training, P1 join, MT5 or orders. Next P2:
BUILD_P2_CAUSAL_SIGNAL_LIFECYCLE_AND_UPDATE_PARSING. P1 next/state unchanged.

8 September later P2 structural finding: local deterministic inspection of 200
saved revisions found 13 supported headers below the first line and none on the
first line, explaining a concrete failure of the current grammar. Thirteen also
have direction/gold/SL/target markers; this is not verified signal accuracy or
performance. No raw Telegram content reached the model. Safe heading/boundary
handling is next; no runtime/test changes or P1 work in this inspection.

8 September latest P2 parser: strict explicit-field parsing and source-attached
results implemented; 80 P2 tests pass and 16 invented selftest cases match expected
classifications. Actual saved-data pass accepted zero of 200 historical revisions:
60 unsupported formats, 39 media without usable text, 101 no supported instruction
pattern. This measures coverage, not accuracy, verified irrelevance or profitability.
Independent saved-file verification preserved source hashes, cursor and execution
disabled flags. Next: synthetic-fixture grammar coverage before causal lifecycle
and broker-price shadow. No Telegram content entered model context/P1 datasets.
No collector/MT5/ML/orders were run. P1 remains untouched with next step
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL; no sealed outcomes reopened.

8 September latest P2 evidence: owner login/history followed by agent-operated
60-second Telegram connection succeeded. 200 historical revisions persisted;
separate locked replay verified checkpoint and separate source/receipt metadata.
No new live event arrived. 55 offline tests passed; this establishes bounded
recorder operation, not signal quality, strategy performance or complete history.
Next P2 build is deterministic parsing with synthetic fixtures and no LLM fallback.
No raw Telegram content was exposed to the agent, joined to P1 or used for ML.
No ongoing collector remains. P1 was untouched and its next step remains
LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL.

8 September later owner evidence: Telegram channel discovery succeeded and showed
the selected FXTradingVision target. This is authenticated metadata-access evidence
only, not a signal-quality or trading result. Next P2 action is configure the
selected ID/remaining recording settings locally, then one-page history smoke.
No P1 work, source/outcome inspection or model conclusion changed.

8 September P2-only update: authentication/discovery now need API ID/hash only;
recording still requires channel/retention/review configuration. Owner selected
FXTradingVision's public link, with numeric ID/access unverified. 55 offline P2
tests passed. Next is owner-local login/discovery; no P1 rerun, model or trading
result changed. P1 next stays `LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL`.

## Current P1/P2 coordination (7 September 2026)

P2's local recorder is now implemented/offline verified with Telethon 1.44.0:
allowlisted history/live observations, revisions, durable raw-file checkpoints,
privacy handling, reconnect and health/status. 51 P2 tests passed and the
synthetic recorder selftest measured 1,000 revisions in ten durable commits.
These are software checks, not provider win rate, P&L or strategy evidence.
No real Telegram/MT5 connection, P1 rerun or sealed outcome read occurred.

Next P2 operator step: privately authenticate/configure one channel and inspect
one-page history plus 60-second capture. Next implementation after evidence:
deterministic provider parsing. See `p2_handoff.md` and `p2_recorder.md`.
No Telegram-derived ML/LLM use or automatic P1 dataset join is enabled.

P1 is preserved: source-capacity pass and August graph/setup refinements below,
independent LONG/SHORT and dynamic lifecycle; no model approved for trading.
Its next remains `LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL`. P1 profitability
is not a prerequisite for constructing the separate P2 recorder or parser.

## Historical coordination (6 September 2026; scaffold status superseded above)

P1 is the graph-first research plan refined in the August sections below, with
no model approved for trading. Its saved next implementation remains
`LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL`; P2 does not replace it.
The owner wants practical experimental builds and diagnostic results, without
production profitability thresholds blocking each preliminary component.

P2 is a separate subsystem/chat in this repository: Telegram observations,
deterministic signal parsing, broker-price shadow comparison, and later approved
demo execution. Its offline scaffold is present. Next: build the local read-only
recorder. Read `p2_plan.md` and `p2_handoff.md`; no Telegram ML training or automatic
join into P1 datasets is authorized. Future combined policies need their own
terms review and comparison; agreement alone is not evidence of reliability.
No P1 source outcomes or model artifacts were opened for this scaffold.

Status date: 17 July 2026

This document is the plain-language operating plan for XAUUSD research. The
authoritative engineering specification remains `trading_system_blueprint.tex`.
If this plan and the blueprint ever disagree, the blueprint controls.

## Decision summary

The project is not skipping the idea of mean reversion. It is correcting how
that idea is tested.

The five one-hour ICMarkets sessions from 22-26 June were sufficient to test the
recorder, UTC normalization, immutable storage, baseline generator, simulator,
cost accounting, and walk-forward code. They were not sufficient to establish
that any trading rule works.

The existing mean-reversion result therefore has this status:

```text
ENGINEERING SMOKE TEST ONLY - NOT A VALIDATED STRATEGY
```

The narrow prospective protocol
`icmarkets-mean-reversion-prospective-01` is retired as a strategy-promotion
gate. Do not collect 1, 2, 3, and 6 July specifically for that protocol, and do
not run its prospective evaluator. Its immutable protocol and the valid 30 June
data remain stored as an audit record.

## What is retained

- ICMarkets Demo remains the primary XAUUSD research broker.
- The read-only MT5 collector, immutable history format, quality reports, and
  event-driven bid/ask simulator remain useful.
- `NO_TRADE`, trend, mean-reversion, and breakout remain comparison baselines.
- Mean-reversion measurements remain candidate input features for trained
  models, including distance from a rolling mean and range/volatility state.
- No order execution, demo trading, or live trading is authorized.

## What is being retired

- Five isolated one-hour windows are not used to select or approve a strategy.
- The positive aggregate mean-reversion result from those windows is not treated
  as evidence of profitability.
- The June 30-July 6 narrow holdout is not a prerequisite for continuing the
  project.
- No rule will be promoted because it performed well over five hours or five
  days.

Retiring the experiment does not hide its result. The record remains available
to show what was tried, why it was insufficient, and why the plan changed.

## How mean reversion will be tested properly

Mean reversion will be tested over the same broad historical dataset as every
other baseline. The test will cover all quality-approved ICMarkets trading
minutes, not only 09:00-10:00 UTC.

The unconditional baseline asks whether always fading a defined range extension
works. It is expected to fail during persistent trends and may work during some
ranges. Results must therefore be reported by:

- month and year;
- UTC session/time of day;
- trend/range state;
- volatility state;
- long and short side;
- normal and stressed transaction costs;
- number of completed, censored, and rejected opportunities.

The rule itself is only a benchmark. A trained regime/direction model may learn
that the same upward extension should lead to `SELL`, `BUY`, `WAIT`, or
`NO_TRADE` depending on the surrounding state.

The old five-bar lookback, fixed 1.00 stop, and fixed 2.00 target are not treated
as universally correct settings. They remain unchanged only as a historical
reference. Before broad research, define a separate small, predeclared
range-mean-reversion baseline family using past-only range/volatility scaling.
Choose any allowed lookback/geometry inside each training fold, freeze it, and
score it on later validation/test folds. Record every attempted configuration so
an unsuccessful test cannot be hidden by trying another setting afterward.

The final system is not restricted to fixed stops and targets. Fixed values may
exist as owner-approved settings or simple comparison cases. Candidate dynamic
geometry may use confirmed structure, volatility, predicted adverse/favourable
movement, time-to-event, and broker constraints. The model proposes; the
deterministic risk service calculates safe volume or rejects the proposal.

Five complete trading days would be better than five isolated hours, but five
days still cannot establish stable profitability. There is no magic number of
hours or days. Evidence depends on independent opportunities, market regimes,
costs, stability through time, and the number of alternatives tested.

## Historical data scope

### Availability probe

First request an availability and size report for up to five years of ICMarkets
XAUUSD history. The probe determines what the terminal actually supplies; it
does not assume five years are complete.

### Initial core dataset

Begin with the most recent two complete years ending 29 June 2026. Two years are
the first engineering dataset, not a promise that two years are statistically
sufficient. Expand toward five years if the older data are compatible and add
useful market regimes.

ICMarkets server/chart time is GMT+2 in standard time and GMT+3 during US
daylight saving. Multi-year collection must use the explicit
`ICMARKETS_US_DST` normalization mode; a fixed June `+3` offset would shift
winter history by one hour.

### Bar timeframes

- Store broker-native M1 bars as the canonical bar source.
- Derive UTC-aligned M3, M5, M10, M15, M30, M45, H1, and H4 datasets from
  complete M1 bars.
- Derive D1 only after broker session/holiday completeness is implemented; a
  normal rollover closure must not be mislabeled as missing data.
- Optionally download broker-native supported higher timeframes for an audit
  comparison; do not silently mix native and derived definitions.
- M45 is derived because it is not a native MT5 timeframe.

Derived bars give every model a reproducible common source. A missing M1 bar
must mark every affected larger bar as incomplete rather than silently inventing
prices.

### Tick data

Five years of full ticks may be very large and may not be available from the
terminal. The implementation must measure availability and estimated storage
before bulk downloading.

M1 bars are used for broad feature/model research. Broker bid/ask ticks are then
required for realistic execution replay of shortlisted models and periods. A
bar-only result is screening evidence, not a promotion result.

## Research workflow

### 1. Bulk history and quality

Build a resumable, bars-only MT5 collector with:

- requested/received range manifests;
- UTC normalization;
- duplicate, gap, impossible-OHLC, and specification-change checks;
- safe retry without overwriting earlier attempts;
- five-year availability and storage estimates;
- two-year initial collection.

### 2. Multi-timeframe dataset

Build deterministic resampling from M1 and verify selected derived bars against
broker-native bars. Every output records its source manifest and code version.

### 3. Decision checkpoints and labels

At quality-approved completed M1 checkpoints, calculate what would happen over
2, 5, 10, 15, 30, 60, 240, and 1,440 minutes.

Targets include future net return, maximum favourable movement, maximum adverse
movement, stop-before-target outcome, time to outcome, and `NO_EDGE` when the
possible movement does not cover costs. Long calculations use ask entry/bid
exit; short calculations use bid entry/ask exit when tick data are available.

### 4. Features

Start with compact families:

- returns and candle shape;
- trend and momentum;
- volatility and range compression/expansion;
- distance from recent highs, lows, and means;
- session and time-of-day;
- spread and activity quality;
- confirmed market structure with its confirmation delay.

No unfinished candle or future value may enter a feature row.

"Recent" describes one feature's past-only lookback, not the age or total size
of the training dataset. For example, every M1 checkpoint in two years can have
a value measuring current price minus its preceding 30-minute average. The
model trains on all quality-approved historical checkpoints and learns whether
that value behaves differently across trend, range, volatility, session, and
cost conditions.

### 5. Chronological evaluation

Never shuffle future rows into the past. Use rolling or expanding walk-forward
folds with separate training, validation/calibration, and test windows. Purge
overlapping future-label periods and keep a final untouched period for a model
promotion decision.

Report results across multiple months and regimes. Keep a log of every model and
parameter family tested so repeated trial-and-error is visible rather than
hidden.

### 6. Baselines and simple trained models

Evaluate on identical folds and costs:

1. `NO_TRADE`;
2. naive direction/reference predictions;
3. trend rule;
4. range mean-reversion rule;
5. breakout rule;
6. regularized logistic regression;
7. one selected gradient-boosted tree implementation;
8. simple path, time-to-event, and cost models.

Deep learning and reinforcement learning remain deferred until a stable dataset,
leakage tests, realistic simulator, and simple-model evidence exist.

### 7. Tick-level confirmation

Shortlisted candidates are replayed with actual bid/ask ticks, observed spread,
declared commission, conservative slippage, latency, quote gaps, broker volume
rules, and stop/freeze constraints. Results must survive stressed costs.

### 8. Free macro and news context

Begin forward point-in-time collection of official/free event data while market
research continues. Historical revised data must not be presented as what was
known at the original time. News is initially used for lockout, event regime,
context, and explanation.

### 9. Promotion gates

A candidate advances only if it is materially better than `NO_TRADE` and simple
baselines across later chronological windows after costs, with acceptable
drawdown, calibration, coverage, and regime stability.

The order remains:

```text
offline research -> untouched holdout -> shadow -> MT5 demo -> explicit review
```

Live trading is outside the current authorization.

## Immediate next implementation

The resumable bars-only XAUUSD history availability probe and collector are now
implemented. They stop at an explicitly completed date, use immutable hashed
chunks, resume safely, and never request ticks or orders.

The five-year availability probe was completed and inspected. It confirmed
998,907 M1 bars from 1 September 2023 through 29 June 2026 with zero failed
chunks. The current operator step is the approved two-year M1 collection from
30 June 2024 through 29 June 2026.

Hash-verified UTC intraday resampling from M3 through H4 is implemented. After
the two-year M1 collection and derived outputs pass quality review come native
cross-timeframe verification, session-aware H4/D1, labels/features,
chronological folds, properly scaled baseline evaluation, and simple ML
training.

The two-year M1 and intraday derived datasets passed the dataset-level quality
gate on 1 July 2026: 24/24 chunks, zero structural/hash/alignment failures. M3
through M30 retain more than 97.7% of UTC buckets; M45 retains 93.5%, H1 95.5%,
and H4 79.6%. The lower H4 coverage confirms that session-aware/native H4 and D1
must be implemented and compared before those long timeframes become features.

The native-timeframe audit is now implemented. It reads broker-native H4 and D1
bars for a short historical range, compares every bar with the hash-verified M1
source, and records native UTC boundaries plus actual contributing M1 counts.
This measurement is the prerequisite for defining the ICMarkets gold session
calendar; the implementation does not assume that D1 always contains 1,440
tradable minutes.

The 22-26 June ICMarkets audit passed: all 29 H4 and all four D1 bars matched
M1-derived OHLC exactly. It measured summer broker midnight at 21:00 UTC and
1,377-1,379 observed M1 bars per normal gold day.

Session-aligned H4/D1 derivation is now implemented and completed over the
two-year source. It produced 3,063 H4 and 489 D1 bars, rejecting 26 H4 and 27
D1 partial/abnormal bars. File hashes passed; seasonal starts are 21:00 UTC in
summer and 22:00 UTC in winter; accepted bars had at most four absent active
minutes under the declared maximum of five.

The point-in-time M1 checkpoint and path-label dataset is now implemented and
built. Each of eight horizons has 706,798 rows. Complete usable labels range
from 705,710 at two minutes to 530,761 at 1,440 minutes; longer windows are
censored more often by weekends, unavailable endpoints, or unexpected gaps.
All eight compressed files passed SHA-256 verification.

Labels contain long and short after-cost return, MFE, MAE, time to each
excursion, scheduled-rollover exposure, and `GOOD_LONG`, `GOOD_SHORT`, or
`NO_EDGE`. They use M1 bid OHLC plus recorded spread as an executable-side bar
approximation and explicitly require later tick-level confirmation. The
original horizon path-label dataset does not contain candidate stop/target
first-barrier outcomes; those outcomes now live in the separate barrier-label
dataset described below.

The compact past-only M1 feature builder is now implemented and built. It
created 706,799 feature rows from the same hash-verified source, with 579,871
fully populated rows and 126,928 degraded rows where at least one rolling
lookback lacked enough contiguous past M1 history. Current features cover
candle shape, rolling returns, distance from recent average/high/low, rolling
range, realized absolute movement, spread/activity, and UTC/ICMarkets local
time-of-day. It does not train models and does not decide trades.

The first-barrier label builder is now implemented and built. It created
1,413,596 rows across two predeclared volatility-based stop/target candidates:
1,216,395 complete rows and 197,201 censored/invalid rows. It records whether
long and short candidates hit target first, stop first, timed out, or were
ambiguous inside one M1 candle. Ambiguous bars require later tick-level
confirmation; they are not guessed.

The purged chronological model dataset is implemented, built, and inspected.
It contains 609,600 TRAIN, 148,365 VALIDATION, 149,023 TEST, and 95,639 final
HOLDOUT rows. It removed 600 rows whose maximum future-label horizon crossed a
later boundary; all four split hashes are recorded.

The first regularized multinomial logistic pipeline is implemented, trained,
and inspected. It selected L2 0.01 and threshold 0.55. Validation accuracy was
28.85%, macro-F1 15.94%, and mean label utility -1.356 ticks per row. Test
accuracy was 28.78%, macro-F1 20.32%, and mean label utility -2.135 ticks per
row. The model made no confident GOOD_SHORT predictions and its trade coverage
changed from 1.81% on validation to 11.97% on test. NO_TRADE produced zero
utility and beat the model. The artifact is retained as a rejected baseline;
HOLDOUT remains unopened.

The model reader requires known utility for both long and short before using a
row. This safely excludes one-sided M1 ambiguity: a row cannot be evaluated if
the classifier could choose a side whose stop/target order and net ticks are
unknown. Exclusion counts are retained in the report.

The label-utility totals are not portfolio P&L because candidate rows overlap.
Text supplied from an external Claude session claimed a logistic diagnostic and
four side-specific models were completed and rejected, but those files and
artifacts are absent from this workspace and therefore are not accepted as
verified project evidence.

The fixed-barrier geometry and continuation audit is implemented, tested, run,
and inspected. Across 906,988 development rows it kept HOLDOUT sealed. Median
estimated round-trip cost consumed 9.46% and 6.61% of the two candidate targets,
so cost was not their main defect. Median stop distance was only about
1.09-1.12 current M1 ranges, first barriers resolved in three to four minutes,
and only about 31-37% of unambiguous outcomes reached target first. The tested
geometry is therefore highly sensitive to ordinary short-term movement.

Among target-first paths, however, 95.9-97.3% showed additional favourable
excursion by 240 minutes, with median additional MFE of 851-897 price ticks.
That is evidence that fixed targets often truncate trends, not proof that those
hindsight-best prices are tradable.

The final-system-aligned position-lifecycle protocol is now implemented, locked,
and inspected. It predeclares model-free hourly entry cohorts for both sides,
five-minute position decisions, a 240-minute research holding boundary, wider
1.5x/2.0x past-60-minute-range protective stops, no profit target, and separate
5/15/60-minute HOLD-versus-CLOSE utility labels. A five-tick indifference band
comes from one configured exit's slippage plus commission. Hindsight-best exits
are forbidden; unsafe paths and split crossings are censored/purged; HOLDOUT is
sealed. The protocol is a design contract, not a strategy or model.

The development-only lifecycle dataset builder and quality/class-balance report
are now implemented, run, and inspected. The artifact contains 336,583 states:
227,471 TRAIN, 57,350 VALIDATION, and 51,762 TEST. File hashes passed and HOLDOUT
remained sealed. Five-minute labels are approximately balanced between CLOSE
(49.1%) and HOLD (47.1%); at 60 minutes, CLOSE is 48.1%, HOLD 33.8%, and 17.4%
are censored, mainly because late states cannot cross the 240-minute maximum.
These overlapping states are not trades or portfolio P&L.

The next completed gate was a simple horizon-specific HOLD/CLOSE lifecycle
baseline with TRAIN-only preprocessing, VALIDATION-only selection, one TEST
evaluation, explicit INDIFFERENT abstention, CENSORED exclusion, calibration
and utility reporting, and no HOLDOUT access.

Free daily dollar/yield context is approved after the price-only lifecycle
baseline. Initial candidates are FRED `DTWEXBGS`, `DGS2`, `DGS10`, and possibly
`DFII10`. They must be stored with actual availability timestamps and joined
as-of; observation dates alone are not safe intraday timestamps. These series
provide slow regime context while MT5 remains the execution source of truth.
Fixed barriers remain measurement/reference and deterministic safety tools
rather than the final exit policy. Deep learning and RL remain deferred.

That lifecycle baseline is now implemented, trained, and rejected. VALIDATION
incremental utility was mildly positive (+1.194/+2.405/+1.368 ticks per row at
5/15/60 minutes) but TEST reversed to -5.149/-15.804/-9.942. ALWAYS_CLOSE
remained the superior deterministic policy. TEST feature means for long-window
range and movement shifted by roughly 2.7 TRAIN standard deviations, both sides
and both stop candidates were negative, and only February was positive for the
60-minute model. This is unstable price-only behavior, not an approved edge.
HOLDOUT remains sealed and the models must not advance to replay.

The zero-paid point-in-time external-context foundation is implemented. It has
typed provider-neutral observations, immutable hash-verified storage, an
allowlisted read-only official FRED graph-CSV collector, and a lifecycle
checkpoint as-of audit. The real 3 July snapshot contains 1,992 values across
`DTWEXBGS`, `DGS2`, `DGS10`, and `DFII10`.

Latest-vintage historical CSV is deliberately not backdated. Every value in
that snapshot becomes available at its actual retrieval timestamp, so it is
expected to have zero strict coverage over the older lifecycle TRAIN,
VALIDATION, and TEST checkpoints. That result must be confirmed by the real
audit before any macro feature dataset or retraining is allowed. Afterward the
next research implementation is a free vintage-aware FRED/ALFRED history path
or forward snapshot schedule. A free API key may be stored only in local
`.env`; no paid data is needed. Observation date alone is never accepted as a
publication timestamp.

The vintage-aware path is now implemented using official FRED/ALFRED API v1
real-time periods. It preserves initial and revised versions and delays each
version until midnight UTC on the day after FRED's `realtime_start`, avoiding
unknown same-day publication times. The API key is free, local, ignored, and
never persisted. The real gateway passed a small DGS10 probe; all 146 tests
pass. The owner must now create the full user-owned vintage artifact and run the
as-of audit. Macro feature engineering and retraining remain blocked until that
real report's coverage, revision counts, and safety flags are inspected.

That real gate passed. The snapshot has 2,478 versions, including 410 revisions
of `DTWEXBGS`; all four series cover every one of the 91,567 unique lifecycle
TRAIN/VALIDATION/TEST checkpoints under strict next-day availability. HOLDOUT
remained sealed.

The first macro context dataset is now implemented, built, and inspected. It
contains all 91,567 checkpoints and 18 past-only features: four levels, one- and
five-release changes, four freshness ages, the 10y-2y slope, and the nominal-
real 10y spread. No rows lacked the required six released observations. It is
an input-quality improvement, not evidence of predictive improvement.

The next experiment is a paired lifecycle logistic comparison. It must keep
the same lifecycle labels, splits, optimizer, hyperparameter grid, abstention,
and utility metrics as the rejected price-only model, adding only the 18 macro
features. HOLDOUT remains unopened. Promotion requires positive and stable TEST
incremental utility over `ALWAYS_CLOSE`, not merely higher accuracy.

The paired logistic experiment is now complete and rejected. Macro context
changed the result meaningfully but did not create an approved policy: 15-minute
TEST utility improved from -15.804 to -0.103 ticks/row and 60-minute improved
from -9.942 to -6.984, while five-minute worsened from -5.149 to -7.579. All
aggregate horizons remain negative versus `ALWAYS_CLOSE`. Side, stop, and month
results remain unstable, and long-window price-volatility drift still dominates.

This is evidence that macro context is relevant mainly at medium horizons but
that an additive linear decision boundary is insufficient. The next model
family permitted by the blueprint is one gradient-boosted-tree baseline, tested
as a paired tabular interaction model on the same TRAIN/VALIDATION/TEST data.
It must use a small predeclared complexity grid, preserve HOLDOUT, report
calibration/coverage/utility and side/stop/month stability, and beat both
logistic artifacts plus `ALWAYS_CLOSE` before further promotion work.

Exness was then measured as a possible longer-history source. It does not
provide five years: its M1 history also begins 1 September 2023 and contains
999,523 bars through 2 July 2026. Its value is therefore independent broker
validation. All 34 raw chunks passed, and a native audit measured UTC H4/D1
boundaries with exact M1/native OHLC agreement.

The pipeline now has explicit ICMarkets and Exness research profiles rather
than copied assumptions. The Exness profile records symbol `XAUUSDm`, zero
history offset, UTC native boundaries, and DST-shifting daily maintenance gaps.
The complete Exness M1 feature artifact has 816,423 OK and 183,100 degraded rows
out of 999,523, with a matching hash. Exness documents `XAUUSDm` as Standard
pricing, so zero separate commission was locked while observed spread and one
point of slippage per side remained in labels.

The comparable Exness path, barrier, and model-ready datasets are complete.
The simple three-way logistic baseline is rejected: validation selected only
one losing trade, while TEST coverage jumped to 0.689%. Positive TEST label
screening utility under that coverage shift is not stable evidence and is not
portfolio P&L. HOLDOUT remains sealed.

The next Exness-specific step is the same geometry/continuation measurement and
position-lifecycle construction used to escape fixed-target labels on
ICMarkets. This checks whether the path structure survives a second broker;
it does not restart strategy discovery or promote Exness. In parallel, the
primary research plan still allows one paired gradient-boosted lifecycle model
to test nonlinear price/macro interactions. Neither path permits shadow/demo
execution until positive, stable, cost-aware chronological gates are passed.

## ICMarkets Standard cost correction

The historical ICMarkets source was confirmed as Standard, not Raw Spread.
Therefore its observed spread already contains Standard pricing and the prior
`3.50` per-side commission was invalid. Every affected ICMarkets label,
geometry, lifecycle, and model artifact has been superseded by a new
`icmarkets-xauusd-standard-*` chain using zero separate commission. Old files
remain only for audit and must not influence promotion.

The correction improved the fixed-barrier TEST utility from `-2.1350` to
`-1.3000` ticks per row, but both VALIDATION and TEST remain negative. Median
cost-to-target fell to 5.04%/3.52%, showing that costs were overstated but were
not the main cause of failure.

The corrected lifecycle logistic repeated the central instability: mildly
positive VALIDATION utility at all three horizons reversed to negative TEST
utility (`-6.0607`, `-15.9769`, `-5.8114`). Thus the project must not rescue the
linear model by retuning TEST.

The corrected macro reference and predeclared gradient-boosted lifecycle model
are now complete. Macro logistic remained negative at every horizon. The tree
produced a very small positive 5-minute TEST utility (`+0.0694`) but failed at
15 minutes (`-7.0829`) and 60 minutes (`-24.9267`), with only 3/5, 1/5, and 1/5
positive TEST months. It therefore fails the promotion gate and HOLDOUT remains
sealed.

No additional linear/tree threshold search is allowed on this TEST period. The
next evidence must change data fidelity or training coverage: probe broker tick
history, collect the available early ten months to form the full 34-month
Standard M1 source, then define a fresh hash-bound protocol before retraining.

That availability step is complete. Sampled ICMarkets Standard ticks exist only
from approximately April 2026 through July 2026, not five years. The sample had
65,525 ticks across nine 15-minute windows and no failed chunks. This is enough
to improve recent within-M1 ordering and execution audits, but not enough to
replace M1 for long-term model training.

The new pricing-aware full Standard M1 dataset contains 999,527 bars from 5
September 2023 through 2 July 2026, all 34 chunk quality states `OK`. This adds
roughly ten months of earlier training history. Before another model is fit,
the project will first verify raw tick timestamp normalization, collect the
available recent ticks immutably, quantify how often M1 approximations disagree
with tick paths, and lock a fresh protocol for the full-M1 source. Existing
TEST/HOLDOUT results cannot select new settings.

The normalization step is now conclusive: seasonal IC Markets broker-time
normalization matched M1 OHLC exactly across 135 sampled bars; native UTC did
not. A full 2 July smoke day passed chronology and hash checks with 600,863
ticks. After the resumable April--July collection, the next implementation
compares tick-resolved stop/target ordering and lifecycle paths against M1
approximations. This measures label noise; it does not itself prove an edge or
authorize reopening TEST/HOLDOUT.

That collection and fidelity audit are complete. The 64 chunks contain
40,117,559 ticks with no failed or unavailable weekdays and no out-of-order
rows. Bid OHLC agrees with M1 almost exactly, validating M1 as the long-history
price-feature source. However, adding each bar's single spread value to bid
OHLC reproduced only 34.77% of actual ask OHLC fields and exactly reproduced
only 11.87% of ask minutes. The bar spread understated 69.46% of tick spreads.

This separates two questions that were previously mixed together: candle price
history is reliable, while executable-side path labels are not reliable when
spread is treated as constant for a minute. Real ticks also resolved all 697
M1 same-bar ambiguities in the overlap (420 stop-first, 277 target-first).

The next stage is not another model search. It is a tick-aware correction
dataset for the overlap: recompute bid/ask barrier and lifecycle outcomes,
compare them with M1 labels, and measure transition/utility error by side,
horizon, spread regime, and candidate. Only after those rules are frozen will
a new full-M1 protocol be locked. HOLDOUT remains sealed.

The development correction is complete and confirms material optimism in the
old M1 labels. Across 23,300 barrier rows, corrected utility was lower by
12.24 LONG ticks and 13.55 SHORT ticks on average. There were 251 best-action
changes and 165 newly invalid rows. Errors worsened in wide spreads and in the
longer/wider candidate. Across 6,397 lifecycle rows, HOLD-minus-CLOSE utility
also shifted negatively at every horizon and side; 60-minute LONG was lower by
17.18 ticks on average. The rejected baseline is therefore not rescued by
better execution fidelity.

The correction deliberately stopped at the old 18 April HOLDOUT boundary. That
protects the locked experiment but leaves only roughly ten tick-development
days, too little for credible retraining. The next protocol decision should be
explicit rather than hidden: either preserve that old holdout and wait for more
development ticks, or retire the rejected protocol, classify all already
inspected April--July data as development, and lock a new prospective holdout
after the latest used date. The recommended route is the latter, combined with
34 months of M1 bid features and tick-accurate executable labels where present.
No boundary reset may occur without owner confirmation.

The owner approved the reset and generation two is now locked. The rejected
April 18 protocol is retired, not erased. All inspected information through
2 July is development; 3--5 July is embargo; the new prospective HOLDOUT starts
6 July. It must accumulate at least 20 trading days and 28 calendar days before
one-time outcome evaluation. Collection may run during that period, but only
operational quality—not outcomes or strategy performance—may be inspected.

The multi-fidelity design avoids pretending that one imperfect source can do
every job. The complete 34-month M1 bid history supplies past-only price and
regime features. The April--July bid/ask tick archive supplies executable label
truth. Constant-spread ask reconstruction is forbidden. Since all historical
periods were inspected, development uses expanding monthly walk-forward checks
rather than relabelling an old period as an untouched TEST.

The next implementation is a generation-two full-overlap tick-label dataset.
It will regenerate barrier and lifecycle rows from 6 April through 2 July,
attach M1 features at the same decision timestamps, and prepare May and
June--July walk-forward validation windows. It will not read July 6+ outcomes,
train a model, or authorize execution.

That dataset is complete. It stores 17,490 feature checkpoints, 28,109 barrier
rows, and 45,476 lifecycle states. Features are calculated from the broad M1
history but retained only at five-minute decision checkpoints. Every label uses
recorded executable bid/ask ticks; missing tick minutes are censored. Entry and
state rows reference feature timestamps, avoiding duplicated feature payloads.

Fold 1 trains on April and validates May. Fold 2 trains on April--May and
validates June--2 July. Labels whose future windows cross May, June, or the
development cutoff are excluded from that fold. The latest feature is 2 July
23:55 UTC; barrier and lifecycle rows stop earlier where their future path would
cross the cutoff. Therefore no prospective HOLDOUT information enters the
dataset.

The generation-two price-only walk-forward lifecycle baseline is complete. It
used one fixed regularized logistic configuration, not validation grid search.
Fold-1 May utility was negative at 5/15 minutes and positive at 60 minutes;
fold-2 June--2 July utility was positive at all horizons. Exact utility ticks
per eligible row were `-1.0148/-1.9821/+2.3246` and
`+0.0479/+4.8542/+12.0099` for 5/15/60 minutes respectively.

This is mixed evidence, not approval. Sixty-minute aggregate utility was
positive in both folds, but profitable side direction reversed between folds.
The short horizons also failed May. Therefore the model is retained as the
generation-two price-only reference and marked `PROMOTION_NOT_ALLOWED`.

The paired point-in-time macro ablation is complete. It used all 12,284
lifecycle checkpoints and 18 dollar/yield features under the existing
revision-aware availability policy. Dataset membership and every training
setting matched the saved price-only reference.

Macro improved aggregate 60-minute utility in both folds: May rose from
`+2.3246` to `+3.4720`, and June--2 July rose from `+12.0099` to `+14.6740`.
It also changed all four 60-minute fold/side groups to positive. It did not
rescue the full experiment: 5-minute utility was negative in both folds,
15-minute May fell to `-8.7579`, and not every paired delta improved. The full
macro model is therefore rejected for promotion.

The frozen 60-minute position/day audit is complete and rejects that lifecycle
candidate. Using one first validation decision per hypothetical position rather
than many overlapping five-minute state rows changed price-only utility to
`-1.6543` ticks per position and macro utility to `-5.3244`. Without partial
July they were `-2.8301` and `-5.9733`. Only 31.11% of macro days were positive;
May and June macro means were both negative, both sides were negative, and both
stop groups were negative. The earlier positive row-level result was therefore
not robust to position-level counting.

The lifecycle candidate is rejected without opening prospective HOLDOUT. The
next development question moves to entry screening, which is a separate part
of the final architecture. The generation-two barrier rows provide real
bid/ask outcomes for LONG and SHORT at each checkpoint. A fixed, simple
walk-forward baseline will predict LONG, SHORT, or NO_TRADE and compare against
deterministic no-skill references. Rejected lifecycle predictions will not be
used to improve or contaminate these entry labels.

The simple generation-two entry logistic baseline is now complete and rejected.
May utility was negative for both the 60m and 240m candidates. The later 60m
candidate was mildly positive overall (`+0.4239`) but reversed from positive
June to negative partial July and had losing LONG predictions. The later 240m
candidate was slightly negative with only seven trades. No fold/candidate set
passed the required positivity, best-constant, and month-stability combination.

One price-only nonlinear entry baseline remains justified because a linear
softmax boundary may miss interactions between volatility, trend, range
position, session, and candidate geometry. The next experiment will use one
predeclared gradient-boosted configuration on the exact same folds and labels,
paired directly against logistic and deterministic references. Failure will
close price-only entry-model escalation for this development period; it will
not trigger repeated tree or threshold searches.

That fixed nonlinear entry experiment is complete and rejected. The tree
improved logistic in three of four paired comparisons and produced positive
aggregate utility for three combinations, but May 240m remained negative, the
later 60m candidate was worse than logistic, and partial-July/month/side
stability failed. The tiny later 240m gain came from only 18 trades and no July
trades. No macro entry model, additional tree configuration, or threshold
search is allowed on this inspected development period.

Neither entry nor lifecycle research has earned prospective outcome access.
The next engineering step is therefore an outcome-sealed prospective tick
collector bound to the generation-two protocol. It will accumulate future
ICMarkets Standard bid/ask evidence and expose only operational quality until a
future, independently justified candidate exists and the minimum 20 trading
days/28 calendar days are complete.

That outcome-sealed collector is implemented. It stores appendable immutable
UTC-day chunks under the protocol ID and exposes only raw-data operational
quality. Dates before 6 July or not-yet-complete UTC days fail closed. The
current real status on 4 July is zero collected/blocked days and an unmet
minimum gate, with outcomes, labels, scoring, and orders all false.

No model research is scheduled while evidence accumulates. Beginning after the
6 July UTC day completes, the owner should append completed ICMarkets Standard
days and inspect operational status only. Collection minimums are necessary but
not sufficient: a future candidate must be independently justified and frozen
before prospective outcomes can ever be opened.

Development engineering can continue without touching prospective outcomes.
On 4 July the project built a past-only tick-microstructure feature family from
all 40,117,559 locked ICMarkets Standard development ticks. It produced 60
features at 17,490 checkpoints; 16,390 rows had complete prior-hour coverage
and 1,100 were explicitly degraded. This adds genuinely new quote-level
information—activity, bid/ask imbalance, spread dynamics, gaps, and duplicate
behavior—instead of retuning a rejected M1-only model.

The immutable no-training join is now implemented. It accepts only exact
checkpoint matches with quality-OK M1 and microstructure inputs and complete
tick-accurate LONG/SHORT outcomes. It records the two feature families
separately so a later ablation cannot change dataset membership. Automated
tests pass; the owner must build and inspect the real joined artifact before
training because Codex could not access the generated local directories.

Once real alignment and hashes pass, one fixed paired expected-net-ticks
comparison is allowed: M1-only versus the identical rows with microstructure.
It must preserve candidates and chronological folds, fit preprocessing on
TRAIN only, and compare validation utility, coverage, month/side stability,
and deterministic references. Prospective outcomes remain sealed. A failed
paired comparison closes this branch; it does not authorize repeated model or
threshold searches.

The real joined microstructure dataset was built on 10 July with 27,924 rows,
51 M1 features, and 60 tick-microstructure features. The fixed expected-
net-ticks experiment then trained paired LONG/SHORT regressors for M1-only
versus M1-plus-microstructure. It failed the gate:

- fold 1, 15m/60m candidate: microstructure improved M1 by +0.8901 ticks per
  row, but both utilities were still negative;
- fold 1, 60m/240m candidate: microstructure was -8.1381 ticks per row worse;
- fold 2, 15m/60m candidate: microstructure was -5.8559 ticks per row worse;
- fold 2, 60m/240m candidate: microstructure was -5.6312 ticks per row worse.

Status: `PROMOTION_NOT_ALLOWED`,
reason: `MICROSTRUCTURE_DEVELOPMENT_GATE_FAILED`. This closes the
development microstructure branch for the inspected ICMarkets Standard period.
Do not run additional tree-size, threshold, side-filter, candidate-filter, or
feature-subset searches on the same validation evidence.

The next implementation should be a research-decision close-out report that
summarizes all attempted ICMarkets Standard branches, artifact IDs, gates,
rejection reasons, and current HOLDOUT status. Prospective raw tick collection
can continue operationally, but no outcome labels should be opened until a new
independently justified idea or materially different data/account source exists.

The research-decision close-out was completed on 11 July 2026. It hash-verified
ten substantive ICMarkets Standard candidate/model artifacts: all ten are
rejected, nine performed ML training, and one was the no-training position/day
robustness audit. The consolidated status is
`NO_CURRENT_CANDIDATE_PROMOTED`; HOLDOUT outcomes, prospective labels/model
scores, shadow/demo/live execution, and orders remain false.

This closes model escalation on the inspected development evidence. It does
not close the engineering project or claim that profitable XAUUSD trading is
impossible. It says the currently tested hypotheses did not earn the right to
see future outcomes. Continue raw prospective tick collection only. The next
model hypothesis must be independently justified and frozen before those
outcomes are opened, or it must use a materially different source/account.
Repeated parameter, threshold, side, candidate, or feature-subset searches on
the same validation period are prohibited because they would turn validation
into hidden training data.

## Tactical shift: multi-timeframe context

The next tactic is no longer to rescue the rejected M1-only/small-barrier model
family. The project now separates roles by timeframe:

- M1 remains the precision sensor for entry detail, spread, volume, and
  execution realism;
- M5/M15/M30 represent lower-timeframe setup structure;
- H1/H4 represent intraday and swing context;
- D1 represents broad active-session market weather.

The first implementation of this shift is the no-training multi-timeframe
context dataset. It creates one row per completed M1 checkpoint and adds
past-only M5, M15, M30, H1, H4, and D1 features. The usable real artifact is
`icmarkets-xauusd-standard-mtf-context-20260711-02`, with 999,527 rows,
818,149 quality-OK rows, 181,378 degraded rows, and 87 features. HOLDOUT,
training, and orders remain false.

The first artifact, `icmarkets-xauusd-standard-mtf-context-20260711-01`, is
superseded because strict wall-clock D1 contiguity is incompatible with the
XAUUSD trading schedule. D1 now uses the last 1,440 active M1 bars. Intraday
M5/M15/M30/H1/H4 windows remain clock-contiguous to protect setup and entry
features from hidden gaps.

This layer is not a strategy and does not prove profitability. Its purpose is
to support a genuinely different future hypothesis: trade rarely, only when
multi-timeframe context indicates enough potential movement to justify broker
cost and risk. That future hypothesis must be written and frozen before any
prospective outcomes are opened.

## Why this process is necessary

Trying many rules on a short history can select a lucky loser. Backtest
overfitting research documents how the best-looking historical strategy can
underperform out of sample when many alternatives were tried. This plan limits
that risk through broad data, chronological tests, a visible experiment log,
simple references, and one-time holdouts.

References:

- `docs/trading_system_blueprint.tex`, especially Features, Labels, Model
  Portfolio, Training Protocol, Backtesting, and End-to-End Training Recipe.
- Bailey, Borwein, Lopez de Prado, and Zhu, "The Probability of Backtest
  Overfitting," Journal of Computational Finance,
  https://doi.org/10.21314/JCF.2016.322
- MetaQuotes MT5 timeframe reference,
  https://www.mql5.com/en/docs/constants/chartconstants/enum_timeframes
- MetaQuotes Python bar-history reference,
  https://www.mql5.com/en/docs/python_metatrader5/mt5copyratesrange_py

## Multi-timeframe regime result and decision (11 July 2026)

The pre-model regime audit is complete. It trained no ML. TRAIN+VALIDATION were
calibration, TEST was chronological confirmation, and old/new HOLDOUT outcomes
remain unopened.

The 60-minute trend references were unstable and are not advanced. Two
240-minute LONG references were positive in both periods:

- all M15/M30/H1/H4/D1 trends upward: +124.54 calibration and +189.44
  confirmation net ticks, with 55.08% and 50.95% selected-LONG positive rates;
- H1/H4/D1 upward while lower context may differ: +143.52 calibration and
  +252.38 confirmation net ticks, with 57.06% and 52.23% positive rates.

This is hypothesis discovery, not proof of trading performance. The next phase
freezes one exact 240-minute LONG protocol and gate before untouched outcomes
are opened. It must define deterministic risk and costs and receive one
tick-accurate evaluation. Failure closes it without threshold searching;
success would lead only to shadow mode, never directly to order execution.

## Frozen 240-minute LONG protocol

The candidate is now locked as
`icmarkets-xauusd-standard-mtf-long240-20260711-02`. H1/H4/D1 must all point
upward; M15/M30 remain recorded subtypes. Decisions occur every 15 minutes,
only one position may exist, spread must be at most 6 points, and entry includes
250ms latency. The protective stop sits below H1 structure with noise and cost
buffers, can tighten but never widen, and deterministic risk may reject it.
There is no fixed target; the first evaluation stops out or closes at 240
minutes. A future dynamic exit remains a separate model problem.

The protocol and one-time gate were frozen before opening old or prospective
HOLDOUT outcomes. The next engineering task builds and fake-tests a tick-accurate
non-overlapping evaluator. Real untouched outcomes remain sealed until that
evaluator and its gate calculations are inspected.

## Tick evaluator engineering status

The frozen evaluator core now passes fake-tick tests. It reproduces delayed
ask entry, bid exits, dynamic initial stop, stop gaps, no target, maximum hold,
non-overlap, spread/no-fill handling, quote-gap censoring, base/stressed costs,
bootstrap uncertainty, and the entire frozen gate. Synthetic artifact storage
refuses real outcome roles.

No candidate performance conclusion changed because real untouched outcomes
remain unopened. The next step is a metadata-only readiness adapter: verify the
locked protocol's context/tick sources, hashes, identity, date coverage, gaps,
and potential sample size. A one-time P&L evaluation is allowed only after that
readiness report passes and is inspected.

## Readiness result: do not open outcomes yet

The corrected `...long240-02` protocol freezes the five-second quote-gap censor
threshold. The real no-outcome readiness audit returned `NOT_READY`.

All hashes, identity, pricing, and date coverage passed. The limitation is
sample capacity and gap policy: 403 eligible signals collapse to 81 conservative
non-overlapping four-hour windows, below the 100-position gate, and only 14 have
no timestamp gap above five seconds. No price outcome or P&L was opened, so the
candidate is not rejected.

Next measure quote-gap distributions without outcomes and classify scheduled
rollover/weekend versus unexplained gaps. Amend the gap rule only if operational
evidence supports it. Do not lower the 100-position gate to fit existing data;
continue prospective collection to increase untouched sample capacity.

## Quote-gap feasibility status (12 July 2026)

The timestamp-only feasibility audit is now implemented and tested. It compares
complete candidate-window coverage at 5, 10, 30, 60, and 300 seconds and
separates scheduled ICMarkets rollover/weekend closures from ordinary intraday
quiet periods and unexplained outages. It also reports alignment-subtype and
UTC-session concentration. Tick prices are not used, outcome labels remain
sealed, no ML is trained, and no order functionality is enabled.

The real immutable artifact
`icmarkets-xauusd-standard-mtf-long240-gaps-20260712-01` was created and its
operator output was inspected. Of 81 windows, 14 are safe at five seconds, 46
at ten seconds, and 63 at thirty seconds. Excluding scheduled rollover/weekend
closures raises thirty-second feed safety to 76. The dominant blocking class is
ordinary intraday quietness (63 windows), followed by 11 scheduled rollovers,
4 unexplained outages, and 3 weekends.

Artifact caveat: this saved audit has no explicit `price_values_used`, outcome,
HOLDOUT, training, or order flags in either its report or manifest. The current
writer requires those flags for future artifacts, but immutability prevents
silently editing this one. Its numerical timestamp-gap result remains usable;
its missing provenance fields are documented as unavailable.

This is useful operational evidence against applying one five-second maximum
to every tick interval during an entire four-hour hold. It is not permission to
choose whichever threshold produces attractive P&L: no prices or outcomes were
used. The next design must separate entry quote freshness, scheduled-closure
avoidance, and uncertainty around possible stop crossings inside longer gaps.
It must be versioned and fake-tested before real evaluation.

The minimum 100-position gate remains unchanged. Threshold redesign cannot
create additional independent windows, so untouched prospective collection
must continue. No candidate P&L evaluation is authorized yet.

## Locked execution-aware gap policy

Protocol `icmarkets-xauusd-standard-mtf-long240-20260712-03` supersedes `-02`.
This is a pre-outcome engineering correction, not strategy tuning:

- the LONG signal, stop formula, 240-minute hold, costs, and acceptance gates
  remain unchanged;
- entry quotes must be no more than five seconds late;
- while open, unobserved intervals above 30 seconds are uncertain and censored;
- known stop breaches after a gap use the first executable bid;
- scheduled rollover/weekend gaps are identified separately;
- no outcome prices selected the 30-second operational knee.

The successor records that the source gap artifact lacks explicit provenance
flags. Its report hash is bound, outcome-like fields are rejected, and real
evaluation remains blocked. Fake tests and the complete suite pass.

Next update readiness for this two-phase policy using timestamps only. Even
perfect engineering coverage cannot satisfy the gate yet. Continue prospective
collection and quantify safe versus merely potential windows; do not open P&L
outcomes or lower the gate.

## Execution-aware readiness result

The schema-2 timestamp-only readiness audit is complete. The old blanket rule
kept 14 windows; the execution-aware policy keeps 63 of 81 conservative
four-hour windows. This is a 49-window increase and approximately 4.5 times the
usable sample. All entries and terminal quotes exist. The remaining 18 blocked
windows consist of 13 scheduled closures and 5 untrusted gaps.

Both alignment subtypes and the principal Asia/London/overlap sessions remain
represented. This supports the engineering policy, not the market hypothesis:
no price values or P&L outcomes were opened.

The prior statement that only 19 more windows were needed was incomplete.
Nineteen would reach 100 potential windows, but only 63 are conservatively safe
for the full hold. Plan for approximately 37 additional safe independent
windows before one-time evaluation. Continue immutable prospective collection
and recompute readiness from timestamps only; never lower the gate to fit the
available sample.

## Prospective context and progress result

Timestamps alone cannot identify the frozen H1/H4/D1 signal. The implemented
bridge therefore creates past-only price features after the candidate is
frozen. At checkpoint `t`, only completed ticks/bars at or before `t` are used;
no future path, label, or P&L is opened.

The first real context contains 1,379 rows from 6 July: 1,020 quality-OK and 359
degraded. Four rows meet the frozen LONG rule; non-overlap reduces them to one
four-hour window. It crosses scheduled closure, so contributes zero safe
positions.

Combined readiness remains 63/100 and `NOT_READY_CONTINUE_COLLECTION`. This is
not negative trading performance: there was no safe new independent test case
and no outcome was calculated. The local prospective dataset contains only 6
July. Collect completed 7-10 July, rebuild under new IDs, and never tune the
signal or gap rule from the prospective count.

## Five-day prospective progress

The 6-10 July collection contains five quality-OK days and 2,464,332 ticks.
Past-only context produced 16 eligible LONG signals and 7 non-overlapping
four-hour windows. Six are conservatively safe; one crosses scheduled closure.
The safe set contains both frozen alignment subtypes and Asia, overlap, and New
York sessions.

Combined readiness is now 69/100, leaving 31 safe independent windows. This is
useful evidence that collection can produce evaluable cases, but still says
nothing about wins, losses, or profitability. No outcomes or P&L were opened.

The new readiness manager verifies whether collected chunks, context, and the
latest report are synchronized, and creates the next immutable context/report
pair with one refresh command. Current state is synchronized through 10 July
with no missing completed weekday. Continue collection after each UTC trading
day completes; never change the candidate or lower the gate from these counts.

## Model conclusion and shadow-plumbing boundary

The earlier ML branches remain rejected. The active research candidate is the
frozen deterministic 240-minute LONG rule, not a trained predictive model.
Readiness is 69/100 after six safe prospective windows. This demonstrates that
the collection/context/execution-quality pipeline can produce evaluable cases;
it does not demonstrate profitability because all future outcomes remain
sealed.

Synthetic shadow decisions are now engineered but real shadow activation is
still prohibited twice: readiness is below 100 and the locked protocol has
`shadow_mode_allowed=False`. A fake eligible LONG is blocked at the readiness
gate; fake invalid contexts produce auditable NO_TRADE reasons. No real context,
P&L, or order path is accepted.

Continue prospective collection without changing the rule. In parallel, build
only synthetic position-state and audit-ledger plumbing. One-time outcome
evaluation remains the prerequisite for any explicit shadow promotion.

## Synthetic position-state milestone (14 July 2026)

The synthetic position-state and audit-ledger plumbing is complete. Six fake
paths prove that a delivered synthetic LONG can move through pending entry and
open state, then terminate by maximum hold, ordinary stop, gap-through stop,
stale quote, excessive spread, or uncertain hidden path. Every transition is
hash chained and immutable storage refuses real context/ticks, future outcomes,
P&L, and orders.

This milestone answers an engineering question only: can the application apply
the frozen safety rules and leave an auditable history? Yes. It does not answer
the market question: does the LONG rule make money? That remains unknown at
69/100 safe independent windows. Earlier ML candidates remain rejected and the
current candidate remains deterministic and unapproved for trading.

Two immutable manager refreshes (`...20260714-01` and `...20260714-02`) cover
the same five collected days. They are harmless duplicate snapshots and both
correctly remain at 69/100. The next refresh must follow a newly collected day
and use `...20260714-03`.

The research sequence remains:

1. Continue point-in-time prospective ticks and refresh past-only context.
2. Reach at least 100 safe, non-overlapping candidate positions without
   changing the signal or gate.
3. Open the declared outcomes once and compute base/stressed expectancy, profit
   factor, uncertainty, month stability, and subtype stability.
4. Reject the rule if any frozen gate fails. If every gate passes, create a new
   explicitly promoted protocol for real shadow mode; do not enable orders.
5. Only after shadow evidence and a separate owner approval may MT5 demo order
   execution be designed.

Next engineering work may test synthetic ledger restart/recovery and duplicate
event prevention while prospective collection continues. It must not consume
the sealed outcomes or create an MT5 execution path.

## 13 July readiness and recovery status (14 July 2026)

The sixth prospective chunk extends verified ticks through 13 July and raises
the total to 3,070,290. After the `...20260714-03` context/progress refresh,
artifacts are synchronized. Context rows increased to 8,152 and quality-OK rows
to 6,598, but eligible signals remain 16, non-overlapping windows remain 7, and
safe windows remain 6. Combined readiness is therefore still 69/100.

Interpretation: 13 July contained no additional occurrence of the exact frozen
H1/H4/D1 LONG rule. No return, stop, or P&L path was inspected, so this day
neither supports nor refutes profitability.

The synthetic recovery milestone is complete. A fake OPEN ledger survives a
serialization/restart round-trip, one fail-safe censor is applied exactly once,
the repeated event key is ignored, and a later event cannot alter the terminal
state. Hashes protect event order/content. No broker state, real ticks, outcomes,
P&L, shadow activation, or orders are involved.

Verification passed: 12 focused recovery/position tests, all 232 project tests,
dependency consistency, compilation, and the no-order safety scan.

Continue daily prospective collection without changing the rule. Parallel
engineering may now build a fake-only session supervisor joining decisions,
single-position ownership, periodic checkpoints, and recovery. Outcome opening
still requires at least 100 safe independent positions; real shadow still
requires a subsequent full gate pass and explicit protocol promotion.

## Revised priority: two-sided expected utility (14 July 2026)

The LONG-only aligned-timeframe candidate remains frozen and may continue its
prospective count, but it is demoted to a narrow baseline. It cannot represent
the final system because it never considers SHORT and rejects mixed-timeframe
opportunities. The fake session supervisor is postponed rather than discarded;
the existing position/recovery infrastructure will later consume the two-sided
decision output.

The blueprint-compatible destination is independent LONG and SHORT forecasting
followed by deterministic arbitration. The synthetic contract and arbiter are
now implemented. Each side carries expected movement, executable round-trip
cost, uncertainty, after-cost positive probability, evidence, and quality. Each
is gated independently. The arbiter opens only a clearly superior eligible side
or abstains for quality, evidence, costs, no edge, or conflict. H1/H4/D1
agreement is not mandatory.

The seven-case synthetic artifact produced one LONG, one SHORT, and five
different NO_TRADE results. This proves decision plumbing only. It does not
prove market predictability: all values were fake, no model was trained, and no
outcomes or P&L were opened.

The owner-run `...two-sided-arbiter-smoke-20260714-02` reproduced the same
result and safety flags, confirming the arbiter is deterministic before the
real development labels are introduced.

Verification passed: seven focused tests, all 239 project tests, dependency
consistency, compilation, and the no-order scan.

## Regime and relationship instability diagnosis (14 July 2026)

The planned non-model stability audit is complete. Relative to April, May had
14 severe feature shifts and 32.57% conditional relationship sign reversals;
June had 20 severe shifts and 59.30% reversals; partial July had 34 severe
shifts and 37.79% reversals. June's median frozen-bin relationship correlation
was -0.1614, providing direct evidence that many April associations did not
merely weaken but reversed.

Monthly 240-minute constant outcomes also switched repeatedly: April SHORT,
May LONG, June SHORT, partial July LONG. The magnitude expanded dramatically
in June and two early-July days. This is not a constant-side trading rule; it is
hindsight evidence that absolute horizon-close targets are dominated by regime,
direction, and scale changes.

Research conclusion:
`DISTRIBUTION_AND_RELATIONSHIP_INSTABILITY_DETECTED`. The current 87-feature
bar/session information plus raw horizon-close after-cost target does not
support promotion through linear or fixed-complexity boosted models. More
algorithm tuning on this exact contract is prohibited. No model, feature,
candidate, P&L, prospective outcome, or order path was created by the audit.

Next implementation: target-formulation audit before any new model. Using only
the existing development rows, compare raw close utility, volatility-normalized
utility, MFE/MAE, close-to-best capture, and protective-stop path behavior by
month, side, and horizon. Determine whether a normalized opportunity target and
separate continuation/exit target are more stable. This is measurement, not
selection. If the target diagnosis supports a replacement contract, then audit
and join additional point-in-time tick-microstructure information. A new model
and a fresh prospective boundary come only after both contracts are frozen.

Verification passed: three focused tests, all 254 project tests, dependency
consistency, compilation, no-order scanning, and diff validation.

## Dynamic-target quality gate result (16 July 2026)

Controlling audit `icmarkets-xauusd-dynamic-target-quality-20260716-02` passed
all hash, join, chronology, action-abstention, microstructure coverage, and
same-minute ambiguity checks. Microstructure coverage is 100% for all entry and
continuation feature references; ambiguity is 0.405%.

The target geometry is not ready for model training. Both 1.5x and 2.0x
`h1_avg_m1_range_ticks` hard-risk probes are crossed in 82.92%-89.52% of
complete 240-minute paths, with median path endings of only 11-22 minutes.
More than half of stopped paths stop within 15 minutes. This is consistent by
month and session, proving a duration/scale mismatch rather than one unstable
month.

Path completeness is also operationally session-biased. Overall missingness is
23.11%, but New York is 80.69% missing versus 1.52%-3.76% in London, Asia, and
overlap. A 240-minute entry late in New York frequently crosses scheduled XAUUSD
closure. The controlling conclusion is
`RISK_PROBES_TOO_NARROW_AND_PATH_COVERAGE_SESSION_BIASED`.

The next branch is not another model. Freeze version-three duration-aware risk
geometry using completed past-only H1/H4-scale information and a deterministic
eligibility rule that forbids entries whose declared horizon crosses known
daily/weekend closure. Declare the small comparison grid before outcome access,
rebuild development targets once, and rerun this same gate. Model training may
resume only if geometry and coverage pass. Prospective outcomes stay sealed;
P&L, shadow activation, and orders remain forbidden.

## Real dynamic-target dataset result and controlling next step (16 July 2026)

The version-two contract is now instantiated on the existing ICMarkets Standard
development data. Artifact
`icmarkets-xauusd-dynamic-targets-v2-development-20260716-01` stores 14,130
quality-OK feature snapshots, 43,456 side/probe entry targets, and 481,294
five-minute continuation targets. The build kept prospective outcomes sealed
and performed no training, variant selection, P&L, shadow activation, or orders.

This is progress in target correctness and research coverage, not evidence of a
tradeable model. The 1.5x and 2.0x H1-average-M1-range risk probes were crossed
in 82.92%-89.52% of complete 240-minute paths depending on side/probe. That
high rate means these probes may be too narrow for four-hour exposure, but it
cannot be interpreted as a loss rate because no entry policy or exit policy was
applied. Both variants remain unselected.

The controlling next task is a development-only target quality and point-in-time
microstructure coverage audit. It must quantify path completeness bias, event
ambiguity, stop-time concentration, label distributions/stability by month,
side, session, fold, and risk probe, and exact feature coverage at every entry
and continuation reference. Only after this audit may a revised predeclared
risk grid or a simple side-specific entry/continuation baseline be proposed.
Prospective outcomes remain sealed and live/demo order execution remains out of
scope.

## Dynamic target contract result and current controlling step (14 July 2026)

The version-two target schema is locked after synthetic tests. It follows the
blueprint rule that 15/60/240-minute horizons describe a path rather than force
binary-expiry closure. LONG and SHORT entry opportunity remain independent;
entry and continuation are different contracts; continuation labels carry no
HOLD/CLOSE answer; and deterministic hard-stop censorship prevents any later
recovery from rewriting a stopped path.

The four synthetic paths proved the intended mechanics only. One path retained
positive MFE separately from a later negative fixed close. One independent
SHORT path was favorable. One path stopped and later recovered, with all data
after the stop ignored. One flat path represented costs/no probe without an
invented action. No real market data, target approval, model training, P&L, or
orders were involved.

Status: `SYNTHETIC_DYNAMIC_TARGET_CONTRACT_LOCKED`. The current next task is to
build a version-two development dataset from existing verified ICMarkets tick
paths and past-only context. Requirements:

1. produce side-specific entry opportunity rows and repeated continuation rows;
2. use executable ask/bid, spread, slippage, and commission assumptions;
3. carry continuous normalized MFE/MAE and censored event timing rather than a
   mandatory fixed-close class;
4. emit declared risk-boundary probe variants without choosing the winner from
   development outcomes;
5. purge labels crossing chronological fold boundaries and keep the current
   prospective outcomes sealed;
6. train no model until dataset quality and point-in-time feature coverage are
   audited.

The synthetic probe numbers in the contract self-test are not approved trading
settings. Deterministic risk remains outside future models.

Verification passed: five focused tests, all 262 project tests, dependency
consistency, compilation, no-order scanning, and diff validation.

## Two-sided nonlinear comparison result (14 July 2026)

The one permitted fixed-complexity nonlinear comparison is complete and failed
promotion. May selection looked strong at +238.3159 overlapping-label utility
ticks per row and beat the best constant reference of +49.5063. The frozen
policy then produced -103.3786 on June through 2 July, below NO_TRADE (0), the
linear baseline (+20.8968), and always SHORT (+205.1424). June was deeply
negative while early July was extremely positive. The policy therefore failed
positive confirmation, constant superiority, linear superiority, extra-cost,
and month-stability gates.

Interpretation: additional nonlinear capacity did not reveal a stable edge in
the current past-only multi-timeframe features for the current horizon-close
LONG/SHORT targets. It mainly increased selection-period fit. The branch status
is `PROMOTION_NOT_ALLOWED`; no prospective outcome was opened and no P&L or
orders were enabled.

Research decision: stop model-family and threshold tuning on this exact
dataset/target formulation. The next implementation is a development-only
regime and feature-stability audit. For April, May, June, and early July it will
measure feature drift and whether similarly ranked feature values map to
different LONG/SHORT outcomes across months and horizons. It will not train a
model or choose a candidate. Depending on its evidence:

1. if the information distribution changed and existing features cannot mark
   the regime, build a version-two point-in-time dataset with additional
   tick-microstructure/session context;
2. if the same features map inconsistently to horizon-close outcomes, change
   the target/decision formulation rather than the algorithm;
3. if a stable relationship exists only in a predeclared subset, define that
   subset prospectively before any new model selection.

This closes one failed branch, not the XAUUSD project. The current prospective
outcomes remain sealed and cannot be used to design the replacement.

Next build a development-only two-sided forecast dataset from executable tick
paths and point-in-time M5/M15/M30/H1/H4/D1 features. Targets must be separate
for LONG and SHORT and include multi-horizon after-cost return, MFE/MAE, and
protective-stop feasibility. Train simple side-specific baselines in
chronological folds, compare with no-trade/constant-side references, and select
arbiter gates only from development. A new prospective boundary must be frozen
after model/rules are complete; the current prospective outcomes remain sealed.

## Two-sided target milestone and next model gate (14 July 2026)

The development-only two-sided forecast dataset is complete. It contains
10,867 quality-complete five-minute checkpoints from the locked pre-HOLDOUT
period. Every row has the same past-only M5/M15/M30/H1/H4/D1 context for both
directions and separate executable LONG and SHORT targets at 15, 60, and 240
minutes. Spread/slippage, MFE/MAE, and H1-range protective-stop touches are
explicit. No mandatory timeframe agreement exists.

The class balance is usable rather than collapsed: LONG-only and SHORT-only
positive outcomes both occur thousands of times at every horizon. The sample
has a downward average drift, especially at 240 minutes, but hindsight direction
counts and mean returns are not predictability. A useful model must identify
the profitable side before the future quote path is known.

Next research gate:

1. Fit deliberately simple, separate LONG and SHORT expected-utility baselines
   on each fold's TRAIN rows only.
2. Select calibration/abstention thresholds from that fold's VALIDATION rows;
   never use the current prospective outcome files.
3. Pass the two side forecasts to the deterministic arbiter and report
   LONG/SHORT/NO_TRADE coverage, after-cost utility, uncertainty, and drawdown-
   aware sequential diagnostics.
4. Compare every fold against constant LONG, constant SHORT, and NO_TRADE.
5. Reject the approach if gains are merely the sample's downward drift, fail
   under higher costs, or are unstable by month/session/horizon.
6. If and only if the development candidate survives, freeze its complete
   feature/model/threshold contract and create a fresh untouched prospective
   boundary. The already-inspected development data can never become a final
   test set.

This milestone does not approve any model, shadow signal, demo order, or live
trade. The older LONG-only aligned candidate remains a background baseline and
does not constrain the two-sided model. Five focused tests and all 244 project
tests passed after this implementation.

## Two-sided linear result and bounded next experiment (14 July 2026)

The independent two-sided linear baseline is complete and rejected for
promotion. May selection chose the 240-minute horizon and produced +105.3456
ticks of overlapping-label utility per row, beating the +49.5063 always-LONG
reference. When frozen and carried into the later fold, it produced only
+20.8968 versus +205.1424 for always SHORT. June was negative and the first two
July development days were extremely positive, so the aggregate was unstable.
The positive selected-label fraction was approximately 50.25%, not evidence of
reliable direction prediction.

This is useful evidence: separate LONG/SHORT machinery works, both directions
are emitted, and the model beats NO_TRADE in aggregate, but a straight-line
relationship across the current features does not generalize robustly across
the regime change. The current model must not enter shadow or demo execution.

Next run exactly one bounded nonlinear comparison using fixed-complexity
histogram gradient boosting regressors/classifiers on the same two-sided target
dataset. Preserve the fold boundary: May may select the declared arbitration
policy; June through 2 July confirms it without reselection. Keep the current
prospective outcomes sealed. Require positive utility, superiority to the best
constant action, both directions, extra-cost survival, and positive monthly
results. If it fails, stop modifying this branch's thresholds/model family and
change the information set or decision formulation before another candidate.

Verification passed: four focused tests, all 248 project tests, dependency
consistency, compilation, and the no-order scan.

## Current controlling research step (updated 14 July 2026)

Any earlier section naming the boosted comparison as the next task is now
historical. That comparison has been run and rejected. The subsequent stability
audit found 14/20/34 severe feature shifts in May/June/partial July and
32.57%/59.30%/37.79% frozen-bin relationship sign reversals versus April.
Status is `DISTRIBUTION_AND_RELATIONSHIP_INSTABILITY_DETECTED`.

The current next task is the target-formulation audit described above: compare
raw horizon-close utility with volatility-normalized utility, MFE/MAE,
close-to-best capture, and protective-stop path behavior. No model or candidate
may be selected in that audit. The current prospective outcomes remain sealed.

## Target-formulation result and current controlling step (14 July 2026)

The target audit is complete. Volatility normalization reduced monthly effect
dispersion for only 15-minute LONG and SHORT (2 of 6 pairs), not for 60/240
minutes. Therefore absolute scale is part of the problem but not the full cause.

Every side/horizon showed material fixed-close path loss. Among paths with MFE
at least twice round-trip cost, 45.28%-53.82% ended nonpositive at the fixed
close. Median fixed-close capture of best hindsight exit was near zero or
negative for LONG and only modestly positive for SHORT. Protective-stop range
touches followed by a later positive fixed close were also material in all six
pairs. These are hindsight diagnostics; they neither prove entry predictability
nor justify removing deterministic hard stops.

Status is `FIXED_HORIZON_CLOSE_LOSES_PATH_INFORMATION`. No replacement target
is selected or approved. The current next implementation is a version-two
target contract plus synthetic path tests:

1. independent LONG/SHORT entry labels must preserve continuous normalized
   favorable/adverse opportunity and event ordering after executable costs;
2. entry labels must not encode mandatory fixed take-profit closure;
3. repeated in-position labels must compare immediate executable close with
   remaining path value, enabling future HOLD/CLOSE learning;
4. deterministic risk keeps an always-present hard safety stop outside models;
5. no real dataset rebuild or model training occurs until this contract and its
   chronology/leakage invariants are tested and locked.

After the contract is locked, build the version-two development dataset from
verified tick paths, then audit point-in-time microstructure coverage before
choosing a simple new baseline. Current prospective outcomes remain sealed.

Verification passed: three focused tests, all 257 project tests, dependency
consistency, compilation, no-order scanning, and diff validation.
## Duration-aware target geometry gate passed (17 July 2026)

The previously planned v3 repair is complete. Four variants were frozen before
v3 outcome construction: completed trailing H1 range x1.0/x1.5 over 60 minutes,
and completed trailing H4 range x1.0/x1.5 over 240 minutes. These are
measurement variants, not owner risk settings and not selected trading stops.
LONG and SHORT remain independent.

The deterministic eligibility rule uses only checkpoint time, declared maximum
horizon, and the ICMarkets broker clock. A checkpoint is excluded when the full
240-minute comparison window reaches another broker-local date. This removes
known rollover/weekend crossings without deciding eligibility from future quote
presence or price outcomes.

The controlling audit is
`icmarkets-xauusd-dynamic-target-quality-v3-20260717-01`. All technical gates
passed: eight side/probe stop rates are 5.9647%--17.1944%; eligible missing-path
rate is 2.8960%; worst month/session missingness is 4.5576%; point-in-time
microstructure coverage is 100%; ambiguity is 0/86,912. Therefore the old
duration/scale mismatch and scheduled-closure bias are repaired sufficiently
to design baselines.

This result proves neither predictability nor profitability. It did not train a
model, choose one risk variant, calculate P&L, open TEST/HOLDOUT/prospective
outcomes, or enable shadow/demo/live execution.

The next implementation is a frozen model-dataset contract and builder for
simple side-specific entry and continuation baselines. All four variants remain
separate. Training may use chronological TRAIN only; model/threshold/variant
comparison may use the declared VALIDATION process; TEST remains sealed until a
single specification passes the prior gates. HOLDOUT and prospective outcomes
remain later one-time evidence.
## Model-ready entry/continuation dataset completed (17 July 2026)

The v3 target gate has now been converted into an immutable normalized
model-ready dataset without training. It contains 14,130 point-in-time feature
snapshots, 86,912 entry examples, and 2,388,476 continuation examples. Each
feature snapshot contains 86 past-only multi-timeframe/context fields and 60
checkpoint-exclusive microstructure fields; raw absolute `close_price` is
excluded. All source examples survived the join.

The entry task does not ask a model directly to BUY or SELL. LONG and SHORT are
separate examples. For each retained H1/H4 risk variant, it records known
geometry separately from future favourable/adverse excursion, path order,
timing, and hard-stop state. The continuation task similarly keeps current
elapsed time, executable net value, and stop headroom separate from future
remaining path measurements. No best-exit or recommended-action label exists.

This design lets later models estimate path opportunity and risk while a
separate policy and deterministic risk service remain responsible for
LONG/SHORT/NO_TRADE, position size, protective stop, HOLD/CLOSE, and rejection.
The dataset itself proves alignment and leakage prevention only; it says
nothing yet about predictability, after-cost utility, or profitability.

Current status: `DYNAMIC_MODEL_DATASET_READY_FOR_BASELINE_PROTOCOL`. The next
implementation must freeze one bounded baseline-training protocol before model
fitting. It must declare separate LONG/SHORT entry objectives, continuation
objectives, chronological TRAIN/VALIDATION use, class-imbalance handling,
calibration/utility metrics, and rejection gates. All four risk variants remain
visible; TEST/HOLDOUT/prospective outcomes remain sealed until a single
specification earns their declared one-time evaluation.

## Dynamic baseline protocol gate locked (17 July 2026)

The pre-training protocol is now immutable and bound by hash to the normalized
v1 dataset. This completes the design gate; it is not a model result.

The experiment separates path opportunity from protective-stop risk. Entry
path models are LONG/SHORT and 60/240-minute specific, with duplicate x1/x1.5
path classes collapsed. Hard-stop and continuation models remain LONG/SHORT and
variant-specific. Continuation weighting gives each entry equal total base
weight across its repeated checkpoints.

The bounded candidate is L2 logistic regression with two predeclared C values.
Scaling and weights use TRAIN only. Both chronological VALIDATION folds must
pass fixed discrimination, calibration, class-support, and favourable-lift
gates. A coherent branch requires matching entry-path, hard-stop, and
continuation groups to pass. At most one branch can earn the later one-time TEST
gate. Failed groups are rejected without result-driven threshold rescue.

Current status is `LOCKED_BEFORE_BASELINE_FIT`. No model, risk variant, target,
P&L, shadow decision, or order was selected. TEST, HOLDOUT, and prospective
outcomes remain sealed.

The exact next implementation is the streaming offline baseline runner and its
immutable result artifact. It may fit only the declared 20 model groups on
TRAIN and score VALIDATION. It may not open later evidence or translate model
probabilities into trading actions.

## Dynamic baseline run interrupted; gate remains incomplete (17 July 2026)

The runner implementation passed fake-data tests, but its first real-data run
was interrupted before an immutable artifact was written. Consequently no
entry, stop-risk, continuation, coherent-branch, or model-family conclusion is
valid yet. The research state remains before the baseline-result gate.

The next action is not to continue from partial work. Re-audit and, if needed,
repair the runner; rerun all tests; then restart the entire real TRAIN/VALIDATION
experiment. TEST, HOLDOUT, prospective outcomes, P&L, shadow mode, and orders
remain sealed.

## Dynamic linear baseline rejected on real development data (17 July 2026)

The interrupted run was cleanly restarted and completed. All 20 groups and 80
C/fold fits were evaluated. Zero groups passed; therefore zero coherent
LONG/SHORT risk branches passed and no candidate earned TEST.

The result rejects this exact class-balanced, multiclass/binary L2-logistic
protocol. It does not reject every dynamic trading formulation. Convergence was
poor, but it was not the sole cause: no candidate-fold evaluation passed the
non-convergence gates either. Brier improvement versus TRAIN-prior probability
was negative for every entry, stop, and continuation evaluation. Increasing
iterations alone is therefore prohibited as a claimed rescue.

There is bounded diagnostic signal worth reformulating rather than promoting:
stop-risk AUC reached 0.60--0.77, and favourable top-decile lift often exceeded
two for continuation. Those are ranking results, while probability calibration
and proper scoring were poor. A useful trading decision needs both ranking and
reliable probability/cost interpretation.

Current controlling status is
`NO_COHERENT_DYNAMIC_BASELINE_PASSED_VALIDATION`. TEST, HOLDOUT, prospective
outcomes, P&L, shadow mode, and orders remain sealed.

The next research implementation must be frozen before fitting: a nested,
chronological calibration-aware ranking protocol. Earlier TRAIN rows fit
separate binary LONG/SHORT opportunity, hard-stop, and continuation rankers;
later TRAIN rows calibrate probabilities; existing VALIDATION rows evaluate
both ranking and proper scoring. Compare unweighted versus bounded weighting
without threshold search. Only a coherent branch that improves AUC/lift and
Brier/log-loss in both folds may become eligible for a later one-time TEST.

## Forecast-first calibration result and controlling next step (17 July 2026)

The owner clarified the final decision order: first forecast direction,
magnitude and path uncertainty; only afterward may a deterministic planner
propose stop/target geometry. The original barrier, hard-stop and continuation
questions remain valid as conditional plan-evaluation and position-management
layers. They are not discarded.

The forecast-first protocol and real run are complete. It used the existing
10,867-row full executable-path development dataset rather than stop-truncated
v3 labels. LONG and SHORT were independent at 15/60/240 minutes. Early TRAIN
fit fixed histogram-gradient rankers/regressors; horizon-purged later TRAIN
calibrated probability, bias and residual uncertainty; outer VALIDATION remained
untouched. Absolute price was excluded. No stop, take profit, probability
threshold, action policy, P&L or order was selected.

Result: 0/6 complete side-horizon packages passed and no horizon had both LONG
and SHORT forecasts. The 24 selected binary fold evaluations had AUC
0.4432--0.5475; none passed the frozen 0.55 gate. Proper-score improvement was
also insufficient. At 240 minutes the first validation fold was materially
worse than random and less calibrated. Only two isolated 15-minute magnitude
components passed one fold each; all complete packages failed comparison with
TRAIN-median magnitude references.

Status:
`NO_COMPLETE_TWO_SIDED_CALIBRATED_PATH_FORECAST_PASSED`.

This proves the earlier poor probabilities were not merely a missing sigmoid
calibration step. On full paths, the current 86 multi-timeframe/context features
do not provide stable enough direction and magnitude forecasts across the two
development periods for a trade planner. The exact model/target/information
combination is rejected. TEST, holdout, current prospective outcomes, P&L,
shadow mode and orders remain closed.

The controlling next implementation is one isolated information-set change:
join already-built checkpoint-exclusive tick-microstructure features to the
same full executable paths, creating forecast-first v2. Preserve target
definitions, nested splits, calibration, fixed model family and gates so any
difference is attributable to information rather than repeated tuning. This is
the final justified technical-price information test because microstructure
showed bounded ranking signal in the separate stop/continuation experiment.

If forecast-first v2 also fails, stop changing technical model families and
thresholds on these outcomes. The next strategic choice must be genuinely new
point-in-time information such as event/news context, or a narrower use of ML
for conditional risk/position management. The original barrier/continuation
logic remains available only after a forecast or externally defined candidate
creates a trade geometry to evaluate.

## Forecast-first v2 paired microstructure decision (17 July 2026)

Forecast-first v2 is complete and rejected. The paired design used the exact
same 10,867 full-path rows, targets, folds, nested calibration, model family and
gates for both runs. The control used 86 context predictors; the enriched run
added 60 strictly pre-checkpoint tick-microstructure predictors.

Both information sets passed integrity and chronology checks. Every forecast
checkpoint had a quality-`OK` microstructure match and no tick at or after the
checkpoint entered the features.

Both runs rejected 6/6 complete side/horizon packages. Mean selected binary AUC
changed from 0.497265 to 0.493229, and mean top-decile lift changed from
0.980010 to 0.976973. Neither run had one of its 24 binary fold evaluations
reach the frozen 0.55 AUC gate. Endpoint-direction AUC improved by only 0.004093
while meaningful-path AUC fell by 0.012165. Regression error improved by only
0.003057 relative-ratio units on average and still produced no complete
package.

Decision: `REJECT_TECHNICAL_ENTRY_PATH_FORECAST_V2`. The microstructure change
did not produce stable new information and must not trigger algorithm,
threshold, target, or fold retuning on these development outcomes. TEST,
holdout, prospective outcomes, P&L, shadow mode and order execution remain
sealed.

This decision closes the current technical-price entry-forecast research
branch; it does not declare all market prediction impossible and does not
discard deterministic risk controls or the later conditional
barrier/stop/continuation layer.

The next research gate is an event-information feasibility and point-in-time
availability audit. Before training anything, define official/free sources and
arrival semantics for scheduled macro events relevant to gold, distinguish
historically reconstructable values from prospectively collectible values, and
reject any field that would be backdated or leak a revision. Existing
FRED/ALFRED macro levels may be reused, but event timestamps and release
surprises require their own provenance.

If zero-paid event data cannot meet that gate, freeze the entry branch and
limit the next ML experiment to a conditional risk/position-management
screener using the previously measured stop/continuation ranking signal. Such
a model may veto or manage an externally defined candidate; it may not be
presented as a profitable or approved entry strategy. No deep learning,
reinforcement learning, paid source, TEST/HOLDOUT opening, shadow promotion, or
order submission is authorized by this result.

## Event-information feasibility decision (17 July 2026)

The zero-paid source and availability gate passed with explicit limitations.
The reviewed source register contains BLS, BEA, Federal Reserve Board, Census,
and FRED/ALFRED. All are free and authoritative for their own releases. Four
provide historical schedules, all five can support prospective polling, and
none provides a comprehensive official market-consensus forecast.

The audit also verified the existing 2,478-row FRED/ALFRED vintage snapshot for
`DFII10`, `DGS10`, `DGS2`, and `DTWEXBGS`. It remains valid for slow as-of
dollar/yield levels. It is not an exact event schedule, historical arrival-time
record, or consensus feed.

Controlling status:
`ZERO_PAID_EVENT_COLLECTION_FEASIBLE_WITH_LIMITS`.

Allowed research path:

- reconstruct official event identity, period, and scheduled time for
  historical event-lockout research;
- add release-specific archive parsers for selected first-release actual,
  previous-as-known, and revision values;
- prospectively collect provider publication metadata, raw payload hashes, and
  local `system_received_at` timestamps;
- derive official actual-minus-previous only from the same valid release
  version.

Prohibited path:

- do not call a scheduled time an actual receive time;
- do not backdate a currently retrieved page or revised series;
- do not synthesize consensus from later market commentary;
- do not calculate consensus surprise while consensus is absent;
- do not train a new event model before normalized event storage and
  point-in-time replay are implemented and audited.

Initial priority is BLS CPI/employment/PPI, then Federal Reserve FOMC
communications, BEA PCE/GDP, and Census retail sales/durable goods.

No network source payload, market outcome, TEST/HOLDOUT, prospective outcome,
model, P&L, or execution state was opened by this audit. The result establishes
data-plumbing feasibility only; it does not rescue or approve the technical
entry model.

The next implementation is the normalized `MacroRelease` schema, immutable
append-only storage, read-only gateway interface, and fake adapter tests. The
first real adapter afterward should implement BLS schedule/release collection
with local arrival stamping before parsing. Consensus remains nullable and
blocked. Only after point-in-time replay proves exactly what was known may an
event lockout or event-feature experiment be designed.

## Normalized event-pipeline gate passed on fake data (17 July 2026)

The schema/storage/interface gate is complete. A synthetic CPI event was
observed first as scheduled and later as released. Both raw messages and both
normalized versions were stored in one immutable batch with source hashes and
separate revision IDs.

The test intentionally placed false 2099 receive timestamps inside both
provider payloads. The collector envelope ignored them and stamped trusted
local 2026 arrival times before parsing. The released version recorded provider
publication at 12:30:00 UTC and local receipt at 12:30:02 UTC, producing a
measured two-second arrival lag. Consensus remained null.

The normalized schema now enforces:

- timezone-aware schedule/observation/publication/receipt/processing times;
- publication, receipt, and processing chronology;
- pre-release consensus provenance when consensus ever exists;
- no consensus surprise without actual and consensus;
- exact official actual-minus-previous arithmetic;
- payload hash and source-message binding;
- immutable event revision identities;
- explicit legal retention mode.

Storage is append-only by immutable collection batch. A collector adds a new
batch ID; it never edits an older schedule or release. This preserves what the
system knew at each observation time.

Controlling engineering status:
`FAKE_EVENT_PIPELINE_READY_FOR_ONE_REAL_SCHEDULE_ADAPTER`.

This is not a research-edge status. No real provider, release outcome, market
outcome, TEST/HOLDOUT, prospective outcome, model, P&L, shadow mode, demo, or
live order path was opened. The event branch has working chronology and storage
plumbing but zero evidence yet that event information improves XAUUSD
decisions.

The next implementation is restricted to the official BLS schedule adapter:

1. dependency-injected read-only HTTP transport;
2. official ICS calendar retrieval;
3. local UTC receipt before parsing;
4. CPI, PPI, and Employment Situation schedule normalization;
5. schedule update/cancellation/reschedule versioning;
6. metadata-only raw retention unless a separate legal review permits more;
7. immutable new batch per collection cycle;
8. fake HTTP tests for valid, duplicate, malformed, partial, and failed
   responses.

Do not collect BLS actual values, train event models, join market outcomes, or
design event trading rules during that adapter step.

## Official BLS schedule gate passed (17 July 2026)

Status: `BLS_SCHEDULE_COLLECTION_READY`.

The real official ICS endpoint was collected twice. Each response contained
313 VEVENT records, of which 69 were the frozen CPI, PPI, or Employment
Situation families. There were 244 intentionally ignored events, zero
duplicate selected UIDs, and 69 scheduled normalized records.

The second immutable observation used the first as comparison evidence:

- new: 0;
- unchanged: 69;
- rescheduled: 0;
- cancelled: 0;
- reactivated: 0;
- removed: 0;
- other changed: 0.

The result validates the source transport, calendar parsing, BLS Eastern-to-UTC
policy, stable UID comparison, append-only history, metadata-only retention,
and safe failure behavior. It does not validate any market prediction.

No actual release numbers or consensus estimates were collected. No XAUUSD
price outcome, TEST, HOLDOUT, prospective outcome, model training, P&L,
shadow decision, demo order, or live order was opened. Consequently this
result neither rescues nor further rejects the already rejected technical
entry model.

Controlling next gate:
`BLS_RELEASE_VALUE_CONTRACT_REQUIRED`.

Before parsing release numbers, freeze exactly which official measurements
each family means:

1. CPI: headline and core measures with explicit monthly/annual and
   seasonal-adjustment identity;
2. PPI: final-demand headline/core measures with explicit unit and adjustment;
3. Employment Situation: nonfarm payroll change, unemployment rate, and any
   chosen earnings measure with explicit units.

Every normalized actual must identify event period, first release versus
revision, official publication time when available, trusted local arrival,
source message/hash, and unit. A later revised page must never be presented as
the value known at the original release time. Consensus remains null and
surprise remains prohibited.

Implement and test that release-value contract and a fake-HTTP-first adapter
before collecting real actuals. Do not reopen rejected technical outcomes or
train an event model during the contract/adapter gate.

## BLS release-value contract gate passed (17 July 2026)

Status: `BLS_RELEASE_VALUE_CONTRACT_READY_FOR_PROSPECTIVE_COLLECTOR`.

The 12-measurement meaning is frozen and hash-bound:

- CPI headline/core monthly and annual percent changes;
- PPI final-demand/core monthly and annual percent changes;
- payroll change, unemployment-rate level, and hourly-earnings monthly/annual
  changes.

Each definition identifies BLS series, unit, adjustment, transformation, and
revision policy. A release must provide all four measurements for its family
or fail atomically.

The fake-HTTP adapter gate passed for all three families. It verified correct
positive, negative, zero, percentage, and thousand-person values; exact
schedule/publication binding; UTC conversion; two-second local arrival;
metadata-only retention; immutable first-release identity; and null consensus.

A key anti-leakage rule is now enforced: a first-release snapshot must be
received within 300 seconds of official publication. Therefore the already
published July pages cannot now be downloaded and falsely treated as if this
project had observed them at release time. Their values may only be used later
under an explicitly historical/retrieval-time role, never as reconstructed
prospective arrival evidence.

The synthetic artifact contains no real BLS actuals and no XAUUSD outcomes.
It does not change the rejected status of the technical model and does not
show that economic releases predict gold. It proves only that the future
collector will preserve value meaning and chronology correctly.

Controlling next gate:
`REAL_PROSPECTIVE_BLS_RELEASE_COLLECTOR_REQUIRED`.

The next implementation must:

1. load and hash-verify an immutable BLS schedule batch;
2. select exactly one active CPI, PPI, or Employment Situation event;
3. refuse requests before its scheduled publication time;
4. poll only during a bounded five-minute first-release window;
5. stamp every HTTP response with local UTC receipt before parsing;
6. require all four contracted measurements;
7. save one immutable real-provider release batch;
8. keep consensus, XAUUSD outcomes, training, P&L, shadow mode, and orders
   closed.

No event-feature model should be trained until enough genuine prospective
release snapshots exist and their point-in-time replay has passed audit.

## Prospective BLS collector gate passed (17 July 2026)

Status: `BLS_PROSPECTIVE_FIRST_RELEASE_COLLECTOR_READY`.

The bounded collector is implemented and tested. It can list exact active
events from the hash-verified real schedule and can collect one selected
release only from its official publication second through 300 seconds later.
It never waits across the embargo: an early invocation exits and performs no
release-page request.

At publication time, BLS may briefly serve the previous page or a partial
update. The collector may retry inside the same five-minute window, retaining
only response metadata. It writes an immutable release batch only after all
four contracted family measurements parse together. Exhausting the window
writes no partial artifact.

The existing real schedule lists the next selected event:

- Employment Situation;
- event ID `BLS:93d74a64-1477-4579-b110-b4981fb17f32`;
- 7 August 2026 at 12:30 UTC (18:30 Bangladesh time).

No real future release value was available to collect on 17 July. Therefore
this gate is positive chronology/collection evidence only. It does not improve
forecast accuracy, demonstrate an XAUUSD edge, calculate P&L, or approve a
model.

Automated verification:

- five prospective-collector tests passed;
- 18 focused BLS tests passed;
- all 319 project tests passed;
- dependency and compilation checks passed.

### Next event-research step

Operate the collector for each future CPI, PPI, and Employment Situation
release, beginning with the 7 August event. Each successful release requires a
new immutable collection ID. Refresh and compare the official schedule shortly
before each event so a stale calendar cannot authorize collection at an old
time. Keep consensus null and keep XAUUSD outcomes sealed during collection.

Engineering does not need to stop while waiting. The next safe implementation
can add the second official event family, beginning with a fake-transport-first
Federal Reserve FOMC schedule/statement metadata adapter. It must use the same
trusted-arrival, immutable-storage, and no-outcomes rules. Do not train an
event model until enough genuine prospective observations exist.

## FOMC schedule and statement-metadata gate passed (19 July 2026)

Status: `FOMC_METADATA_SOURCE_READY`.

The second official zero-paid event source is connected. Production gateways
and adapters were built against the official Federal Reserve meeting-calendar
HTML and monetary-policy RSS formats, while automated tests use injected fake
HTTP only.

Real immutable results:

- 56 regular meetings across 2021–2027;
- 28 SEP-marked meetings;
- one notation vote intentionally ignored;
- 44 already-published statement links;
- 15 current RSS items, of which four are exact 2026 FOMC statements and 11
  unrelated monetary-policy releases were ignored.

The next regular meeting is 28–29 July 2026. Its current conservative lockout
timestamp is 29 July at 18:00 UTC, corresponding to the standard 2:00 p.m.
Eastern release convention. This time is explicitly tentative because the
calendar page provides the meeting dates but does not explicitly confirm the
future statement time.

Historical RSS statement rows preserve both:

- the official statement `pubDate`; and
- the actual 19 July local collection receipt.

They do not pretend that the project received January–June statements at their
original release times.

This gate improves scheduled-event awareness and future collection readiness.
It does not improve the rejected technical model, establish FOMC predictive
value, extract sentiment, calculate P&L, or approve trading.

Verification:

- six focused FOMC tests passed;
- 24 combined FOMC/BLS tests passed;
- all 325 project tests passed;
- dependency and compilation checks passed;
- both real artifacts loaded through full hash verification.

### Controlling next gate

`PROSPECTIVE_FOMC_STATEMENT_COLLECTION_REQUIRED`.

Before the 28–29 July meeting, implement a bounded prospective coordinator
that:

1. refreshes and hash-verifies the meeting schedule;
2. selects exactly the 29 July statement event;
3. treats 2:00 p.m. Eastern as a tentative polling anchor, not confirmed source
   fact;
4. polls official monetary-policy RSS only inside a bounded window;
5. accepts the event only when an exact official statement item appears;
6. uses the RSS `pubDate` as provider publication and local clock as arrival;
7. stores metadata first and leaves statement-text extraction for a separate
   reviewed contract;
8. keeps XAUUSD outcomes, training, P&L, shadow mode, and orders closed.

Normal non-event XAUUSD model work remains a parallel branch; FOMC metadata is
additional context and a potential lockout, not the primary price model.

## Prospective FOMC coordinator gate passed (19 July 2026)

Status: `PROSPECTIVE_FOMC_COORDINATOR_READY_WAITING_FOR_EVENT`.

The coordinator now proves, before any release polling, that:

1. the selected event is exactly
   `FED:FOMC:20260729:STATEMENT`;
2. the event comes from a hash-verified real Federal Reserve schedule;
3. its 18:00 UTC timestamp is visibly tentative;
4. the target is absent from a hash-verified real RSS baseline;
5. that baseline was captured before the polling window;
6. network access is permitted only from 17:55 through 18:15 UTC;
7. only the exact official RSS statement item can be persisted;
8. a missing event produces no partial artifact.

The real status command passed against the 19 July artifacts and returned
`WAITING`. It made no network call. Twelve focused tests and all 331 project
tests passed.

Research conclusion: this gate neither rescues nor further rejects the
technical model. It contributes point-in-time event context and a future
deterministic safety input. No real July statement has been collected, no
statement content was interpreted, and no XAUUSD outcome was opened.

### Controlling next engineering gate

`DETERMINISTIC_EVENT_REGIME_CONTEXT_REQUIRED`.

Build a schedule-only context layer that combines hash-verified BLS and FOMC
events and returns one of:

- `NORMAL`;
- `PRE_EVENT_LOCKOUT`;
- `EVENT_WINDOW`;
- `POST_EVENT_STABILIZATION`.

This is not an event-direction predictor. It must ensure that ordinary
non-news timestamps remain available to the normal price/microstructure branch
while deterministic risk logic can block scheduled high-risk windows. Keep
market outcomes, model training, P&L, shadow execution, and orders closed.

Operationally, refresh the FOMC schedule and RSS baseline before 17:55 UTC on
29 July, then run the prospective collector in the documented foreground
window. The event collector does not run in the background.

## Deterministic event-regime context gate passed (19 July 2026)

Status: `DETERMINISTIC_EVENT_REGIME_CONTEXT_READY`.

The project now has the blueprint's first-version scheduled-event role:
official events become deterministic risk context before any attempt to use
news as a directional signal.

The fixed initial policies are:

- CPI/PPI/Employment: 15-minute pre-lockout, 5-minute event window, then
  30-minute stabilization;
- FOMC: 30-minute pre-lockout, 15-minute event window, then 60-minute
  stabilization.

These durations are safety defaults, not optimized parameters and not
profitability claims. A later approved research protocol may compare
alternatives without rewriting historical results.

Real schedule-only verification around the 29 July FOMC anchor produced:

- `NORMAL` at 17:20 UTC;
- `PRE_EVENT_LOCKOUT` at 17:45 UTC;
- `EVENT_WINDOW` at 18:05 UTC;
- `POST_EVENT_STABILIZATION` at 18:30 UTC;
- `NORMAL` again at 19:15 UTC.

Therefore the implementation does not eliminate ordinary technical trading or
label all gold movement as news. It identifies only bounded scheduled-event
intervals. The normal price/microstructure branch remains responsible outside
them.

The service also:

- hash-verifies both official schedule snapshots;
- rejects future schedule observations in historical classification;
- selects a later known schedule revision when supplied;
- ignores cancelled releases;
- resolves overlap by the most restrictive state;
- keeps every overlapping event in the audit explanation;
- uses no prices, outcomes, training, P&L, MT5, or orders.

Eight focused tests and all 339 project tests passed. The result is positive
risk-engineering evidence only. It does not improve model accuracy or approve
the current model.

### Controlling next gate

`REJECT_ONLY_EVENT_PROPOSAL_GATE_REQUIRED`.

Implement a deterministic wrapper around a synthetic research/shadow
LONG/SHORT/NO_TRADE proposal:

1. load the event context;
2. permit an existing proposal to remain eligible only in `NORMAL`;
3. convert LONG or SHORT to `NO_TRADE_EVENT_LOCKOUT` in every non-normal state;
4. preserve event IDs and reason codes in the decision explanation;
5. never create a LONG or SHORT proposal from `NO_TRADE`;
6. never alter direction, manage a position, open outcomes, train a model,
   calculate P&L, contact MT5, or submit orders.

This gate should use synthetic proposals and fake schedules first. It is a
reject-only safety integration, not a trading implementation.

## Reject-only event proposal gate passed (29 July 2026)

Status: `REJECT_ONLY_EVENT_PROPOSAL_GATE_READY_SYNTHETIC`.

The independent event-risk boundary now consumes an existing entry proposal
without reading or changing model calculations. Its permitted transformations
are intentionally asymmetric:

- LONG may remain LONG or become NO_TRADE;
- SHORT may remain SHORT or become NO_TRADE;
- NO_TRADE may only remain NO_TRADE.

It can never perform:

- NO_TRADE to LONG/SHORT;
- LONG to SHORT;
- SHORT to LONG.

In `NORMAL`, LONG and SHORT are preserved. In `PRE_EVENT_LOCKOUT`,
`EVENT_WINDOW`, and `POST_EVENT_STABILIZATION`, both directions become
`NO_TRADE_EVENT_LOCKOUT`. Original NO_TRADE decisions retain
`PROPOSAL_ALREADY_NO_TRADE`.

The synthetic gate result was:

- seven scenarios;
- two normal directional proposals preserved;
- three event-risk directional proposals rejected;
- no NO_TRADE escalation;
- no direction reversal;
- no real schedule, price, outcome, training, P&L, MT5, or order access.

Eight focused tests and all 347 project tests passed.

Research conclusion: this improves deterministic safety but supplies no
forecasting edge and does not change the rejected/unapproved status of the
current technical model. It provides a reusable proof that event risk can only
remove, never manufacture, entry intent.

### Controlling next gate

`TWO_SIDED_DECISION_EVENT_GATE_ADAPTER_REQUIRED`.

After completing the time-sensitive 29 July FOMC collection, implement a typed
synthetic adapter that:

1. accepts an existing `TwoSidedDecision`;
2. copies its LONG/SHORT/NO_TRADE action into `EntryProposal` without changing
   scores, probabilities, utility, or reason codes;
3. applies the independent event gate;
4. writes an immutable audit containing pre-gate and post-gate decisions;
5. proves an event gate cannot promote a rejected model decision;
6. keeps real outcomes, training, shadow activation, P&L, MT5, and orders
   closed.

The event-safety branch then has a complete research-to-risk boundary and can
pause while the primary normal-market model research continues.

## 30 July FOMC prospective observation disposition

Status: `MISSED_PROSPECTIVE_WINDOW_NO_ARTIFACT_WRITTEN`.

The refreshed Federal Reserve feed arrived at 18:20:32 UTC, after the 18:00
publication and the 18:15 prospective close, and already contained the target.
The collector failed safely. This sample must not be called pre-event or
prospective and must not be backdated. It remains retrieval-time metadata only.

This operational miss does not invalidate the event-regime or proposal-gate
code. It reduces the prospective event sample count by one.

## Two-sided decision/event-gate adapter gate passed (30 July 2026)

Status: `TWO_SIDED_DECISION_EVENT_GATE_ADAPTER_READY_SYNTHETIC`.

The complete synthetic research-to-event-risk boundary is now demonstrated:

1. LONG and SHORT are assessed by the independent arbiter;
2. its complete result is snapshotted before risk gating;
3. only its action is copied into a non-execution proposal;
4. normal context preserves LONG/SHORT;
5. event context rejects both directions symmetrically;
6. NO_TRADE remains NO_TRADE;
7. scores, probabilities, utility, eligibility, and reasons remain unchanged;
8. immutable hashes make later audit modification detectable.

Six scenarios produced two normal directions preserved, two event directions
rejected, zero source-decision changes, zero escalations, and zero reversals.
No real schedule, price, outcome, training, shadow, P&L, MT5, or order path was
opened.

Research conclusion: this is positive safety/integration evidence, not a
forecasting or profitability improvement. It closes the scheduled-event
adapter task without approving a model for trading.

Verification: six focused tests and all 353 project tests passed; the synthetic
CLI audit reported no changed decisions, escalations, reversals, training, or
orders; dependency and compilation checks passed.

### Controlling next gate

`NORMAL_MARKET_MODEL_EVIDENCE_REASSESSMENT_REQUIRED`.

Pause event-safety implementation. Build one read-only, development-only
inventory of the latest normal-market artifacts and exact rejection reasons.
Use it to select one justified next model experiment. Do not open TEST,
holdout, prospective outcomes, trade P&L, MT5 execution, or orders.

## Normal-market evidence reassessment completed (30 July 2026)

Status: `NORMAL_MARKET_MODEL_EVIDENCE_REASSESSMENT_COMPLETE`.

The hash-verified inventory covered eight reviewed artifacts: six model
experiments and two diagnostics. All six model experiments were rejected and
zero were promoted:

- two-sided linear failed confirmation against the best constant and failed
  month positivity;
- two-sided boosted was negative in confirmation, failed the constant and
  linear references, failed cost stress, and failed month positivity;
- dynamic entry/stop/continuation passed 0/20 model groups and no coherent
  branch;
- calibrated path v1 passed 0/6 complete side/horizon packages;
- paired-context calibrated path v2 passed 0/6;
- microstructure calibrated path v2 passed 0/6.

The two diagnostics explain why another immediate retune is not justified:

- month-to-month feature distributions shifted and feature/outcome
  relationships frequently changed sign;
- all six target/path pairs had high giveback and high stopped-winner
  behavior, showing that fixed-horizon closes discard important path
  information.

Research conclusion:

- `CURRENT_NORMAL_MARKET_MODEL_BRANCH_REJECTED`;
- dead-end scope:
  `CURRENT_TECHNICAL_INFORMATION_AND_MODEL_FORMULATIONS`;
- project dead end: false;
- approved trading model: none.

The inventory performed no new training and opened no later outcomes. It
selects no model. It justifies freezing a different protocol direction:
`REGIME_ADAPTIVE_TWO_SIDED_FORECAST`.

### Controlling next gate

`REGIME_ADAPTIVE_TWO_SIDED_PROTOCOL_REQUIRED`.

Before any training, freeze:

1. independent LONG and SHORT forecasts;
2. normal scheduled-event context for entry research;
3. rolling chronological train/calibration/validation folds;
4. TRAIN-only regime and feature-drift definitions;
5. NO_TRADE outside training support;
6. separate entry-path, hard-stop, and continuation targets;
7. NO_TRADE and best-constant comparators;
8. fixed discrimination, calibration, utility, coverage, drift, and
   month/regime stability gates;
9. sealed TEST, holdout, prospective outcomes, P&L, shadow, MT5, and orders.

This next gate is protocol design only. It must not train or select another
model before the rules are immutable.

## Regime-adaptive two-sided protocol locked (30 July 2026)

Status: `REGIME_ADAPTIVE_TWO_SIDED_PROTOCOL_LOCKED_NO_TRAINING`.

The protocol asks whether recent-window fitting plus explicit regime/drift
abstention generalizes better than rejected fixed-across-month formulations.

Frozen folds:

- April 6–30 fit, May 1–15 calibrate, May 16–31 validate;
- May 1–31 fit, June 1–15 calibrate, June 16–30 validate;
- partial July excluded and 240-minute boundary purges required.

FIT only defines session/H1-volatility/H1-efficiency regimes, minimum support,
1st–99th percentile row support, and PSI drift. Unknown event context,
non-normal events, unsupported regimes, outliers, or PSI above `0.25` force
NO_TRADE.

This is not upward-only: LONG and SHORT are independent. Entry path, hard-stop
risk, and continuation remain separate. Volatility stop probes are
measurements, not chosen stops, and horizons are not forced exits.

Histogram gradient boosting is fixed without search to isolate adaptation and
abstention—not because the earlier boosted result succeeded. Every component
must pass both folds, stable-regime and constant-action comparisons, coverage,
calibration, utility, and cost stress without result-driven rescue.

No model was trained. Five focused and all 364 tests passed.

### Controlling next gate

`REGIME_ADAPTIVE_DATASET_ADAPTER_REQUIRED`.

The adapter must assign frozen roles, classify point-in-time event context,
derive regime/support/drift values from FIT only, preserve side/task targets,
and report quality/coverage before fitting. TEST, holdout, prospective,
training, P&L, shadow, MT5, and orders stay closed.

## Regime-adaptive adapter result (1 August 2026)

The adapter implementation passed, but the experiment is not yet eligible to
train.

Measured result:

- 14,130 source feature checkpoints;
- 56,520 fold/horizon annotations;
- 36,684 FIT/calibration/validation annotations;
- 84 correctly purged boundary annotations;
- fold 1: 19 supported regimes;
- fold 2: 22 supported regimes;
- 36,684 in-fold annotations with unknown as-of event context;
- zero model-eligible annotations.

This narrows the problem. There are enough FIT checkpoints to support many
session/volatility/efficiency regimes. The rejection is not caused by a lack
of regime cells. It is caused by schedule provenance: BLS and FOMC schedule
snapshots were first retrieved in July, after the April-June development
checkpoints. Backdating those retrievals would create future leakage.

No outcomes were opened and no model was trained. Therefore this result says
nothing new about forecast accuracy or profitability. It says the currently
locked normal-event-only protocol cannot legally consume its historical rows
until schedule coverage is resolved.

### Controlling next gate

`HISTORICAL_EVENT_SCHEDULE_RECONSTRUCTION_PROTOCOL_REQUIRED`.

The next implementation is protocol/feasibility work, not model fitting:

1. inventory official zero-paid BLS and Federal Reserve historical schedule
   evidence;
2. define what proves a release time was known before each checkpoint;
3. keep local retrieval time distinct from official publication/effective
   time;
4. reconstruct only events with adequate official provenance;
5. keep every unverifiable checkpoint as event-context unknown;
6. forbid release values, outcomes, prices, TEST, holdout, prospective results,
   and model metrics from influencing the reconstruction rule;
7. rerun the adapter only after that protocol is frozen and reviewed.

If official as-of schedule evidence is inadequate, the project must explicitly
choose between a documented development-only historical calendar assumption
or retaining NO_TRADE for affected history. That choice must be made before
seeing new model results; the adapter must not silently weaken its own gate.

## Historical schedule reconstruction protocol result (1 August 2026)

Status: `HISTORICAL_EVENT_SCHEDULE_RECONSTRUCTION_RULES_LOCKED`.

The project has not yet reconstructed the calendars. It has frozen what counts
as valid evidence before any historical payload or model result is opened.

Two modes are now explicit:

1. `STRICT_ASOF` can authorize a historical model row only when official
   provider metadata proves the complete relevant calendar was available
   before that checkpoint.
2. `RETROSPECTIVE_SAFETY_MASK` can remove eventual event windows for a
   sensitivity diagnostic, but cannot authorize training, select a model, or
   contribute to promotion evidence.

FOMC feasibility is strong: a dated Federal Reserve press release from
9 August 2024 announced the 2026 meeting dates and the ordinary statement time
well before April-June 2026. Later dated official changes would supersede it
only after their publication.

BLS feasibility remains conditional: each April-July monthly official calendar
must be downloaded and audited. Its visible last-modified date must precede the
pre-event boundary, and the same page must contain complete CPI, PPI, and
Employment Situation schedule information. The current ICS snapshot collected
in July is prospective evidence from July onward, not proof of April knowledge.

No new model evidence exists. The 36,684 adapter rows remain blocked and model
status remains `NO_MODEL_APPROVED_FOR_TRADING`.

### Controlling next gate

`HISTORICAL_EVENT_SCHEDULE_EVIDENCE_COLLECTOR_AND_COVERAGE_AUDIT_REQUIRED`.

The next implementation must:

1. download the official dated FOMC schedule announcement read-only;
2. download official BLS monthly schedule pages for every development month;
3. stamp current retrieval time before parsing and retain payload hashes;
4. parse provider publication/last-modified evidence independently;
5. normalize selected event families and any dated revisions;
6. calculate strict coverage intervals and checkpoint counts without prices,
   targets, model metrics, or outcomes;
7. write an immutable quality report showing known, unknown, conflicting, and
   event-lockout coverage;
8. leave the existing adapter untouched until the coverage report is reviewed.

## Historical schedule evidence coverage result (2 August 2026)

Status: `PARTIAL_STRICT_ASOF_EVENT_COVERAGE_AVAILABLE`.

The collector/audit gate is complete. Five official pages were retained by
SHA-256 and normalized to 20 scheduled events. Across 36,684 in-fold
annotations, 29,340 (79.9804%) have strict schedule coverage, 29,076 are
strict-normal, 264 are event lockouts, and 7,344 remain strict-unknown.

The unknown rows are intentional. The BLS May page becomes conservatively
effective on 7 May and the June page on 11 June, so earlier checkpoints cannot
claim final-calendar knowledge. April is covered; partial July stays excluded.

This clears the event-context blocker for about four-fifths of development
annotations. It does not prove better predictions or profitability: no target,
outcome, model, accuracy, utility, P&L, TEST, holdout, or prospective result was
opened.

### Controlling next gate

`INTEGRATE_HASHED_EVIDENCE_WITH_REGIME_ADAPTER_AND_RERUN_ELIGIBILITY_WITHOUT_TRAINING`.

The next adapter must consume the evidence artifact by hash, retain existing
fold/purge/regime/support/drift rules, authorize only strict-normal rows, leave
lockout and unknown rows NO_TRADE, and report eligibility by fold, horizon,
month, and regime before targets or training are opened.

## Evidence-backed adapter result (2 August 2026)

Status: `BLOCKED_NO_ELIGIBLE_CALIBRATION_OR_VALIDATION_ROWS`.

The strict event evidence integration is complete and hash-bound. It produced
11,024 eligible annotations (5,512 unique checkpoints), but every one is FIT.
Calibration and validation each have zero eligible rows.

The event gate is no longer the only blocker:

- 7,344 annotations remain event-context unknown;
- 264 are scheduled-event lockouts;
- 10,024 are outside FIT-derived feature support;
- 7,734 are blocked by the frozen PSI drift rule;
- 294 have insufficient/unknown drift evidence.

Calibration is mostly blocked by unknown early-month schedules plus support
and drift. Validation has known event context but is completely blocked by
support and drift. Therefore opening targets or fitting on the available FIT
rows would not create a valid chronological experiment: there would be no
eligible later data on which to calibrate or validate it.

The canonical artifact is
`icmarkets-xauusd-regime-adaptive-event-evidence-v3-20260802-01`. The earlier
v2 artifact is superseded because its summary did not separate eligible rows
by role.

### Controlling next gate

`AUDIT_SUPPORT_AND_DRIFT_REJECTIONS_BY_ROLE_REGIME_AND_FEATURE_WITHOUT_OUTCOMES_OR_RETUNING`.

The next diagnostic must use annotations and FIT references only. It will
measure feature-level p01/p99 failures, PSI contributors, prior-window sample
capacity, and independent gate survival by role/fold/regime. It cannot alter
the frozen thresholds, inspect targets, train, calculate P&L, or open later
outcomes. Its result will determine whether a new pre-registered support/drift
protocol is justified or this regime-adaptive branch should be closed.

## Regime support/drift bottleneck result (2 August 2026)

Status: `BLOCKED_DRIFT_GATE_HAS_ZERO_EVENT_NORMAL_EVALUATION_SURVIVORS`.

The no-outcome diagnostic proves support is not the zero-capacity gate. Of
18,820 calibration/validation annotations, 13,226 pass normal-event context,
11,686 pass row support independently, and 8,028 pass event plus support. Zero
pass drift, so zero pass all gates.

The frozen PSI uses the previous 24 hours within each fine regime. Evaluated
windows contain only 1-38 observations, median 9, and all fewer than 100.
Ten-bin PSI from those sparse samples produces minimum 2.58 and median 9.24
against a 0.25 block threshold. All 13,978 calculable rows block and 4,842 are
unknown.

This is a methodology-capacity failure, not evidence that price behaviour is
universally unpredictable. It also does not establish that a replacement
drift method will rescue model performance. No target or outcome was opened.

### Controlling next gate

`LOCK_REVISED_REGIME_DRIFT_CAPACITY_PROTOCOL_BEFORE_ADAPTER_RERUN`.

The next protocol must pre-register a sample-capacity-aware drift design. It
must define grouping/window, minimum current sample, reference bins or an
alternative distance measure, warning/block rules, insufficient-capacity
action, and immutable evaluation criteria using metadata only. Event and row
support stay unchanged. No threshold sweep, target access, training, P&L,
TEST, holdout, prospective outcome, shadow, MT5, or order access is permitted
before that protocol is locked.

## Revised drift-capacity protocol decision (2 August 2026)

Status: `REVISED_REGIME_DRIFT_CAPACITY_RULES_LOCKED`.

The replacement protocol is now immutable and bound to the exact diagnostic
that found 18,820 evaluation annotations, 8,028 normal-event plus row-support
survivors, zero drift survivors, and previous-window samples with median 9 and
maximum 38.

The replacement changes only the capacity mechanics of the drift safety gate:

1. Drift is grouped by trading session, not each fine regime.
2. Current evidence uses the preceding 168 hours, strictly before checkpoint.
3. Each session needs 500 FIT reference observations and 100 current rows.
4. FIT-session quintiles create five bins.
5. A 0.5 count is added per bin only to keep PSI logarithms finite.
6. The original 0.10 warning and 0.25 block thresholds remain unchanged.
7. Insufficient capacity is `NO_TRADE_DRIFT_CAPACITY_UNKNOWN`.

Chronology, strict event context, fine-regime support definitions, p01-p99 row
support, sides, tasks, 60/240-minute horizons, and risk probes do not change.
Only one replacement may be evaluated; window/bin/threshold sweeps are
forbidden. This prevents choosing a method merely because it gives a desired
answer on already-seen evaluation rows.

No predictive result exists from this step. No target, outcome, TEST, holdout,
prospective outcome, feature value, model, P&L, shadow session, MT5 connection,
or order was opened. The protocol proves only that the next capacity test was
specified before its result.

### Controlling next gate

`BUILD_METADATA_ONLY_REVISED_DRIFT_ADAPTER_AND_AUDIT_CALIBRATION_VALIDATION_CAPACITY`.

The next implementation must:

1. consume the canonical protocol by manifest and internal hashes;
2. preserve event, chronology, regime, support, side/task/horizon, and risk
   metadata;
3. calculate only the frozen session-level FIT/current drift metadata;
4. fail closed when reference/current capacity is insufficient;
5. report reference/current capacity, drift states and PSI drivers by fold,
   role, session, and horizon;
6. report combined event/support/drift eligibility;
7. require at least 500 eligible rows in each FIT, calibration, and validation
   fold/horizon before any later target join;
8. keep targets, outcomes, TEST, holdout, prospective outcomes, training, P&L,
   shadow, MT5, and orders closed.

If this one pre-registered replacement fails the row-capacity gate, close this
revised regime-adaptive branch rather than redesigning drift repeatedly around
observed results.

## Revised drift-capacity evaluation result (2 August 2026)

Status: `REVISED_DRIFT_CAPACITY_GATE_FAILED_BRANCH_CLOSED`.

The sample-capacity redesign succeeded at its narrow engineering purpose. All
18,820 evaluation annotations now have enough recent same-session observations
(generally 192-300), versus 1-38 under the old method. Sixteen of twenty
reference cells are supported; the four unsupported cells are unused `OTHER`
sessions. No evaluation row is capacity-unknown.

The fixed-reference market-condition gate nevertheless fails:

- 18,336 evaluation annotations are PSI `BLOCK`;
- 484 are `WARNING`; none are `OK`;
- only 22 annotations pass event, p01-p99 support, and drift together;
- FIT retains 11,024 eligible annotations;
- calibration retains zero;
- validation retains 22 total, eleven per fold-2 horizon;
- all eight required calibration/validation group-role checks are below 500.

Average H1 spread is the largest PSI contributor in 10,884 rows. Tick
intensity leads 4,784, 15-minute realized volatility 2,902, and H1 range 250.
The result is therefore no longer an artifact of tiny PSI samples. It shows
that these market-condition distributions moved too far from the fixed FIT
references for this pre-registered formulation to provide a usable
chronological calibration/validation experiment.

This is not evidence that all gold prediction is impossible. It is evidence
that a model trained against one fixed earlier reference and protected by this
gate cannot be honestly calibrated or validated on the later periods. Per the
locked failure action, no further PSI window, grouping, bin, smoothing, or
threshold redesign is allowed within this branch.

No targets, outcomes, TEST, holdout, prospective outcomes, model training,
P&L, shadow mode, MT5 connection, or order path was opened. Current system
status remains `NO_MODEL_APPROVED_FOR_TRADING`.

### Controlling next gate

`LOCK_ROLLING_WALK_FORWARD_ADAPTATION_PROTOCOL_AS_A_NEW_BRANCH_WITH_TARGETS_SEALED`.

This must be a distinct research hypothesis, not a rescue edit. Before any
label or outcome is opened, lock:

1. trailing training lookback and refit cadence;
2. strictly chronological FIT/calibration/validation windows and purge;
3. minimum rows and market-session coverage per refit;
4. independent LONG and SHORT forecast outputs plus NO_TRADE arbitration;
5. probability calibration and ranking requirements;
6. spread, commission, slippage, latency, hard-stop, and deterministic risk
   assumptions;
7. stability and utility failure gates;
8. TEST, holdout, prospective, P&L, shadow, MT5, and order prohibitions during
   protocol lock and metadata feasibility checks.

## Weekly rolling adaptation protocol decision (2 August 2026)

Status: `WEEKLY_ROLLING_ADAPTATION_RULES_LOCKED`.

The fixed-reference regime branch remains closed. A separate hypothesis is now
pre-registered: whether a complete weekly offline refit can adapt to changes in
spread, quote activity, volatility, and price range without relaxing safety
thresholds after seeing results.

Seven folds cover complete development weeks through 29 June. Every fold uses:

1. the immediately preceding 28 days for FIT;
2. the next seven days for probability calibration only;
3. the following seven days for frozen validation only;
4. a seven-day advance before the next refit;
5. 240-minute boundary purge and embargo;
6. weekly clustering when interpreting overlapping-fold uncertainty.

This is materially different from the failed branch's two broad fixed-period
folds. It does not amend or reinterpret that failure.

The information and model contract is frozen:

- context plus tick-microstructure features available at checkpoint;
- strict as-of normal-event entry context;
- fold-local regime/support and session-level capacity-aware PSI;
- independent LONG and SHORT path, hard-stop, and continuation outputs;
- fixed histogram gradient boosting with logistic reference;
- Platt calibration on calibration rows only;
- LONG, SHORT, WAIT, and NO_TRADE final research decisions;
- deterministic risk owns the hard stop, broker constraints, and sizing;
- no automatic live retraining and no LLM order authority.

Before targets may be joined, every fold/horizon needs at least 2,000 FIT, 500
calibration, and 500 validation metadata-eligible rows. Future trained evidence
would require six of seven folds and all final three folds to pass ranking,
calibration, stability, and after-cost label-utility gates. These requirements
were fixed without reading any feature value, target, outcome, model result, or
P&L.

The canonical protocol hash is
`013c0d2a1a854a5bd4eb23dd982767a300bd30147da99672949dcf1cfd262345`.
No model has been trained or approved.

### Controlling next gate

`BUILD_WEEKLY_ROLLING_METADATA_FEASIBILITY_WITH_TARGETS_SEALED`.

The next implementation must:

1. load the protocol and all bound sources by hash;
2. open feature snapshots and strict event coverage only;
3. assign FIT/calibration/validation/purge/embargo/excluded roles for all seven
   folds and both horizons;
4. derive each fold's regime tertiles, p01-p99 support, and session PSI from FIT
   only;
5. apply event, support, drift, and capacity gates chronologically;
6. report eligibility by fold, horizon, role, session, and rejection reason;
7. enforce every 2,000/500/500 minimum without labels;
8. close the branch if metadata capacity fails;
9. keep targets, outcomes, TEST, holdout, prospective outcomes, model training,
   P&L, shadow, MT5, and orders closed.

## Weekly rolling metadata result (2 August 2026)

Decision: `WEEKLY_ROLLING_METADATA_GATE_FAILED_BRANCH_CLOSED`.

The seven-fold weekly branch was tested at the metadata layer before opening
any labels. It produced 197,820 fold/horizon annotations from 14,130 feature
checkpoints. Across all duplicated fold/horizon roles, 35,678 FIT rows survived
the event, support, and chronology rules, but only 650 calibration rows and 88
validation rows survived. Thirty locked capacity cells fail.

No fold reaches the required 500 validation rows; fold 2 is best with 44 per
horizon. Folds 1-6 have at least 2,000 FIT rows, while fold 7 has 1,915. Later
rows are mostly removed by strict unknown/lockout event context, movement
outside fold-local FIT support, or blocked session drift. This is too little
chronological evidence to fit, calibrate, and independently validate the weekly
model contract without weakening rules after observing the result.

Research interpretation:

- weekly adaptation was a materially new hypothesis and has now been tested;
- weekly adaptation did not solve the evidence-capacity problem;
- no claim about target predictability, accuracy, utility, or profitability was
  made because targets and outcomes stayed sealed;
- no model was trained or approved;
- changing the 2,000/500/500 minima, PSI limits, support percentiles, sessions,
  or event policy now would be post-result tuning and is forbidden in this
  branch;
- current status remains `NO_MODEL_APPROVED_FOR_TRADING`.

### Controlling next gate

`RECORD_WEEKLY_ROLLING_BRANCH_CLOSEOUT_AND_REASSESS_RESEARCH_DIRECTION`.

The next implementation must record an immutable closeout linked to the exact
protocol and metadata hashes, preserve every unopened-data flag, and prevent
this failed branch from being mistaken for a candidate awaiting training. A
later branch must introduce materially different information or evidence—not
merely looser versions of gates that failed here.

## Weekly rolling branch formally closed (2 August 2026)

Decision: `WEEKLY_ROLLING_BRANCH_CLOSED`.

The failure is now recorded in an immutable, hash-bound closeout. It executes
the protocol's original `CLOSE_WEEKLY_ROLLING_BRANCH_BEFORE_TARGET_JOIN`
action. It does not add a new experiment or reinterpret the result.

Locked consequences:

- target joining is forbidden for this branch;
- model training and scoring are forbidden for this branch;
- the 2,000/500/500 row gates cannot be lowered after seeing the result;
- PSI thresholds, support percentiles, and event policy cannot be relaxed to
  rescue the same branch;
- the branch cannot be promoted to shadow, demo, or live execution;
- current status remains `NO_MODEL_APPROVED_FOR_TRADING`.

The closeout does not say that all XAUUSD forecasting is impossible. It says
that the weekly refit plus current strict event/support/drift information set
does not retain enough chronological calibration and validation evidence.

### Controlling next gate

`SELECT_MATERIALLY_DIFFERENT_INFORMATION_HYPOTHESIS_BEFORE_NEW_PROTOCOL`.

Before another target join or model run, build a no-outcome feasibility
inventory for genuinely different information sources or decision problems.
The selection must state what new information changes, what point-in-time
coverage exists, why it is not a relaxed copy of a rejected branch, and what
minimum evidence would justify a new frozen protocol. If no option has adequate
coverage, record `NO_NEW_BRANCH_READY` instead of training another weak model.

## New-information feasibility decision (2 August 2026)

Decision: `NO_NEW_MODEL_BRANCH_READY_CROSS_ASSET_PROBE_SELECTED`.

The metadata-only comparison found:

1. Event plus tick microstructure has 88 days, 79.9804% strict schedule
   coverage, and 17,490 checkpoints. It does not meet the newly fixed 180-day,
   95%, and 25,000-checkpoint evidence requirements.
2. Prospective execution evidence has 6 safe non-overlapping windows versus the
   existing locked minimum of 100.
3. Two-year price and macro metadata are large enough, but reusing them is not
   a new hypothesis: six prior price/microstructure branches and one paired
   macro branch were already rejected.
4. Broker-aligned intraday cross-asset information is blueprint-supported but
   has no local availability artifact yet.

No model protocol, target join, or training is authorized. The selected action
is a read-only availability probe for intraday cross-asset context. XAUUSD
remains the only instrument in trading scope; other symbols would be context
inputs only.

### Controlling next gate

`BUILD_READ_ONLY_MT5_CROSS_ASSET_AVAILABILITY_PROBE`.

The probe must search the local IC Markets demo terminal for aliases matching:

- broad USD or DXY proxy;
- US nominal-yield or real-yield proxy;
- XAGUSD;
- equity-risk proxy.

For every candidate it must record symbol identity, visibility, trade/session
metadata, available M1/M5/M15/H1 history boundaries and row counts, and local
arrival timestamps. It must not download paid data, use account credentials,
open targets/outcomes, train a model, calculate P&L, or add any order method.
If no useful symbols exist, record `CROSS_ASSET_CONTEXT_NOT_AVAILABLE_FROM_THIS_BROKER`
instead of forcing a new model branch.

## Cross-asset broker availability result (3 August 2026)

Decision: `CROSS_ASSET_AVAILABILITY_MEASURED_REVIEW_REQUIRED`.

The corrected IC Markets Standard demo probe enumerated 7,423 broker symbols
and found six exact, context-only candidates. All M1/M5/M15/H1 checks passed:

- dollar context: `DXY_U6`;
- rate context: `UST10Y_U6`, `UST30Y_U6` (Treasury prices, inversely related to
  yields rather than direct yield percentages);
- metals context: `XAGUSD`;
- equity-risk context: `US500`, `US30`.

The 20,000-row probe cap was reached in 21 of 24 arrays. It therefore proves
minimum availability, not complete oldest-history coverage. `DXY_U6` and the
Treasury `U6` contracts also require an explicit futures-roll policy; blindly
joining an expiring symbol across time would create false discontinuities or
missing future data.

The first real probe selected false-positive stock symbols because matching
was too broad. It is superseded by the corrected exact-root classifier and
retained only for audit history. This correction happened before any context
price dataset, target, or model was created.

Research conclusion:

- cross-asset context is operationally available from the selected free broker
  source;
- this is materially new information relative to the rejected XAUUSD-only and
  macro branches;
- availability alone does not establish as-of alignment, predictive value,
  accuracy, utility, profitability, or permission to train;
- current status remains `NO_MODEL_APPROVED_FOR_TRADING`.

### Controlling next gate

`REVIEW_CROSS_ASSET_COVERAGE_AND_LOCK_COLLECTION_PROTOCOL`.

Before collecting any price values, freeze:

1. the primary and fallback symbol for each context family;
2. futures expiry/roll treatment for DXY and Treasury contracts;
3. common UTC checkpoint and forward-fill/staleness limits;
4. holiday, session, missing-bar, and source-failure rules;
5. minimum common overlap with XAUUSD and chronology partitions;
6. hashes and point-in-time arrival fields;
7. explicit separation between context symbols and the only tradeable scope,
   XAUUSD;
8. no-target, no-outcome, no-training, no-P&L, no-shadow, and no-order gates.

## Cross-asset collection contract (3 August 2026)

Decision: `LOCKED_RAW_COLLECTION_ONLY_ROLL_AUDIT_REQUIRED`.

The corrected broker availability evidence was sufficient to lock collection,
but not sufficient to authorize features or training. Four feeds are required:
`DXY_U6`, `UST10Y_U6`, `XAGUSD`, and `US500`. `UST30Y_U6` and `US30` are
auxiliary diagnostics. None may be silently substituted for another semantic
series, and all remain context-only; XAUUSD is still the only potential trading
instrument.

The canonical raw source is native M1. M5, M15, and H1 will be derived from the
same M1 rows, which gives all instruments one UTC boundary rule and prevents
native-timeframe revisions from creating contradictory inputs. Only completed
bars may be joined backward as-of a five-minute checkpoint. Raw price levels
cannot be forward-filled. Bar ages over 3/10/30/120 minutes for M1/M5/M15/H1
are missing, with scheduled closure distinguished from an unexpected gap.

The futures problem is explicitly contained rather than ignored. DXY and
Treasury contracts are stored separately. Price levels cannot be spliced or
back-adjusted before a continuity audit. The deterministic planned roll is five
business days before broker-reported expiration, requires at least three
overlapping trading days, and cannot use outcome data. Until that audit passes,
only within-contract changes or returns may later be considered.

The raw quality gate requires:

- hash-verified immutable seven-day chunks;
- unique, increasing, UTC-aligned M1 timestamps and valid OHLC;
- no future as-of joins;
- session-aware missingness;
- at least 252 common trading days;
- at least 90% coverage for each required source;
- audited futures continuity.

Failure stops the branch before feature joining or model training. These gates
cannot be relaxed after seeing the result. No market prices, labels, outcomes,
model, P&L, MT5 session, or order path was opened while locking this protocol.
Current model status remains `NO_MODEL_APPROVED_FOR_TRADING`.

### Controlling next gate

`EXTEND_MT5_SYMBOL_METADATA_AND_BUILD_HASHED_CROSS_ASSET_M1_COLLECTOR`.

The next implementation must add safe start/expiration metadata to the MT5
symbol record, collect each of the six raw M1 streams separately over the
locked development-discovery window, persist retrieval timestamps and raw
server times in immutable seven-day chunks, and produce a collection summary.
It must not align with XAUUSD features, open targets/outcomes, train a model,
calculate P&L, or add trading functions. After collection, a separate audit
will decide whether common overlap and futures continuity pass.

## Cross-asset raw collector gate implemented (3 August 2026)

Decision: `COLLECTOR_READY_FOR_CAPPED_REAL_MT5_SMOKE`.

The raw collector now implements the locked contract without expanding model
authority. It requests native M1 history for the six exact IC Markets aliases,
keeps each contract separate, records broker contract dates and original MT5
source epochs, normalizes bar boundaries to UTC, and persists immutable,
hash-verified gzip chunks. Collection is date-major so the first bounded batch
compares all six feeds over the same interval before deeper requests.

The full requested range contains 94 seven-day periods and six symbols, or 564
possible chunks. The first real run is capped at six new attempts. This quickly
tests whether each currently named alias has history at the beginning of the
range and avoids a full download before detecting the likely futures-specific
issue: a dated `U6` contract may not contain 2024 history.

No research conclusion changed merely because collector tests passed. There is
still no approved model and no evidence yet that cross-asset context improves
prediction. Real MT5 responses provide the next evidence:

- `WRITTEN` establishes one immutable source/date chunk;
- `UNAVAILABLE` establishes that the exact contract/date pair lacks history;
- missing futures start/expiry stops before price collection;
- saved chunks are never silently overwritten or spliced.

Automated result: 34 focused tests and 432 full project tests pass. Dependency
and compilation checks pass. They validate implementation behavior with fake
and wrapper-level responses, not real historical coverage.

### Controlling next gate

`INSPECT_FIRST_CROSS_ASSET_M1_BATCH_AND_BUILD_RAW_COVERAGE_ROLL_AUDIT`.

Run the six-request smoke batch for
`icmarkets-xauusd-cross-asset-m1-development-01`. Then:

1. inspect written/unavailable status by exact symbol;
2. compare futures start/expiry with requested dates;
3. discover historical exact-root contracts if current aliases cannot cover
   the development period;
4. build the session-aware common-overlap and roll audit;
5. continue resumable collection only for a valid contract chain and feeds;
6. keep targets, outcomes, training, TEST/holdout/prospective outcomes, P&L,
   shadow mode, and orders sealed until this gate passes.

## Zero-chunk result and futures inventory gate (6 August 2026)

Decision: `WAITING_FOR_REAL_MT5_CONTRACT_INVENTORY`.

The first canonical cross-asset collection request exists, but its inspected
report has zero verified chunks and zero bars out of 564 possible chunks. This
is not negative predictive evidence because no context prices were collected.
It is an operational failure before the coverage experiment began.

The original failure text was lost when the old `status` implementation wrote
an empty last-run summary. That defect is fixed: future status refreshes retain
the latest successful, unavailable, or failed attempt, and preflight failures
are recorded before they are raised.

The research sequence is now narrowed to the actual uncertainty. A metadata-
only inventory must establish whether the MT5 catalog exposes enough dated
`DXY`, `UST10Y`, and `UST30Y` contracts whose broker start/expiration periods
could span 10 September 2024 through 30 June 2026. Exact-root matching prevents
unrelated symbols from entering the inventory.

This inventory cannot prove price coverage. Even a complete date chain only
authorizes per-contract history probes. Actual M1 bars, at least three trading
days of adjacent-contract overlap, session-aware gaps, and common overlap with
spot/index feeds remain separate later gates. Price-level splicing and outcome-
selected roll dates remain forbidden.

Automated result: 38 focused tests and all 436 project tests pass. The real
inventory was not run because MT5 was closed. No model result, accuracy,
utility, or P&L changed. Current status remains
`NO_MODEL_APPROVED_FOR_TRADING`.

### Controlling next gate

`INSPECT_REAL_CONTRACT_INVENTORY_AND_LOCK_HISTORY_SOURCE_DECISION`.

After the operator runs
`icmarkets-xauusd-contract-inventory-20260806-01`:

1. if all three metadata chains cover the interval, implement bounded native
   M1 availability probes for every dated contract;
2. if historical chains are absent, stop the IC Markets futures-history branch
   and compare zero-paid continuous/public context sources without changing
   XAUUSD targets or opening outcomes;
3. do not restart the 564-chunk collector until one of those source paths is
   explicitly locked;
4. keep training, model selection, TEST/holdout/prospective outcomes, P&L,
   shadow mode, and orders sealed.

## Real futures decision and hybrid-context gate (6 August 2026)

Decision: `BUILD_HYBRID_MT5_SPOT_INDEX_M1_COLLECTOR_AND_QUALITY_AUDIT`.

The real IC Markets catalog inventory returned
`HISTORICAL_CONTRACT_CHAIN_NOT_DISCOVERED`. Although all six previously locked
aliases are present, each of DXY, UST10Y, and UST30Y has only one `U6` contract,
with no broker start/expiration metadata and no chain overlapping the September
2024 through June 2026 development window. The old six-symbol collection plan
is therefore superseded. Treating those `U6` aliases as continuous history or
splicing unverified contracts is forbidden.

This is an operational source conclusion, not a predictive-model conclusion.
It prevents the project from training on mislabeled or discontinuous context
data. No prices or outcomes were inspected and no accuracy, utility, or P&L
changed.

The replacement protocol
`icmarkets-xauusd-hybrid-context-v1-20260806-01` is now locked:

1. FRED `DTWEXBGS` and `DGS10` are required daily slow-regime context;
2. FRED `DGS2` and `DFII10` are auxiliary daily slow-regime context;
3. IC Markets `XAGUSD` and `US500` are required native M1 intraday context;
4. IC Markets `US30` is auxiliary native M1 intraday context;
5. M5, M15, and H1 will be derived deterministically from each MT5 M1 stream;
6. FRED values become usable only according to their stored point-in-time
   availability and can never serve as same-minute surprise triggers;
7. DXY and Treasury futures remain excluded unless a future, separately locked
   source supplies a verified historical chain.

This does not assume that more features improve the model. FRED macro context
has already been tested in earlier research and was insufficient by itself.
The new hypothesis is narrower: slow dollar/yield regime plus synchronized
intraday silver/equity context may explain some XAUUSD movement that price-only
and macro-only branches missed. It must earn inclusion through development-only
coverage and later predictive tests.

The next implementation will collect only XAGUSD, US500, and US30 native M1
history in resumable, hash-verified chunks and audit:

- exact common trading-date coverage with XAUUSD;
- missing/duplicate/misaligned M1 bars;
- session-specific and long quote gaps;
- deterministic M5/M15/H1 derivation;
- FRED as-of age and missingness without forward filling across unavailable
  releases;
- the minimum 252 common-day and 90% required-MT5 coverage gates.

Failure of the quality gate stops this branch without opening outcomes. Passing
the gate would authorize a separate feature/dataset protocol; it would not
automatically authorize training or trading. TEST, holdout, prospective
outcomes, P&L, shadow mode, and all order paths remain sealed.

Automated result: 41 focused tests and all 439 project tests pass. Dependency
and compilation checks pass. The protocol lock read metadata and hashes only;
it performed no model training and produced no profitability result.

## Hybrid MT5 smoke collection result (6 August 2026)

Decision: `CONTINUE_RESUMABLE_HYBRID_MT5_COLLECTION`.

The restricted XAGUSD/US500/US30 collector and M5/M15/H1 quality derivation are
implemented. A real date-matched seven-day smoke request succeeded for all
three symbols and persisted 20,644 M1 bars in three immutable chunks. Every raw
chunk has quality state `OK`, and complete higher-timeframe buckets were
derived for every source.

The smoke audit reports `PARTIAL_COLLECTION_QUALITY_NOT_DECIDABLE` because it
contains 3/282 chunks, 1.0638% per-symbol coverage, and six common trading dates
against the frozen 90% required-source coverage and 252 common-day gates. A
partial result is prohibited from approving or rejecting predictive value.

This is concrete progress:

1. the replacement IC Markets spot/index aliases return real historical M1
   prices for the requested development start;
2. all three streams can be normalized, hash-verified, resumed, and converted
   into complete M5/M15/H1 bars;
3. the collector cannot request the rejected DXY/Treasury futures;
4. the quality gate cannot be passed by a convenient small sample;
5. no model conclusion has changed because no targets or outcomes were opened.

The roughly 49-hour maximum gap in each seven-day chunk crosses the weekend.
It is retained in the report and will be classified in the full session-aware
audit; it is not currently treated as an unexplained outage.

The collection must now resume under the same ID until 282/282 chunks are
verified. Only then may a new full quality-audit ID be created. If full MT5
coverage passes, the next implementation audits point-in-time FRED as-of age
and missingness. Only that combined quality pass may authorize a separate
development feature protocol. Training, outcomes, TEST, holdout, prospective
outcomes, P&L, shadow mode, and orders remain sealed.

Automated result: 44 focused tests and all 442 project tests pass. The real
smoke result built raw and derived context prices only; training, model
selection, P&L, and orders are all false.

## Full hybrid source-quality decision (7 August 2026)

Decision: `V1_SOURCE_CONTRACT_FAILED_ON_DTWEXBGS_FRESHNESS_ONLY`.

The full MT5 branch passed: 282/282 chunks, 1,905,212 native M1 bars, 100%
required-source chunk coverage, all raw chunks `OK`, and 562 common XAUUSD/
XAGUSD/US500 trading dates. The data is sufficient for the frozen MT5 quality
gate, but that gate alone cannot authorize features or training.

The strict point-in-time FRED audit then evaluated the earliest XAUUSD M1
checkpoint on each common date. All required series had a safely available
historical version at all 562 checkpoints, proving chronology was not the
problem. Freshness was mixed:

- DGS10 required: 100%, maximum age seven days;
- DGS2 auxiliary: 100%, maximum age seven days;
- DFII10 auxiliary: 100%, maximum age seven days;
- DTWEXBGS required: 64.7687%, 198 stale checkpoints, maximum age eleven days.

DTWEXBGS contributed only 94 unique selected observation dates across 562
trading checkpoints. It therefore behaves as weekly regime context in this
snapshot, not as the required fresh daily context assumed by v1. The frozen
eight-day/100% gate was not changed after the result, so v1 correctly failed
before feature construction.

This does not reject cross-asset information or the trading model. It rejects
one source-role formulation. No targets or outcomes were examined, making a
new source hypothesis legitimate without outcome leakage. The next protocol
must be separately identified and must preserve v1 unchanged:

1. XAGUSD and US500 remain required intraday sources;
2. US30 remains auxiliary;
3. DGS10 remains required fresh daily yield context;
4. DGS2 and DFII10 remain auxiliary;
5. DTWEXBGS becomes optional weekly regime context with explicit age and
   missingness and can never be a same-minute trigger;
6. the new protocol must pass its own source-only audit before feature work;
7. no post-outcome threshold tuning is permitted.

The proposed next gate is
`LOCK_HYBRID_SOURCE_PROTOCOL_V2_WITH_EXPLICIT_WEEKLY_DOLLAR_SEMANTICS`.
Passing v2 source quality would authorize only a paired development feature
ablation protocol: XAUUSD-only versus XAUUSD plus hybrid context. It would not
authorize model approval, TEST/holdout access, P&L, shadow mode, or orders.

Automated result: 17 focused tests and all 445 project tests pass. The real
audit persisted no selected FRED values and performed no model training.

## Hybrid source protocol v2 decision (7 August 2026)

Decision: `V2_SOURCE_QUALITY_PASSED_FEATURE_BUILD_ONLY`.

V2 is a new immutable hypothesis rather than a rewrite of v1. The v1 failure
remains preserved, and the eight-day DTWEXBGS threshold remains unchanged. The
new roles are justified only by source-quality evidence collected before
opening targets or outcomes.

Required sources are XAGUSD, US500, and DGS10. US30, DGS2, DFII10, and DTWEXBGS
are auxiliary. DTWEXBGS is explicitly a weekly slow-regime variable: when its
latest safe version is more than eight days old, the value is missing and
`available/age/stale` fields must record why. Stale forward filling and
same-minute triggering are forbidden.

The source-only evidence now supports feature construction:

- MT5 required coverage: 100%;
- common XAUUSD/XAGUSD/US500 dates: 562;
- DGS10 strict and fresh coverage: 100%;
- DTWEXBGS optional fresh coverage: 64.7687%;
- outcome information used to choose source roles: false.

The next experiment is frozen as a paired ablation, but it is not executable
yet:

- control rows: XAUUSD price, time, and cost features only;
- treatment rows: the identical control rows plus v2 hybrid context;
- both must later have identical checkpoints, chronology, targets, model
  family, and tuning budget.

The immediate next implementation is
`BUILD_AND_AUDIT_V2_HYBRID_FEATURES_WITHOUT_LABELS_OR_OUTCOMES`. It must perform
backward-as-of joins, build control and treatment columns at identical XAUUSD
checkpoints, retain source ages/missingness, hash every source artifact, and
produce a feature-only quality report. A successful feature-quality audit may
then authorize a separate paired evaluation protocol. It does not authorize
training, TEST/holdout access, P&L, shadow mode, or orders.

Automated result: 20 focused tests and all 448 project tests pass. The real v2
lock opened no price or macro values and built no features or model.

## V2 paired feature-quality result (7 August 2026)

Decision: `V2_FEATURE_QUALITY_PASSED_LOCK_ABLATION_PROTOCOL_NEXT`.

The v2 builder produced 636,670 paired development checkpoints across all 562
common trading dates. Every row contains the existing 51-feature XAUUSD control
mapping exactly once and a separate 98-feature context mapping. The future
treatment is defined as the control plus context, so control/treatment row or
timestamp drift cannot occur.

The market join is backward-as-of and complete-bar-only. M5/M15/H1 context is
derived from the already verified native M1 sources; it is not fetched again.
Staleness is explicit and values beyond three timeframe lengths are null. M5
freshness is 99.649% for XAGUSD, 99.278% for required US500, and 99.356% for
auxiliary US30.

FRED uses the latest version genuinely available at each checkpoint. DGS10,
DGS2, and DFII10 are fresh on every written row. DTWEXBGS is fresh on 485,428
rows (76.245%) and stale/null on 151,242 (23.755%). This minute-weighted result
is compatible with the earlier 64.7687% date-weighted audit because dates have
unequal numbers of XAUUSD checkpoints.

A real-run defect was caught before evaluation: freshness was initially
measured from revision availability rather than economic observation date,
making old weekly values look newly fresh. The invalid generated artifact was
deleted, the rule was corrected to use observation age, a regression test was
added, and the artifact was rebuilt. This is why feature quality is a separate
gate before outcomes.

What this result establishes:

1. source hashes and identities are bound to v2;
2. market bars and FRED revisions cannot travel backward in time;
3. stale/missing context is represented honestly;
4. control and treatment can be compared fairly at identical timestamps;
5. there are more than 252 trading dates for a chronological development
   comparison.

What it does not establish:

1. hybrid context predicts XAUUSD;
2. accuracy, calibration, utility, or P&L improved;
3. any model is approved;
4. TEST, holdout, or prospective outcomes may be opened;
5. shadow, demo execution, or live trading may start.

No labels, targets, outcomes, model training/selection, or P&L were opened in
this step. All 454 tests pass. Current status remains
`NO_MODEL_APPROVED_FOR_TRADING`.

### Controlling next gate

`LOCK_PAIRED_HYBRID_ABLATION_EVALUATION_PROTOCOL`.

Before outcomes are opened, freeze one immutable comparison contract that
binds this exact feature artifact and requires:

1. identical eligible checkpoints and chronological development splits;
2. identical target definitions and missing-value preprocessing;
3. identical model family, random seeds, and bounded search budget;
4. a price-only control and control-plus-context treatment;
5. predefined ranking, calibration, coverage, and utility pass/fail metrics;
6. no TEST/holdout/prospective access or P&L during selection;
7. a fail-closed result if treatment does not beat control robustly.

Protocol locking itself must not open labels/outcomes or train a model. The
subsequent separately authorized development evaluation will answer whether
the 98 context features add useful information rather than merely adding
complexity.

## Paired hybrid ablation design locked (7 August 2026)

Decision: `BUILD_SHARED_M1_PATH_TARGETS_AND_AUDIT_SUPPORT_NEXT`.

The exact comparison is now immutable. The control uses 50 scale-safe XAUUSD
price/time/cost inputs; the treatment uses the same 50 plus 98 hybrid-context
inputs. Raw absolute `close_price` is excluded from both. No row, target,
chronological fold, model setting, weighting/calibration option, random seed,
or pass threshold may differ between arms.

This experiment does not wait only for upward movement. LONG and SHORT are
independent forecast packages at 15, 60, and 240 minutes. Each package asks:

1. is the endpoint positive after spread/slippage costs;
2. is favourable movement at least twice cost and larger than adverse movement;
3. how large are endpoint net movement, MFE, and MAE relative to a past-only
   volatility/range scale?

These are forecasts, not preselected orders. No fixed take-profit is imposed,
and the horizon is not a forced exit. If a later forecast passes, deterministic
risk logic may use predicted path/risk to propose dynamic stop and management
choices, subject to separate simulation and risk gates.

The five expanding folds test different future quarters from March 2025
through June 2026. A candidate must pass at least four folds, including the
last two, so one favourable month or one old regime cannot rescue it. The
branch needs at least one coherent LONG package and one coherent SHORT package.
Absolute AUC/calibration/magnitude gates and paired treatment-over-control gates
must both pass.

Why M1 screening is used next: the hybrid context spans 562 dates, while
historical bid/ask ticks do not cover the whole interval. M1 BID OHLC plus
recorded spreads can cheaply test whether context adds any broad path
information. This stage cannot resolve intraminute order, latency, rejection,
or exact fills and therefore cannot approve profitability. A passing package
must later survive tick-accurate confirmation before any trade-plan test.

The protocol lock itself opened no feature rows or outcomes and trained no
model. All 460 tests pass. There is still no evidence that hybrid features
improve results, and status remains `NO_MODEL_APPROVED_FOR_TRADING`.

### Controlling next gate

`BUILD_AND_AUDIT_PAIRED_M1_PATH_SCREENING_TARGETS_WITHOUT_TRAINING`.

The next implementation must:

1. select five-minute, base-quality-OK checkpoints without looking at outcomes;
2. join each checkpoint to the hash-verified XAUUSD M1 future path;
3. generate one shared LONG/SHORT 15/60/240 target record for both arms;
4. apply recorded spread, one-tick-per-side slippage, and zero Standard
   commission;
5. censor missing paths and scheduled-closure crossings identically;
6. purge labels crossing fold boundaries;
7. report row counts, class balance, path completeness, months/sessions, and
   fold support;
8. stop before model training if support is inadequate.

Only a separate later step may fit paired control/treatment models after this
target-quality gate passes. TEST, holdout, prospective outcomes, P&L, shadow
mode, demo execution, and live trading remain sealed.

## Paired M1 screening-target quality result (7 August 2026)

Decision: `TARGET_SUPPORT_PASSED_RUN_LOCKED_PAIRED_MODELS_NEXT`.

The target builder selected 104,121 five-minute/base-quality-OK checkpoints
across 464 dates and generated one shared LONG/SHORT record for both experiment
arms. It used only the locked IC Markets Standard M1 BID bars, recorded
spreads, one tick of slippage per side, and zero separate Standard commission.

Complete future paths are 102,703/104,121 at 15 minutes, 98,457/104,121 at 60
minutes, and 81,589/104,121 at 240 minutes. The lower 240-minute ratio is mostly
the deliberate broker-local-day crossing censor (21,618 rows), not unexplained
missing data (914 rows). The closure rule is intentionally conservative so a
four-hour target cannot pretend a normal daily closure was continuous trading.

Target support passed before model fitting. All LONG and SHORT horizons have
both classes in all five validation folds. The minimum observed fold support
is 11,181 rows with at least 4,719 positives and 4,766 negatives, far above the
locked 500/100/100 requirements. All six side/horizon packages may therefore
enter the same frozen paired model comparison.

This does not mean results improved. Balanced targets merely mean the model is
not being asked to learn from an empty or one-class sample. No predictions,
AUC, calibration, magnitude error, paired improvement, P&L, or profitability
result exists yet. Current status remains `NO_MODEL_APPROVED_FOR_TRADING`.

### Controlling next gate

`RUN_LOCKED_PAIRED_CONTROL_TREATMENT_MODELS`.

The next implementation must train control and treatment on exactly the same
development rows and shared targets for each LONG/SHORT horizon. It must use
the frozen five expanding folds, nested fit/calibration chronology, fixed
histogram-gradient-boosting budget, identical seeds and weighting choices, and
predeclared absolute plus paired gates. A failure closes this hybrid
information hypothesis without threshold rescue. TEST, holdout, prospective
outcomes, portfolio P&L, shadow mode, demo orders, and live orders remain
forbidden.

## Paired hybrid information-ablation result (7 August 2026)

Decision: `REJECT_HYBRID_CONTEXT_HYPOTHESIS_AND_CLOSE_WITHOUT_RETUNING`.

The full 50-feature price-control versus 148-feature hybrid-treatment
comparison completed on the shared 104,121-row target set. All 300 frozen
arm/fold/target units were executed with resumable hashes. The two arms used
identical rows, targets, folds, model complexity, seeds, weighting choices,
calibration rules, and validation gates.

No side/horizon package passed. The result is not caused by an undersized or
one-class dataset: all binary evaluations passed support. The models simply
did not separate future outcomes reliably:

- binary AUC gate: 0/60 passed;
- Brier improvement over training prior: 0/60 passed;
- log-loss improvement over training prior: 0/60 passed;
- top-decile lift: 5/60 passed;
- expected-calibration-error: 58/60 passed;
- regression MAE improvement over training median: 8/90 passed;
- regression residual-interval coverage: 90/90 passed;
- complete fold packages: 0/30 passed.

Calibration passing while Brier/log loss and AUC fail means the probabilities
are mostly honest about uncertainty but contain no useful discrimination. The
model generally behaves like a well-calibrated near-prior estimate, not a
directional/path forecasting edge.

Some 240-minute treatment comparisons improved AUC relative to control, but
mean treatment AUC remained approximately 0.50--0.51. The protocol requires
both absolute quality and paired improvement, so a small relative improvement
over another weak model is correctly rejected.

This result closes only the frozen hypothesis: XAGUSD, US500, US30 and the
selected FRED context, encoded by the locked 98 fields and learned by the fixed
histogram-gradient-boosting family for these targets. It does not prove all
XAUUSD approaches impossible. It does prohibit post-result threshold rescue,
greater complexity, or another seed/search variation under the same hypothesis.

No deployment model was selected or persisted. TEST, holdout, prospective
outcomes, portfolio P&L, trade-plan simulation, shadow mode, demo execution,
and live trading remain sealed. Current status is still
`NO_MODEL_APPROVED_FOR_TRADING`.

### Controlling next gate

`WRITE_IMMUTABLE_HYBRID_ABLATION_CLOSEOUT`.

The next implementation must preserve this negative result as a hash-bound
research decision and return to the information-direction gate. Any later
experiment must be a genuinely new, predeclared information hypothesis. It
cannot silently retune this feature set/model/target combination after seeing
the failure.

## Blueprint-aligned end-to-end research reset (9 August 2026)

Decision: `LOCK_END_TO_END_DECISION_DESIGN_BEFORE_NEW_LABELS_OR_TRAINING`.

The immutable protocol
`data/research_protocols/xauusd/end_to_end_decision/`
`icmarkets-xauusd-end-to-end-reset-v1-20260809-01` now replaces the fragmented
sequence of isolated forecast-component experiments as the controlling research
direction. It does not erase their negative evidence; it hash-binds and closes
the latest hybrid branch without allowing post-result rescue.

The corrected research question is no longer merely “will one predefined path
component occur?” At each completed M5 flat-market checkpoint, independently
estimate LONG and SHORT after-cost opportunity distributions and compare them
against `WAIT` and `NO_TRADE`. If a simulated position exists, update evidence at
completed M1 checkpoints and choose `HOLD`, `REDUCE`, or `EXIT` subject to a hard
deterministic risk boundary.

M1/M5 are the timing layers, M15/M30 describe local structure, and H1/H4/D1 are
context. None of the higher timeframes must point in the same direction. Fixed
2/5/10/15/30/60/240/1440-minute horizons describe a possible path; they are not
automatic close times.

The future model portfolio is explicitly specialist-based:

1. market-state/liquidity/event/out-of-distribution context;
2. independent LONG and SHORT probabilities plus return quantiles;
3. MFE/MAE and stop-before-target path distributions;
4. censored time-to-event and signal-decay estimates;
5. spread, slippage, commission, and fill-risk estimates;
6. a meta-policy trained only on out-of-fold specialist forecasts and compact
   regime/quality/cost inputs.

Forecast quality alone will not promote a candidate. Validation must also use
the event-driven bid/ask simulator with spread, commission, slippage, latency,
gaps, stops, and broker constraints. A complete candidate must be calibrated,
have positive expectancy under stressed costs, remain within the owner-approved
risk budget, survive across time/session/regime slices, avoid dependence on one
month/event, and materially beat no-trade/naive/simple-rule references.

No new model was trained by this reset. TEST, holdout, prospective outcomes,
P&L, shadow mode, MT5, and orders remain closed. Therefore this is a design
correction, not evidence that prediction or profitability improved.

### Controlling next gate

`BUILD_DECISION_EPISODE_DATASET_CONTRACT_WITHOUT_TRAINING`.

Before opening new targets, freeze exactly how one candidate episode is created:
decision timestamp, executable bid/ask entry, candidate stop/target references,
waiting triggers, path/censoring rules, dynamic supervision rows, split/embargo
boundaries, available feature families, and the simulator metrics. Only after its
metadata and leakage audit passes may a separate implementation build development
labels. Model fitting remains forbidden at the next gate.

## Decision-episode dataset contract result (10 August 2026)

Decision: `CONTRACT_LOCKED_RUN_SOURCE_CAPACITY_AUDIT_NEXT`.

The contract
`data/research_protocols/xauusd/decision_episode_contract/`
`icmarkets-xauusd-decision-episode-contract-v1-20260810-01` is now immutable and
bound to the end-to-end reset. This is the first artifact in the revised branch
that defines entry and open-position research as one connected episode rather
than unrelated model targets.

The policy checkpoint is each completed M5 bar. Both sides receive identical
available information, but LONG and SHORT executable paths are measured
independently. LONG uses ask entry/bid exit; SHORT uses bid entry/ask exit. Open
counterfactual episodes are re-evaluated on completed M1 checkpoints. M15/M30 and
H1/H4/D1 remain features/context rather than mandatory directional filters.

The contract teaches paths rather than a predetermined trade answer:

- continuous endpoint, MFE, MAE, time, barrier, and waiting-probe outcomes;
- structure and volatility stop references plus non-forced 1R/2R/3R zones;
- no “best hindsight exit minute” label;
- no preassigned `HOLD`, `REDUCE`, or `EXIT` action;
- hard-stop touch ends an episode, so a later recovery cannot turn a stopped
  counterfactual into a winner;
- horizon-specific censoring preserves valid short paths while rejecting missing,
  stale, crossed, ambiguous, closure-crossing, boundary-crossing, or financing-
  incomplete paths.

The Standard cost correction remains in force: separate commission is zero,
recorded spread is charged, base slippage is one point per side, and later
economic validation must use 1x/1.5x/2x cost stress. Tick confirmation is required
before any economic promotion because M1 OHLC cannot always determine which
intraminute barrier occurred first.

No evidence about predictability or profitability was produced. No rows, prices,
labels, models, TEST, holdout, prospective outcomes, P&L, shadow state, MT5
connection, or orders were opened. Current status remains
`NO_MODEL_APPROVED_FOR_TRADING`.

### Controlling next gate

`AUDIT_DECISION_EPISODE_SOURCE_CAPACITY_WITHOUT_TARGETS`.

The next implementation will answer whether the existing immutable sources can
actually support this contract before expensive label construction. It may count
timestamps, completed M5 checkpoints, hourly/event seeds, months/folds, expected
horizon completeness, scheduled closure exposure, and tick/M1 coverage using
metadata only. Price fields and outcomes remain forbidden. If capacity fails,
revise the contract before seeing labels; if it passes, separately authorize a
development dataset builder.

## Decision-episode source-capacity conclusion (10 August 2026)

Result: `CAPACITY_PASSED_SOURCE_READY_FOR_DEVELOPMENT_BUILD_PROTOCOL`.

The immutable result is
`data/research/xauusd/decision_episode_capacity/`
`icmarkets-xauusd-decision-episode-capacity-v1-20260810-02`. It is bound to the
locked episode contract and hash-verifies 999,527 M1 timestamps plus 64
compressed-tick chunks without decoding prices or tick payload records.

All declared capacity gates passed: 197,006 M5 checkpoints, 15,946 hourly
episode seeds, 33 complete months, 20 possible expanding folds, 16,959
tick-covered checkpoints, and sufficient uninterrupted timestamp paths from 2
through 240 minutes. The possible two-sided open-position supervision ceiling is
7,090,640 rows.

The data architecture is therefore:

- long-history M1 is the broad development tier;
- the 8.608% tick-overlap subset is the execution-fidelity tier used to measure
  M1 proxy error and resolve intraminute ordering where possible;
- horizons 2/5/10/15/30/60/240 are eligible for the first development build;
- continuous 1,440-minute labels are excluded because the broker's daily metals
  closure makes all such paths discontinuous;
- a future overnight/D1 branch must explicitly model closure gaps and financing
  instead of silently treating absent quotes as a continuous path.

This result answers only “is there enough correctly ordered source coverage to
build the revised experiment?” The answer is yes. It does not answer whether
the paths are predictable or profitable. No price-derived labels, model,
accuracy, TEST, holdout, prospective outcome, P&L, shadow decision, or order was
opened. Status remains `NO_MODEL_APPROVED_FOR_TRADING`.

### Controlling next gate

`LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL`.

The next protocol must freeze the actual development builder before targets are
created: source hashes, M5 flat rows, hourly M1 supervision seeds, independent
LONG/SHORT paths, 2-240-minute horizons, M1 proxy rules, tick-correction subset,
censoring, expanding folds, feature families, row schemas, and quality gates.
That protocol is still a no-training step. Only after it passes may a later
builder decode development prices and construct labels.

## Price-action and market-structure refinement (12 August 2026)

The research direction is refined from generically “graph aware” to explicitly
graph/price-action first. This aligns with the blueprint's compact feature
starter set and market-structure sections; the authoritative blueprint does not
need modification. The next gate and all safety boundaries remain unchanged.

### Research hypothesis

Previous candidates did not establish a tradeable edge using their limited
target and feature formulations. The new, still-untested hypothesis is that
causally encoded graph location and developing structure may add information
beyond raw return/momentum/volatility features. In particular, the same movement
may imply different risk near resistance, near support, in the middle of a
range, at a third repeated touch, or after a failed breakout.

This hypothesis is not yet supported by model results. It must be tested rather
than assumed.

### Frozen starter families for the next protocol

1. **Raw path and candle state**: side-correct price/return, OHLC body/range/wick,
   gaps, MFE/MAE-compatible path inputs, time, and completed-bar identity.
2. **Volatility**: ATR/true-range and realized-volatility level, ratio,
   expansion/contraction, and volatility-scaled distance.
3. **Causal pivots and developing turns**: multi-scale confirmed pivots with
   confirmation availability timestamps plus candidate-turn distance, approach,
   slowing/acceleration, and early rejection state.
4. **Structural sequence**: HH/HL/LH/LL, structural break, failed break,
   weakening, and time/distance between swings.
5. **Zones and repeated tests**: support/resistance clustering, equal highs/lows,
   prior session/day/week references, touch count, age, reaction magnitude,
   distance, double/triple-top/bottom and third-touch state.
6. **Trendlines/channels**: causal pivot-fitted upper/lower boundaries, slope,
   width, boundary distance, touch count, widening/narrowing, third touch,
   rejection, breach, and return.
7. **Range/breakout state**: range position, compression/expansion, breakout,
   retest, failed breakout, and timed breach-and-reclaim proxy.
8. **Compact transforms**: EMA/SMA distance/slope, RSI level/slope and causal
   divergence, Bollinger width/position, and Donchian position/break. These are
   measurements, never automatic trade rules.
9. **Execution/context**: observed spread, estimated slippage, broker tick
   activity/rate where available, session, market-hours/rollover, quote/data
   quality, and event/macro context.
10. **Multi-timeframe representation**: M1/M5 timing, M15/M30 local structure,
    and H1/H4/D1 context with no forced directional agreement.

### Pattern representation rule

Do not create a large independent pattern-vote library. Named formations are
derived explanations over shared measurements. A three-touch resistance setup,
for example, requires past-only swing/zone/touch/pullback information and current
rejection-versus-breakout evidence. The current third turn remains a prediction;
future confirmation candles may be targets but never entry-time features.

### Controlled ablation order

Development evaluation must compare nested predeclared families:

1. raw candle/path/time and executable-cost baseline;
2. baseline plus pivots/zones/structure/channels/retests;
3. previous stage plus compact technical transforms;
4. previous stage plus execution/session/quality context;
5. previous stage plus event/macro context.

Lookbacks are a small declared grid. Correlated features are clustered or
regularized, transformations are fitted on each training fold only, and a family
is retained only for stable later-fold improvement. No family may be rescued by
reading TEST, holdout, or prospective outcomes.

### Explicit deferrals

The first build does not include every named candlestick pattern, harmonic
patterns, Elliott Wave, a broad Fibonacci grid, every technical indicator,
volume-profile claims unsupported by CFD data, or chart-image deep learning.
These require separate future hypotheses and ablations.

### Unchanged next implementation

`LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL` must turn the starter families
into exact versioned algorithms, schemas, timestamps, quality rules, source
hashes, fidelity tiers, and folds. It remains a no-price-opening/no-target/no-
training protocol lock. The subsequent dataset builder—not this planning change—
will construct development features and two-sided path outcomes.

## Setup-identification layer added to the graph-first plan (12 August 2026)

The controlled graph registry alone is necessary but not sufficient for an
explainable strategy. A setup-identification layer is now required between graph
state and final policy evaluation. It must answer “what recognizable opportunity
is forming and what evidence would trigger or invalidate it?” without turning
that answer into an automatic order.

### Initial setup families

The next protocol must define causal algorithms for:

1. trend pullback/continuation;
2. repeated support/resistance or channel-boundary rejection;
3. breakout/retest;
4. failed breakout or breach-and-reclaim;
5. range reversal;
6. structural transition/reversal.

Double/triple tops and bottoms and third-touch entries are representations within
the repeated-zone specialist, not separate strategy votes. Likewise, channel
touches use the shared causal pivot/boundary representation.

### Setup lifecycle contract

Every setup/side/checkpoint must produce causal strength measurements and exactly
one state: `ABSENT`, `FORMING`, `TRIGGERED`, `FAILED`, `INVALIDATED`, or `EXPIRED`.
The protocol must define the information required for every transition and when
that information became available. A later candle may confirm an outcome but
cannot be backdated into an earlier feature row.

`TRIGGERED` means only that declared observable evidence exists. It does not
authorize entry. `FORMING` may support `WAIT`. `FAILED` or `INVALIDATED` may
support the opposite side or no trade, but never does so automatically.

### Dual-path evaluation rather than a rigid setup gate

The development experiment must retain both:

- setup specialists that evaluate understandable opportunity families; and
- a broad checkpoint model that evaluates every eligible M5 checkpoint.

Consequently, `setup = ABSENT` cannot force `NO_TRADE`, and `setup = TRIGGERED`
cannot force a trade. The eventual meta-policy compares out-of-fold specialist
forecasts and broad-model forecasts with costs, uncertainty, quality, and risk.
This tests whether setup knowledge adds value without preventing discovery of
non-catalogued opportunities.

Regime is also probabilistic context, not a rigid first gate. Trend, range,
volatility-transition, liquidity, and event-state probabilities may influence
specialists and the final policy, but one hard regime classification cannot
silence every other hypothesis.

### Forecast contract remains distributional

For LONG and SHORT independently, the planned outputs remain:

- endpoint net-return distributions across 2/5/10/15/30/60/240 minutes;
- MFE and MAE distributions and times;
- stop-before-zone probabilities across predeclared causal geometries;
- continuation, reversal, failure, invalidation, and signal-decay probabilities;
- waiting/pullback opportunity and expected entry improvement;
- uncertainty and out-of-support state.

Fixed TP-before-SL is retained as a specialist diagnostic, not elevated into the
whole strategy. Targets remain optional zones, the hard stop remains
deterministic, and open-position management remains dynamic.

### Required setup ablations

The development plan must compare chronologically:

1. broad checkpoint model without setup features;
2. each setup specialist as an explainable standalone reference;
3. broad model plus out-of-fold setup strengths/states;
4. leave-one-setup-family-out variants;
5. setup layer before and after compact technical transforms;
6. setup layer before and after execution/session/event context.

The outcome is still unknown. This refinement supplies a clearer trading
architecture; it is not evidence that any setup predicts XAUUSD or earns money.
The next implementation remains the no-training development-build protocol lock.


Private local October 23 audit note (exclude from publication): Unresolved P2 entry-linking case: a new EXTRA instruction can be blocked by a newer unexecuted signal even with an older same-side group open. Analyze entry eligibility separately from management ownership; no policy or runtime changes made. ML work is unrelated to this rejection. See current_project_handoff.md for evidence.


## October 30: read-only investigation of management-expiry pause

At 11:51 UTC (17:51 Dhaka), status showed EXECUTION_PAUSED,
last_error P2_MANAGEMENT_EXPIRED, heartbeat age 0.2 seconds and Telegram
collection active. No stop/restart/resume or broker mutation performed.
The saved account/position snapshot is stale while execution is paused; it
reports two positions, last reconciled 10:23:58 UTC, not a fresh MT5 inventory.

Local provisional record for message 19323 links to OPEN 19322. Two 0.03 SELL
allocations were filled at 10:23:20/22 UTC. Later details planned SL4000 and
TP3980/3970, with deadline 10:24:06.069896 UTC. First SLTP intent was persisted
ATTEMPTED/send_count=1 at 10:24:02.760110, quote time 10:24:01.272; no retcode
or confirmed result and no second-allocation amendment exists. Detail batch
is PARTIAL_OR_BLOCKED with P2_MANAGEMENT_EXPIRED and empty outcomes.

Code inspection: NativeBroker._manage_once marks ATTEMPTED before its last
deadline/quote-age check. That check can raise P2_MANAGEMENT_EXPIRED before
order_send, but its exception handler still writes engine.stop, leaving an
apparently uncertain attempt and pausing all execution. This code can confuse
known-unsent expiry with actual send uncertainty. The saved error combines
deadline and stale-quote conditions, so artifacts do not distinguish which
clock condition fired. No evidence here of a parser failure or broker rejection.

Next repair: distinguish pre-send expiration/quote staleness from submitted
uncertainty, preserve durable evidence, and test delayed preflight/persistence
with both allocations and subsequent signals. Do not change approved timing,
risk settings, revive old instructions, or restart the controller implicitly.
Diagnostic only this turn; no runtime fix or new test result claimed.


<!-- management-unsent-20261030-start -->
## October 30: P2 execution timing repair, independent of ML

Phase2.3c/f repair implemented/tested: known-unsent SL/TP expiry is local to the
instruction; stale quote preparations are bounded within original deadlines;
both allocations and subsequent OPEN/EXTRA/management streams tested.
184 distinct tests passed. No settings/risk changes or controller restart.
The final status was STOPPED with the older expiry incident still saved.
Next:authorized read-only incident reconciliation, then authorized deployment
and operational observation. Do not infer broker acceptance from fake tests.
Phase2.1–2.2 acceptance and remaining interpretation cases stay open. ML remains
owned by the other chat; no training or model work was performed.
<!-- management-unsent-20261030-end -->

Product acceptance reference (November 6): [owner-only demo controls and broker evidence](product_demo_console_acceptance.md). This product milestone concerns the Telegram trading console and the two product accounts.

Product-only checkpoint (Nov 7) — The product account and two-broker acceptance work is recorded in [the product plan](p2_product_platform_plan.md). ML and research decisions were outside this change.

Telegram product handoff (November 7) — [Local PC, live server and payment/email status](product_remaining_work.md#november-7-customer-onboarding-and-worker-evidence--current-checklist). The Telegram acceptance audit and product tests are separate from research.

Separate Telegram product checkpoint — [single-installation acceptance and remaining gates](product_remaining_work.md#shared-mt5-base-acceptance--november-7-current). No ML or strategy parameter changes.


## November 7 continuation — fresh terminals and worker recovery

Current results and remaining gates: [local acceptance](product_local_acceptance_20261107.md).
8.6e–f now has actual flat-account crash/recovery evidence on both newly created
Exness and IC Markets terminals, plus customer Disable/Activate while the peer
kept running. The order-enabled acceptance run stopped at STALE_QUOTE on both
brokers (about 14 hours old); it sent no orders. This is not a missing owner
permission. The original controller stayed stopped; complete settings matched
both original policies. The full local release is still open until fresh-quote
order/management/failure acceptance, loaded capacity, attribution and the trading-day
audit are complete. Real-money execution remains gated. ML was not touched.

Expanded controller sequences found and fixed a lost management reply causing an
unnecessary halt despite an observable broker effect. Exact effect/history is
now checked before halting; unconfirmed sends remain blocked and are never
blindly repeated. The owner timing page excludes malformed historical timestamps.


Final November 7 continuation verification: 620 product/browser tests passed,
130 account-worker/controller tests passed, 107 management tests passed, and seven
preflight tests passed. Counts for focused suites overlap these totals. Django
checks passed, no migration drift. Actual isolated broker test evidence is in
`data/product_platform/acceptance/acceptance_demo_20261107_120628_95064a/result.json`.
Both workers recovered independently and customer Disable/Activate preserved the
peer; both stale quotes blocked order acceptance. Original desired-running controls
and final MT5 process counts were zero; both copied settings objects exactly
matched original policies. No orders, risk edits, ML changes or `.env` changes.

## November 7 — product implementation update; ML unchanged

Local product 8.6c.3c / 8.6e–f now shares the Demo/Real execution pipeline and renews scoped worker transport keys automatically. This is trading infrastructure work, not an ML experiment or trading-performance result. Numerical risk rules, lot defaults/overrides and research data are unchanged. See [current implementation and test evidence](product_shared_execution_20261107.md). Next local evidence: market-open demo sequences/recovery, host capacity and trading-day audit. Windows deployment and Payment + email acceptance remain separate; no real-money pilot occurred.


## November 8 — product clean-base acceptance, ML unchanged

Local PC 8.4f / 8.6c.3b: stale unused broker templates removed, identical shared policies preserved and executable rebuilt from MT5 Base. 92 isolated account tests plus six browser regressions passed. Actual three-demo-account panel setup/activation awaits owner sign-in/MFA and customer trial setup; 8.6c.3c / 8.8c broker acceptance is not completed by these tests. Live server 8.7–8.8 and Payment + email remain separate. [Checkpoint](product_clean_base_acceptance_20261108.md).


## November 8 — actual clean-base account activation; ML unchanged

Local PC 8.4f/8.6c.3b onboarding/activation passed for owner Exness, owner IC Markets and test-customer Exness, with independent automatically provisioned terminals and unchanged policies/default lots. Final status: all three listening, zero order attempts. Native/product/status-browser suites passed 11/63/4 tests. Next local implementation is 8.6f host-lifetime separation and protected cold-terminal restoration after whole-tree loss; two accounts required explicit recovery after the development web session exited. Fresh-market 8.6c.3c/8.8c execution acceptance, 8.5e attribution, 8.6g capacity and 2.1–2.2 operational audit remain. Live server 8.7–8.8 and Payment + email are separate. ML was not changed. [Actual evidence and limits](product_clean_base_acceptance_20261108.md).


## November 8 — product Phase 8.6f process recovery; ML unchanged

Windows execution hosting is independent of web-server lifetime. Activated accounts restore approved terminals, reconcile and require fresh broker observations before replacing interrupted workers. Three-demo-account fault testing and focused regressions are documented in [recovery acceptance](product_recovery_20261108.md). This closes the earlier local host-lifetime/cold-recovery implementation gap; it does not complete market-open 8.6c.3c/8.8c sequence/open-exposure recovery acceptance, 8.5e attribution, 8.6g capacity or 2.1–2.2 trading-day audit. Live server 8.7–8.8 and Payment + email remain separate. Risk parameters, lot defaults/overrides and ML code/data are unchanged.


2026-11-19 — Product track · 8.4f Exness referral verification is implemented locally. Next is host deployment and customer onboarding acceptance. [Phase 8.4f runbook](product_exness_partner_verification.md)

2026-11-19 — Product plan 8.4f / 8.7: owner report-access deployment check verified locally. Next is Windows VPS acceptance. Operational 8.6e–f / 8.8c: demo runner amendment expiry confirmed; characterize timing before considering performance changes. [Verification runbook](product_exness_partner_verification.md)

2026-11-19 — Product Local PC 8.6g / 8.8c retained-evidence timing measured. The next step is collecting the new preparation and per-allocation timings on fresh activity. [Amendment timing runbook](product_amendment_latency.md)

2026-11-21 — Local PC product 8.2 / 8.3: discoverability updates cover the account, customer billing and operations actions. Worker measurement and operational acceptance retain their existing phases.

2026-11-21 — Local product 8.2 / 8.3. Customer-directory extensions now open in a responsive dialog. The existing billing rules and operational acceptance phases continue.

2026-11-21 - Local product 8.2 / 8.3: package catalogue lifecycle controls and separate monthly, profit-sharing and settings entry points implemented. Verification uses isolated billing and browser fixtures.

2026-11-21 - Local product 8.2 / 8.3: split owner billing screens by task. Remaining catalogue and trial-upgrade work is tracked in docs/product_billing_profit_sharing_plan.md.

2026-11-21 - Local product 8.2: corrected populated Plans list layout. No billing-rule or trading change.

2026-11-21 - Product track 8.2/8.3/8.4f: paid account onboarding, identity conflicts, fixed tiers, trial conversion and sales enquiries are implemented locally. See docs/product_billing_profit_sharing_plan.md for the real/demo verification and partner-report coverage boundary.

2026-11-21 - Product 8.4f acceptance: the new referred pair matched one client UUID. The remaining evidence depends on broker-side trading permission for those logins. See product_billing_profit_sharing_plan.md.

2026-11-21 - Product track 8.4f / 8.3 local identity and duplicate-debt acceptance complete on two real accounts without funding or order execution. See product_billing_profit_sharing_plan.md. Live-host acceptance remains separate.

2026-11-22 - Product 8.4f / 8.3: first-submit duplicate rejection passed with a live referred pair and isolated test invoices. See the billing plan.

2026-11-23 · Product account lifecycle only (8.4 / 8.6e–f / 8.8c). [Terminal cleanup and Windows acceptance](product_account_self_service.md#terminal-cleanup-and-retry).

November 23, 2026 · Local PC, 8.6e–f / 8.8c. First setup with zero balance passed on one verified real account through the no-order preparation path. Payment-triggered worker start still requires a separate observed heartbeat. This repair changes no strategy parameters.

November 23, 2026 · Local PC 8.3 / 8.6e–f / 8.8c. Customer manual package settlement from a confirmed off state to a listening real worker passed in the actual panel and backend, with zero native sends. This completes the local manual-payment acceptance case. It provides no external gateway or deployment evidence.

November 23 · Local PC, existing phases 8.2 / 8.3 / 8.5e. Customer package identification, history, panel navigation and owner billing edits are product UI work. The trade report uses the existing broker accounting records and customer scope. These checks provide no additional broker-execution or research evidence.

November 24 · Local PC, existing 8.2 panel review. Responsive panel and maintenance layouts, compact machine and billing edits, invoice navigation and signal history are covered in the UI audit and handoff. Browser scenarios use synthetic accounts and test services.

November 24 · Local PC · 8.2 / 8.4f. All 84 panel, billing browser and host setup tests passed together in 606.082 seconds. The first rerun exposed a dropped status refresh after Exness verification. Overlapping requests now share a follow-up read and the regression holds the stale response until the decision changes. The visual audit rendered 420 views and recorded no issues. No known coding or testing items remain for this local panel review. Evidence: data/product_platform/browser/panel-full-after-refresh-fix.log and data/product_platform/browser/full-ui-audit/.

November 24 · Local PC · 8.2 session navigation. The combined panel, customer billing, host setup and account identity suites passed all 173 tests in one run (754.704 seconds). The isolated browser checks covered both signed-in roles, signed-out routes, server-side expiry, incomplete MFA, cross-tab sign-out and a normal restart with the same Chromium profile. After reloading the local web process, anonymous HTTP checks confirmed private no-store responses on home and pricing and an Accounts redirect to login. Evidence: data/product_platform/browser/public-session-regression.log.


November 25 · Local PC · 8.2 panel presentation. The owner and customer account detail view uses the selected account as its title and shows login verification separately from live automation status. The responsive inventory now includes the website content editors and public documents. See the November 25 account detail entry in current_project_handoff.md for the audit outcome.


November 25 · Local PC · 8.6e–f shared-feed recovery. A persisted invalid timestamp no longer traps the collector in a restart loop. Verified archival of the 215-message backlog with zero database deliveries and restored the owner account to Listening for signals. The first natural post-recovery receipt remains an observation. See current_project_handoff.md for evidence.


2026-11-25 · Existing 8.4f / 8.7 local panel verification. Manual affiliation checks show the result directly above their button. The local isolated tests cover a missing partner listing and a successful affiliation check. No new trading research phase or broker acceptance run was required.


2026-11-25 · Existing local 8.4f / 8.7 panel work. The redesigned account connection page passed its isolated desktop, tablet and mobile checks, including the missing-affiliation and successful verification states.


### 2026-11-25 · Billing overview and invoice checkout

Existing phases 8.3 / 8.4 cover navigation from billing to an outstanding invoice and checkout. The no-gateway path, remaining balance and access checks have local test coverage. Collecting a live online payment still requires an enabled payment provider.


### 2026-11-25 · Direct payment and renewal

Existing billing phases 8.3 / 8.4 include direct customer checkout, renewal and scheduled-change navigation. Live money collection remains pending gateway configuration.


### 2026-11-25 · Payment invoice and provider handoff

Within 8.3 / 8.4, existing-invoice payments now hand off from one customer action when a provider is configured. The local invoice remains available to read or print, including while online payments are unavailable. Live payment acceptance still depends on gateway activation.


### 2026-11-25 · Panel card and button colors

The existing local panel UI checks now include rendered card and button colors for both appearances across the owner and customer route inventory.

The same local UI check now covers links styled as buttons and flags action fills outside the selected palette. The directory interaction test checks Manage packages at rest, on hover and with keyboard focus.

The local panel palette check covers error and destructive states, account notices and billing badges in both appearances.

Local panel checks cover the account tool links in both appearances on cards and details, including hover and keyboard focus.

Local UI acceptance now requires translucent scarlet error surfaces and destructive controls in both panel appearances, including the validation response and overdue-payment access block.

## Local panel · Seasonal package presentation

The six approved discount cards use isolated, catalogue-only styles on the public and panel screens. Deployed acceptance includes shipping the stylesheet and WebP files with billing migration 0033. The pending external sandbox checkout and the two-account worker-start acceptance remain separate from this UI change.

Local billing maintenance on 27 November 2026 updated catalogue editing and USD pricing. Migration 0035 was applied locally. See [the catalogue handoff](billing_change_impact.md#editing-a-catalogue-package).

Local panel verification on 27 November 2026 covered first-payment deadlines and sandbox settlement. See [the billing change map](billing_change_impact.md#invoice-deadline-and-first-payment).

Local billing acceptance now includes an enrolled sandbox receipt under review and its customer-facing status. Production funding and the two-account activation test remain separate acceptance steps.

Local billing UI coverage now distinguishes an initial unactivated purchase from an expired renewal and exercises the existing-checkout link from subscription settings.

Local billing audit extended to catalogue choices, sign-in landing, renewal reminders and the customer directory. The local Duo invoice was inspected without settlement. The two-listener acceptance test still requires eligible broker accounts.

Local panel verification includes desktop and mobile rendering of a first package payment under review. The two-account listener test still depends on two eligible trading accounts.

Local panel acceptance covered the unpaid first-invoice registration gate and two available subscription slots after sandbox simulation. Live two-account activation remains a separate test.

Local billing acceptance now covers switching packages before activation. This display fix does not settle invoices or qualify a trading account for the two-listener acceptance test.

## Subscription acceptance follow-up · 27 November

Local subscription and payment evidence is in [billing acceptance](billing_acceptance_20261127.md). The next external checks are a funded production receipt and the two-account listener acceptance when eligible Exness accounts are available. This work changes billing and its screens. It does not supply trading or research performance evidence.

## Signal execution repair · December 1

The [December 1 signal execution repair](signal_repair_plan_20261201.md) covers XAUUSD channel order handling. The per-message lookup measurement covers offline parsing. Broker dispatch throughput still needs a separate test.

December 2 local execution controls: owner-managed entry stop and resume now act independently of exposure cleanup. Synthetic worker tests and panel browser coverage are recorded in the [trade controls handoff](trade_controls_and_signal_dispatch_20261202.md#independent-entry-permissions--december-2).

December 2. [Three-target gold signals](trade_controls_and_signal_dispatch_20261202.md#three-target-gold-signals) documents the new forward execution rule. Historical research baselines keep their original policies.

December 2. [Stop change followed by extra entries](trade_controls_and_signal_dispatch_20261202.md#stop-change-followed-by-extra-entries) covers deterministic handling of a compound channel message. The proposed model fallback remains a separate future change.
## December 3 paired execution measurement

Ajay Demo 3 confirmed two real demo fills from an isolated short buy instruction. The measured 91 ms native start gap proves overlapping submission at this terminal. A separate populated-ledger read-only profile measured the cost of reconciling 63 historical attempts. Production latency distributions and natural Telegram-entry latency need their own measurements. See the December 3 handoff.


December 3 latency work: the monitoring pass now performs one fewer full account snapshot. Connected timing and fleet load acceptance remain open.
## Deployment Phase 3 worker onboarding

The LAN worker now supports installer download and owner code approval. Physical second-host heartbeat, demo login and boot recovery remain acceptance steps. [Deployment runbook](lan_worker_phase3.md)


Deployment Phase 3 now targets the main customer queue. The private gateway, operating-system startup and reviewed broker inheritance were verified on the main PC. Physical PC2 pairing and MT5 login remain open. See docs/lan_worker_phase3.md.

Deployment Phase 3 PC2 acceptance: the retired-worker archive retry passed local Windows lock tests. Physical enrollment and its first main-project heartbeat still require a fresh installer run on PC2.

2026-12-09 panel update: the Windows terminal inventory was exercised with 500 test installations across hosts, including the last page in mobile Chromium. This verifies inventory browsing. Physical PC2 terminal launch and broker login remain separate deployment checks.

## Native Linux service names · 12 December

Deployment-only update: native systemd service names and the [Linux service contract](linux_central_phase1.md#native-linux-deployment-contract) changed. Signal research and fleet acceptance retain their existing milestones.

## 13 December · Admission and hosting follow-up

Local PC work covers screening real accounts before saving credentials, terminal inventory, and owner alert delivery. These changes add no market data or trading decisions. Phase 3 still requires physical PC2 cleanup and re-enrollment and an independent eligible Exness client. Live server migration and external payment and mail acceptance remain open. No backtest or execution approval follows from these checks.

FIX-1.4 retains the separate Limit column and displays used/limit above the usage bar. Phase 3 capacity acceptance still depends on the Available and Cleanup columns.

## P2 team management · independent of P1

The [team workspace](team_management.md) is a P2 web change on an isolated worktree. No research dataset, split, strategy, label, evaluation, order logic or P1 source file changed. Continue P1 on its existing branch.

Local P2 verification uses a dedicated PostgreSQL cluster, browser profiles and test data in the team worktree. See the team management entry in [the handoff](current_project_handoff.md) for the results. Live acceptance is outstanding and independent of any research work.

## P2 · Customer membership in the team workspace

This web change is isolated from P1 research. A delegated administrator may use one affiliated real Exness account alongside paid capacity. No P1 code, historical data, strategy, training, terminal, risk or order logic changes. [Team guide and test procedure](team_management.md).

The P2 member layout check covers four browser widths and leaves P1 research unchanged. See the [verification record](current_project_handoff.md#p2--team-member-layout).
