# P2 version 2 causal inputs and finite sample assessment

24 September 2026 (Dhaka). Built and measured offline on the saved independent
Exness archive. **Result: NOT_READY under the predeclared sample requirements.**
This closes this version's preparation attempt; it does not fail the Telegram
strategy, pause demo execution, or justify another automatic model/data search.

## What changed and why

The owner requested the next implementation after v1's training dates had no
returned ticks. `docs/p2_ml_protocol_v2.json` is a separate registered version;
v1 and its registration remain unchanged. Dates were chosen from returned calendar
coverage before feature/candidate/outcome generation:

| Split | UTC interval (end exclusive) | Required resolved decisions |
|---|---|---:|
| Train | 19 June–29 July 2026 | 300 |
| Validation | 29 July–12 August 2026 | 100 |
| Test | 12 August–23 September 2026 | 185 |

The 30-test-market-date minimum, two-family/12-fit ceiling, cost requirements and
promotion rules were retained. No new download, lower sample floor, altered live
entry rule or Telegram/P1 training join was introduced. These are this experiment's
predeclared requirements, not universal claims about how much data all ML needs.

The builder creates causal **inputs and original-episode candidates**, not a
completed labeled training dataset. It stops short of expensive paired-position
replay/model work when even the candidate upper bounds cannot meet the requirements.

## Actual result

All 21,214,949 saved ticks were read with page-hash/shape/count/window validation.
The build produced 93,054 minute records, of which 68,941 have causal features.
Invalid bars, warmup, no-action minutes and overlapping candidates are retained
with reasons rather than disappearing from the denominator.

| Split | Minute records | Feature records | Original candidates | Required |
|---|---:|---:|---:|---:|
| Train | 38,101 | 28,599 | **248** | 300 |
| Validation | 13,778 | 9,748 | **91** | 100 |
| Test | 41,175 | 30,594 | **267** | 185 |

There are 29/12/32 UTC dates with feature rows respectively. A date with a feature
row is not proof of full-day coverage. There are 2,340 invalid-bar rows across
splits; quality-reason counts may overlap and must not be added as unique rows.

One original candidate can generate at most one hold/replace decision. Many may
produce none: no eligible opposite setup, closed position, invalid fill/cost/path,
or broker constraints. Therefore 248 and 91 are **upper bounds**, already below
300 and 100. Test has enough original candidates only in this optimistic sense;
it has not passed resolved-sample, censoring, cost or trading-outcome checks.

Conclusion: this version cannot pass the frozen training/validation sample checks.
No labels, branch P&L, winners/losers, model fits or orders were generated. No final
test trade outcomes were opened; none have been constructed. This finding saves
the model budget and does not alter the earlier Telegram-signal replay findings.

## Important functions and chronology

- `p2/causal_inputs.py: minute_bars()` forms half-open UTC M1 bid bars from aligned
  pages without sorting, filling gaps or fabricating sub-millisecond order. Invalid
  prices, gaps above five seconds, uncovered minute edges or ambiguous last-tick
  closing prices invalidate a bar. Internal same-time conflicts remain flagged;
  unordered interior quotes do not change high/low. Future path replay would still
  apply the stricter trajectory-ambiguity checks.
- `FeatureStream.push()` uses only completed valid bars. Missing/invalid minutes
  and split changes reset lookback. A 60-minute return needs 61 closes, explicitly
  clarified in v2. ATR uses the last 14 true ranges; a breakout compares current
  close against the previous 20 bars, excluding the current bar from the threshold.
- Features are 1/5/15/60-minute mid returns, ATR, ATR/mid, spread/ATR, breakout
  distance/ATR and UTC time sine/cosine. Position-dependent fields and labels are
  null, never invented zeros. All rows preserve actual source retrieval time apart
  from reconstructed event-time availability; these are not live receipts.
- Candidate scheduling keeps original episodes at least 120 minutes apart,
  regardless of whether later replay would fill/close them. Split-start embargo
  and split-end horizon checks exclude boundary overlap. Candidates are not orders.
- `source_bars()` verifies each exact byte buffer before decoding its tick array.
  `build()` binds protocol/source digests, writes each split separately and publishes
  the completion manifest last. `inspect()` verifies output/protocol/source-manifest
  bindings without inspecting any trade outcome. Repeated build reuses a verified
  complete artifact; a partial or changed build requires review instead of reset.
- `services/p2_causal_inputs.py` exposes offline build/inspect and records content-free
  file/line error diagnostics. It has no MT5 connection, training or order operation.

## Commands and expected output

Open the repository in VS Code and select `venv\Scripts\python.exe`. Use the
existing activated PowerShell terminal; otherwise activate it once with
`.\venv\Scripts\Activate.ps1`.

**Already run successfully; no need to repeat build or tests:**

```powershell
python -m trading_app.services.p2_causal_inputs build
python -m unittest discover -s tests -p "test_p2_causal_inputs.py" -q
```

**Optional safe offline inspection, already verified this turn:**

```powershell
python -m trading_app.services.p2_causal_inputs inspect
```

Expected exit 0 with NOT_READY, 248/91/267 original candidates, zero labels/fits/orders
and explicit training/validation upper-bound shortfalls. NOT_READY is a completed
research assessment, not a process error. Do not rerun the history download.

Saved ignored directory: `data/p2/research/hold_replace_v2/` containing
`protocol.json`, `manifest.json`, and `train.inputs.jsonl.gz`,
`validation.inputs.jsonl.gz`, `test.inputs.jsonl.gz`.

`P2_INPUT_SOURCE_HASH_MISMATCH` or output-hash mismatch means corruption or changed
source files; investigate rather than training from them. Binding mismatch means
the saved source/plan differs. `P2_INPUT_PARTIAL_BUILD_REQUIRES_REVIEW` prevents
using interrupted output as complete data. Diagnostics: `data/p2/logs/`.

No dependency or `.env` edits; both ICMarkets and commented Exness example blocks
remain unchanged. Demo startup/status/stop and optional report-watcher commands:
[p2_demo_acceptance.md](p2_demo_acceptance.md). No controller restart is required.

## Verification actually performed

15 focused tests passed in 0.775 seconds. They cover causal prefix invariance,
ATR/returns, independent BUY/SELL comparisons, equality at a threshold, gap/reset,
split purging/embargo, nonoverlap, missing labels, ambiguity, nonfinite prices,
immutable v1/protocol binding, source/output corruption and actual temporary-file
build/reuse. A full execution suite was not rerun; execution code was untouched.

The real build and offline inspection both completed. Independently opened all
93,054 saved rows, reconciled per-split counts, confirmed every label and position
field is null, and verified candidate spacing. This is software/data evidence,
not strategy efficacy or a claim that every possible model would fail.

## Next and remaining plan

Close ML v2 preparation NOT_READY now; no automatic extra download, lower sample
minimum, shorter holding horizon, revised split, additional family or model fit.
Do not spend another implementation constructing full labels solely to discover
the same already-proven sample shortfall.

The next project work returns to **Phase 2 actual demo observation/reconciliation
and its scheduled acceptance/P1 findings review**. It does not require successful
ML. Any later ML attempt needs a specifically agreed change in data or hypothesis,
with a new bounded plan before outcome inspection; it is not the default next task.
Phases 4–6 remain conditional and unstarted. After operational acceptance, Phase 7
hosting can proceed independently; then Phase 8 isolated two-user demo and Phase 9
explicit real-money release. P1 remains untouched, with its saved Phase 1.3
supervision then 1.4 assembly/quality steps preserved.
