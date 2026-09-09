# P2 local recorder: operator runbook

Latest 9 September addition: [p2_quote_capture.md](p2_quote_capture.md) provides a
bounded paired Telegram/ICMarkets read-only capture command. Clean real quotes are
now saved, but cost/scenario settings and new-signal overlap remain pending; no
provider performance measured. 171 P2 tests passed. Stop paired collection before
running parser/lifecycle/replay writers; status is safe concurrently. The offline
replay itself remains offline. See the latest p2_handoff.md for exact evidence.

9 September update: the first offline bid/ask replay slice is implemented; see
[p2_shadow_replay.md](p2_shadow_replay.md) for current results/commands. It refreshes
parsing/lifecycle automatically, shares the writer lock, and stores its disposable
private projection inside lifecycle.shadow_replay. All execution stays disabled.
A lifecycle-only rebuild replaces that replay cache; rerun shadow replay to restore it.

9 September: [p2_lifecycle.md](p2_lifecycle.md) adds offline causal update replay.
Stop collection before running p2_lifecycle; it shares the same lock. Journal
source/parse mutations now invalidate and compact its derived cross-message view,
including deletion/retention/purge. No collector behavior, credentials or broker
configuration changed; lifecycle is not automatic background processing.

Latest correction: parser 1.1.0 now recognizes the reviewed provider signal
heading/footer and SL @ format. Actual pass extracts 12 distinct saved signals;
one malformed SELL stop is rejected. 83 P2 tests pass. The earlier zero-result
notice below is historical. Commands and writer-lock rules remain unchanged.

Latest 8 September: real recorder history/timed connection passed. The new
[p2_parser.md](p2_parser.md) documents offline parsing and its actual limits:
zero accepted of 200 retained revisions in the first grammar. Stop collection
before p2_parse; it shares the writer lock. Parsed fields attach to source rows
and inherit deletion/expiry/provider purge. No automatic parsing or service added.
Earlier login-pending notices below are historical; setup need not be repeated.

Implemented 7 September 2026 (Asia/Dhaka). Status: **OFFLINE_VERIFIED_OWNER_LOGIN_PENDING**.
Updated 8 September: login/channel discovery now require only API ID/hash. Leave
channel/retention/review fields blank for these two commands. The owner selected
the public target https://t.me/FXTradingVision; its numeric ID/access are unverified.
The configuration fix passed 55 offline P2 tests; no real login was performed.
This Python application uses the Telegram API through an authorized user session.
It records selected broadcast channels locally. It does not parse signals, evaluate
prices, use an LLM/ML model, connect MT5, or expose order operations.

## What this slice does

Suppose a provider posted `BUY GOLD 3000 SL 2990 TP 3020` ten days ago and later
changed SL to 2995. A history request today can record the version accessible
today, its publication/edit dates, and today's actual retrieval time. It cannot
recover an original version Telegram no longer supplies. While running, the
recorder can preserve distinguishable observed amendments. An explicit deletion
removes all retained versions, leaving a minimal timestamped tombstone.

Every record has `execution_eligible=false`. `LIVE_CAPTURE` means received through
the update stream, **not** proven fresh. Updates recovered by Telegram/Telethon
after a disconnect can look like ordinary updates; their delivery context is
`TIMELINESS_UNVERIFIED`. Historical requests use `HISTORICAL_BACKFILL` and
`HISTORY_RETRIEVAL`. Neither becomes an order. Source publication/edit timestamps
and actual Python callback/request-return receipt timestamps remain separate.
These are application receipt times, not packet arrival or unknown provider arrival.

## Adapter decision and provider register

Selected: **Telethon 1.44.0**, pinned in the optional `p2` dependency group. Its
maintained stable documentation lists this version and supports native Python
user authentication, history, raw updates and reconnect controls. TDLib remains
a reasonable later option, but requires a native library/build and a more involved
authorization/update bridge on this Windows setup. No TDLib dependency was installed.
The transport namespace is `telegram-mtproto`, not `tdlib`; do not mix native IDs.

| Register field | Local recorder contract |
| --- | --- |
| Source/access | Telegram, owner's legitimately authorized user account; already joined broadcast channels only |
| Selection | Exact marked numeric channel ID mapped to a stable local provider alias; maximum ten mappings, start with one |
| Endpoint | Telegram MTProto data centers resolved by Telethon; no Bot API assumption |
| Authentication | Owner's application API ID/hash plus hidden local phone/code/2FA prompts; session under `.secrets/p2/` |
| Read path | Bounded dialog metadata, history pages, raw updates, state/access checks, exact retained-ID rechecks |
| Rate controls | History page <=100 messages, one-second page pacing, <=100 pages per provider per command; full server flood wait respected |
| Retry | At most five reconnect attempts per invocation, exponential delay capped at 30 seconds unless Telegram asks for longer; heartbeat during waits |
| Timing | No latency guarantee; actual local receipts recorded; old edit/deletion completeness unknown |
| Retention | Owner configures 1..365 days from earliest observed receipt per message, consistent with provider permission; deletion/restriction may remove sooner |
| Terms | Telegram API terms and content-licensing/AI terms; selected provider's independent access/retention terms must also permit the chosen use |
| Attribution/export | Stable provider alias and source identity retained locally; no redistribution/export of message content implemented |
| Review evidence | Implementation sources checked 7 September 2026 local; owner records their own applicable review date in `.env`; nonsecret current policy stored in journal |

First-party/reference documentation:

- [Telethon changelog](https://docs.telethon.dev/en/stable/misc/changelog.html).
- [Telethon client reference](https://docs.telethon.dev/en/stable/modules/client.html)
  for bounded history, reconnect and catch-up behavior.
- [Telethon update events](https://docs.telethon.dev/en/stable/modules/events.html)
  for deletion limitations: deletion notifications are not guaranteed for all history.
- [Telethon session security](https://docs.telethon.dev/en/stable/concepts/sessions.html).
- [TDLib getting started](https://core.telegram.org/tdlib/getting-started).
- [Telegram API terms](https://core.telegram.org/api/terms), including privacy/basic
  functionality and AI/ML restrictions, and
  [content licensing and AI terms](https://telegram.org/tos/content-licensing).
- [Obtain your own application ID](https://core.telegram.org/api/obtaining_api_id).

This recorder does not display channel messages as a replacement messaging client,
alter read statuses or implement a ghost mode. No public reader/dashboard, sponsored
message display, redistribution or monetization product is implemented. Any later
viewer needs its own review of Telegram's client and sponsored-message requirements.
The API/provider review is not a claim of blanket legal permission. No Telegram-
derived AI/ML training, fine-tuning, model selection, LLM parsing or automatic P1
join is authorized. A future learning experiment needs an independently licensed
dataset and applicable terms review; a premium Telegram subscription is insufficient.

## Run now without account access

Open this existing repository folder in VS Code. Use **Python: Select Interpreter**
and select `venv\Scripts\python.exe`. Open **Terminal > New Terminal**, PowerShell.
Do not create another environment. No routine `PYTHONPATH` is needed.

```powershell
.\venv\Scripts\Activate.ps1
python -m trading_app.services.p2_recorder_selftest
python -m unittest discover -s tests -p "test_p2_*.py" -v
python -m trading_app.services.p2_recorder status
python -m pip check
```

The new selftest must report `P2_RECORDER_OFFLINE_OK`, two revisions before deletion,
zero after deletion, one duplicate, one filtered delivery, one fake reconnect, and
1,000 synthetic benchmark revisions. All connection/training/order flags are false.
It uses temporary files and removes them when finished. The original
`python -m trading_app.services.p2_selftest` remains the smaller scaffold check.

The tests must end in `OK`. Adapter tests use Telethon's real classes with fake
clients; they do not contact Telegram. Without the optional adapter installed those
adapter tests explicitly skip and are **not** evidence of adapter compatibility.
`status` initially reports `NOT_STARTED`; that is expected before a real run.
`pip check` should report `No broken requirements found.`

The optional adapter was installed in this existing venv during implementation.
Only if setup is missing on another checkout/interpreter, install with:

```powershell
python -m pip install --no-cache-dir -e ".[p2]"
```

This also performs the normal editable install. `--no-cache-dir` avoids the pip
wheel-cache permission error encountered here. No dependency upgrade to P1 was
requested. If activation is blocked, use `.\venv\Scripts\python.exe` instead of
`python`; do not change the machine's permanent execution policy.

## Owner-only account setup and exact .env edits

The actual account/channel and retention choice remain private owner inputs.
No identity was inferred from Traders Paradise or FX Trading Vision. Do not paste
API values, phone/account numbers, codes, 2FA, sessions, titles or channel content
into this chat. Code review uses synthetic fixtures only.

1. Obtain your own application API ID/hash through [my.telegram.org](https://my.telegram.org),
   following Telegram's application setup. Use the Telegram app normally to verify
   legitimate membership/access to the desired channel. This recorder never joins.
2. In VS Code, **edit your existing `.env` directly**. Do not copy `.env.example`
   over it: that would replace your broker settings. Append these supported keys:

   ```dotenv
   P2_API_ID=
   P2_API_HASH=
   P2_CHANNELS=
   P2_RETENTION_DAYS=
   P2_TERMS_REVIEWED_ON=
   ```

   Fill only API ID/hash privately. Leave channels, retention and review date
   blank during login/discovery. Those settings belong to message recording,
   not authentication; the CLI no longer requires them prematurely.
3. Protect `.env`, `.secrets/p2/` and `data/p2/` using Windows folder/file
   **Properties > Security > Advanced**. Restrict access to your Windows account
   and required system administrators; avoid shared/cloud-synced folders and
   terminal transcription. Git ignore is not encryption or an ACL. A session file
   gives account access. Use Windows device/disk encryption if available.
   Create the two local folders before applying folder permissions:

   ```powershell
   New-Item -ItemType Directory -Force .secrets\p2, data\p2 | Out-Null
   ```

   Apply permissions in the UI before authentication/recording. The code does not
   silently change your Windows ACLs or claim to encrypt the data itself.
4. Run local authentication and list a bounded set of joined broadcast channels:

   ```powershell
   python -m trading_app.services.p2_recorder login
   python -m trading_app.services.p2_recorder channels --limit 100
   ```

   Phone, code and 2FA use hidden input in your terminal. Expected login result:
   `P2_LOGIN_OK`. Unsupported authentication challenges fail without storing or
   printing the prompt values; use the official app to resolve the account state.
   Channel titles/IDs print **only in your local terminal**. If needed increase
   the dialog scan to `--limit 500`; accounts beyond that bounded selection need
   a later pagination improvement, not a guessed ID.
5. In `.env`, set `P2_CHANNELS` to one JSON mapping using the ID you saw locally:
   `P2_CHANNELS={"gold_provider_1":YOUR_NUMERIC_CHANNEL_ID}`.
   Replace the entire `YOUR_NUMERIC_CHANNEL_ID` token with the negative integer,
   without quotes. This explanatory placeholder is not runnable configuration.
   Use the full Telethon marked ID (normally begins `-100...`), not a TDLib message
   ID, username, invite URL, shortened number or provider brand guess. Keep the
   alias stable. Later mappings must use unique channel IDs and aliases.

Before running history/record, configure the remaining retention/review fields:
the actual chosen storage duration (1..365 days) under the applicable rules and
the date you reviewed those rules. Neither is supplied by Telegram's API setup.
There is no universal Telegram seven-day allowance, and no review date is invented.

The active ICMarkets block and commented Exness block in `.env.example` were both
preserved. P2 ignores their settings and needs no MT5 process. The agent did not
read or edit the owner's `.env` while implementing this recorder.

## First real smoke, history and continuous recording

These commands are implemented but **have not been run against your account**.
After the local setup above:

```powershell
python -m trading_app.services.p2_recorder history --pages 1
python -m trading_app.services.p2_recorder status
python -m trading_app.services.p2_recorder record --history-pages 0 --seconds 60
python -m trading_app.services.p2_recorder status
```

The first command requests at most one 100-message older-history page per provider.
Status should show `STOPPED`, a history cursor and retained-revision counts if the
channel has accessible content. Zero rows can mean an empty/service-only/protected
window; it is not automatically a connection failure. No expected provider count
is invented. The 60-second command also performs a bounded recent-head recovery
scan and rechecks retained content; startup requests may consume the timed window.
In-flight RPCs have a 30-second deadline. A requested flood wait can end the timed
run before reconnecting; it never triggers an early retry.

After inspecting this smoke locally, extend history and start continuous recording:

```powershell
python -m trading_app.services.p2_recorder history --pages 10
python -m trading_app.services.p2_recorder record --history-pages 0
```

The history command resumes the committed older-history cursor. Ten pages means
at most 1,000 returned message/service slots per provider; it is not ten days and
does not assert complete history. Page sizes can be smaller. A final empty response
marks only the accessible endpoint observed then. Re-running does not invent gaps
or reclassify missing message IDs as deletions.

`record` runs in the foreground until **Ctrl+C** or process shutdown. An inactive
chat does not monitor, and closing the terminal stops this program. No scheduled
task, service, VPS or deployment was created. While it runs, open a second VS Code
PowerShell terminal, activate the same venv, then run:

```powershell
python -m trading_app.services.p2_recorder status
```

`CONNECTED_IDLE` means a running process with no new batch in that loop; check the
separate `last_server_roundtrip_at`. Successful remote health checks occur roughly
every 15 seconds plus request/recheck work. `RECORDING` means it persisted a batch.
`RATE_LIMITED`, `DISCONNECTED` and `RECOVERING` are explicit states.
`STALE_PROCESS` means no status heartbeat for more than 60 seconds; `CLOCK_REGRESSION`
means the system clock predates the saved heartbeat. Quiet channels need not post
messages to prove the transport is alive. Check Windows automatic time sync too.

Every start/reconnect scans up to 200 recent accessible slots per channel,
independently of the older-history checkpoint. This is bounded reconciliation,
**not a guarantee that every downtime message or intermediate edit was recovered**.
After a long outage or previously unavailable history, explicitly restart at the
head and page farther back if appropriate:

```powershell
python -m trading_app.services.p2_recorder history --restart-head --pages 10
python -m trading_app.services.p2_recorder history --pages 10
```

`--restart-head` resets only the retrieval cursor; it does not erase observations
or revive redacted messages. Continue without that flag to reach older accessible
history. All re-fetched snapshots are still backfill. The queue holds at most 1,000
allowlisted updates; overflow stops with a visible error instead of silent loss.

## Persistence, privacy and operational limits

- `.secrets/p2/user.session*`: Telethon authentication/DC/update state; secret.
  Entity saving is disabled, but in-memory account metadata and session state
  are not guaranteed to be restricted to the allowlist. Treat the whole directory
  as secret. This application does not download media or archive complete API objects.
- `.secrets/p2/process.lock`: OS-enforced single-writer/session lock, released
  automatically when a process exits. Do not delete a lock to bypass an active process.
- `data/p2/raw/journal.jsonl`: normalized permitted observations, source IDs,
  revision hashes, real receipt provenance, provider bindings, policy, checkpoints
  and privacy metadata. This is a local raw-file spool permitted by the blueprint's
  collector/filesystem boundary, not a replacement for its future PostgreSQL
  decision/order/operational database. No PostgreSQL server is needed for this slice.
- `data/p2/state/status.json`: atomic content-free status/counters. No raw message,
  phone, API hash, login code or session material is printed in status.

Each journal transaction is one newline-terminated JSON record. The recorder
flushes and `fsync`s observations and cursors together before advancing in-memory
state. Restart drops only a torn final line, replays complete commits, rejects
malformed complete records, and compacts the file. An ambiguous filesystem failure
stops the run; replay can accept a complete transaction that actually reached disk.
Durability depends on Windows/filesystem/storage honoring flush and atomic replace;
these tests do not simulate physical power failure or guarantee forensic erasure.
One channel's retained index is held in memory; this is not a high-volume server.

Revision identity uses normalized source/content fields, not receipt mode or the
NEW-versus-EDIT delivery label. Matching history/live deliveries share a revision
but preserve each mode's earliest proven receipt. Different content or edit time
produces another revision, including reverting to old text at a later edit time.
Identical repeated deliveries add no new revision. There is no latest-signal or
execution selection function that could accidentally promote an old snapshot.

Captions, album IDs and reply message IDs are retained. Explicit cross-channel
reply IDs retain their channel namespace; references never trigger extra retrieval
outside the allowlist. Cross-private-user reply references are omitted. Service
messages count for pagination but are not signal content. Unsupported media remains
typed metadata: no attachment download, OCR, LLM fallback or guessed prices.

Explicit deletion notices scrub text/caption and revision hashes for that message
from the active journal, keeping minimal identity/receipt/reason metadata. Protected
or self-destructing messages use `REDACT`, distinct from `DELETE`. Exact retained IDs
are rechecked in rotating batches up to 100/channel per health cycle; inaccessible
IDs are scrubbed as `UNAVAILABLE_OR_DELETED`, not asserted deleted. No numeric-gap
inference is used. A Telegram API may omit past deletions/edits; privacy rechecks and
configured retention reduce, but cannot eliminate, this visibility limitation.

Protection/access loss detected for a configured channel conservatively purges and
blocks all currently configured providers before stopping. Removing a provider from
configuration alone does not erase its existing data. Stop the recorder and use:

```powershell
python -m trading_app.services.p2_recorder purge-provider --provider gold_provider_1
python -m trading_app.services.p2_recorder maintain
```

`purge-provider` removes that alias's retained content and permanently blocks
reingestion in this journal; it needs no Telegram credentials or network. This is
local deletion only, never a Telegram deletion request. `maintain` enforces the
configured retention locally, even without credentials. Retention expires a whole
message based on its earliest observed receipt, including all revisions. Purged
identities cannot be resurrected by replay. Content in copies, backups, filesystem
snapshots, session caches or SSD remanence is outside journal compaction: remove
authorized backups/copies separately when required. Do not make unprotected raw
backups. If privacy cleanup itself fails, stop and repair local storage, then run
`maintain` before resuming. No content expiry occurs while every process is stopped;
run maintenance before reviewing old local records.

If a session leaks, terminate the corresponding session through Telegram's official
**Settings > Devices**, secure the local files and authenticate again. Do not share
or export session strings. This CLI does not implement account management/revocation.

## Common failures and what to do

| Output | Meaning/action |
| --- | --- |
| `P2_CONFIG_INVALID` | Fill the five supported keys locally; ensure JSON integers and unique aliases; never paste values into chat. |
| `P2_ADAPTER_MISSING` or import error | Select the existing venv and install `-e ".[p2]"`; no new venv. |
| `P2_LOGIN_REQUIRED` / `P2_LOGIN_FAILED` | Session is absent, revoked or login failed; authenticate locally, resolve challenges in the official app. |
| `P2_CHANNEL_NOT_ACCESSIBLE_IN_BOUNDED_DIALOG_LIST` | Selected ID is not a joined broadcast in the first 500 dialogs; do not guess, join automatically or bypass access. Existing configured content is purged/blocked conservatively. |
| `P2_CHANNEL_PROTECTED` / `P2_ACCESS_OR_PROTECTION_CHANGED` | Protected/access-restricted content is not retained; recorder stops and purges/blocks configured providers. |
| `P2_PROVIDER_BLOCKED` | Provider was purged; remove it from active config. Re-enabling requires a separately reviewed recovery/change, not deleting tombstones. |
| `P2_PROVIDER_BINDING_CHANGED` / `P2_PROVIDER_ALIAS_REUSED` | Do not silently rename channels/providers and mix historical identities. Restore the original mapping. |
| `RATE_LIMITED` | Program waits for the full requested cooldown with heartbeat; do not evade rate limits. |
| `P2_RECONNECT_LIMIT_REACHED` | Five automatic retries exhausted; repair network/account state, inspect status, then restart. |
| `P2_ALREADY_RUNNING` | Another login/collection/privacy command holds the session lock; stop it first. `status` can run concurrently. |
| `P2_QUEUE_OVERFLOW_RECOVERY_REQUIRED` | Incoming work exceeded the bounded queue; run stopped. Reconcile accessible history and report missing revisions as uncertain. |
| `P2_JOURNAL_CORRUPT` / local failure | Stop, check disk space/permissions and preserve evidence privately. Do not edit cursors to skip data. No traceback containing private values is printed. |
| `STALE_PROCESS` | Process crashed, blocked too long, or was killed; inspect the local process and disk/network before restarting. |

## Verification limits and next step

The test suite covers config, real Telethon type mapping through fake clients,
history pagination, overlap, edits/reverts/deletes, replies/captions, allowlisting,
partial persistence, restart, rate limits/disconnects, storage failures, privacy,
health and locking. Software tests are not strategy evidence and do not establish
real channel access, real deletion delivery, completeness, signal quality, win rate,
ICMarkets execution costs or profitability. See `p2_handoff.md` for exact runs/counts.

Next operator step: privately configure one authorized channel and inspect the
one-page history plus 60-second capture smoke locally. Next implementation after
that evidence: one-provider deterministic parser with synthetic/redacted fixtures,
strict unknown/ambiguous handling, versioned source revisions and no LLM fallback.
Broker bid/ask shadow evaluation follows; approved demo execution is later. No P1
profitability prerequisite, risk amount or signal timeout was introduced.
