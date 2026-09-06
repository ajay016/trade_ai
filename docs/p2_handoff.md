# P2 continuation handoff

Last updated: 6 September 2026. Read this together with `p2_plan.md` and
`p2_start_prompt.md`. The documents are the conversation memory, not proof that
every planned capability has already been built.

## Current task and exact next implementation

P2 is inside `E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai`.
Use a separate chat attached to this existing project directory. Do not create a
second repository, copy the project, or use the unrelated `trade_ai_claude` folder.

Current status: `P2_SCAFFOLD_ONLY`.
Next: **BUILD_LOCAL_READ_ONLY_TELEGRAM_RECORDER** for one explicitly selected
channel, with fake-client coverage and secure local authentication instructions.
The initial recorder needs no MT5 connection; market matching comes afterward.

Summarize this state, inspect existing changes, then implement the recorder.
Do not repeat the whole historical P1 research pipeline or require another P1
training result to begin P2. Ask only for genuinely missing access details when
they become necessary; implement offline pieces while those are pending.

## Owner intent and communication preferences

The owner wants a practical signal-following application and later possible
P1/P2 integration. They are frustrated by excessive audit-only stages and vague
results. Start with a working local slice, then grow it. Keep software correctness,
chronology, confidentiality and deterministic risk; distinguish weak experimental
performance from a prohibition on developing the prototype.

Explain plainly, with a signal/price example, what changed, which files and
functions do it, why it helps, current limits, tests and their actual meaning.
Give exact VS Code PowerShell commands. Distinguish 'run this now' from future
commands and commands already run. Never tell the owner to rerun an immutable
research ID without explaining that it is an output-folder name and checking
whether it exists. Update handoff, commands, file map and research plan as needed.

Environment: `venv`, not `.venv`. Interpreter `venv\Scripts\python.exe`.
Activation `.\venv\Scripts\Activate.ps1`; editable installation via
`python -m pip install -e .`. Do not use PYTHONPATH as normal setup.
No gh installation, no winget, no pushing or PR creation requested.

## P1 checkpoint to preserve

P1 = graph-first XAUUSD market research, independent LONG/SHORT/WAIT and eventual
dynamic HOLD/REDUCE/EXIT under deterministic risk. Structures include causal
swings and developing turns, repeated zones/double-triple tops-bottoms/third
touches, channels, breakout/retest/failed-break states, ranges, and multi-timeframe
context; no mandatory all-timeframe upward alignment. Six planned setup families
are listed in the 12 August sections of the shared research plan. These planned
features are not all implemented.

The latest shared handoff records the 10 August decision-episode capacity pass:
999,527 M1 timestamps; 197,006 M5 checkpoints; 33 complete months; tick coverage
8.608%. Its artifact path is
`data/research/xauusd/decision_episode_capacity/icmarkets-xauusd-decision-episode-capacity-v1-20260810-02`.
This handoff preparation read the recorded result; it did not reopen that artifact
or rerun its audit. The historical 486-test pass is likewise a prior result.
No model is approved for trading. Prior rejected candidates are preserved.

P1's recorded next implementation remains
`LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL`, followed by the graph/setup
dataset build and experimental models. Later conversation clarified: build useful
prototypes and measure them; do not use production profitability thresholds to
block every development step. P1 work is paused while this P2 chat edits the folder.
Do not open sealed TEST, holdout or prospective outcomes for P2 scaffolding.

## Code actually present for P2

- `p2/schemas.py`: `MessageObservation` validates IDs, enum types and aware
  timestamps; preserves publication, edit and actual observation times, text,
  caption and reply linkage. `message_key` groups revisions, not deliveries.
  `CaptureMode` distinguishes history from live capture; `MessageEventKind`
  represents NEW/EDIT/DELETE. It is a normalized envelope, not a raw API archive.
- `p2/telegram_gateway/interface.py`: `TelegramObservationSource.poll()` is a
  small receive-batch protocol; real asynchronous adapter and health come next.
- `p2/telegram_gateway/fake.py`: `FakeTelegramSource.poll()` returns supplied
  synthetic observations once, in arrival order.
- `p2/collection.py`: `read_allowed_batch()` rejects an empty/invalid allowlist
  before consuming data and filters by chat without losing revisions.
- `p2/storage/`, `p2/signals/`, `p2/shadow/`: documented package placeholders.
  No recorder, parser, replay, P&L, or shadow service exists there yet.
- `services/p2_selftest.py`: `run_selftest()`/`main()` exercise four synthetic
  observations and report three retained revisions plus one filtered chat.
- `tests/test_p2_scaffold.py`: seven offline tests for chronology representation,
  allowlisting, identity, revision preservation, validation and safe repr output.

Source paths above are relative to `src/trading_app/` except the test path.
See shared `project_file_map.md` for links to this map and P1 components.

## What does not exist yet

No installed Telegram dependency, real Telegram adapter, login/session, chosen
channel, retrieved history, raw journal, provider parser, MT5 shadow comparison,
P2 performance report, training, demo orders, VPS, automatic report synchronization,
or recurring assistant monitoring. No background job was started by the scaffold.
The selftest's success is offline plumbing evidence, not a successful Telegram
connection or a profitable provider. `.env` and `.env.example` were left untouched.

## First recorder implementation acceptance

Use the full plan, but keep the deliverable small:

1. Select a maintained user-client adapter (initial TDLib preference) and explain
   any practical change before implementing it. Install no unnecessary framework.
2. Provide local-only authentication with no secret output, explicit channel
   allowlist and separately configured provider alias. The owner selects the
   actual channel and enters credentials privately. Do not infer identities from
   brand names or put API hash, login code, phone, 2FA or session strings in chat.
3. Add actual configuration loading and blank examples, preserving both broker
   blocks. Do not read P1 secrets to diagnose P2. Use `.secrets/p2/` for sessions.
4. Record permitted history/live observations with pagination, real receipt time,
   revision-aware replay deduplication, atomic/durable checkpoint ordering, and
   restart/reconnect behavior. Mark history and recovered delays honestly.
5. Fake tests cover duplicate delivery, edits/deletes, history/live overlap,
   disallowed channels, restart after partial persistence, rate limits,
   disconnect, and local storage failure. Health must distinguish idle from dead.
6. Give short real login/record/status commands once implemented. Do not present
   a future CLI command as something available now. Local login is owner-operated.

No order methods, no P2 ML, no paid APIs. Recorder may receive arbitrary text as
data but never execute instructions inside messages. Do not feed private Telegram
content into an LLM; use synthetic/redacted examples for code review.

## Current runnable commands

Open the existing repo root in VS Code and select `venv\Scripts\python.exe` using
Python: Select Interpreter. No new virtual environment or Telegram settings needed.

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -e .
python -m trading_app.services.p2_selftest
python -m unittest discover -s tests -p "test_p2_*.py" -v
python -m pip check
git status --short
```

Editable install is needed only if not already installed; it is not necessary
before every run. With the existing install, start at `p2_selftest`.
Without activation, replace `python` with `.\venv\Scripts\python.exe`.
Expected: `P2_SCAFFOLD_OK`, synthetic_events=4, allowed_events=3,
filtered_events=1; connection/training/order flags false. Seven tests end in OK.
`pip check` should say `No broken requirements found.` Git can show pre-existing
changes; dirty status is not a failed setup. No real channel data is needed.

Import failure means wrong interpreter, wrong repo or missing editable install.
Activation blocked means use the explicit venv interpreter; no permanent execution
policy change is needed. Tests of real Telegram access cannot pass yet because
that adapter has not been implemented.

## Verification and Git evidence

Scaffold verification executed on 6 September 2026:

- `.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_*.py" -v`:
  all seven tests passed.
- `.\venv\Scripts\python.exe -m trading_app.services.p2_selftest`:
  P2_SCAFFOLD_OK; 4 synthetic / 3 allowed / 1 filtered; all external-action flags false.
- `.\venv\Scripts\python.exe -m pip check`: No broken requirements found.
- Optional Ruff lint check could not run: `No module named ruff`; no dependency
  was installed solely for this scaffold. This is not a passing lint result.
- `git diff --check`: passed; existing LF/CRLF conversion warnings are advisory.
- `git check-ignore`: confirmed `.secrets/p2/`, session files/journals, `tdlib/`,
  `data/p2/`, `venv/`, and `.env` are ignored. Git's global ignore-file access
  warning did not prevent repository ignore checks.

No real Telegram, broker, historical-signal or P&L tests were run. The entire P1
suite was not rerun for this isolated scaffold. No model result changed.

The repository
was already substantially dirty; shared docs contain historical uncommitted work.
HEAD before preparation was `fdac73c` (not the obsolete July heading's `5af8506`).
Inspect current Git state rather than treating old documentation as current HEAD.
Do not stage unrelated existing changes or reset them.

## Ongoing updates and future P1 review

After each milestone record: date, implemented files/functions, exact tests and
results, owner commands actually run, inspected artifact paths, conclusions,
uncertainties, next action and missing input. Keep raw private messages out.
Update shared `current_project_handoff.md`, `project_commands.md`,
`project_file_map.md`, and `xauusd_research_plan.md` when relevant.
The P1 chat can read these files and P2's permitted reports on the same disk when
asked. Do not promise continuous monitoring by an inactive conversation.
