# Protection amendment timing · Local PC · 8.6g / 8.8c

When the channel sends full trade details after an initial entry, each open allocation can need an SL/TP update. This report measures where time passed between observing the details and confirming each update. It reads the retained account journals and ledgers. It can run while the workers are active.

## Run from the trade_ai project directory

```powershell
.\venv\Scripts\python.exe -m trading_app.services.p2_amendment_latency --start 2026-11-17 --end 2026-11-19
```

Both dates select UTC observation dates inclusively. Use `--root PATH` for another workspace collection, or repeat `--workspace PATH` to select specific account directories. Success prints JSON on standard output. If the command cannot find journals, check the project directory and source path. An empty date range in valid journals yields zero batches. A live read sees complete journal transactions and individually saved ledgers. A later snapshot can contain more evidence.

## Measurement on November 19

Seven local account journals were present. Two had no detail ledger. Two stored details across all dates had no matching retained revision and could not be assigned to a sample. Within November 17–19, 20 matched live account batches contained 38 prepared allocations.

| Recorded outcome | TP1 | TP2 |
| --- | ---: | ---: |
| Confirmed | 15 | 13 |
| Expired | 3 | 4 |
| Stale quote | 1 | 0 |
| No allocation outcome recorded | 1 | 1 |

Both missing outcomes belonged to one batch with a recorded aggregate margin limit. The report counts a batch reason once, separately from the outcomes on its legs. Signals rejected before a batch was saved are outside these figures.

| Measured stage | Observations | Median | 95th percentile |
| --- | ---: | ---: | ---: |
| Observation to prepared batch | 20 | 3.204 s | 5.162 s |
| Prepared to TP1 native intent | 19 | 2.212 s | 4.558 s |
| Prepared to TP2 native intent | 13 | 2.849 s | 4.131 s |
| TP1 intent to confirmation | 15 | 0.819 s | 1.416 s |
| TP2 intent to confirmation | 13 | 0.769 s | 2.126 s |

Time before the native intent accounts for several seconds. The original timestamps cannot identify a specific slow check. Intent to confirmation includes work on the PC, transmission and evidence checks. Percentiles use nearest rank per metric. Each metric has its own denominator, and the medians do not add up to an end-to-end percentile. Missing or chronologically invalid durations are counted as unavailable. Negative time remaining at confirmation represents a late confirmation.

The busiest observed 15 minutes began November 17 at 18:45 UTC with ten distinct channel messages and zero prepared amendment batches. Among intervals containing an amendment, the busiest began November 18 at 15:15 UTC with seven distinct messages and two account batches. All four allocations in that interval had recorded confirmations. Neither peak establishes a Windows server's account capacity. The report deduplicates the same channel message across account workers within each clock quarter hour.

## Next observation

On their next normal load, updated workers record time to enter the details handler, the initial guard and reconciliation, resolving the allocations, the checked snapshot, constructing the amendment operations and each allocation's preview. The stage durations use a monotonic clock. Observation to handler and ledger milestones use UTC timestamps. Preview time is part of the prepared-to-intent interval. The timing fields travel with existing ledger writes. Historical batches remain readable. Failures before the batch is saved have no stage record.

After naturally occurring amendments, repeat the report for the new dates. Positive sample counts for the new stages show that the updated worker recorded them. Compare preparations with the remaining time at each confirmation before selecting a change. Production server capacity additionally requires sustained host resource measurements at the intended concurrency.

## Regression commands

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_amendment_latency.py
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_message_evidence_audit.py
.\venv\Scripts\python.exe -m unittest discover -s tests -p "test_p2_provisional*.py"
.\venv\Scripts\python.exe -m unittest discover -s tests -p test_p2_management_unsent_stream.py
```

The first two suites check the report joins, sample counts and time arithmetic. The last two use simulated accounts to exercise the actual controller through paired updates, partial success, stale quotes, expiry and subsequent signals.

On November 19 all 67 tests passed (4 timing, 15 evidence, 37 provisional entry and 11 controller stream). The stream suite ran with local Windows asyncio loopback access. An initial regression changed the contents of a frozen allocation record during measurement. The final implementation stores preview timings separately, preserving the existing exact-match check for both allocations. The workers were not reloaded for this measurement.
