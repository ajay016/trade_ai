"""O1b: count the M15 prior-day sequence, without reading a single outcome."""

import json
from collections import Counter
from datetime import timedelta
from itertools import groupby
from pathlib import Path

from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset as offset
from trading_app.research.session_resampling import (
    _bucket_utc,
    _expected_active_interval,
    _local_bucket,
)

from .artifacts import _contained, read_metadata
from .chart_dataset import file_hash, iter_bars
from .chart_features import FrameAggregator, utc
from .strategy_shapes import Side

SESSION = Path("data/normalized/mt5/xauusd/session_bar_history/icmarkets-xauusd-session-h4-d1-two-year-01")
NATIVE = Path("data/research/xauusd/native_bar_audits/icmarkets-native-h4-d1-20260622-26-01.json")
D1_HASH = "b0145fb1364d6c2697be63b4f85c80af2b1f968ba528b222bad84a54fceb19b9"
AUDIT_HASH = "646c478ff9d1a31f004b2adacdb48b182c679ffb970d7054abbab7920457b6a7"
STAGES = ("sweep", "swing", "break", "gap", "touch", "engulf")
MINUTE = timedelta(minutes=1)


def daily_reference(root):
    """Older D1 is a cross-check only. Its four native matches are not 489 matches."""
    folder = _contained(root, root / SESSION)
    manifest, digest, _ = read_metadata(_contained(folder, folder / "manifest.json"))
    audit, native_hash, _ = read_metadata(_contained(root, root / NATIVE))
    if digest != D1_HASH or native_hash != AUDIT_HASH:
        raise ValueError("changed broker-day evidence")
    path = _contained(folder, folder / "bars_d1.jsonl")
    if (file_hash(path) != manifest["files"]["D1"]["sha256"]
            or file_hash(_contained(folder, folder / "request.json")) != manifest["request_sha256"]):
        raise ValueError("session file mismatch")
    expected = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        start = utc(row["start_time"])
        if start in expected or not row["complete"] or row["timeframe"] != "D1":
            raise ValueError("bad daily comparison row")
        expected[start] = (row["source_m1_count"], *(float(row[k]) for k in
                                                    ("open", "high", "low", "close")))
    native = next(v for v in audit["comparisons"] if v["timeframe"] == "D1")
    if len(expected) != 489 or native["state"] != "OK" or len(native["matches"]) != 4:
        raise ValueError("incomplete session evidence")
    return expected, {utc(x["start_time"]) for x in native["matches"]}


def prior_weekday(day):
    # No jump across an unobserved weekday: it might be an outage, not a holiday.
    return day - timedelta(days=3 if day.weekday() == 0 else 1)


def verify_day(bucket, minutes, reference):
    """Same 01:00 start and five-minute tolerance as the D1 session builder."""
    first, last = minutes[0], minutes[-1]
    start = _bucket_utc(bucket, first.start, offset)
    a, b = _expected_active_interval(bucket, "D1")
    a, b = start + (a - bucket), start + (b - bucket)
    if (not a <= first.start <= a + 5 * MINUTE or not b - 5 * MINUTE <= last.end <= b
            or not 0 <= (b - a) // MINUTE - len(minutes) <= 5):
        return "incomplete", None
    if start not in reference:
        return "no_accepted_reference", None
    actual = (len(minutes), first.open, max(m.high for m in minutes),
              min(m.low for m in minutes), last.close)
    if actual != reference[start]:
        return "daily_mismatch", None
    return "verified", start


def engulfs(prev, bar, sign):
    return (sign * (prev.open - prev.close) > 0 and sign * (bar.close - bar.open) > 0
            and sign * (bar.open - prev.close) <= 0 and sign * (bar.close - prev.open) >= 0)


def last_peak(values):
    """Only strict peaks with two already closed neighbors on either side."""
    for i in range(len(values) - 3, 1, -1):
        if values[i] > max(values[i-2:i] + values[i+1:i+3]):
            return values[i]
    return None


def sequence(bars, level, sign):
    """One path per broker day and side; each timestamp is a candle CLOSE."""
    side = Side(sign)
    low, high = side.low, side.high
    level *= sign
    marks, past = {}, []
    for i, bar in enumerate(bars):
        if i and bars[i-1].end != bar.start:
            if marks:
                break
            past.clear()
        close = sign * bar.close
        stamp = int(bar.end.timestamp())
        if not marks:
            if not low(bar) < level < close:
                past.append(high(bar))
                continue
            marks["sweep"] = stamp
            peak = last_peak(past[-12:])
            if peak is None:
                break
            marks["swing"] = stamp
            deadline = i + 8
        elif i > deadline or close < level:
            break
        elif "break" not in marks:
            if sign * bars[i-1].close <= peak < close and close > sign * bar.open:
                marks["break"] = stamp
                lower = high(bars[i-1])
                deadline = i + 1
        elif "gap" not in marks:
            upper = low(bar)
            if upper <= lower:
                break
            marks["gap"] = stamp
            deadline = i + 8
        else:
            if close < lower:
                break
            if low(bar) <= upper and high(bar) >= lower:
                marks.setdefault("touch", stamp)
            if "touch" in marks and engulfs(bars[i-1], bar, sign):
                marks["engulf"] = stamp
                break
    return marks


def scan(minutes, reference, native, validation_times):
    verified, checks, blocked, records = {}, {}, {}, []
    native_matches, total, usable = 0, 0, 0
    for bucket, group in groupby(minutes, lambda m: _local_bucket(m.start, "D1", offset)):
        rows = list(group)
        total += len(rows)
        day = bucket.date()
        if day.weekday() >= 5:
            blocked[str(day)] = "weekend"
            continue
        # Decide today's eligibility before assessing today's completeness.
        prior = prior_weekday(day)
        if prior in verified:
            usable += 1
            high, low = verified[prior]
            frame = FrameAggregator(15)
            bars = [bar for m in rows if (bar := frame.push(m)) is not None]
            for side, sign, level in (("LONG", 1, low), ("SHORT", -1, high)):
                marks = sequence(bars, level, sign)
                if marks:
                    records.append(dict(day=str(day), prior=str(prior), side=side, **marks))
        else:
            blocked[str(day)] = checks.get(str(prior), "missing_prior_weekday")
        status, start = verify_day(bucket, rows, reference)
        checks[str(day)] = status
        if start is not None:
            verified[day] = max(m.high for m in rows), min(m.low for m in rows)
            native_matches += start in native

    def counts(side, later):
        return {stage: sum(stage in r and (not later or r[stage] in validation_times)
                           for r in records if r["side"] == side) for stage in STAGES}

    full = {s: counts(s, False) for s in ("LONG", "SHORT")}
    later = {s: counts(s, True) for s in full}
    times = [r["engulf"] for r in records if r.get("engulf") in validation_times]
    weeks = len({(t // 86400 + 3) // 7 for t in times})
    enough = len(times) >= 100 and min(v["engulf"] for v in later.values()) >= 30 and weeks >= 12
    return dict(source_minutes=total, checked_days=dict(Counter(checks.values())),
                usable_days=usable, blocked_days=dict(Counter(blocked.values())),
                native_audit_overlap=native_matches, full=full, validation_at_stage=later,
                validation_weeks=weeks, outcomes_opened=False, ml_training_performed=False,
                decision=("PLAN_MATCHED_COMPARISON" if enough else
                          "INSUFFICIENT_CAPACITY" if usable else "BLOCKED_DAILY_LEVELS")), dict(
                              daily_checks=checks, excluded_decision_dates=blocked, events=records)


def feasibility(root, protocol, chunks, validation_times):
    reference, native = daily_reference(root)
    minutes = iter_bars(chunks, utc(protocol["specification"]["cutoff_exclusive"]))
    summary, audit = scan(minutes, reference, native, validation_times)
    if summary["source_minutes"] != protocol["binding"]["capacity_counts"]["m1_timestamps"]:
        raise ValueError("M1 count mismatch")
    return summary, audit
