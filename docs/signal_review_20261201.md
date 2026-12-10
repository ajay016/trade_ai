# December 1 signal review

Times are local to Dhaka. Coverage runs from midnight through message 22446 at 8:13 p.m. The investigation used read-only queries against the local panel's signal receipts, delivery decisions and allocation reports, plus the saved Ajay Demo 3 worker journal, native broker history, group ledger and management confirmations. Redeliveries and edits of one channel message count once in the timeline. Channel TP claims alone do not establish broker fills.

| Time | Channel message | Ajay Demo 3 outcome |
|---|---|---|
| 12:36 a.m. | 22398, extra gold “sella” | Unrecognized wording. No additional order. |
| 2:15 a.m. | 22403, close at entry, replying to 22396 from the previous day | Both positions were open. No close instruction was scheduled. Both later closed at broker TPs around 3 a.m. The runner's SL move to entry was also confirmed. |
| 2:34 a.m. | 22404–22405, sell | The short call was unrecognized. The complete signal opened both allocations. They closed at 3623 and 3622 at 5:52 and 5:53 a.m. Neither was open for the 2:50 p.m. TP and breakeven update (22406). |
| 4:05–4:06 p.m. | 22412–22413, buy and details | Two fills. Both positions received the published SL and their respective TP. |
| 4:11 p.m. | 22414, close here at entry | The wording was unrecognized. TP1 later closed at 3654. The automatic TP1 rule moved the runner's stop to its own entry, 3650.802, where it closed at 4:21. |
| 4:11–4:15 p.m. | 22415–22417, switch to sells, open sells, then full prices | The switch announcement generated no order. The sell call was stale at processing. Its details were blocked because the call had not executed. No allocation opened for this idea. |
| 4:22 p.m. | 22418, extra gold sells | Two provisional sells filled, each 0.06 lots. |
| 5:19 p.m. | 22419, move SL to 3683 | Both sells were open. The full message was unrecognized. No stop amendment was confirmed. Both retained 3670.536 and closed at that price at 6:31:50 p.m. Recorded demo losses were USD 120.14 and USD 120.24. |
| 5:35 p.m. | 22420, new sell at 3666 | Received at 5:35:21. The worker reported management expiry at 5:35:33. No new pair or confirmed amendment. Offline evaluation of the detail selector returned 22418, the already executed short call from 73 minutes earlier. The implicit-link age check exempts previously executed short calls. The worker's recorded quote quality was OK. |
| 5:50 p.m. | 22421, TP1 and TP2 hit, move SL back to entry | Reply to 22420. Received at 5:50:57 and classified as a reference. No stop moved. No separate positions existed for 22420. |
| 6:33–6:37 p.m. | 22427–22429 | Two sells filled and received their published protections. The runner's move to entry was confirmed. Both were already closed at their broker TPs by the channel update. |
| 6:48 p.m. | 22430, still holding | Commentary replying to 22417, which had no fills. |
| 6:53–6:59 p.m. | 22431–22433 | Two sells filled. Both broker TPs closed before the channel update. |
| 7:19–7:36 p.m. | 22434–22437 | Two sells filled and closed at broker TPs before 22436. The separate 7:36 update replied to 22417, the unfilled idea. |
| 7:51–8:01 p.m. | 22441–22443 | Short “selle” wording was unrecognized. Complete details opened two sells. Automatic runner SL move confirmed. Both closed at broker TPs before 22443. |
| 8:06–8:11 p.m. | 22444–22445 | Allocation 1 filled 0.06 lots at 3639.552. The second allocation failed its final freshness check. Deadline 8:07:00.865, rejection 8:07:01.326, native send attempted false. The later short-form breakeven instruction succeeded. Broker history confirms an exit at 3639.552 at 8:11:34, zero net. |
| 8:13 p.m. | 22446, new message with the same sell levels | Two new fills at 8:13:22 and 8:13:24 under the new message ID. |

The saved native attempts and panel projection support 17 filled allocations across nine groups opened on Ajay Demo 3 in this interval. No fill was recorded for the reviewed signals on Ajay Real 1 or Koushik Real 1. Decisions included nonpositive equity or rejected entry checks. Koushik's 22445 management decision also recorded an account-binding mismatch.

## Follow-up

At 8:19:08 p.m., message 22447 asked to open more gold sells. Capture was at 8:19:09.104 and gateway receipt at 8:19:09.513. Ajay Demo 3 recorded a stale signal at 8:19:20.510, with zero allocations and a valid quote. The two real accounts reported nonpositive equity. Duplicate edits did not open new trades. These records distinguish a worker timeout from a missing feed message, but do not time every intermediate call.

The two-target engine submits orders in sequence. The first 8:06 sell was attempted about 8.8 seconds into a ten-second capture window. A local engine change now reuses one verified TP1 evidence response to calculate actual first-fill risk in the same TP2 preparation step. The native adapter still checks the broker state before sending. This removes one redundant lookup, but cannot ensure both fills or establish that the observed timeout is fixed. The running workers were not restarted for this review.

Regression run from the project root with PowerShell: set `$env:PYTHONPATH='src;tests'` and run `.\venv\Scripts\python.exe -m unittest test_p2_demo test_p2_native_broker test_p2_quote_retry test_p2_snapshot_race test_p2_pending_native test_p2_execution_isolation`. All 133 simulated tests passed together. Windows asyncio requires local loopback for its internal socket pair.

The local offline workflow parser returned `UNRECOGNISED_CLAUSE` on the two close-at-entry messages, the numeric SL update and the combined “TP 1 & 2 are BOTH hit” wording. The short-form TP1 update at 8:11 p.m. succeeded. Test the exact messages and their reply scopes offline, including cases with several groups open and cases where broker targets have already closed. Treat channel claims separately from confirmed fills.

Reproduce the 73-minute implicit detail match in `src/trading_app/p2/demo/provisional.py` alongside legitimate delayed explicit replies. Profile the time between capture and each pair allocation's final send check. The records establish expiry, but do not isolate a single source of latency. No historical messages were resubmitted or broker operations invoked during this investigation.
