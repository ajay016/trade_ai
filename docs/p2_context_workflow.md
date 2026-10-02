# Contextual channel workflow replay — 2 October 2026

## Outcome

Implemented the offline portion of revised Phase 2.3a/b: typed instructions,
persistent channel-idea context, and a repeatable reviewed sequence replay.
This is Deliverable 1 of `p2_channel_workflow_review_20261002.md`, not a new phase.
The demo controller does NOT import this new interpreter yet. Existing order,
approval, account, lot-size and risk settings are unchanged. No trading restart,
MT5 connection, Telegram download, order or model fit occurred in this implementation.

Actual saved input: 227 accessible posts from October 1–2, retrieved October 2
18:20:43 Dhaka, through the 18:18:30 post. This is historical backfill, not original
live receipt evidence. Two polls and one document have no inspected media body.

| Replay result | Count / meaning |
|---|---|
| Complete entry contracts | 32 separate ideas |
| Other interpreted messages | 101, including context/claims; not 101 executable commands |
| Unsupported/commentary | 91; not automatically missed trade instructions |
| Non-text/empty | 3 |
| Reviewed expected action/link checks | 227 passed, 0 failed, 0 unlabelled |
| Exact reply operations | 15 |
| Ambiguous unscoped operations | 28, deliberately unresolved |
| Side/basket operations | 10, candidate ideas only; actual positions needed |
| Broker position links / orders / training fits | 0 / 0 / 0 |

These are known-case checks after implementation against this reviewed sample,
NOT an unseen-language accuracy measurement or proof of live execution. Counts
of operations and messages differ because a message may contain multiple actions.
Expected unresolved cases count as correct classifications, not successful closes.
No profitability conclusion follows from this work.

The private expectation manifest was reviewed separately from predictions and
bound to the source SHA256. Two label corrections were recorded: a separate size
instruction on 15301, and exclusion of revised signal 15212 from earlier stop
instruction 15213. The saved edit of 15212 is at 15:22:09 UTC; instruction 15213
is at 15:21:58. The missing original wording cannot be reconstructed or backdated.

## What the code does

- `src/trading_app/p2/signals/workflow.py`: `Operation` is the typed intent
  contract; `understand()` handles reviewed full clauses, annotations, compound
  messages, directional/basket stops, precursor/size/hedge notes, corrections
  and conditional continuations. It reuses the existing initial-signal and
  management grammars. Unknown clauses reject the whole proposed interpretation.
- `WorkflowLedger.apply()` records source and receipt times separately, deduplicates
  deliveries, invalidates changed revisions, scrubs removed message payloads and
  retains a restartable JSON ledger. No channel claim establishes a broker fill.
- `_reply()` follows bounded reply chains to the original idea, including older
  trades. `_resolve()` separates idea identity from broker ownership. Unscoped
  ambiguity stays explicit; it does not assume the newest signal is the only trade.
  Side/basket lists are historical candidates, NOT open-position lists. A later
  correction references an earlier instruction without rewriting its history.
- Explicit hedge context marks a subsequent complete entry as a separate hedge
  candidate. Incomplete entry/add-on/size notes never create an order contract or
  change approved volume. Potential stop widening is annotated, never authorized.
- `src/trading_app/services/p2_workflow_replay.py`: `build()` reconstructs the saved
  sequence at publication/latest-known-edit time, applies the active retention
  setting and source/label checks, and writes a private ledger, JSON and HTML.
  `compare()` checks independently supplied expectations. `render()` escapes output.
- `tests/test_p2_workflow.py`: 25 invented-sequence tests cover older replies,
  ambiguity, hedges, corrections, conditions, revisions, deletion, restart,
  unsafe mixed wording, chronology, retention and invalid expectations.

Actual inspected examples: 15150 closes the source idea 15143; 15268 amends SELL
15263; 15283 and 15284 close different replied BUY ideas 15260 and 15267.
15275 retains separate SELL-entry-stop and BUY-price-stop operations. Continuation
15136 references 15135, and correction 15226 references 15225, but both still lack
an unambiguous trade target in this historical-only replay. They are not executable.

This is bounded deterministic language interpretation with context, not an LLM or
predictive model. It does not understand arbitrary future wording or media. A
constrained language-model comparison remains a candidate within 2.3a, not an
installed service or a requirement before explicit supported commands can work.

## Commands and validation

Open this repository in VS Code; select `venv\Scripts\python.exe` with Python:
Select Interpreter. No `.env` edits, dependencies or installation are needed.
Both broker configuration blocks remain untouched.

Already run successfully; no need to repeat unless inspecting/retesting changes:

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_workflow_replay --input data/p2/reports/message_review_20261002.json --expectations data/p2/reports/workflow_expected_20261002.json
```

Expected current result: messages 227, passed 227, failed 0, orders_sent 0. This
rebuilds the three private outputs in `data/p2/reports/workflow_replay/` and never
connects to Telegram or MT5. Open the result with:

```powershell
Start-Process ".\data\p2\reports\workflow_replay\index.html"
```

Tests actually run: 25 workflow + 19 management + 26 management-execution + 29
parser = **99 passing tests**. All are offline. The initial dotted-module test
invocation could not import an existing fixture; discovery below corrected the
test invocation. No production import change was needed.

```powershell
foreach ($testFile in @('test_p2_workflow.py','test_p2_management.py','test_p2_management_execution.py','test_p2_parser.py')) {
    python -m unittest discover -s tests -p $testFile
    if ($LASTEXITCODE -ne 0) { throw "Test failed: $testFile" }
}
```

`P2_WORKFLOW_REPLAY_FAILED` means the input/labels/scope/retention check failed.
Missing or expired local exports require a newly permitted retained input; do not
increase retention just to bypass the check. Mismatched expectations exit with
code 1 and show the mismatch. Failed source checks invalidate this tool's previous
outputs. An active replay lock prevents two simultaneous builds.

Inputs, private labels and derived reports are ignored exports, not Git artifacts.
They include channel-derived information: keep local, apply the same retention and
deletion policy to ALL copies, and remove these exports when their source must be
removed. No background cleanup task is introduced here. `expires_at` is recorded;
rebuilding an expired source clears derived outputs. A static open page is not a
live monitor. This tool can run independently of an existing controller against
the saved export; do not run a second Telegram collector.

Existing demo operation commands remain in `docs/p2_demo_operator_guide.md`:

```powershell
# Only if YOU intend to start the existing approved, limited demo policy:
python -m trading_app.services.p2_demo_run run --terminal-path "C:\Program Files\MetaTrader 5\terminal64.exe"
# Separate terminal: inspect or request stop.
python -m trading_app.services.p2_demo_run status
python -m trading_app.services.p2_demo_run stop
```

Run ONE controller. Starting it does not activate this new workflow. Stop/Ctrl+C
does not close broker positions or cancel pending orders. None of these demo
commands was run in this implementation. Last stop evidence is in the prior review;
it is not a fresh account snapshot.

## Phase accounting and next implementation

| Phase/subphase | Status after this implementation |
|---|---|
| 1.1–1.2 pending support | Existing implementation preserved |
| 2.3a interpretation | Reviewed deterministic extension and typed contract implemented; unseen wording/model comparison unproven |
| 2.3b context/linking | Channel-idea ledger/reply replay implemented; actual owned-position linking and frozen basket membership next |
| 2.3c/d guarded management/recovery | Narrow existing implementation retained; expanded workflow integration pending |
| 2.3e hedge/add-on groups and portfolio limits | Planned; no multi-group activation or limit changes |
| 2.3f sequence/fault acceptance | New interpreter tests done; full broker execution acceptance pending |
| 2.1–2.2 monitoring/reporting | Existing tools implemented; expanded-workflow operational acceptance pending |
| 3.1–3.2 causal data/preparation | Prior independent broker-only dataset preserved; no new training/join |
| 4.1–4.2 ML evaluation | Pending; bounded two-family/max-12-fit experiment follows operational repair |
| 5.1–5.2 ML shadow; 6.1–6.2 optional ML demo | Pending/conditional |
| 7.1–7.2 hosting | Pending; Linux service/MT5 worker design |
| 8.1–8.3 multi-user | Pending |
| 9.1–9.2 real-money release | Pending; not authorized |

**Next, already in the plan:** finish 2.3b by joining typed instructions to actual
owned broker allocations, freezing per-message target membership and rejecting
ambiguous/manual/closed positions. Then extend 2.3c/d close/amend actions with
per-target idempotency, TP1-confirmed runner protection and restart reconciliation.
Test close/fill races and partial basket success before enabling that extension.
Hedges/add-ons and any stop-widening policy follow in 2.3e, within separately
reviewed concrete exposure settings. Historical messages must never become orders.
P1 work and its current saved next step remain unchanged.
