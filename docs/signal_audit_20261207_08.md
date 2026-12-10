# December 7–8 channel and execution audit

## December 8 repair

Replayed all 208 original receipts through the current parser without dispatch. The six audited wording misses (#22972, #22980, #22989, #22995, #23006 and #23027) now resolve locally. In both combined commands the stop applies to the basket. Confirming the stop changes precedes submitting the extra sell under the account's existing entry and risk controls.

For #22996's sequence, once the worker has proved that otherwise valid details belong to a filled group, an unusable target batch preserves the reply link with zero submitted amendments. A later explicit break-even reply can resolve the original group's remaining owned legs. Unknown or invalid standalone trade ideas never grant ownership of a different group.

Identical text edits with the same source, publication time and reply target preserve an in-flight fallback proposal on the original message. Changed wording, reply target, deletion, expiry and newer messages still invalidate it. The verified MT5 update policy was already enabled on Ajay Demo 3. Pre-session entries stay expired. The three repeated sell envelopes with a TP above entry remain invalid.

Regression commands from PowerShell in `trade_ai`:

The signal and management run passed 145 tests, the additional terminal/worker run passed 126 (including some repeated entry-exit tests), and the isolated PostgreSQL gateway/recovery run passed 80. A separate fake-broker run of #23027 produced two additional fills after both stops were confirmed and zero after a stop rejection. The main trading host reloaded and reconciled at 12:31 Dhaka. At 12:33 Ajay Demo 3 was listening with a fresh heartbeat, zero queued deliveries, zero open positions and zero pending orders.

~~~powershell
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_december_management test_p2_trade_group_mode test_p2_price_target_sequences test_p2_workflow test_p2_provisional test_p2_entry_exits test_p2_fallback_route
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_fallback_service operations.test_live_signals operations.test_enrollment operations.test_managed_host_recovery --keepdb --parallel 1
~~~

Window in Dhaka time: December 7 00:00 through December 8 02:15:45. The main panel stored 208 receipts for 99 distinct message IDs from one channel, #22935–#23033 inclusive. Every receipt had a completed Ajay Demo 3 delivery. Completion means the worker recorded a decision. There were no other account deliveries in this window. The preceding stored message is #22897 on December 5 Dhaka time. No independent Telegram history was available in this audit to date the intervening IDs or verify activity before the first receipt or after the last. Four rows with no captured text cannot be classified by media content.

## Counts

| Message disposition | Unique messages |
|---|---:|
| Action or follow-up received before the account worker session | 18 |
| Trade instructions unrecognized or without an executable interpretation while running | 6 |
| Entry, price or protection validation rejection | 5 |
| Management with no resolved or owned target, or already closed | 7 |
| Executed or remaining protection already in place | 16 |
| Commentary, prompts, sizing/context fragments, promotions, or empty text without a separate executable instruction | 47 |
| Total | 99 |

The first category contains eight entry calls (one also requested closing sells), five detail messages, and five management messages. Only one count per message even if it has multiple clauses. The 6 wording misses are #22972, #22980, #22989, #22995, #23006 and #23027. #23006 has a rhetorical conditional lead-in. Context-only fragments near #22980 are not counted as separate orders. Among the 16 handled messages are seven opening signals with three broker fills apiece. Three of the five validation rejections are separate posts repeating one invalid setup. Of the seven no-target/closed cases, #22996 merits separate attention because a related sell was still open. None of these counts supplies a hypothetical profit figure.

## Ajay Demo 3 broker reconciliation

Using the reporting ledger's corrected UTC timestamps, per-deal attribution and separate test evidence, realized net was **−807.30 USD**. Commission, swap and fees on included rows were zero. There were 24 entry and 30 exit deals. The reporting collection covered through 02:15:25 Dhaka. There were no deals in the available records for the real accounts in the window, but their history coverage predates it.

| Opening message | Realized USD |
|---|---:|
| #22891, carried into the window | −439.10 |
| #22895, carried into the window | −232.90 |
| #22970 | +10.39 |
| #22974 | +5.39 |
| #22986 | +15.51 |
| #22992 | +5.69 |
| #23001 | +9.70 |
| #23022 | −103.16 |
| #23026 | −79.76 |
| Identified demo tests | +0.94 |

The older six sell legs all exited at 3800 at 05:10:26 Dhaka on December 7. The preceding December 5 stop instruction #22896 requested 3800, and all six changes were confirmed. The first December 7 receipt in the local evidence was at 16:40. The two losing groups opened inside the window closed on December 8 at 02:03 and 02:00 respectively. The missed 00:37 stop instruction (#23027) requested 3788, above both groups’ eventual sell exits (3775 and 3770.972 on their first legs). The later break-even messages targeted or followed invalid 3765 details. A profitable or break-even alternative fill cannot be inferred.

## Message register

Times below are original post times in Dhaka. Text is abbreviated for lookup. The classification considers all stored revisions and the historical worker and fallback decisions. No signal was dispatched by this audit.

| ID | Time | Channel text | Result | Evidence or detail |
|---|---|---|---|---|
| 22935 | 12-07 16:40:41 | OPEN GOLD SELLS! | Before worker session – opening call | P2_PROVISIONAL_PRE_SESSION |
| 22936 | 12-07 16:41:22 | NEW TRADE IDEA XAUUSD SELL 3770 TP 1 3766 TP 2 3765 TP 3 3730 SL @ 3790 | Before worker session – details of missed entry | P2_PROVISIONAL_DETAILS_CALL_NOT_EXECUTED |
| 22937 | 12-07 16:41:51 | OPEN EXTRA GOLD SELL POSITIONS. | Before worker session – opening call | P2_PROVISIONAL_PRE_SESSION |
| 22938 | 12-07 16:54:13 | I am using little high lotsize on this trade. Looks clean. | Context or no standalone action | Revision recorded |
| 22939 | 12-07 16:55:07 | IS EVERYONE IN GOLD SELLS? | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22940 | 12-07 17:42:31 | Don’t let the market scare you off. Still expecting the targets. | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22941 | 12-07 17:51:22 | TP 1 & 2 are BOTH hit ✅ + 90 pips profit secured 🔥🔥🔥 Move your SL back to entry. | Before worker session – management | P2_MANAGEMENT_PRE_SESSION_OR_REVISED |
| 22942 | 12-07 17:53:02 | Send me your profits | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22943 | 12-07 18:03:19 | CLOSE ALL GOLD SELLS OPEN GOLD BUYS | Before worker session – opening call | Both the close-sells and open-buys clauses preceded recovery. |
| 22944 | 12-07 18:03:37 | NEW TRADE IDEA XAUUSD BUY 3756 TP 1 3760 TP 2 3761 TP 3 3785 SL @ 3740 | Before worker session – details of missed entry | P2_DEMO_PRE_SESSION_RECEIPT |
| 22945 | 12-07 18:09:34 | TP 1 & 2 are BOTH hit ✅ + 90 pips profit secured 🔥🔥🔥 Move your SL back to entry. | Before worker session – management | Revision recorded |
| 22946 | 12-07 18:10:28 | That’s how we do baby. We rided the way down with gold sells. Now riding the way up with gold buys. That’s what you call a trader. | Context or no standalone action | Revision recorded |
| 22947 | 12-07 18:11:31 | Send me your profits baby! 🍸 | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22948 | 12-07 18:23:55 | Close gold buys. | Before worker session – management | P2_MANAGEMENT_PRE_SESSION_OR_REVISED |
| 22949 | 12-07 18:24:05 | Open GOLD sells | Before worker session – opening call | P2_PROVISIONAL_PRE_SESSION |
| 22950 | 12-07 18:24:33 | NEW TRADE IDEA XAUUSD SELL 3758 TP 1 3754 TP 2 3753 TP 3 3730 SL @ 3775 | Before worker session – details of missed entry | P2_PROVISIONAL_DETAILS_CALL_NOT_EXECUTED |
| 22951 | 12-07 18:28:56 | OPEN EXTRA GOLD SELLS HIGH LOT | Before worker session – opening call | P2_PROVISIONAL_PRE_SESSION |
| 22952 | 12-07 18:29:01 | TIME FOR TARGETS | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22953 | 12-07 18:44:40 | EVERYONE IN HEAVY GOLD SELLS? | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22954 | 12-07 19:31:50 | TP 1 & 2 are BOTH hit ✅ + 90 pips profit secured 🔥🔥🔥 Move your SL back to entry. | Before worker session – management | P2_MANAGEMENT_PRE_SESSION_OR_REVISED |
| 22955 | 12-07 19:33:13 | Come on…. who else give trades on this level? HIGHEST accuracy in the market. | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22956 | 12-07 19:33:16 | Send me your profits baby | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22957 | 12-07 19:34:01 | If you want me to continue… | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22958 | 12-07 19:35:34 | Final 3 spots are left to join the competion for FREE! Who is taking it? Go to 👉 www.fxcup.com & finish it. | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22959 | 12-07 19:35:34 | (no text captured) | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22960 | 12-07 19:35:47 | Are you taking the $50,000 prize of FXCup home? | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22961 | 12-07 19:38:52 | OPEN GOLD SELLS HIGH LOT | Before worker session – opening call | P2_PROVISIONAL_PRE_SESSION |
| 22962 | 12-07 19:39:33 | NEW TRADE IDEA XAUUSD SELL 3758 TP 1 3754 TP 2 3753 TP 3 3730 SL @ 3775 | Before worker session – details of missed entry | P2_PROVISIONAL_DETAILS_CALL_NOT_EXECUTED |
| 22963 | 12-07 19:46:13 | STAY TUNED | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22964 | 12-07 19:46:15 | WE MAY ADJUST PLAN | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22965 | 12-07 19:46:27 | Close here - 60 pips! | Before worker session – management | P2_MANAGEMENT_PRE_SESSION_OR_REVISED |
| 22966 | 12-07 19:46:34 | OPEN GOLD BUYS HIGH LOT | Before worker session – opening call | P2_PROVISIONAL_PRE_SESSION |
| 22967 | 12-07 19:46:59 | NEW TRADE IDEA XAUUSD BUY 3764 TP 1 3768 TP 2 3769 TP 3 3790 SL @ 3740 | Before worker session – details of missed entry | P2_PROVISIONAL_DETAILS_CALL_NOT_EXECUTED |
| 22968 | 12-07 19:48:08 | OPEN EXTRA GOLD BUYS! | Before worker session – opening call | P2_PROVISIONAL_PRE_SESSION |
| 22969 | 12-07 19:53:14 | TP 1 & 2 are BOTH hit ✅ + 90 pips profit secured 🔥🔥🔥 Move your SL back to entry. | Management – unresolved target | Latest referenced idea had no owned open group. |
| 22970 | 12-07 19:53:38 | OPEN NEW GOLD BUYS HIGH LOT | Executed or protection already in place | PROVISIONAL_OPEN_PAIR |
| 22971 | 12-07 19:53:48 | NEW TRADE IDEA XAUUSD BUY 3760 TP 1 3764 TP 2 3765 TP 3 3790 SL @ 3740 | Executed or protection already in place | PROVISIONAL_DETAILS_UPDATED |
| 22972 | 12-07 20:02:06 | Close here around entry | Missed wording while running | Luna proposed a conditional close on the edit. Neither receipt produced a close. The buy group later realized +10.39 USD. |
| 22973 | 12-07 20:02:12 | Next trade open DOUBLE LOT OK? | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22974 | 12-07 20:02:23 | OPEN GOLD SELLS DOUBLE LOT | Executed or protection already in place | PROVISIONAL_OPEN_PAIR |
| 22975 | 12-07 20:02:40 | NEW TRADE IDEA XAUUSD SELL 3757 TP 1 3753 TP 2 3752 TP 3 3730 SL @ 3780 | Executed or protection already in place | PROVISIONAL_DETAILS_UPDATED |
| 22976 | 12-07 20:02:42 | NOW FIRE IT | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22977 | 12-07 20:02:45 | HIGH LOT EXTRA POSITIONS | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22978 | 12-07 20:02:47 | GOLD SELLS | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22979 | 12-07 20:02:49 | LET IT DROP! | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22980 | 12-07 20:02:56 | OPE. EXTRA GOLD SELLS | Missed wording while running | Typo in the explicit extra-sell call. Luna returned no instruction on the edit. |
| 22981 | 12-07 20:03:19 | NOWWWW | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22982 | 12-07 20:03:21 | DOUBLE LOT | Context or no standalone action | MANAGEMENT_CONTEXT_ONLY |
| 22983 | 12-07 20:03:25 | WE GONNA DROP HARD | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22984 | 12-07 20:07:06 | ANYONE NOT IN GOLD SELLS WILL REGRET | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22985 | 12-07 20:15:59 | TP 1 & 2 are BOTH hit ✅ + 90 pips profit secured 🔥🔥🔥 Move your SL back to entry. | Management – already closed or no owned allocation | The sell group had already closed by 20:10 Dhaka. |
| 22986 | 12-07 20:16:03 | OPEN NEW GOLD SELLS HIGH LOT | Executed or protection already in place | PROVISIONAL_OPEN_PAIR |
| 22987 | 12-07 20:16:36 | NEW TRADE IDEA XAUUSD SELL 3753 TP 1 3749 TP 2 3748 TP 3 3720 SL @ 3775 | Executed or protection already in place | PROVISIONAL_DETAILS_UPDATED |
| 22988 | 12-07 20:31:13 | MOVE SL TO 3785 | Executed or protection already in place | Three stop amendments confirmed. |
| 22989 | 12-07 20:31:17 | OPEN NEW GOLD SELLS HERE | Missed wording while running | Standalone entry wording with trailing HERE went unrecognized. |
| 22990 | 12-07 20:31:29 | NEW TRADE IDEA XAUUSD SELL 3767 TP 1 3763 TP 2 3762 TP 3 3730 SL @ 3785 | Rejected by price or risk validation | Outside entry-distance limit. Same idea as the preceding missed call. |
| 22991 | 12-07 20:33:20 | TP 1 & 2 are BOTH hit ✅ + 90 pips profit secured 🔥🔥🔥 Move your SL back to entry. | Management – unresolved target | Latest idea was not open or owned after the preceding entry rejection. |
| 22992 | 12-07 20:38:40 | OPEN NEW GOLD SELLS HIGH LOT | Executed or protection already in place | PROVISIONAL_OPEN_PAIR |
| 22993 | 12-07 20:52:57 | NEW TRADE IDEA XAUUSD SELL 3777 TP 1 3773 TP 2 3772 TP 3 3740 SL @ 3793 | Rejected by price or risk validation | Details arrived 14m17s after the call. First sell fill was 3761.571 and the proposed TP1 was 3773, above that fill. The per-fill validation rejects this geometry. |
| 22994 | 12-07 20:53:01 | MOVE ALL GOLD SL TO 3793 | Executed or protection already in place | Stop changes to 3793 confirmed on six legs. |
| 22995 | 12-07 21:10:41 | MOVE ALL GOLD SL TO 3806 ONE LAST TIME & OPEN EXTRA GOLD SELLS HERE: | Missed wording while running | Two directives, neither executed. Original superseded, fallback timed out on edit. |
| 22996 | 12-07 21:28:50 | TP 1 & 2 are BOTH hit ✅ + 90 pips profit secured 🔥🔥🔥 Move your SL back to entry. | Management – already closed or no owned allocation | Exact reply to rejected details #22993 found no owned allocation. The earlier sell group #22992 still had open positions. This is a follow-up linkage concern. |
| 22997 | 12-07 21:44:09 | DID YOU LISTEN TO ME? | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 22998 | 12-07 21:44:14 | TP 1 & 2 are BOTH hit ✅ + 90 pips profit secured 🔥🔥🔥 Move your SL back to entry. | Management – already closed or no owned allocation | Exact reply to #22990, which failed the distance check and had no position. |
| 22999 | 12-07 21:46:08 | WERE YOU STILL IN GOLD SELLS BABY? | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23000 | 12-07 21:47:17 | DID EVERYONE MAKE SOME NICE PROFITS TODAY? | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23001 | 12-07 22:01:39 | OPEN NEW GOLD SELLS DOUBLE LOT | Executed or protection already in place | PROVISIONAL_OPEN_PAIR |
| 23002 | 12-07 22:01:42 | LETS MILK ITTT OFFF | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23003 | 12-07 22:01:51 | IS EVERYONE ACTIVEEE OR WHAT??? | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23004 | 12-07 22:02:03 | NEW TRADE IDEA XAUUSD SELL 3756 TP 1 3752 TP 2 3751 TP 3 3730 SL @ 3780 | Executed or protection already in place | PROVISIONAL_DETAILS_UPDATED |
| 23005 | 12-07 23:05:32 | IT IS COMING BABYYYY | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23006 | 12-07 23:05:37 | IF YOU HAVE BALLS OPEN MORE GOLD SELLS | Missed wording while running | Colloquial add-on request; fallback returned no instruction. Counted once as a missed call, with the rhetorical lead-in noted. |
| 23007 | 12-07 23:05:40 | (no text captured) | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23008 | 12-07 23:05:51 | MONEY, POWER AND RESPECT! | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23009 | 12-07 23:07:13 | Final 2 spots are left to join the competion for FREE! Who is taking the $50,000? Go to 👉 www.fxcup.com & finish it. | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23010 | 12-07 23:07:13 | (no text captured) | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23011 | 12-07 23:07:34 | Only 6 days left before the competition starts again! | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23012 | 12-07 23:11:30 | The winner of FXCup Edition One was Seven86! Congratulations once again! Enjoy your $20,000! ❤️ | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23013 | 12-07 23:11:30 | (no text captured) | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23014 | 12-07 23:11:42 | Only 6 days left before the new competition starts! | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23015 | 12-07 23:12:31 | Seven86 is one of our VIP members. If he can do it, you can do it aswell. | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23016 | 12-07 23:14:19 | Who is taking the $50,000? Go to 👉 www.fxcup.com & join it. | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23017 | 12-07 23:29:04 | O LA LA BABYYYY | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23018 | 12-07 23:29:11 | TP 1 & 2 are BOTH hit ✅ + 90 pips profit secured 🔥🔥🔥 Move your SL back to entry. | Executed or protection already in place | One remaining runner already protected. |
| 23019 | 12-07 23:29:18 | TP 1 & 2 are BOTH hit ✅ + 90 pips profit secured 🔥🔥🔥 Move your SL back to entry. | Executed or protection already in place | Two remaining runners already protected. |
| 23020 | 12-07 23:29:40 | EASYYYY | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23021 | 12-07 23:29:44 | DID YOU ALL MAKE PROFITS BABY? | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23022 | 12-07 23:29:53 | OK! OPEN NEW GOLD SELLS!!! | Executed or protection already in place | PROVISIONAL_OPEN_PAIR |
| 23023 | 12-07 23:30:09 | NEW TRADE IDEA XAUUSD SELL 3750 TP 1 3746 TP 2 3745 TP 3 3720 SL @ 3775 | Executed or protection already in place | PROVISIONAL_DETAILS_UPDATED |
| 23024 | 12-07 23:47:57 | Who is taking the $50,000? Go to 👉 www.fxcup.com & join it. | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23025 | 12-07 23:47:59 | Do it. | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23026 | 12-08 00:00:01 | OPEN EXTRA GOLD SELLS | Executed or protection already in place | PROVISIONAL_OPEN_PAIR |
| 23027 | 12-08 00:37:11 | Move all sl to 3788 & OPEN EXTRA SELLS | Missed wording while running | Basket stop to 3788 plus another sell. Model marked it unclear. Neither action executed. |
| 23028 | 12-08 00:37:28 | NEW TRADE IDEA XAUUSD SELL 3765 TP 1 3761 TP 2 3770 TP 3 3720 SL @ 3788 | Rejected by price or risk validation | Sell 3765, TP2 3770 is above entry. |
| 23029 | 12-08 00:59:20 | TP 1 & 2 are BOTH hit ✅ + 90 pips profit secured 🔥🔥🔥 Move your SL back to entry. | Management – unresolved target | Reply to the invalid #23028. No group could be resolved. |
| 23030 | 12-08 01:13:44 | NEW TRADE IDEA XAUUSD SELL 3765 TP 1 3761 TP 2 3770 TP 3 3720 SL @ 3788 | Rejected by price or risk validation | Repeat of the same invalid sell setup. |
| 23031 | 12-08 01:37:20 | TP 1 & 2 are BOTH hit ✅ + 90 pips profit secured 🔥🔥🔥 Move your SL back to entry. | Management – unresolved target | Unthreaded break-even request. Latest idea was not open or owned. |
| 23032 | 12-08 01:41:00 | Who is taking the $50,000? Go to 👉 www.fxcup.com & join it. | Context or no standalone action | NOT_PARSED_INITIAL_SIGNAL |
| 23033 | 12-08 01:45:25 | NEW TRADE IDEA XAUUSD SELL 3765 TP 1 3761 TP 2 3770 TP 3 3720 SL @ 3788 | Rejected by price or risk validation | Repeat of the same invalid sell setup. |
