# October 21 trade/message audit (read-only)

**Confirmed incident: a blocked close instruction preceded the day's losing pair; a later price-precision error halted the controller and left two TP2 positions unmanaged. This is not a healthy running controller.**

## Evidence and scope

Broker snapshot: October 21, 2026, 23:14:44 Asia/Dhaka (17:14:44 UTC).
Account matches the existing system ledger. Read-only MT5 deal history, positions,
three quote windows, saved controller decisions/management actions/error log, and
165 channel messages were inspected. History retrieval reached the preceding-day
boundary; newest returned message was 22:58 local. The fresh history contains 128
messages after the last saved live message 17621. The system process was absent
in the read-only Windows process check. No orders, closes, stop changes, policy
changes, controller restart, recovery or halt clearing were performed.

Historical retrieval shows the latest available message versions, not proof of
original edit contents. Saved live observations and decisions establish what the
controller actually received before it halted. Media-only messages are not treated
as text instructions. All times below are Asia/Dhaka.

## Actual results

| Signal / opened | TP1 allocation | TP2 allocation | Realized total |
|---|---|---|---:|
| 17579 / 00:21 | TP +$8.29 | Entry SL $0.00 | +$8.29 |
| 17601 -> 17602 / 15:58 | TP +$6.80 | Entry SL $0.00 | +$6.80 |
| EXTRA 17603 -> 17606 / 16:05 | TP +$9.24 | Entry SL $0.00 | +$9.24 |
| 17610 / 16:40 | SL -$27.35 | SL -$26.89 | -$54.24 |
| 17617 -> 17618 / 17:11 | TP +$6.17 at 20:08 | Still open | +$6.17 |
| 17620 -> 17621 / 17:42 | TP +$6.98 at 18:15 | Still open | +$6.98 |

Ten closed allocations: five profitable, two losing, three flat. Twelve allocations
opened today across six signal groups. Realized net **-$16.76** ($37.48 gains less
$54.24 losses). Two open allocations' combined floating P&L **+$5.21** at the
snapshot; it is not realized profit. Balance $381.44; equity $386.65.

## The losing pair: close instruction was blocked

- 16:40:08, message17609: OPEN NEW GOLD ZELLS. Typo was not recognized;
  decision NOT_PARSED_INITIAL_SIGNAL / MISSING_SIGNAL_ENVELOPE.
- 16:40:39, message17610: full SELL4126, TP4122/4110, SL4140. Two 0.02
  allocations filled at4126.326 and4126.555.
- 16:56:40, message17611: Close around entry. Received16:56:42.242763;
  decision16:56:42.989606 MANAGEMENT_PARTIAL_OR_BLOCKED. Management ledger:
  PRICE_OR_ALLOCATION_CONDITION_REQUIRES_POLICY. No close action submitted.
- 17:01:36, message17614: open new gold sells. Blocked
  P2_ENTRY_PRIOR_CLOSE_NOT_CONFIRMED. Details17615 were consequently blocked;
  TP1/entry-stop message17616 correctly had no owned allocation for that signal.
- 17:42:04.755: both17610 allocations closed by broker SL4140, total-$54.24.

This is a confirmed missed management instruction, not simply an ordinary loss
with no preceding exit instruction. However, at the instruction receipt quote,
ask4127.135 exceeded both SELL fill prices: immediate closing was not entry-or-
better. Historical asks subsequently reached each fill or better at16:57:39.916
(TP1) and16:57:32.856(TP2), within the inspected interval ending17:01:36.
That establishes an available price opportunity, not guaranteed hypothetical fills
or exact recovered P&L. The recently approved AROUND ENTRY policy was added in
commit39f628f at22:50 local; the failed session started11:59 and reported grammar7.
It had not loaded grammar8. Updating files cannot retroactively change that run.

## Why the two remaining stops are not at entry

At18:15:24.511, TP1 of17620/17621 closed automatically at4136 for+$6.98.
At18:15:25.043750, the controller logged a ValueError along this stack:
controller.py:207 -> management_execution.py:266 -> native_broker.py:528/534
-> management_execution.py:138. Saved last_error is P2_MANAGEMENT_PRICE_STEP.

The entry returned by MT5 is4139.4890000000005, while the symbol tick size is0.001
and digits3. MOVE_SL_TO_ENTRY copies the raw fill string; its exact Decimal modulo
check rejects the binary floating-point tail: remainder0.0000000000005. The
valid tick-aligned value4139.489 has zero remainder. The error propagates out of
protect_runner and halts the controller instead of completing the stop change.
This is a code defect, not a channel-language interpretation problem or a broker
order rejection. The current source still contains this strict check.

| Still-open SELL allocation | Actual fill (display precision) | Current SL | TP | Floating P&L at snapshot |
|---|---:|---:|---:|---:|
| 17617/17618 TP2, 0.02 lot | 4127.083 | 4145.000 | 4110 | -$9.80 |
| 17620/17621 TP2, 0.02 lot | 4139.489 | 4159.489 | 4120 | +$15.01 |

Both stops are **not at entry**. The earlier group's TP1 closed20:08, after the
controller halted, so its automatic entry-stop action could not run either.
Broker-held SL/TP continued to operate without the controller, explaining later
TP1 execution despite no running application.

## Applicable instructions after the halt

- 18:16:15,17622 replies17621: TP1 hit / Move sl to entry.
- 18:25:37,17623 replies17618: Close around entry.
- 18:25:50,17624 replies17621: Close tp2 here / +160 pips profit.
- 18:34:43,17627 replies17618: Closed now (provider outcome statement, not
  independently a broker fill).
- 19:58:36,17684: CLOSE GOLD SELLS HERE AROUND ENTRY.

These are present in newly retrieved history, absent from the saved live journal,
and later than the fatal error. They were not parsed/rejected by the running bot;
the controller was no longer processing messages. In particular17624 is an explicit
TP2 close for an allocation that is still open. At its publication the first
available historical ask was4132.170, below that allocation's4139.489 fill, but
no bot close was submitted. This quote is not a claim of an actual realizable fill.

For17623, ask never reached the bot's4127.083 fill or better in the inspected
18:25:37-18:34:43 window (minimum4127.173). The provider's signal entry4128 is
not the bot's actual fill. Under the owner's actual-entry-or-better choice, this
conditional close would need to wait; the provider saying Closed now does not
prove the bot could close at its own entry without loss. Later quote opportunities
outside this interval were not exhaustively evaluated.

## Other verified behavior

The two16:00-hour runners were successfully protected at actual entry and later
closed flat. The unscoped17604 directive itself was unresolved, but automatic
TP1 protection had already succeeded on the first pair at16:13:17. The EXTRA pair
was protected16:16:21 after its actualTP1 close. Do not label all management as
failed. Conversely those successes did not cover the floating-point-tail case.
Message17619 requestedSL4160 at17:42:26, after the losing pair already hitSL;
for the remaining4127.083 group that is32.917 units away and was rejected by the
existing skip30 policy. This is a policy rejection, not a parsing failure.

## Conclusion and next repair

Phase2.3f has a newly confirmed operational blocker: normalize broker price
representations to the symbol tick grid without accepting materially off-grid
requested prices; ensure proven-unsent management validation failures cannot
silently terminate all subsequent processing. Test actual4139.4890000000005 and
4127.0830000000005 fills in full consecutive/overlapping controller sequences,
including TP1 auto-protection followed by explicit TP2 close and reconnect.
Then verify the already-approved around-entry handling on17610->17611->17614.
No runtime repair or additional test suite was performed in this read-only audit.
The exact Decimal rejection was reproduced without sending an order.
The ten-day operational acceptance cannot be described as passed from this run.

Private artifacts (ignored by Git):
- data/p2/reports/trade_message_audit_20261021_broker.json
- data/p2/reports/trade_message_audit_20261021_quotes.json
- data/p2/reports/message_review_20261021.json
- data/p2/audit_messages_20261021.json
- data/p2/reports/trade_message_audit_20261021/index.html

View the saved report (no trading):
```powershell
Start-Process ".\data\p2\reports\trade_message_audit_20261021\index.html"
python -m trading_app.services.p2_demo_run status
```
Status is a saved controller snapshot, not current broker state; check heartbeat
age. Do not infer running from old CONNECTED or open-position counters.
