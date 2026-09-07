# P2 deterministic parser: local operating guide

Implemented 8 September 2026. Version: `gold-explicit-1.0.0`.
This is a conservative first grammar registered for the `fxtradingvision` alias,
developed from invented examples. It is **not yet a validated FXTradingVision
format adapter**: the first local pass accepted zero of 200 retained revisions.

## Outcome and limits

The parser can extract explicit BUY/SELL gold snapshots with a numeric entry or
range, SL, numbered TP1..TP6, and optional timezone-qualified ISO expiry. It
recognizes explicit LIMIT/STOP labels without inferring a market fill. Decimal
prices avoid binary rounding; SL/TP geometry must agree with direction across the
whole entry range. Missing or contradictory fields remain UNPARSED.

Invented supported example:

```text
BUY GOLD @ 3000-3002
SL: 2990
TP1: 3010
TP2: 3020
```

Also supports GOLD/XAUUSD/XAU/USD, reversed header order (`GOLD BUY`), a separate
ENTRY/ENTRY RANGE/ENTRY ZONE line, common decorative emoji, typographic dashes,
and text captions. Expiry, if supplied, must look like
`EXPIRY: 2026-09-09T12:00:00+06:00`; no relative/default timeout is invented.

Single-line replies can express `MOVE SL TO 3001`, `MOVE SL TO ENTRY` (or BE),
`TP1 HIT`, `CLOSE TRADE`, or `CANCEL SIGNAL`. They require an explicit native
reply ID, preserve cross-chat namespaces, and remain REFERENCE_ONLY_UNRESOLVED.
The parser does not choose the latest trade as a target, fetch parent messages,
apply updates to positions, or treat a provider TP claim as a verified fill.
Moving a stop to entry does not guarantee breakeven after costs.

Every retained source revision receives a result with status/reason, parser
version, source key/revision and execution_eligible=false. Complete EDIT bodies
are separately parsed snapshots under the same message identity, not new trade
authorizations. Source publication/edit time, receipt/capture provenance and
parser processing time remain distinct. Backfill remains backfill.

Unsupported: arbitrary prose, multiple instructions/signals in one message,
unlabelled targets, partial closes, inferred reply links, images/OCR, missing
SL/TP, arbitrary symbol aliases, language translation, LLM fallback, lifecycle
resolution, broker quotes/costs, performance measurement, ML and all orders.
PARSED means understood syntax only. IRRELEVANT means no supported instruction
pattern was found; it is not human-verified irrelevance. No confidence or win
rate is fabricated. Parsed fields are not model inputs or P1 training data.

## Setup and commands

Open the existing repository in VS Code. Use **Python: Select Interpreter** and
choose `venv\Scripts\python.exe`. In a PowerShell terminal at repository root:

```powershell
.\venv\Scripts\Activate.ps1
```

No new dependencies, venv or .env keys are needed. Existing editable installation
discovers these modules. Do not reinstall or redo Telegram login for this change.
The agent did not edit .env or .env.example; ICMarkets and the commented Exness
block are preserved. Parsing needs only the existing P2_RETENTION_DAYS value,
recorded provider binding and local journal; it never opens Telegram/MT5 sessions.

**Already run by the agent successfully; no need to repeat now:**

```powershell
python -m unittest discover -s tests -p "test_p2_*.py" -q
python -m trading_app.services.p2_parser_selftest
python -m trading_app.services.p2_parse --provider fxtradingvision
```

- Tests: 80 passed in 1.322s (25 parser tests plus the preceding 55 P2 tests).
  Covers explicit fields, ambiguity, malformed/adversarial text, expiry,
  revisions, repeat processing, torn writes/failure, provider scope, locking,
  deletion/privacy/retention and safe reports/errors. No P1 tests were rerun.
- Selftest: P2_PARSER_SYNTHETIC_OK, 16 invented cases in 0.0642s in this run:
  eight parsed, seven deliberately unparsed, one greeting with no instruction.
  Reopens durable data, verifies expected classifications and repeat-write count
  zero, then proves provider purge removes source and parsed fields. Saves an
  inspectable synthetic report to data/p2/reports/parser_selftest.json.
- Real pass: P2_PARSE_OK means the pass completed, **not** that it found a signal.
  Examined 200 historical revisions: zero PARSED, 60 unsupported text formats,
  39 unsupported media, 101 with no supported instruction pattern. First pass
  wrote 200 results; repeated pass wrote zero. Zero messages expired. The 176
  EDIT / 24 NEW source kinds are retained historical snapshots, not evidence
  that 176 edits arrived live during this task.

Agent used the explicit `.\venv\Scripts\python.exe` interpreter for these commands.
Agent reopened actual files in a separate locked process: checked all 200 source
hashes unchanged, result/source references, processing-time chronology, preserved
history checkpoint, and all execution flags false. Saved synthetic BUY/SELL
outputs and the real aggregate summary were inspected. Raw Telegram message
bodies and credentials were not exposed to the model.

**Run after collecting additional messages, if desired:**

```powershell
python -m trading_app.services.p2_parse --provider fxtradingvision
```

Stop the recorder with Ctrl+C first. Parser and recorder share the same OS writer
lock. Repeating parsing is safe: unchanged results are not appended again. The
parser is an explicit offline pass; it does not automatically process new captures.

Read the saved aggregate result, safe to share:

```powershell
Get-Content .\data\p2\reports\parser_summary.json
```

Read the invented examples/results, also safe to share:

```powershell
Get-Content .\data\p2\reports\parser_selftest.json
```

## Recorder commands, when needed

Authentication/history/timed connection already succeeded in the previous
checkpoint. No collector is left running. These are optional future operations,
not commands the owner must repeat to complete this parser step:

```powershell
python -m trading_app.services.p2_recorder status
python -m trading_app.services.p2_recorder history --pages 1
python -m trading_app.services.p2_recorder record --history-pages 0 --seconds 60
python -m trading_app.services.p2_recorder record --history-pages 0
```

- status: reads the last collector heartbeat/counters without connecting; safe
  alongside collection. Its counts are a recorder snapshot, not parser progress.
- history: retrieves at most one additional older-history page per provider,
  advancing the saved cursor. Repeating is **not** a harmless status check.
- timed record: bounded head recovery and a 60-second listener; STOPPED at the
  end is normal. --history-pages 0 still performs two recent recovery pages.
- untimed record: foreground collection until Ctrl+C. A fresh CONNECTED_IDLE
  heartbeat means waiting for messages. Run only one of the above writers.

Privacy maintenance when the collector is stopped:

```powershell
python -m trading_app.services.p2_recorder maintain
```

This removes records beyond the configured retention, including attached parsed
fields. The parser also enforces retention before parsing. Neither an inactive
chat nor a stopped application performs ongoing cleanup. For deliberate provider
removal, the existing `purge-provider --provider fxtradingvision` command removes
source and derived fields and blocks reingestion; do not run it as a test on real
data. It was tested only on synthetic data here. Login/channel-discovery commands
and full privacy guidance remain in [p2_recorder.md](p2_recorder.md).

## Persistence and failures

`data/p2/raw/journal.jsonl` stores signal_parse and signal_parsed_at alongside
each source row. This keeps deletion, unavailable-source redaction, expiry and
provider purge responsible for the derived prices too. A parser update replaces
the prior parse for that source revision; older parser output is reproducible
from its code version while the source is legitimately retained. No separate
content-bearing parsed export is created. Existing atomic write/fsync and replay
rules apply. OS/storage backups and forensic erasure remain outside this guarantee.

`data/p2/reports/parser_summary.json` contains only counters and timestamps; it
is a historical aggregate at generated_at, not a live inventory. Re-run parsing
to refresh it. It contains no message text, prices, message/channel IDs or source
hashes. The synthetic selftest report contains invented examples only.

- P2_ALREADY_RUNNING: another recorder/parser/login/maintenance writer owns the
  lock. Stop it first. Status and offline tests do not take that shared lock.
- P2_NO_RECORDED_DATA: no existing journal; use bounded history after local login.
- P2_UNKNOWN_PROVIDER: selected alias has no stored channel binding.
- P2_PROVIDER_BLOCKED: provider was purged; do not bypass the privacy block.
- P2_RETENTION_DAYS_INVALID: check the existing local retention setting.
- P2_PARSE_LOCAL_FAILURE / P2_JOURNAL_CORRUPT: no success claimed; preserve the
  file and investigate locally. Private payloads/tracebacks are not printed.

## Conclusion and next part

The structured parsing/persistence boundary works on supported synthetic forms,
and an actual replay is measurable and repeatable. **Real channel format coverage
is currently insufficient (zero accepted), so shadow evaluation is premature.**
Tests are software evidence, not parsing accuracy on labeled real messages or
strategy evidence. Profitability remains unknown.

Next: EXTEND_PROVIDER_GRAMMAR_WITH_SYNTHETIC_FORMAT_FIXTURES. An owner-local
review can supply independently authored fictional examples of required forms,
without posting raw Telegram content to a model. Preserve ambiguity and measure
coverage again. Then build causal reply/revision lifecycle resolution, followed
by broker bid/ask shadow evaluation. Do not join P2 into P1 or begin orders/ML.
