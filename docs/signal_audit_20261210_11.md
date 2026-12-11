# December 10–11, 2026 · Gold signal audit

The review covers December 10 at midnight through December 11 at 19:12:54 in Dhaka. Ajay Demo 3 was the only account with recorded deliveries for this channel during the window. The other four routed accounts showed a requested state of stopped at inspection.

## What reached the worker

| Measure | Dec 10 | Dec 11 through cutoff | Total |
| --- | ---: | ---: | ---: |
| Delivery receipts acknowledged by Ajay Demo 3, including edits and deletions | 392 | 180 | 572 |
| Channel posts still visible in Telegram | 164 | 86 | 250 |
| Visible posts missing from TradeHum | 34 | 3 | 37 |
| Clearly actionable text among those missing posts | 13 | 0 | 13 |

One channel message can have several receipts. Acknowledgement means that the worker finished handling a delivery. It can acknowledge a message after ignoring it, declining it, or applying only part of it. The source comparison covers messages still visible in Telegram and identifiable instructions in their text. The effect of deleted posts that never reached TradeHum or of media without text remains unknown.

## Thursday, December 10

The collector had no live receipts between 18:09:06 and 20:49:55. Windows reported an unexpected shutdown at 18:14:35 and a boot at 20:15:08. All 13 missing instructions below were sent during the outage. The logs establish a longer interruption in collection than the time Windows was off.

| Instructions absent from TradeHum | Dhaka time and Telegram message ID |
| --- | --- |
| Close the extra sell from 3790, then close all gold sells | 18:21:30 #23370 and 19:09:22 #23378 |
| Move remaining stops back to entry | 18:20 #23369, 18:33 #23372, 19:18 #23384, 19:30 #23388 |
| Sell entries, buy entries and their follow-up details | 18:26 #23371, 19:01 #23377, 19:11 #23380, 19:12 #23381, 19:16 #23383, 19:20 #23386 and #23387 |

The earlier sell from 3783 had its last recorded leg close at 18:18:20. The requested extra sell from 3790 had never opened on Ajay Demo 3. The broker records show no matching TradeHum sell still open at either missed close instruction.

Additional problems while the collector was online:

- At 00:45, #23266 called for all gold stops to move to 3750. The fallback returned invalid output. Four buys retained stops at 3760. At 00:59, #23271 gave a conditional move-to-entry instruction. Whether its take-profit trigger was reached before exit remains unconfirmed.
- At 16:25, #23350 combined a stop change to 3797 with sell-limit instructions. The existing sell positions kept their 3780 stops. At 17:22–17:24, #23359 and its restatement #23360 combined a move to 3806 with an extra sell. The pending sell that had filled at 3783 retained the earlier 3797 stop, and the extra sell from 3790 never opened.
- From 20:50 to 21:23, five detail messages (#23402, #23407, #23415, #23421 and #23427) reached the worker after entries opened. Eight individual protection updates reached their management deadline before confirmation. On #23407, TP1’s update was confirmed and the TP2 and TP3 updates expired.
- At 22:35, #23438 explicitly requested moving all gold stops to entry and was left unparsed. At 23:23, the worker understood #23466 but could not resolve the reply to its target. The surviving legs seen in the surrounding snapshots already had stops at entry.

## Friday, December 11

| Dhaka time | Telegram message | Worker and broker evidence |
| --- | --- | --- |
| 15:37 and 17:53 | #23517 and #23532, move remaining stops to entry | The worker acknowledged the messages in 0.10 and 0.30 seconds. OpenAI proposed the break-even instruction after 4.07 and 3.70 seconds. Neither proposal was applied. Snapshots showed the surviving positions already protected at entry. |
| 16:23 | #23522, move stops to 3695 | The fallback returned invalid output. At 16:24 three open buys still showed stops at 3710. |
| 17:41 and 19:02 | #23530 and #23551, open an extra gold buy | Both were classified as containing no instruction. The 19:02 message specified entry at 3710. |
| 18:05 and 18:44 | #23540 and #23548, move all gold stops to 3702, then 3695 | Both contained the typo “ATOPLOSSES” and were recorded as unclear. At 18:46 and 18:58 the six buys still had three stops at 3715 and three at 3702. |
| 19:05 | #23554, take profit on the extra buy from 3710 | The worker acknowledged the message after 0.073 seconds. OpenAI proposed a close after 3.38 seconds. The earlier extra buy had never opened, so there was no matching position to close. |

Three of the six buys closed at 18:59:00 for a combined net loss of USD 93.80. The other three closed at 19:00:09 for a combined net loss of USD 97.08. Their recorded total was **−USD 190.88**. The records cannot establish the result of a hypothetical stop at 3695.

No explicit instruction to close near, at, or around entry was found in the available message text during the window. The channel did issue direct close instructions and separate instructions to move stop losses to entry.

## Evidence and remaining gaps

- The independent Telegram history read used the project history reader. Local comparisons used live signal receipts, per-account deliveries and fallback reviews. Broker snapshots and allocation outcomes supplied stop levels and closing times. The native worker's provisional management journal supplied per-leg expiry details. Windows System events 6008 and 12 supplied the shutdown and boot times.
- Seven distinct entry messages reached a risk check and were rejected. Three failed the margin limit (#23262, #23403 and #23549), two exceeded allowed entry distance (#23267 and #23435), and two were rejected for nonpositive equity (#23277 and #23280). These have explicit rejection reasons.
- The fallback delivery logic waits for review on a limited set of locally recognized actions. For #23517, #23532 and #23554, the wording did not qualify and the worker had already acknowledged the original message when the proposal arrived. Compound and misspelled instructions also produced invalid or unclear results. The separate per-leg deadline failures happened after recognition.
- This retrospective used read-only evidence. The subsequent repairs are documented below.

## December 11 repairs

The captured texts for messages 23266, 23271, 23350, 23359, 23360, 23438, 23466, 23517, 23522, 23530, 23532, 23540, 23548, 23551 and 23554 were replayed without sending orders. The stop prices 3702 and 3695 parsed from the original misspellings. The close of the extra buy at 3710 requires an owned extra group at that entry. A price or side conflict leaves it unbound. Frozen provisional details can link a later reply to the exact owned group if the original entry post was deleted. The link requires the exact account journal, message revision, source fingerprint and successful detail update.

A fresh, validated multi-leg detail update now gets an execution interval after admission. Its absolute maximum age still applies and retries retain the persisted deadline. Conditional break-even after a TP requires broker evidence of a TP close on the same group. Already protected and already closed positions retain their existing handling.

The collector saves acknowledged message IDs. Following reconnect it can archive available intervening history under its private receipt review directory. Interrupted reviews retain their lower bound while live receipts continue. Archived posts have no route into the execution queue. A separate always-on collector is required for continuous live receipt during a PC power outage.

On December 11, Ajay Demo 3 filled all three test legs (0.02, 0.01 and 0.01 lots). The two-target details updated the three positions. The broker confirmed the revised stops on all three and the subsequent close instruction left zero positions and zero pending orders. The normal demo worker resumed and its runtime lease was verified. Capture to native submission start measured 2.886, 3.055 and 2.972 seconds. One leg exceeded the three-second target. A real network outage on the deployed collector and latency under multi-server load remain unverified. The seven documented risk rejections continue to enforce their original checks.
