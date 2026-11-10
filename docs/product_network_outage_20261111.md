# Actual broker network outage acceptance — November 11, 2026

Existing phases **8.6e–f / 8.8c**. These tests use actual per-terminal Windows Firewall blocks, not injected exceptions or a simulated broker. Risk policies, account lot rules and ML are unchanged.

## What was implemented

- A bounded, opt-in four-minute network-block helper restricted to one verified demo terminal executable. It checks that Windows Firewall is already enabled, never changes general firewall policy, and removes its own GUID-named rule afterward.
- Independent scheduled cleanup runs after seven minutes or at startup if the test process disappears. Normal cleanup removes that task too. Windows administrator approval is required for each outage.
- A persistent read-only MT5 observer starts before the outage. It records connection state every two seconds and requires at least 180 continuous observed offline seconds. Unknown results or observation gaps cannot pass as a confirmed disconnect.
- Pending-order acceptance checks exact order tickets before and after automatic recovery, wrong-reference cancellation, a subsequent pair, and final flatness.
- A separate no-order observer tests an already-running owner demo worker. It requires recovery to a fresh Listening state, unchanged exposure, unchanged entry-attempt identities and no new opening deals in independently read broker history. It never starts, stops or restarts that operational worker itself.

No operational trading algorithm or risk-policy change was required by the completed Exness sequence. Acceptance tooling was repaired: reinitializing MT5 during a network outage cannot reliably observe terminal connection state. The monitor now keeps IPC open from before the outage.

## Evidence

### Exness — passed

Successful run: `acceptance_demo_20261110_195806_2aa668`.

- Firewall block: 19:58:47–20:02:51 UTC; continuous observed broker disconnection **242.3 seconds**.
- The worker recovered automatically, with a fresh second execution lease, and retained the exact original two pending-order tickets.
- Correct cancellation settled that pair. The next signal placed exactly two new orders; an old-reference cancellation did not alter them; the correct cancellation settled both.
- All four allocations used the unchanged **0.03 lot** equity tier. Final exposure: zero positions and zero pending orders.
- Independent broker-history audit across both attempts: **6 expected = 6 actual pending orders, zero duplicates, zero fills, USD 0 test P/L**.

The first attempt (`acceptance_demo_20261110_195316_3d08b3`) was aborted by the test monitor after about 102 seconds, not counted as a successful extended outage. Its fresh observer could not initialize while offline; a child-interface change during that diagnostic run then terminated observation. Networking was restored. Its two exact unfilled test orders were canceled after identity/contract checks and their cancellation reconciled against broker history. No channel position was closed. This failed attempt remains included in the six-order audit.

### IC Markets — verified after a read-only follow-up

Run `acceptance_demo_20261110_200409_e7ec87` used the installed operational worker without test orders. A channel position closed naturally before its preflight; the verified starting account was flat. No close was sent by this test.

- Firewall block: 20:04:15–20:08:19 UTC; the bounded runner confirmed **242.2 continuous offline seconds**. The complete observer file contains 244.2 seconds including the broker reconnect delay.
- The installed host recovered the worker automatically. No restart/resume command was issued for IC Markets. At 20:09:30 UTC it was Listening with a replacement worker process.
- Its first post-recovery quote probe caught a transient unavailable connection. The acceptance script initially exited with that verification failure. The check was repaired to require both a fresh worker heartbeat and two successive fresh broker quotes, within a bounded wait.
- A read-only follow-up at 20:11:12 UTC verified the **same original outage**, without another firewall block or worker intervention: unchanged flat exposure, zero new journal entry attempts, zero opening deals and zero total broker deals in the test window.
- This is a flat-account reconnect result. It does not claim an IC Markets pending order or open position was held through this particular outage. Pending-response loss, partial reduction and natural-fill acceptance have their separate earlier evidence.

The follow-up proof is `post-recovery-verification.json` in the private run folder. It preserves the distinction between the initial verification failure and the final broker-evidence conclusion.

## Automated checks

18 focused checks passed: continuous-disconnect measurement, gaps/unknown/connected samples, exact exposure/protection comparisons, fresh-heartbeat plus stable-quote recovery, pending acceptance predicates and independent history auditing. Python compilation and PowerShell parsing passed. These do not substitute for the real broker evidence above.

## Final operational state

November 11 **02:11:35 Dhaka**: all three normal workers Listening; publisher alive. Both owner accounts flat, no pending orders on any account. The customer still has exactly the same two positions, volumes, entries, SL and TP, and the same worker process. Saved risk hashes and per-account lot rules/revisions match the pre-test snapshot. Independent Windows checks found **zero test firewall rules and zero test cleanup tasks remaining**. Private combined proof: `network_final_proof.json`.

## Operator commands

Normal daily operation remains [Accounts](http://127.0.0.1:8000/accounts/) → status / Signal history / Reports. No new daily setup or environment variables are needed. Existing Exness and IC Markets examples remain unchanged.

From the project directory, these regression checks send no orders:

```powershell
$env:PYTHONPATH='src;tests;web/scripts'
.\venv\Scripts\python.exe -m unittest test_demo_network_outage test_demo_pending_acceptance test_demo_history_check
```

`PYTHONPATH` adds the source, tests and acceptance helpers for the current PowerShell session. `OK` is the expected result.

The following developer acceptance command sends demo pending orders. First stop only the selected original owner worker and verify the account is flat. It uses a separate database and asks for Windows administrator approval:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/demo_pair_acceptance.py --run-demo --existing-terminals --network-outage --acceptance-broker Exness
```

`--acceptance-broker "IC Markets"` selects that enrolled owner demo instead. Afterward independently audit broker history, reconcile the original account and restore its previous running intent. A failed test is not permission to delete journals or blindly resend orders.

This alternate command leaves the existing installed worker responsible for recovery and sends no test orders. Replace the placeholders with the owner username and account UUID from the panel's operator reference:

```powershell
.\web\.venv\Scripts\python.exe web/scripts/demo_network_existing.py --run-demo --owner OWNER_USERNAME --account ACCOUNT_UUID
```

It requires a verified demo account already Listening and also asks for Windows administrator approval. Channel entries or natural position changes during the window make its strict unchanged-exposure result inconclusive and require a separate history audit; they must not be called duplicates without evidence.

## Remaining work in the established categories

- **Local PC:** 8.5e historical attribution and 2.1–2.2 retained message/trading-day audit; 8.6g sustained representative CPU/RAM and dispatch-latency measurements. No 100–300-account capacity claim follows from these few terminals. This four-minute test does not cover every possible hour-long, repeated or whole-host outage.
- **Live server:** 8.7c–f / 8.8d–e deployment, service identity, TLS/networking, backup restore, alerts, reboot/logoff and deployed capacity/recovery acceptance on the selected Windows host.
- **Payment + email:** 8.4d/g / 8.3g production Whop/crypto, domain-dependent integration and production email delivery acceptance.

No new phase numbers, environment variables or migrations. ML remains with the other chat.
