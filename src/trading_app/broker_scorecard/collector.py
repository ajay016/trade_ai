"""Broker scorecard collection service."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone

from trading_app.mt5_gateway.interface import MT5MarketDataGateway
from trading_app.schemas import BrokerScorecardRow, SpreadObservation


class BrokerScorecardCollector:
    """Collect read-only broker measurements through an injected gateway."""

    def __init__(
        self,
        gateway: MT5MarketDataGateway,
        broker_name: str,
        broker_server: str,
        account_type: str = "demo",
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if account_type.lower() != "demo":
            raise ValueError("initial broker scorecard collection is demo-only")
        self._gateway = gateway
        self._broker_name = broker_name
        self._broker_server = broker_server
        self._account_type = account_type
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def collect(self, broker_symbol: str) -> BrokerScorecardRow:
        specification = self._gateway.get_symbol_specification(broker_symbol)
        tick = self._gateway.get_latest_tick(broker_symbol)
        spread = SpreadObservation.from_tick(tick, specification)
        return BrokerScorecardRow(
            broker_name=self._broker_name,
            account_type=self._account_type,
            broker_server=self._broker_server,
            collected_at=self._clock(),
            specification=specification,
            spread=spread,
        )
