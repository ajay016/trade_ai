"""Read-only, bounded broker deal-cost evidence; never an executable fee policy."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation

from trading_app.p2.shadow.quote_capture import CaptureError, LocalMT5Source
from trading_app.p2.storage.journal import utcnow

VERSION = "p2-account-cost-evidence-1.0.0"
MAX_ROWS = 10000
ENTRY = {0: "IN", 1: "OUT", 2: "INOUT", 3: "OUT_BY"}
COST_FIELDS = ("commission", "fee", "swap")


def decimal_text(value, *, positive=False):
    if value is None:
        return None
    try:
        result = Decimal(str(value))
        if not result.is_finite() or (positive and result <= 0):
            raise ValueError
        return str(result)
    except (InvalidOperation, ValueError):
        raise CaptureError("P2_COST_INVALID_DEAL") from None


def summarize(rows):
    """Keep signed cash entries and volume-weighted observations, not fee promises.

    INOUT reversals and OUT_BY exits stay separate; averaging them into a single
    per-side rate or doubling an entry charge would invent a round-trip tariff.
    """
    groups = {}
    for entry in ENTRY.values():
        selected = [row for row in rows if row["entry"] == entry]
        volume = sum((Decimal(row["volume_lots"]) for row in selected), Decimal(0))
        totals = {}
        for field in COST_FIELDS:
            values = [row[field] for row in selected]
            complete = bool(values) and all(value is not None for value in values)
            total = sum((Decimal(value) for value in values), Decimal(0)) if complete else None
            totals[field + "_signed_usd"] = str(total) if total is not None else None
            totals[field + "_missing_rows"] = sum(value is None for value in values)
            # Negative broker cash postings become positive observed debit rates;
            # rebates remain negative and are never clipped away.
            totals[field + "_observed_debit_usd_per_lot"] = (
                str(-total / volume) if total is not None and volume else None)
        groups[entry] = {"deals": len(selected), "volume_lots": str(volume), **totals}
    return {"gold_deals": len(rows), "by_entry": groups,
            "evidence": "OBSERVED_DEAL_FIELDS_ONLY" if rows else "NO_GOLD_DEALS_IN_WINDOW",
            "commission_per_lot_per_side": None, "round_trip_cost_usd": None,
            "account_profitability": "NOT_EVALUATED", "replay_costs_changed": False}


class CostSource(LocalMT5Source):
    allowed_brokers = {'ICMarkets'}  # Existing tariff/deal evidence is broker-specific.
    def connected_identity(self):
        self.check_identity()
        if not getattr(self.module.terminal_info(), "connected", False):
            raise CaptureError("P2_MT5_DISCONNECTED")

    def deals(self, start, end):
        self.connected_identity()
        # All symbols are requested in bounded daily windows so standalone charge
        # rows are detectable. Other instruments and raw identities never persist.
        values = self.module.history_deals_get(start, end)
        received = self.clock()
        self.connected_identity()
        if values is None:
            raise CaptureError("P2_COST_HISTORY_UNAVAILABLE")
        return values, received


def collect(source, days, *, clock=utcnow):
    if type(days) is not int or not 1 <= days <= 31:
        raise CaptureError("P2_COST_DAYS_INVALID")
    end = clock()
    if end.tzinfo is None:
        raise CaptureError("P2_COST_CLOCK_INVALID")
    end = end.astimezone(UTC)
    start = end - timedelta(days=days)
    rows, pages, seen = [], [], {}
    excluded = {"other_symbol_deals": 0, "non_trade_rows": 0, "duplicate_deliveries": 0}
    raw_count = 0
    try:
        source.initialize()
        source.connected_identity()
        spec = source.specification()
        spec["commission_evidence"] = "SEE_DEAL_SUMMARY_NOT_A_VERIFIED_TARIFF"
        cursor = start
        while cursor < end:
            until = min(cursor + timedelta(days=1), end)
            values, received = source.deals(cursor, until)
            raw_count += len(values)
            if raw_count > MAX_ROWS:
                raise CaptureError("P2_COST_ROW_LIMIT_EXCEEDED")
            pages.append({"requested_from": cursor.isoformat(), "requested_to": until.isoformat(),
                          "received_at": received.isoformat(), "returned_rows": len(values)})
            for deal in values:
                ticket = getattr(deal, "ticket", None)
                if type(ticket) is not int or ticket <= 0:
                    raise CaptureError("P2_COST_INVALID_DEAL")
                # Tickets exist only in memory for boundary deduplication. Changed
                # duplicates fail instead of silently discarding a revised charge.
                signature = tuple(getattr(deal, key, None) for key in
                                  ("symbol", "type", "entry", "time_msc", "time", "volume", *COST_FIELDS))
                if ticket in seen:
                    if seen[ticket] != signature:
                        raise CaptureError("P2_COST_DEAL_CHANGED")
                    excluded["duplicate_deliveries"] += 1
                    continue
                seen[ticket] = signature
                if getattr(deal, "type", None) not in (0, 1):
                    excluded["non_trade_rows"] += 1
                    continue
                if getattr(deal, "symbol", None) != "XAUUSD":
                    excluded["other_symbol_deals"] += 1
                    continue
                entry = ENTRY.get(getattr(deal, "entry", None))
                raw_msc = getattr(deal, "time_msc", None)
                raw_seconds = getattr(deal, "time", None)
                source_time = raw_msc if raw_msc else raw_seconds * 1000 if raw_seconds else None
                if entry is None or type(source_time) is not int or source_time <= 0:
                    raise CaptureError("P2_COST_INVALID_DEAL")
                # Preserve reported epoch fields. Quote-history offset conventions
                # are NOT assumed to apply to deal timestamps without verification.
                rows.append({"entry": entry, "side": "BUY" if deal.type == 0 else "SELL",
                             "raw_time_msc": raw_msc, "raw_time_seconds": raw_seconds,
                             "source_time_epoch_rendered_utc": datetime.fromtimestamp(source_time / 1000, UTC).isoformat(),
                             "received_at": received.isoformat(),
                             "volume_lots": decimal_text(getattr(deal, "volume", None), positive=True),
                             **{key: decimal_text(getattr(deal, key, None)) for key in COST_FIELDS}})
                if rows[-1]["volume_lots"] is None:
                    raise CaptureError("P2_COST_INVALID_DEAL")
            cursor = until
        source.connected_identity()
    finally:
        source.close()
    return {"version": VERSION, "collected_at": clock().isoformat(), "days": days,
            "requested_from": start.isoformat(), "requested_to": end.isoformat(),
            "source_clock": "BROKER_REPORTED_EPOCH_UNVERIFIED", "pages": pages,
            "specification": spec, "rows": rows, "excluded": excluded, "summary": summarize(rows),
            "limits": ["BOUNDED_ACCESSIBLE_HISTORY_NOT_COMPLETENESS_PROOF",
                       "NON_TRADE_CHARGES_NOT_ATTRIBUTED", "NO_POSITION_OR_ROUND_TRIP_MATCHING",
                       "ZERO_OBSERVED_FIELDS_DO_NOT_PROVE_ZERO_TOTAL_COST",
                       "CURRENT_DEMO_ACCOUNT_ONLY_NOT_LIVE_TARIFF",
                       "IDENTITY_CHECKED_WITHIN_CAPTURE_NOT_BOUND_ACROSS_RUNS",
                       "NO_SLIPPAGE_SPREAD_OR_FUTURE_COST_ESTIMATE"],
            "orders_enabled": False, "ml_training_performed": False, "execution_eligible": False}
