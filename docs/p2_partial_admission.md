# Verified partial groups and consecutive entries

An older slippage rule left one confirmed allocation open and the second provably
unsent. Concurrent entry nevertheless rejected OPEN_PARTIAL as unresolved. This
was an incorrect state classification; no parser or quote failure was involved.

`verified_unsent_partial` now requires the recognized durable completion reason,
exactly one FILLED first allocation, explicit unsent allocation 2, exactly one
matching native attempt and current confirmed protection/ownership. Such a group
can proceed to normal admission. Native reservations still count its group slot,
risk and margin. A hidden second attempt, missing protection, missing skip proof
or unknown outcome still blocks. Nothing backfills the old second allocation.

The observed account already had two active groups, equal to its saved limit of
two. The corrected code would reject a third group for capacity. This fix does not
raise that limit or claim the observed signal would have executed.

## Verify

```powershell
python -m unittest discover -s tests -p "test_p2_partial_admission.py" -v
python -m unittest discover -s tests -p "test_p2_slippage_continuation.py" -v
```

Success is OK. Tests cover legacy and quote-rejection partials, restart, EXTRA,
consecutive signals, group-cap rejection, correct close targeting, resumed capacity
and uncertain/native-second-attempt cases. No real orders or restart are performed.

Code changes require an owner-controlled restart; see
[p2_project_start_commands.md](p2_project_start_commands.md). Risk/approval files
are unchanged. This is Phase 2.3e/f maintenance, not operational acceptance.
The separate deleted-source binding issue remains unresolved, including the
observed later basket SL instruction. A healthy heartbeat does not prove all
instructions executed. Private incident details remain under data/p2/reports.

Verification: 132 regression tests passed; after the final explicit native-status
guard, all five focused tests passed. Logs remain in data/p2.
