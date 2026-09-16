"""Bounded broker tick history and descriptive initial-level chronology."""

from collections import Counter
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from itertools import groupby
import json

from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset
from trading_app.p2.shadow.context import measure
from trading_app.p2.shadow.inputs import Quote, fingerprint, number, timestamp
from trading_app.p2.shadow.quote_capture import CaptureError, LocalMT5Source
from trading_app.p2.storage.journal import atomic_json

VERSION = "p2-history-review-1.0.0"
MAX_PAGE_ROWS = 20000
MAX_RUN_ROWS = 250000
MAX_EXTENDED_RUN_ROWS = 1250000


class HistoricalSource(LocalMT5Source):
    # Saved history still labels ICMarkets pages; adaptation is a separate step.
    allowed_brokers = {'ICMarkets'}

    def read_page(self, start, end):
        if not 0 < (end-start).total_seconds() <= 60:
            raise ValueError("P2_HISTORY_PAGE_BOUNDS")
        self.check_identity()
        offset = timedelta()
        if self.source_clock == "icmarkets-server":
            offset = icmarkets_us_dst_history_offset(start)
            if offset != icmarkets_us_dst_history_offset(end-timedelta(microseconds=1)):
                raise ValueError("P2_HISTORY_DST_BOUNDARY")
        raw = self.module.copy_ticks_range(self.settings.broker_symbol, start+offset, end+offset,
                                          self.module.COPY_TICKS_ALL)
        received = self.clock()  # One real batch receipt shared by every returned tick.
        self.check_identity()
        if raw is None:
            raise CaptureError("P2_HISTORY_REQUEST_FAILED")
        if len(raw) > MAX_PAGE_ROWS:
            raise CaptureError("P2_HISTORY_PAGE_LIMIT")
        rows = []
        for item in raw:
            msc, seconds = int(item["time_msc"]), int(item["time"])
            original = datetime.fromtimestamp(msc/1000 if msc else seconds, UTC)
            event = original-offset
            # Preserve out-of-window rows in raw pages for diagnosis; only the
            # exact half-open UTC interval is eligible for derived observations.
            rows.append({"raw_time_msc": msc, "raw_time_seconds": seconds,
                         "original_source_at": original.isoformat(), "event_at": event.isoformat(),
                         "bid": str(item["bid"]), "ask": str(item["ask"]), "flags": int(item["flags"])})
        return {"start": start.isoformat(), "end": end.isoformat(), "received_at": received.isoformat(),
                "source_clock": self.source_clock, "offset_seconds": int(offset.total_seconds()),
                "rows": rows, "provenance": "HISTORICAL_BACKFILL"}


def write_page(path, page):
    atomic_json(path, {"version": VERSION, "page": page, "digest": fingerprint(page)})


def read_page(path):
    if path.stat().st_size > 12_000_000:
        raise ValueError("P2_HISTORY_PAGE_LIMIT")
    stored = json.loads(path.read_text())
    if stored["version"] != VERSION or fingerprint(stored["page"]) != stored["digest"]:
        raise ValueError("P2_HISTORY_HASH_MISMATCH")
    page = stored["page"]
    if len(page["rows"]) > MAX_PAGE_ROWS or page["provenance"] != "HISTORICAL_BACKFILL":
        raise ValueError("P2_HISTORY_PAGE_INVALID")
    return page, stored["digest"]


def pages_for(start, end):
    while start < end:
        following = min(start+timedelta(seconds=60), end)
        yield start, following
        start = following


def load_window(directory, index, start, end):
    quotes, hashes, issues = [], [], Counter()
    duplicates, outside, total = 0, 0, 0
    prior_event = prior_receipt = None
    for page_index, (left, right) in enumerate(pages_for(start, end)):
        page, digest = read_page(directory / f"w{index:02d}-p{page_index:03d}.json")
        hashes.append(digest)
        if (page["start"], page["end"]) != (left.isoformat(), right.isoformat()):
            raise ValueError("P2_HISTORY_WINDOW_MISMATCH")
        if not page["rows"]:
            issues["EMPTY_PAGE"] += 1
        total += len(page["rows"])
        # Longer windows remain bounded independently of total batch size.
        if total > (500000 if (end-start).total_seconds() > 7200 else MAX_RUN_ROWS):
            raise ValueError("P2_HISTORY_RUN_LIMIT")
        for raw in page["rows"]:
            at = timestamp(raw["event_at"])
            if not left <= at < right:
                outside += 1
                continue
            try:
                number(raw["bid"], positive=True)
                number(raw["ask"], positive=True)
                q = Quote(event_at=raw["event_at"], received_at=page["received_at"],
                          bid=raw["bid"], ask=raw["ask"], broker="ICMarkets", symbol="XAUUSD",
                          provenance="HISTORICAL_BACKFILL", tradable=False,
                          reject_entry=False, reject_exit=False, reject_modify=False)
            except ValueError:
                issues["INVALID_QUOTE"] += 1
                continue
            receipt = timestamp(q.received_at)
            if (prior_event and at < prior_event) or (prior_receipt and receipt < prior_receipt):
                issues["REGRESSING_TIME"] += 1
                continue
            if quotes and at == prior_event:
                if (q.bid, q.ask) == (quotes[-1].bid, quotes[-1].ask):
                    duplicates += 1
                    continue
                # Keep both observations; millisecond precision cannot establish
                # their within-timestamp ordering. Never create fake receipt times.
                issues["CONFLICTING_SAME_TIMESTAMP"] += 1
            quotes.append(q)
            prior_event, prior_receipt = at, receipt
    gaps = [(timestamp(b.event_at)-timestamp(a.event_at)).total_seconds() for a,b in zip(quotes, quotes[1:])]
    return quotes, {"page_digests": hashes, "raw_rows": total, "quotes": len(quotes),
                    "duplicate_quotes": duplicates, "out_of_window_rows": outside,
                    "issues": dict(issues), "max_observed_gap_seconds": max(gaps) if gaps else None,
                    "first_event_at": quotes[0].event_at if quotes else None,
                    "last_event_at": quotes[-1].event_at if quotes else None,
                    "coverage": "ACCESSIBLE_BROKER_HISTORY_COMPLETENESS_UNVERIFIED"}


def initial_level_path(quotes, cutoff, parsed):
    """Observed thresholds under the saved INITIAL terms, not a fill/P&L replay.

    No hindsight amendments or assumed entry-stop policy are applied. Price gaps
    may hide intervening touches, so order labels explicitly say OBSERVED.
    """
    result = {"status": "ENTRY_NOT_OBSERVED", "entry_observed_at": None,
              "initial_sl_observed_at": None, "targets": [], "net_pnl": None,
              "terms_basis": "SAVED_INITIAL_SNAPSHOT_EDITS_MAY_BE_MISSING",
              "execution_eligible": False}
    if parsed["entry_kind"] != "PROVIDER_PRICE":
        result["status"] = "ENTRY_KIND_UNSUPPORTED"
        return result
    long = parsed["side"] == "BUY"
    targets = [target for target in parsed["targets"] if target[0] in (1,2)]
    result["targets"] = [{"target": target[0], "observed_at": None, "order_vs_initial_sl": "NOT_OBSERVED"}
                         for target in targets]
    for at, items in groupby(quotes, key=lambda q: timestamp(q.event_at)):
        group = list(items)
        stamp = group[0].event_at
        if at < cutoff:
            continue
        if result["entry_observed_at"] is None:
            if not any(number(parsed["entry_low"]) <= number(q.ask if long else q.bid) <=
                       number(parsed["entry_high"]) for q in group):
                continue
            result["entry_observed_at"] = stamp
            result["entry_same_timestamp_order_unknown"] = len(group) > 1
            result["status"] = "INITIAL_LEVEL_OBSERVATIONS_ONLY"
        exits = [number(q.bid if long else q.ask) for q in group]
        stop = number(parsed["stop_loss"])
        if result["initial_sl_observed_at"] is None and any(p <= stop if long else p >= stop for p in exits):
            result["initial_sl_observed_at"] = stamp
        for target, (_, level) in zip(result["targets"], targets):
            if target["observed_at"] is None and any(p >= number(level) if long else p <= number(level) for p in exits):
                target["observed_at"] = stamp
    stop_time = result["initial_sl_observed_at"]
    for target in result["targets"]:
        target_time = target["observed_at"]
        if target_time:
            target["order_vs_initial_sl"] = ("TARGET_OBSERVED_SL_NOT_OBSERVED" if not stop_time else
                "SAME_TIMESTAMP_UNCERTAIN" if timestamp(target_time) == timestamp(stop_time) else
                "TARGET_OBSERVED_BEFORE_INITIAL_SL" if timestamp(target_time) < timestamp(stop_time) else
                "INITIAL_SL_OBSERVED_BEFORE_TARGET")
        elif stop_time:
            target["order_vs_initial_sl"] = "INITIAL_SL_OBSERVED_TARGET_NOT_OBSERVED"
        if result.get("entry_same_timestamp_order_unknown"):
            if stop_time == result["entry_observed_at"]:
                target["order_vs_initial_sl"] = "ENTRY_AND_SL_SAME_TIMESTAMP_UNCERTAIN"
            elif target_time == result["entry_observed_at"]:
                target["order_vs_initial_sl"] = "ENTRY_AND_TARGET_SAME_TIMESTAMP_UNCERTAIN"
    return result


def historical_context(quotes, cutoff, before_seconds):
    # Mean of distinct recorded quotes per source millisecond is a descriptive
    # statistic invariant to within-timestamp ordering, not a fabricated raw tick
    # or executable price. Never export these aggregates to the trade simulator.
    aggregated = []
    for _, items in groupby(quotes, key=lambda q: timestamp(q.event_at)):
        group = list(items)
        aggregated.append(replace(group[0], bid=str(sum(number(q.bid) for q in group)/len(group)),
                                  ask=str(sum(number(q.ask) for q in group)/len(group))))
    context = measure(aggregated, cutoff, before_seconds, reconstruction=True)
    context["aggregation"] = "DISTINCT_QUOTE_MEAN_PER_SOURCE_MILLISECOND_NOT_EXECUTABLE_PRICES"
    return context


def compare_reference(page, live_quotes):
    by_time = {}
    for row in page["rows"]:
        by_time.setdefault(timestamp(row["event_at"]), []).append(row)
    expected = [q for q in live_quotes if timestamp(page["start"]) <= timestamp(q["event_at"]) < timestamp(page["end"])]
    times = mids = exact = 0
    deltas = Counter()
    for q in expected:
        candidates = by_time.get(timestamp(q["event_at"]), [])
        times += bool(candidates)
        matching_mid = [r for r in candidates if number(q["bid"])+number(q["ask"]) == number(r["bid"])+number(r["ask"])]
        mids += bool(matching_mid)
        exact += any((number(q["bid"]),number(q["ask"])) == (number(r["bid"]),number(r["ask"])) for r in candidates)
        if len(matching_mid) == 1:
            r = matching_mid[0]
            deltas[(str(number(q["bid"])-number(r["bid"])), str(number(q["ask"])-number(r["ask"])))]+=1
    return {"reference_quotes_in_window": len(expected), "matching_source_times": times,
            "matching_midpoints": mids, "matching_bid_ask": exact,
            "time_and_midpoint_reference_match": bool(expected) and times == mids == len(expected),
            "bid_ask_equivalent_in_reference_window": bool(expected) and exact == len(expected),
            "live_minus_history_deltas": [{"bid": b, "ask": a, "count": n} for (b,a),n in sorted(deltas.items())],
            "historical_spread_adjustment_applied": False,
            "interpretation": "ONE_REFERENCE_WINDOW_NOT_HISTORICAL_ACCOUNT_COST_CALIBRATION"}


def review_window(quotes, coverage, cutoff, parsed, before_seconds):
    # Conflicting/regressing ticks can affect extrema and threshold order; retain
    # the raw evidence and coverage instead of manufacturing definitive metrics.
    ambiguous = any(k in coverage["issues"] for k in ("REGRESSING_TIME", "INVALID_QUOTE"))
    return {"coverage": coverage,
            "context": historical_context(quotes, cutoff, before_seconds) if not ambiguous else
                       {"status": "QUOTE_QUALITY_REQUIRES_REVIEW", "metrics": None},
            "initial_level_path": initial_level_path(quotes, cutoff, parsed) if not ambiguous else
                                  {"status": "QUOTE_QUALITY_REQUIRES_REVIEW", "targets": [], "net_pnl": None},
            "execution_eligible": False}
