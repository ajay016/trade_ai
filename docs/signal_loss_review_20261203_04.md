# December 3–4, 2026 · TradeHum loss review

All times are Dhaka time. The window runs from December 3 at 00:00 through the start of December 5, exclusive. This review uses the customer panel’s stored channel receipts, historical per-account decisions, fallback review records, local native order and management ledgers, MT5 deal history and verified test-deal attribution. The current parser was run offline on all 738 receipt revisions. A successful language replay establishes recognition only. It cannot establish historical execution, scope resolution or a hypothetical fill price.

## Realized results

| Date | Ajay Demo 3 signal trades | Identified demo tests | Account total |
|---|---:|---:|---:|
| Thu Dec 3 | +397.33 | −17.23 | +380.10 USD |
| Fri Dec 4 | −1,003.06 | 0.00 | −1,003.06 USD |
| Both days | −605.73 | −17.23 | −622.96 USD |

Amounts are realized by the corrected broker deal timestamp, including recorded fees, commissions and swaps. Raw accounting rows say “unknown” origin. Matching the native allocation outcomes to deal IDs and independently checking the eight test round trips reconciles the totals. Thursday includes a prior-day group that closed for −257.18. The last Friday group, #22884, earned +34.29 across its three legs with its last exit on Saturday. Its gain is outside Friday’s realized total.

## Friday losses

| Entry message | Direction and size | Broker evidence | Net USD |
|---|---|---|---:|
| 22756 | Buy, 0.16 lots | All three legs filled at 3764.639 and exited at the initial stop, 3744.702, at 02:50:06. Captured intervening messages were promotional. | −319.00 |
| 22795 | Sell, 0.12 lots | Three legs from 3636.579 closed at 3655 at 17:31:58. #22802 at 16:22 asked for 3665. This would have widened the sell stop. The 19:10 break-even instruction replying to #22796 arrived after exit. | −221.04 |
| 22833 | Sell, 0.12 lots | Three legs from 3711.109 exited at 3717 at 20:05:37. | −70.68 |
| 22865 | Sell, 0.12 lots | Three legs from 3719.303 exited at 3765 at 22:49:59. The details initially set 3745. #22870 and #22879 moved the basket stop to 3755 and then 3765. | −548.37 |
| 22877 | Sell, 0.12 lots | Three legs from 3743.050 exited at the same price and time as #22865. Its own details, #22878, specified 3765. | −263.40 |

Five losing groups cost 1,422.49 USD. Nineteen winning groups earned 419.43 USD. The two evening groups alone lost 811.77 USD. In #22865, the 20-unit widening from the first detailed stop to the final stop increased loss exposure by 240 USD on 0.12 lots at the recorded 100-unit contract size, assuming exact stop fills and the same position size. That is a comparison of stop levels, not an alternative trading result.

## Management decisions that mattered

- Thursday 13:47 and 14:24, #22578 and #22580. The local parser missed the requested stops of 3642 and 3638 amid commentary. Model proposals exist, but there is no matching confirmed amendment for these messages in the demo management ledger. The 3668 buy exited at 3650 for −90. Moving its stop to either lower level would have increased the permitted downside. The second message had no reply and two recorded buy positions were then open.
- Thursday 18:30, #22662. The worker confirmed one protection action. Another expired. At 18:46, #22669 (“CLOSE NOW”) produced two confirmed closures. At 18:57, #22680 (“CLOSE NOW DON’T WANNA RISK”) had four recorded buy legs open across two groups. The local parser missed it, and the model proposal has no corresponding confirmed close for that message. Both groups ultimately closed in profit.
- Thursday 19:43, #22709. “CLOSE NOW / RESISTANCE HERE” was missed and the fallback timed out. No signal-linked demo leg was still open at that instant. At 21:10, #22722 (“CLOSE WITH LOSS / OPEN GOLD BUYS DOUBLE LOT”) was also missed. Three legs of sell group #22719 were open. That group ultimately made 10.81 USD. A subsequent independent buy signal did open.
- Friday 15:06–15:12, #22792–22794. The instruction to close extra buys was missed with one leg of extra group #22791 still open. The separate “close … around entry” instruction was understood and waited for its price condition. The later unconditional “Close!” replied to #22782, the buy details for #22781. It was missed while three legs of that buy group remained open. Its last leg closed at 18:22 and the group realized +28.06. This close did not target either evening sell.
- Friday 21:38 and 22:05, #22870 and #22879. Both basket-wide stop changes have native confirmation. For each instruction, three legs were amended and three already had the requested protection.
- Friday 22:19, #22880. The compound request for an extra sell and a basket stop of 3775 was missed by the local parser. Fallback timed out. The six older sell legs retained 3765. The separate trade details #22881 opened another group with its own protection. At 22:51, the missed request for 3785 (#22885) arrived after the six earlier legs had closed. A wider stop could have kept them open longer but the eventual outcome is unknown.

## Coverage and open issues

Thursday had 437 receipts. Ajay Demo 3 had 392 delivery records. Five receipts lacked a delivery between 16:20:51 and 16:20:54, and 40 between 17:48:04 and 18:05:57. These are receipts including revisions, not 45 separate trade instructions. Friday had 301 receipts and 301 demo deliveries. The supplied records cannot detect Telegram messages the collector never saw.

The account control history records a stop at 16:19:47 and reactivation at 16:23:21. It records a stop at 17:43:06, brief reactivation at 18:03:24, another stop at 18:03:51, and reactivation at 18:06:34. Both gaps coincide with the demo stop/start windows; the collector continued receiving channel updates.

Ajay Real 1 and Koushik Real 1 had no trade deals in the stored broker history for this window. Nonpositive equity blocked entries on both accounts; Koushik also had 242 Friday deliveries marked permission expired. The measured loss belongs to Ajay Demo 3.

At the time of the initial review, deterministic replay recognized Friday’s #22774, #22792, #22794, #22802, #22880 and #22885 and Thursday’s #22709. Six additional Thursday messages required the changes below. The delivery gaps remain part of the historical record.

The [December 4 incident review](signal_audit_20261204.md) documents the corrections previously made. The local [receipt-by-receipt comparison](../data/product_platform/acceptance/dec03_04_analysis/message-review.md) lists historical decisions and current grammar results for both dates.

## December 7 fixes and verification

All 738 receipt revisions were replayed offline. The six missed original messages now take the local route, costing zero API calls in this replay.

| Message | Action |
| --- | --- |
| 22578, 22580 | Apply the explicit numeric stop to the referenced group using ordinary account and broker validation. |
| 22597 | Cancel the matching pending sell limit. An unthreaded singular instruction requires one eligible group on that account and channel. A reply identifies the group explicitly. Filled positions remain open. |
| 22625 | Retain the TP1 claim and act on the separate break-even instruction. Broker history supplies the fill evidence. |
| 22680 | Close the remaining owned positions in the resolved group. An unthreaded instruction uses the existing causal group rules. |
| 22722 | Close the referenced group and confirm closure of every targeted position with the broker. Only then process “OPEN GOLD BUYS” using the account’s sizing, freshness and entry checks. |

Group protection must be accepted within the original receipt deadline. After binding multiple positions, execution gets one fixed processing interval capped by the maximum publication age. Each update rechecks the exact position. A proven-unsent stale quote can wait for a fresh quote within that interval. Ambiguous submissions require broker reconciliation. The signal history identifies the source group, leg, requested operation and recorded result. New historical evidence never reopens an expired instruction.

The connected Exness test on Ajay Demo 3 opened three positions and applied a two-target details message. MT5 confirmed SL 3755.59 on all three after the spread-wick instruction and confirmed all three closures after the unthreaded risk message. Final inspection found zero positions and zero pending orders. The restoration check exposed an additional problem with large historical ledgers. A fully retired group book now takes its flat-exposure timestamp at the final broker reread. At 12:28 Dhaka the normal panel showed **Listening for signals**, with the only active account lease belonging to Ajay Demo 3. [Connected test evidence](../data/product_platform/acceptance/acceptance_demo_20261207_062313_8350fc/result.json)

After the final worker reload, the 12:38 and 13:08 Dhaka checks showed **Listening for signals**. Ajay Demo 3 was the only account enabled and the only one holding a lease.

Full trading test discovery completed with Windows loopback enabled. Of 2,640 tests, 2,639 passed on that run. The only failure expected message 22680 to go to OpenAI. The routing test now asserts local handling for that exact text and still checks that unfamiliar wording goes to the fallback. All five tests in the corrected module passed on rerun. The 34 focused web, API and browser tests also passed. The pending-limit and reversal cases used broker fixtures. The connected MT5 test exercised the stop change and group close.
