# OpenAI fallback for unfamiliar channel instructions

## 22 December · Separate interpretation from execution

As of workflow 21, an unconditional OPEN gold call followed by FIRE or LET’S FIRE AGAIN yields one entry intent. The second line cannot open a position on its own. The independent model path remains restricted to verified management instructions. Unrecognized entries cannot be authorized by a model proposal.

Some real messages generated a local proposal that failed the worker's independent source check. A proposal alone never authorizes an order. The reviewed multiline close, stop and extra-order cases now use the local workflow first. Fallback can verify additional side-specific closes and a protective move to entry with a compatible hold when the source accounts for every clause. A partial close without a quantity stays unexecuted. An independently explicit protection instruction can still proceed. Missing reply targets never authorize closing a different group. The owner can distinguish an unaccepted proposal in Signal history. See [replay and rollout checks](project_commands.md).

## December 17 · Interpreter deadline

One review recorded 19,172 ms elapsed with 8.603 seconds of freshness remaining at receipt. Per-operation timeouts can accumulate. The old record does not identify which network stage stalled. The interpreter now reuses an asynchronous HTTP connection pool. A monotonic deadline covers connection, request, response headers and all body reads together. The parser and database recheck freshness. The original ten-second message window and nine-second maximum API budget remain in force. A timeout releases the review, records no proposal and never triggers a replay. Provider delays remain possible.

The [verification commands](project_commands.md#signal-interpreter-timeout-regression) include an isolated API probe. A successful probe confirms provider response and agreement on a synthetic example. Actual delivery needs an eligible new message.

## December 11 · Phase 5 follow-up for missed stop-loss instructions

**Implementation.** The deterministic parser recognizes the recorded complete messages, including `ATOPLOSSES`. Unknown phrasing can propose the explicit `all_gold` scope. Execution checks the full original phrase, action, scope, side and literal price. A candidate management instruction can wait for a shared review within the existing freshness limit, and a newer signal supersedes it. The captured typo passed offline replay. A separate synthetic instruction, `Adjust all our gold stops to 3695`, exercised the actual Luna endpoint. Its proposal passed validation with the requested scope and price. This request used 485 input and 101 output tokens. The test had no broker connection. [Signal verification](signal_audit_20261210_11.md#december-11-repairs)

**Original findings and acceptance criteria · shared demo and real execution path.** The December 10–11 signal audit found that the fallback recorded `unclear` for both December 11 messages #23540 and #23548. They requested moving all gold stops to 3702 and 3695. A read-only replay of each short instruction with `ATOPLOSSES` produced an unsupported local intent and a fallback candidate. Changing the spelling to `STOPLOSSES` on the 3695 example produced an immediate local basket stop amendment. The previous model schema represented one trade group, all groups on one side, or unclear scope. It could not express all managed gold groups across both sides. The record establishes the model outcome, not its private reason for choosing it.

1. **Recognize and validate the instruction.** Handle the observed typo locally in a complete management instruction. For unfamiliar wording that reaches OpenAI, support an explicit all-managed-gold scope in the prompt, structured response, gateway, worker and owner history. Preserve the original evidence, exact requested price, any conditions and instrument. A reply or side restriction must retain its narrower scope. Restrict execution to the channel's managed positions on that account and validate each stop at the broker.
2. **Deliver valid proposals within their original deadline.** Address the separate early acknowledgement observed on #23517, #23532 and #23554. A receipt can await one shared interpretation without delaying local handling of subsequent signals. Revalidate freshness, newer revisions, intent and targets immediately before execution. Report expired, superseded, declined, already protected, and broker-confirmed outcomes per leg. API timeouts, refusal and depleted credits must leave workers running.
3. **Prove both paths.** Replay the original revisions and plausible unfamiliar variants through the model route as well as the local parser. Include reports, negation, conditional instructions, wrong or missing prices, unrelated symbols, manual trades, stale proposals, repeats, mixed buys/sells and broker rejections. Verify per-leg outcomes with a fresh controlled demo instruction. Historical replay uses no broker connection. Record actual model use and cost for any approved paid replay. Channel capture across outages and per-leg deadline failures identified in the [December audit](signal_audit_20261210_11.md) remain distinct open items.

## December 7 · Open-session routing and measured cost

The local parser gets the full message first. Unknown text from the configured live channel can reach Luna regardless of trade vocabulary, including promotions. Empty posts, deletions, duplicates, credential-bearing text and foreign reply targets are excluded. URLs and email addresses in otherwise eligible messages are masked. The regular Exness XAUUSD weekend starts Friday at 16:58 New York time and ends Sunday at 18:05. Both the source revision and dispatch time must be outside that window. Weekend revisions do not queue for Monday. Existing freshness, supersession, cooldown and execution checks still apply.

December 3–4 replay covered 738 receipts. There were 289 handled locally, 124 duplicates, 51 deletions, six blank revisions and 268 eligible revisions. The isolated replay sent all 268 eligible revisions with same-channel parent entry context when available. Results were 233 no-instruction, 21 unclear, 12 proposals, one incomplete and one rejected by validation. Standard-rate cost was **USD 0.0198022** for 119,482 input and 15,708 output tokens including the two unsuccessful interpretations. All 268 returned usage with zero cache reads or writes. Replay used a 30-second response timeout and had no broker connection. Live workers keep their existing deadlines. [Luna pricing](https://developers.openai.com/api/docs/models/gpt-6-luna) · [Exness hours](https://get.exness.help/hc/en-us/articles/4405235684498-Instrument-trading-hours)

Verification on December 7 passed 15 local routing/worker tests and 54 isolated PostgreSQL/API, delivery and interpretation tests. The native Windows managed host reported STOPPED. The local gateway rejected its TLS setup and the server certificate expired at 2026-12-04 22:33:44 UTC. Live rollout requires restoring trusted gateway TLS and verifying a fresh host heartbeat. Recovery can resume eligible real-account workers.

From the repository root in PowerShell, the first command replays routing offline. The measured responses are saved under the same acceptance directory in `luna-weekday-usage.jsonl`. Passing `--paid-report` with a new file path explicitly starts another paid run.

```powershell
.\web\.venv\Scripts\python.exe web/scripts/replay_fallback_usage.py data/product_platform/acceptance/dec03_04_analysis/receipts.json --chat-id=-1003683111599
.\venv\Scripts\python.exe -m unittest discover -s tests -p 'test_p2_fallback*.py'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_fallback_service operations.test_fallback_api operations.test_live_signals operations.test_interpretation --keepdb
```

## Local PC · December 3, 2026

The configured local policy is **execute** for eligible demo and real accounts. Luna medium proposes an interpretation. Both the gateway and the worker check it against the original instruction. API time, queue time and account validation all consume the same ten-second source deadline.

| Phase | Implemented and exercised | Deployment status |
|---|---|---|
| 1 · Local routing | Existing entry and management parsers run first. See the December 7 rule above for unrecognized posts. | See December 7 verification |
| 2 · Shared interpretation | A separate Django process interprets a revision once, independent of account count. The request contains channel text and, for a verified reply, the parent entry side. It uses structured output, disables response storage and has no broker tools. | Local observer running |
| 3 · Failure isolation | A refused, invalid, failed or late result produces no action. A quota or credential error immediately pauses paid calls for five minutes. Three consecutive availability failures also trigger that pause. Account workers can continue processing. | Exercised with injected failures and concurrent database sessions |
| 4 · Observation | Owners can expand **Channel interpretation** in **Accounts → account → Signal history**, under **Decision at processing**, to see the reason, proposal and latency. The separate broker-evidence cell shows execution evidence. | Collect fresh channel examples and review interpretation accuracy |
| 5 · Shared execution | An enrolled demo or real account can use a whole-clause close, move-to-entry or exact-price stop amendment when both the local safety check and the model agree on scope, side, allocation, price and evidence. The worker resolves its own positions using the original message and existing broker checks. Conditions, compound messages and other paraphrases remain proposals for review. | Both account types use the same execution path. The local enrollment is `*`. |

### Run and verify

Open the `trade_ai` folder in VS Code. The Django service uses the `web/.venv` Python interpreter. The simulated account suite uses `venv`. The web environment example lists these settings:

| Variable | Values |
|---|---|
| `OPENAI_API_KEY` | Server-side OpenAI project key with Responses Write permission |
| `WEB_SIGNAL_FALLBACK_MODE` | `off` (installation default), `observe` (log only), `execute` (shared account execution) |
| `WEB_SIGNAL_FALLBACK_MODEL` | `gpt-6-luna` (default). The client explicitly requests medium reasoning for Luna and `gpt-6.1-terra`. |
| `WEB_SIGNAL_FALLBACK_ACCOUNTS` | Comma-separated account UUIDs, empty for zero accounts, or `*` for all eligible routed accounts, including future activations. |

Run these PowerShell commands from `trade_ai`. The migration adds the interpreter service and review tables. The API check sends one synthetic sentence, verifies agreement with the worker and prints the result.

```powershell
.\web\.venv\Scripts\python.exe web/manage.py migrate operations 0030
.\web\.venv\Scripts\python.exe web/manage.py product_signal_fallback --check-api
```

The Windows managed host starts and supervises the interpreter when accounts are active. Reload trading services from Windows hosting after changing the settings. Inspect the host status file for `fallback_alive`, `fallback_mode` and worker count. Set mode to `off` and reload to disable. Existing deployments using the legacy demo setting retain their original scope. API credit restoration only affects fresh messages.

To rerun the automated acceptance checks, use the project's disposable PostgreSQL cluster. `TRADEHUM_TEST_CLUSTER_PORT` points the test runner at that cluster. `PYTHONPATH` makes the source and test fixture modules available to the second interpreter.

```powershell
$env:TRADEHUM_TEST_CLUSTER_PORT='45038'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_fallback_api operations.test_fallback_service operations.test_live_signals operations.test_interpretation portal.test_browser.TemplateBrowserTests.test_owner_can_read_channel_proposal_separately_from_broker_evidence --parallel 1
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_fallback_route test_p2_fallback_demo test_p2_workflow test_p2_account_messages test_p2_price_target_sequences test_p2_entry_linking
```

### Model comparison · December 3

On the execution rollout the stricter provider diagnostic exposed a scope mismatch that the earlier outcome-only diagnostic missed. The final prompt passed four synthetic worker agreement checks: buy-side close (1.66 s), sell-side close (1.60 s), stop to price (2.22 s) and stop to entry in a reply (2.48 s). The interpreter restarted under the managed host while all three account workers continued. Mock broker tests exercise the actual account management effects. A natural live-channel fill remains separately verifiable in account history.

From the repository root, these commands reproduce the focused worker and gateway runs. The web command requires the project's disposable PostgreSQL cluster on the configured test port.

```powershell
$env:PYTHONPATH='src;tests'
.\venv\Scripts\python.exe -m unittest test_p2_account_runtime test_p2_account_messages test_p2_account_close_all test_p2_account_controller test_p2_fallback_demo test_p2_fallback_route test_p2_workflow_execution
$env:TRADEHUM_TEST_CLUSTER_PORT='45038'
.\web\.venv\Scripts\python.exe web/scripts/test_product.py operations.test_fallback_service operations.test_fallback_api operations.test_live_signals operations.test_runtime_lease worker_gateway.test_runtime_lease worker_gateway.test_close_all worker_gateway.test_live_signals operations.test_managed_host_recovery --parallel 1
```

TradeHum sent six synthetic messages to each model using the production response schema and the nine-second API budget. Both interpreted a side-wide close, a stop price, a conditional exit, a TP1 close with the runner held, a result report and a negated instruction correctly. Luna took 1.40–3.65 seconds (median 2.4); Terra took 2.49–7.75 seconds (median 4.4). Luna medium is the selected observer model. This small comparison supplements the pending review of natural channel messages.

### Operating limits

December 3 verification passed all 141 focused tests (94 worker/parser and 47 web/API/browser). The simulated broker checks included duplicate delivery, a side close isolated to one account, protecting both legs at the quoted stop and closing the remaining runner after TP1. A concurrent PostgreSQL test held the external call open, renewed an account lease and acknowledged a fresh known message, then returned an out-of-quota response. The desktop and mobile browser test opened the interpretation alongside separate broker evidence. Actual provider validation used synthetic text; actual channel review count was zero at handoff.

The observer starts at its launch time and examines up to the latest 128 receipts while they remain fresh. Overload or downtime can leave a receipt with no interpretation. A newer channel receipt suppresses an older pending proposal. In execute mode, only a reviewed candidate on an enrolled account may await interpretation, before taking a delivery lease. Another channel message ends that wait. A claimed delivery has one opportunity to carry the proposal; redelivery cannot grant a second opportunity. In all modes the source receipt and existing account-level trading checks remain authoritative.

### Live server and payment + email

Live-server rollout requires a supervised observer service, the migration and separate deployment configuration. A demo test exercises the same interpretation, validation and execution code used for an enrolled real account. Broker fills depend on the account and market. Payment and email have no dependency on this service.

## Original phased plan (historical; current execution policy above)

## 1. Decide locally which messages qualify

Run the existing entry and management grammars first. Send a message for interpretation only when its wording is unrecognized and the text or a verified reply suggests an actionable trade instruction. Skip ordinary promotions, challenge invitations and result reports. Preserve instructions mixed with commentary. Keep fixtures for “TP1 hit” versus “close TP1 here”, and for the 21:46 stop-and-add message, which the updated local parser already understands. Known instructions should produce zero API calls.

## 2. Interpret once per channel message revision

Use the shared receipt before per-account interpretation is duplicated. The receipt and delivery paths in `web/operations/live_signals.py` already record channel events and deliver them to eligible accounts. Put API work in a separate bounded background job. Never wait for HTTP inside the ingest transaction, an account delivery lease, or a trading worker. Persist the revision, deadline and job state so concurrent workers or redelivery cannot start one call per account. An uncertain outbound call may expire without retry.

Request structured output containing ordered proposed actions, side, scope, explicit prices, conditions and supporting source text. Include “no instruction” and “unclear” outcomes. Send only relevant channel wording and necessary channel reply context. Account credentials, customer data and broker access stay inside TradeHum.

## 3. Validate every proposal and isolate failures

Validate the whole message against TradeHum's supported operations. Preserve negations, entry conditions, exact prices and dependencies. Each account independently resolves the group and its surviving positions from its own broker evidence. Existing permission, risk, freshness and idempotency checks govern execution. A late result, superseding instruction, edit or deletion must never revive an obsolete action.

A refusal, empty or malformed output, timeout, unavailable service, expired key or exhausted credit ends that fallback attempt. Record the reason. During sustained failures, temporarily suppress further paid calls. Account heartbeats, open-position management and the next recognized signal must continue while a fallback is still pending. Restoring credits must never replay skipped messages.

## 4. Observe first

Test on labelled historical examples, then record proposals and latency for incoming messages in observation mode. Show routing, interpretation and skip reasons in Signal history. Check promotions, mixed messages, ambiguous replies, multiple open groups, compound instructions and messages near the deadline. Observation mode writes no broker commands.

## 5. Prove the demo path before enabling live use

Exercise approved actions on demo accounts. Verify isolation across accounts, duplicate and concurrent delivery, crash recovery, late responses, and edits arriving before an interpretation returns. Force zero-credit and unavailable-service responses while delivering a known signal. Check that each worker keeps its heartbeat, manages existing positions and processes the known signal within its original deadline. Verify per-action evidence for partial outcomes. Enable live use only after reviewing demo results and making an explicit rollout decision. Disabling the fallback must restore local-only routing immediately.
