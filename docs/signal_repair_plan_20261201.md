# Signal execution repair plan · December 1

The [incident timeline](signal_review_20261201.md) distinguishes received instructions, confirmed fills, unsent orders and management outcomes. The local Windows panel and worker are the first release target.

| Phase | Repair | Acceptance evidence |
|---|---|---|
| 1. Reproduce | Use the recorded 22414, 22419–22421, 22444 and 22447 cases. | Independent checks for unrecognized language, incorrect group selection, zero sends and partial fills. |
| 2. Entry dispatch | Measure capture, queue, preparation, submission and confirmation times. Prepare both protected targets before either request. Decouple dispatch from TP1 confirmation while preserving account approval, aggregate risk and recovery of uncertain sends. | A delayed TP1 acknowledgement must not delay TP2 dispatch. Simulate rejection, lost acknowledgement, account changes, crashes and duplicate delivery. Inspect both broker results on demo before enabling on real accounts. |
| 3. Source and management | Bound implicit short-call links, preserve explicit replies, distinguish a confirmed unsent short call from an uncertain send, and recognize the observed close, numeric SL and TP-update wording. | Replay exact phrases and timelines with multiple groups and already closed targets. Verify conditional closes, actual stop changes and absence of duplicate entries. |
| 4. Visibility and binding | Show each target's dispatch and confirmation status. Trace Koushik's binding mismatch to the account-specific evidence before changing recovery behavior. | The same signal identifies TP1 filled and TP2 unsent on the account history page. Mismatched ownership cannot authorize a send. |
| 5. Acceptance and rollout | Run the relevant suite, exercise independent accounts with injected slow workers and report tested concurrency and latency. Inspect running worker state before reload. | Record which changes are deployed, confirm worker heartbeats and reconcile existing positions. Record remaining demo and live-server acceptance separately. |

Historic calls are evidence for offline tests. Replaying them into a connected worker would create new orders at different prices.

## Implemented in the first repair

* **Entries and details.** Implicit details can attach to an executed short call for 30 minutes. This preserves the established 16-minute delayed protection case and excludes the observed 73-minute mislink. The existing five-minute context window still applies to unsent calls. Explicit replies and previously recorded detail aliases keep their original target. A fresh independent full signal following a same-side plain short call that timed out can proceed through ordinary entry checks when the ledgers prove no submission. An uncertain attempt, a denied call, and a linked hedge cannot use that exception.
* **Trade updates.** The December 1 close-at-entry wording retains the actual entry-or-better condition. The numeric SL instruction and its market commentary are recognized together. The combined TP claims are informational. A separate explicit move to entry applies to owned open allocations. The exact “selle” and “sella” entry variants are recognized. Unknown extra clauses still invalidate the instruction.
* **Entry latency.** The selector starts with the newest causally eligible row and stops at the first qualifying anchor. An offline five-run sample for 22420 found the same anchor after two parses. Parsing all 126 candidates took a median of 75.35 ms and the revised lookup took 1.14 ms. This measures lookup only. The native adapter removes one duplicate grant call per allocation across a read of local intent files. Each allocation still obtains authorization before preflight and again immediately before recording its native send intent.
* **Timing evidence.** In the private worker journal, compare the collector observation, worker receipt, handling start and decision. For prepared pairs the engine also records entry start and pair preparation. For each native attempt compare attempted time, return time and evidence-check completion. Missing fields on older records are expected. They cannot reconstruct historical delays.
* **Panel evidence.** New account acknowledgements include explicit unsent allocations. Conflicting native evidence gives an unconfirmed result. Native attempts with uncertain outcomes retain that uncertainty. Existing acknowledgements remain historical snapshots. A worker with a matching settings digest, an unbound empty engine and zero native attempts reports that it has no owned entry to manage. An actual identity mismatch still blocks management.

## Remaining dispatch work

The installed Python MT5 package (5.0.5735) exposes a synchronous single-order sender. The current adapter holds an account operation lock and persists a native intent, sends, and queries fill/protection evidence for each leg. Its second-leg risk check uses the first leg's actual fill. Running two copies of this method in threads would violate the ledger and reservation protocol.

For independent dispatch, reserve both protected requests against a bounded group risk before either leaves the worker. Persist their two stable client keys together. A terminal transport must accept both submissions independently and correlate each result to its client key. A restart between sends must reconcile unknown results without resending. Verify stop fencing, grant expiry, rejection of either leg, and a delayed or lost TP1 acknowledgement on an isolated demo terminal. Benchmark concurrent accounts before making a capacity claim. Broker fills can still differ in time or one request can be rejected.

## Reproduce the regression suite

In PowerShell from the `trade_ai` folder, `PYTHONPATH` below lets unittest import the application and its test fixtures for this shell.

```powershell
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_entry_linking test_p2_reviewed_eight_days test_p2_demo test_p2_native_broker test_p2_quote_retry test_p2_snapshot_race test_p2_pending_native test_p2_execution_isolation test_p2_account_messages test_p2_account_adapter test_p2_workflow_binding test_p2_provisional test_p2_workflow_execution test_p2_account_controller
```

These tests use simulated MT5 calls and temporary account workspaces. A passing run ends with `OK`.

## December 1 acceptance and worker state

The combined 14-module run passed all 299 tests in 347 seconds. After the additional concurrent-account case and final partial-pair report text, the eight tests in `test_p2_account_messages` passed together. One synthetic account held its first broker acknowledgement while a peer submitted and confirmed both legs. This validates isolation between two accounts. Independent dispatch within one account and fleet-scale throughput still need their own acceptance runs.

At approximately 8:59 p.m. Dhaka time, all three existing workers recorded `PRODUCT_GRANT_UNAVAILABLE` during an interruption. This code identifies the unavailable authorization request but does not establish its underlying cause. The supervisor recovered the enabled workers without a manual restart. Ajay Real 1 and Ajay Demo 3 started replacement processes at 9:03:17 and 9:03:19, followed by Koushik Real 1 at 9:03:55. All three started after the runtime changes. The panel subsequently reported **Listening for signals** with fresh heartbeats and zero claimed deliveries on each account. Local engine records showed the demo pair still open with two recorded legs, no halt on either initialized engine, and no unsettled group on Ajay Real 1. The implementation tests placed no broker orders and did not replay past signals.
