# P2 continuation handoff

Last updated: **8 September 2026**, Asia/Dhaka.
Status: **LOCAL_RECORDER_IMPLEMENTED_OFFLINE_VERIFIED_OWNER_SMOKE_PENDING**.

## Owner channel discovery succeeded (8 September 2026)

Owner ran `python -m trading_app.services.p2_recorder channels --limit 100` in
the existing activated venv and supplied its successful terminal output.
The selected FXTradingVision display title and a numeric marked channel ID were
present. This establishes authenticated dialog discovery, not history retrieval
or continuous capture. No raw messages, .env or session files were inspected.
Other channel names/IDs and the selected numeric ID are intentionally omitted
from tracked docs. Owner should copy the selected ID into ignored `.env` using
the stable alias `fxtradingvision`. Retention/review configuration has not been
confirmed. Next: complete local recording configuration, then one-page smoke.
No tests rerun for this documentation-only observation; 55 remains the prior
offline test result. P1 state and saved next step are unchanged.

## Current work and exact next action

8 September usability fix: `login` and `channels` now use separate
`LoginSettings`/`load_login_settings()` requiring only P2_API_ID/P2_API_HASH.
P2_CHANNELS, P2_RETENTION_DAYS and P2_TERMS_REVIEWED_ON can remain blank until
history/record. No review date or retention allowance is invented by login.
The owner selected the public target `https://t.me/FXTradingVision`; numeric ID
and authenticated discovery are now evidenced by the owner output noted above.
Message-history retrieval and capture remain unverified.

Ran `.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_*.py" -q`:
**55 tests passed** (four additional tests for credential-only login/discovery,
secret-safe errors and unchanged recording requirements). These tests use fakes;
no real Telegram connection, .env inspection, channel content or MT5 access.
Changed config loader, CLI routing, tests and configuration/runbook documentation.

BUILD_LOCAL_READ_ONLY_TELEGRAM_RECORDER is implemented in this existing
E:\Work and Projects\NSU\freelancing_projects\trading_app\trade_ai repository.
Use the existing venv, not .venv or a second repository. One editing chat at a
time; P1 is paused while P2 owns edits. Do not copy to trade_ai_claude.

Next operator action: **OWNER_LOCAL_TELEGRAM_LOGIN_AND_ONE_CHANNEL_RECORDER_SMOKE**.
Follow [the recorder runbook](p2_recorder.md): privately fill application
credentials in .env, authenticate locally, then configure recording fields,
select one joined broadcast channel, run one history page and a 60-second capture.
No numeric channel/account, win rate or retention entitlement was invented.
FXTradingVision is now the owner's public target; Traders Paradise remains an
example. Never request secrets in chat.

Next implementation after that evidence: **BUILD_ONE_PROVIDER_DETERMINISTIC_SIGNAL_PARSER**,
using permitted synthetic/redacted fixtures. Ambiguous instructions stay unparsed;
no LLM fallback. Broker bid/ask shadow evaluation follows, approved demo later.
P1 profitability is not a prerequisite for developing P2.

## Code that actually exists

- Existing scaffold remains runnable: MessageObservation, read_allowed_batch(),
  TelegramObservationSource, FakeTelegramSource and p2_selftest.
- Maintained **Telethon 1.44.0** user adapter, pinned optional p2 extra, installed
  in the existing venv. TDLib was evaluated but not installed; the Python client
  avoids its native Windows build/auth bridge for this slice. No Bot API assumption.
- P2-only five-key config, hidden local login, bounded channel metadata listing,
  numeric channel allowlist and immutable channel/provider alias bindings.
- Bounded history/live capture with NEW/EDIT/DELETE and separate privacy REDACT;
  captions, album IDs, reply namespace; no media downloads.
- Real application receipt time distinct from Telegram publication/edit dates.
  BACKFILL versus LIVE provenance, live timeliness explicitly unverified.
- Durable local JSONL raw spool: observations and cursors share one fsynced
  transaction, torn-tail recovery, privacy compaction and OS single-writer lock.
  This is the blueprint's raw filesystem collector boundary, not a replacement
  for the future PostgreSQL decision/order database.
- Reconnect/flood waits, independent 200-slot recent-head recovery per connection,
  explicit history-head restart, rotating retained-ID rechecks, heartbeat/status.
- Deletion/retention scrubbing and credential-free offline provider purge.
  Suppression prevents replay resurrection; every row has execution_eligible=false.
- Fake recorder source, 51 offline tests including existing scaffold, measured
  synthetic recorder selftest. Full function map is in project_file_map.md.

## What has not happened

No real Telegram login/connection, selected channel, retrieved private message,
actual edit/deletion observation, real P2 artifact inspection, parser, price
matching, P2 P&L, training, background process, deployment, scheduled monitoring
or orders. No MT5 connection. Real network behavior is **owner-smoke pending**.
Local status returned NOT_STARTED. The owner's .env was not read or edited.
Only blank supported P2 keys were appended to .env.example; both broker blocks
remain intact. signals/ and shadow/ remain reserved packages.

No trade risk or signal timeout was hard-coded. Later reference remains two equal
TP1/TP2 allocations, initial provider SL, then remaining SL to entry after TP1.
Entry-stop does not guarantee breakeven after costs. Future demo must validate
hedging/netting, lots/steps, combined risk, commission and broker bid/ask evidence.

## Operational and data boundaries

Accessible history is not complete original history. Numeric ID gaps are never
deletion evidence. Telegram may omit old revisions/deletions; no unknown original
receipt is invented. Telegram/Telethon update offsets and the raw journal cannot
commit atomically: a crash can lose queued intermediate revisions. Bounded
history/rechecks help but cannot reconstruct unavailable content. Backfill stays
historical and live-stream delivery alone never proves freshness.

Deletion, privacy restriction, unavailability and retention have distinct reasons.
Known affected content is scrubbed from the active spool with minimal time/identity
metadata. Offline retention needs maintain; no inactive chat enforces it.
Backups, filesystem snapshots and forensic storage remnants require separate
owner handling. Git ignore does not encrypt or apply Windows ACLs.

Start one channel; up to ten mappings, dialog discovery capped at 500. Larger
account pagination/high-volume hosting remain later work. Five reconnect attempts
per invocation, full flood wait, bounded 1,000-event queue, visible failure on
overflow/disk/cursor errors. Status runs concurrently; only one authentication,
collection or maintenance command may hold the session lock.

Telegram content is not P1/ML/LLM data. Official terms were rechecked; the selected
provider's permission/retention remains owner-specific. The runbook has source
links/register. Future learning needs a separately licensed dataset and terms
review, not moving Telegram messages into another directory.

## Verification actually run

All commands used the existing venv interpreter; no new environment:

```powershell
.\venv\Scripts\python.exe -m pip install --no-cache-dir -e ".[p2]"
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_*.py" -v
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_*.py" -q
.\venv\Scripts\python.exe -m trading_app.services.p2_recorder_selftest
.\venv\Scripts\python.exe -m trading_app.services.p2_selftest
.\venv\Scripts\python.exe -m trading_app.services.p2_recorder status
.\venv\Scripts\python.exe -m trading_app.services.p2_recorder --help
.\venv\Scripts\python.exe -m compileall -q src/trading_app/p2 src/trading_app/services/p2_recorder.py src/trading_app/services/p2_recorder_selftest.py
.\venv\Scripts\python.exe -m pip check
git diff --check
git check-ignore .env .secrets/p2/user.session data/p2/raw/journal.jsonl data/p2/state/status.json venv/
```

Results at this checkpoint:

- **51 P2 tests passed**, no skips (44 recorder tests and seven scaffold tests).
  Real Telethon classes were exercised through fake clients, not network access.
  Coverage includes config, provenance, pagination/cursors, overlap/revisions,
  allowlist, partial persistence/restart, disconnect/flood waits, disk failure,
  deletion/retention, offline purge, health and single-writer locking.
  The final `-q` run includes hidden 2FA, existing-session login, protected-channel
  rejection, source-policy replay and history-response peer validation.
- P2_RECORDER_OFFLINE_OK: two revisions before delete, zero after; one duplicate,
  one filtered delivery, one fake reconnect. One measured run wrote **1,000
  synthetic revisions in 10 durable commits in 0.0911 seconds**; total selftest
  **0.1625 seconds**, compacted spool **747,124 bytes**. Temporary synthetic files
  were removed by the selftest. Timings vary; this is local storage evidence.
- Original P2_SCAFFOLD_OK: four synthetic / three allowed / one filtered.
  External-action flags false. Real local recorder status: NOT_STARTED.
- Dependency check, compilation, CLI help, whitespace and ignore checks passed.
  Git LF/CRLF/global-ignore-access warnings were advisory; repo ignore rules matched.
- Initial pip install failed on its wheel-cache permissions; --no-cache-dir
  succeeded. Installed Telethon 1.44.0, pyaes 1.6.1, rsa 4.9.1, pyasn1 0.6.4.
  Existing P1 numerical package versions were unchanged.
- Initial receipt-time test assumed the local date was already UTC; fixed to
  bracket the actual UTC clock. Data was never backdated.
- P1 suite/research was not rerun. No sealed outcomes were opened. Ruff was not
  run; no passing lint result is claimed. Software tests are not strategy evidence.

The complete runbook provides exact .env edits, owner-only login/history/record/
status/privacy commands, VS Code interpreter setup, success outputs and failures.
Those real account commands are **new owner actions**, not already-run commands.

## P1 checkpoint preserved

P1 is graph-first XAUUSD research: causal confirmed/developing swings, repeated
levels/double-triple tops and bottoms/third-touch, channels, breakout/retest and
failed breaks, six setup specialists, broad-model coexistence, independent LONG/
SHORT, WAIT/NO_TRADE and eventual dynamic HOLD/REDUCE/EXIT under deterministic
risk. No mandatory all-timeframe upward alignment. Planned features are not all built.

Recorded capacity: 999,527 M1 timestamps; 197,006 M5 checkpoints; 33 complete
months; tick coverage 8.608%. Recorded artifact:
data/research/xauusd/decision_episode_capacity/icmarkets-xauusd-decision-episode-capacity-v1-20260810-02.
These figures were read from docs, **not rerun/reopened**. The old 486-test result
is historical. No model is approved for trading.

P1 next remains **LOCK_DECISION_EPISODE_DEVELOPMENT_BUILD_PROTOCOL**. Preserve
the August graph/setup refinements, rejected candidates and sealed TEST/holdout/
prospective outcomes. Do not reopen them for P2.

## Git and coordination

Actual starting HEAD was aab9be5 (scaffold), not the older documented fdac73c.
Twelve shared/P1 files were already modified, with many untracked P1 modules/tests.
No pre-existing changes were reset or staged as P2. Shared handoff/commands/file
map/research plan edits remain mixed with pre-existing uncommitted documentation;
do not stage those files indiscriminately. Only isolated P2 files and clean
configuration/doc changes are eligible for this task's commit. No push or PR.

After a real owner run, record its command, permitted status evidence, artifact
inspected locally, limitations and next action here and in the shared handoff.
Never copy private raw channel content into these documents.
