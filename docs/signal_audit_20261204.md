# December 4 signal audit

All times below use Dhaka time. Scope is the local collector, each routed account's delivery decisions, worker timing diagnostics, native attempt and management ledgers, and broker financial snapshots. At the final check at 23:55, the most recent receipt was at 22:51:44. The collector cannot establish whether Telegram published additional messages it never observed.

## Account outcomes

| Account | Evidence from the December 4 cohort |
| --- | --- |
| Ajay Demo 3 | Processed 301 receipts. Opened 25 groups, each with three broker-confirmed legs. At the audit checkpoint 72 legs had closed and three remained open. |
| Ajay Real 1 | Processed 301 receipts. No entry from this cohort reached the native ledger. There were 37 nonpositive-equity outcomes including revisions. The day's broker snapshots consistently recorded USD 0.00 equity. |
| Koushik Real 1 | Processed 59 receipts before its permission expired at 13:44 Dhaka. The collector had left another 242 awaiting a worker which could no longer accept them. Those untouched deliveries have been finalized as skipped. |

There were 139 new-event notifications, 143 edits, and 19 deletions across 139 distinct message IDs. A delivery acknowledgement alone does not establish a fill. Repeated receipts, reports of a target hit, and promotional messages must not be counted as independent trade ideas.

## Demo results and latency

Of the 24 fully closed groups, 19 made money and five lost money. Broker-verified net realized result on the 72 closed legs from today's entry cohort was **USD -1,003.06**. This excludes unrealized P&L and positions entered on earlier days. The winning groups earned USD 419.43 combined. The losing groups lost USD 1,422.49 combined. The largest losses were message 22865 (USD -548.37), 22756 (USD -319.00) and 22877 (USD -263.40). For the first sell group the recorded stop was amended to 3745, then 3755 and finally 3765. Both evening sell groups closed at 3765 at 22:49:59. The later requested stop of 3775 never became a confirmed amendment. The records cannot establish what alternative execution would have earned or lost.

The worker's capture-to-native diagnostic for the last of three legs had a median of 1.442 seconds. Twenty-three groups met the under-three-second target. Message 22769 took 3.074 seconds, including 868 ms for guard and reconciliation. Message 22791 took 4.095 seconds and required protection before an extra entry. The gateway-receipt to handling-start intervals were about 103 ms and 171 ms respectively. These timings measure the application submission path. Exchange/broker fill time is a separate measure. Three read-only runs against a copy of the retained demo records took 286 to 357 ms to reconstruct the 624-event context for message 22791. The compound path now avoids one such reconstruction. This benchmark excludes the broker and does not establish the post-fix live submission time.

## Findings and corrections

| Messages | Observed issue and change |
| --- | --- |
| 22774, 22794 | A pips annotation plus a wait instruction, or a terse close, obscured the immediate close. Both now enter normal reply/group ownership resolution. |
| 22779, 22837 | An extra-entry call followed by emphasis and an imperative buy with a double-lot request now reach the existing entry and sizing policy. An edit still requires the existing source and freshness checks. |
| 22792 | A close directed at extra buys must select only proven additional groups on the specified side. Parent positions and opposite-side groups remain outside its scope. |
| 22802, 22815, 22824, 22885 | Explicit stop instructions with commentary now preserve their scope, numeric stop or break-even condition. The high-impact news text by itself cannot trigger management. |
| 22806, 22880 | Combined stop and additional-entry instructions now preserve parent versus basket scope. The addition requires confirmed protection and an eligible parent. A reply to the combined message keeps the child as its target. When the child never opened, a reply cannot silently inherit the managed parent. The message ledger is reconstructed once for this operation. Native ownership and pre-send checks still run. |
| 22813 | A replied-to instruction requested an unspecified partial exit plus an explicit break-even move. Volume remains unspecified. Only the independent protection can run and requires an owned extra group. |
| 22828 | During the target amendment the worker found unsettled ownership. A change between two native snapshots, or briefly unresolved ownership, can now trigger up to two additional reads, 100 ms apart, within the original deadline. No submitted action is retried by this change. |
| Expired customer permission | Fan-out now records a terminal skip and omits the wake-up. Before replacing an expired approval, untouched post-expiry deliveries are retired. A claimed delivery, a receipt preceding expiry, and owner maintenance follow their existing rules. Signal history shows the skip reason. |

## Other decisions checked

- Messages 22763 and 22773 exceeded the allowed entry distance. Message 22786 reached the configured active-group limit.
- Message 22835 made an entry conditional on a stop being hit. Message 22836 specified a pending buy-stop. The parser recognized the order type. The execution engine supports market and enabled limit entries and now reports a specific unsupported-stop reason. Message 22849 supplied sell targets and a stop on the wrong sides of the entry.
- Luna timed out on both evening stop messages, 22880 and 22885. It returned proposals for 22802, 22813 and 22815. All five now have deterministic interpretations, including a non-executable partial quantity on 22813.
- Promotional posts, profit reports, and comments without an actionable side or target remain non-executable. Unknown conditions invalidate the reviewed full-message forms.
- Historical misses were analyzed offline. Corrected parsing cannot reconstruct historical quotes or prove a missed order would have passed live checks. No old instructions were replayed to a broker.

## Verification and remaining acceptance

The complete P2 regression run passed 2,624 tests in 1,176 seconds. Focused suites were rerun against the final changes. All 301 stored receipts passed an offline parser run using the original event types, timestamps and reply metadata. The 12 identified wording cases reached their expected interpretations. This check sent zero orders. The isolated PostgreSQL suite passed 62 tests covering live fan-out, authorization, account configuration, history display and activity labels. The simulated management, provisional entry, reply binding and execution suite passed 110 tests. Both active workers reported listening after the managed reload. The collector outbox was empty.

Use the signal sequence, provisional details, workflow binding, native authorization and live-delivery tests referenced in the project command index. The three-second goal still needs fresh post-fix compound traffic and fleet load measurements. Expired customer trading permission requires renewal if that customer wants to resume. Broker-reported equity is a separate prerequisite for entries.
