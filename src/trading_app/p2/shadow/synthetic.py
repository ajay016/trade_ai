"""Wholly invented messages, quotes and costs; NOT ICMarkets measurements."""

from datetime import UTC, datetime, timedelta

from trading_app.p2.schemas import CaptureMode
from trading_app.p2.shadow.inputs import Assumptions, Quote
from trading_app.p2.signals.synthetic import BUY, envelope, observation

NOW = datetime(2026, 9, 9, 12, tzinfo=UTC)


def at(seconds):
    return (NOW + timedelta(seconds=seconds)).isoformat()


def assumptions(**changes):
    return Assumptions(**({"broker": "ICMarkets", "symbol": "XAUUSD", "evidence": "SYNTHETIC",
        "valid_from": at(-60), "valid_until": at(3600), "contract_size": "100",
        "lots_per_allocation": "0.01", "volume_min": "0.01", "volume_max": "100",
        "volume_step": "0.01", "commission_per_lot_per_side": "3.5", "adverse_slippage": "0.1",
        "stops_distance": "0.1", "freeze_distance": "0.1", "max_spread": "2",
        "max_combined_risk_usd": "100", "max_signal_age_seconds": "30",
        "max_quote_age_seconds": "2", "max_quote_gap_seconds": "5", "latency_seconds": "0"} | changes))


def quote(seconds, bid, ask, **changes):
    return Quote(**({"event_at": at(seconds), "received_at": at(seconds), "bid": str(bid), "ask": str(ask),
                   "broker": "ICMarkets", "symbol": "XAUUSD", "provenance": "SYNTHETIC", "tradable": True,
                   "reject_entry": False, "reject_exit": False, "reject_modify": False} | changes))


def message(mid=1, seconds=0, body=None, reply=None, **changes):
    return observation(**(dict(message_id=mid, text=envelope(BUY) if body is None else body,
                       observed_at=NOW + timedelta(seconds=seconds), published_at=NOW + timedelta(seconds=seconds),
                       capture_mode=CaptureMode.LIVE, delivery_context="TIMELINESS_UNVERIFIED",
                       reply_to_message_id=reply) | changes))


def two_target_quotes():
    return [quote(1, 3000, 3001), quote(2, 3010, 3011), quote(3, 3011, 3012), quote(4, 3020, 3021)]
