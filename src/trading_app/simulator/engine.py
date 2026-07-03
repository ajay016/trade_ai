"""Deterministic offline event-driven replay for one XAUUSD trade plan."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR

from trading_app.schemas import HistoricalMarketTick, SymbolSpecification
from trading_app.simulator.loader import ReplayDataset
from trading_app.simulator.models import (
    ExitReason,
    SimulationCosts,
    SimulationResult,
    SimulationStatus,
    TradePlan,
    TradeSide,
)


def simulate_trade(
    dataset: ReplayDataset,
    plan: TradePlan,
    costs: SimulationCosts = SimulationCosts(),
) -> SimulationResult:
    """Replay one offline plan through quotes in timestamp order."""

    specification = dataset.specification
    ticks = dataset.ticks
    _validate_plan(dataset, plan)
    eligible_time = plan.signal_time + timedelta(milliseconds=plan.latency_ms)
    slippage_price = costs.slippage_points * specification.point

    entry_tick: HistoricalMarketTick | None = None
    entry_price: Decimal | None = None
    stop_price: Decimal | None = None
    target_price: Decimal | None = None
    mfe = Decimal("0")
    mae = Decimal("0")
    previous: HistoricalMarketTick | None = None

    for index, tick in enumerate(ticks, 1):
        gap = _gap_seconds(previous, tick)
        if gap is not None and gap > costs.max_quote_gap_seconds:
            gap_blocks_entry = (
                entry_tick is None
                and previous is not None
                and previous.event_time < eligible_time <= tick.event_time
            )
            if entry_tick is not None or gap_blocks_entry:
                return _censored_result(
                    plan,
                    ticks_processed=index,
                    entry_tick=entry_tick,
                    entry_price=entry_price,
                    stop_price=stop_price,
                    target_price=target_price,
                    observed_gap=gap,
                )

        if entry_tick is None and tick.event_time >= eligible_time:
            entry_tick = tick
            entry_price = _entry_price(tick, plan.side, slippage_price, specification.tick_size)
            stop_price, target_price = _barriers(entry_price, plan, specification.tick_size)

        if entry_tick is not None:
            assert entry_price is not None
            assert stop_price is not None
            assert target_price is not None
            executable = tick.bid if plan.side == TradeSide.LONG else tick.ask
            excursion = (
                executable - entry_price
                if plan.side == TradeSide.LONG
                else entry_price - executable
            )
            mfe = max(mfe, excursion)
            mae = min(mae, excursion)
            reason = _exit_reason(
                side=plan.side,
                executable_price=executable,
                stop_price=stop_price,
                target_price=target_price,
            )
            if reason is not None:
                exit_price = _exit_price(
                    tick,
                    plan.side,
                    slippage_price,
                    specification.tick_size,
                )
                return _completed_result(
                    plan=plan,
                    costs=costs,
                    specification=specification,
                    entry_tick=entry_tick,
                    exit_tick=tick,
                    entry_price=entry_price,
                    exit_price=exit_price,
                    stop_price=stop_price,
                    target_price=target_price,
                    exit_reason=reason,
                    ticks_processed=index,
                    mfe=mfe,
                    mae=mae,
                )
        previous = tick

    if entry_tick is None:
        return SimulationResult(
            simulation_id=plan.simulation_id,
            source_run_id=plan.source_run_id,
            status=SimulationStatus.NO_FILL,
            exit_reason=ExitReason.NO_QUOTE_AFTER_LATENCY,
            side=plan.side,
            signal_time=plan.signal_time,
            volume=plan.volume,
            ticks_processed=len(ticks),
        )

    last_tick = ticks[-1]
    assert entry_price is not None
    assert stop_price is not None
    assert target_price is not None
    exit_price = _exit_price(last_tick, plan.side, slippage_price, specification.tick_size)
    return _completed_result(
        plan=plan,
        costs=costs,
        specification=specification,
        entry_tick=entry_tick,
        exit_tick=last_tick,
        entry_price=entry_price,
        exit_price=exit_price,
        stop_price=stop_price,
        target_price=target_price,
        exit_reason=ExitReason.END_OF_DATA,
        ticks_processed=len(ticks),
        mfe=mfe,
        mae=mae,
    )


def _validate_plan(dataset: ReplayDataset, plan: TradePlan) -> None:
    specification = dataset.specification
    if plan.source_run_id != dataset.source_run_id:
        raise ValueError("trade plan source_run_id does not match replay dataset")
    if not specification.trade_enabled:
        raise ValueError("broker symbol was not trade-enabled when history was collected")
    if not specification.volume_min <= plan.volume <= specification.volume_max:
        raise ValueError("trade plan volume is outside broker minimum/maximum")
    if plan.volume % specification.volume_step != 0:
        raise ValueError("trade plan volume is not aligned to broker volume_step")
    minimum_stop_distance = specification.stops_level_points * specification.point
    if plan.stop_distance < minimum_stop_distance:
        raise ValueError("trade plan stop_distance is below broker stops level")
    if plan.stop_distance % specification.tick_size != 0:
        raise ValueError("trade plan stop_distance is not aligned to tick_size")
    if plan.target_distance % specification.tick_size != 0:
        raise ValueError("trade plan target_distance is not aligned to tick_size")


def _barriers(
    entry_price: Decimal,
    plan: TradePlan,
    tick_size: Decimal,
) -> tuple[Decimal, Decimal]:
    if plan.side == TradeSide.LONG:
        stop = entry_price - plan.stop_distance
        target = entry_price + plan.target_distance
    else:
        stop = entry_price + plan.stop_distance
        target = entry_price - plan.target_distance
    return _nearest_step(stop, tick_size), _nearest_step(target, tick_size)


def _entry_price(
    tick: HistoricalMarketTick,
    side: TradeSide,
    slippage: Decimal,
    tick_size: Decimal,
) -> Decimal:
    if side == TradeSide.LONG:
        return _ceil_step(tick.ask + slippage, tick_size)
    return _floor_step(tick.bid - slippage, tick_size)


def _exit_price(
    tick: HistoricalMarketTick,
    side: TradeSide,
    slippage: Decimal,
    tick_size: Decimal,
) -> Decimal:
    if side == TradeSide.LONG:
        return _floor_step(tick.bid - slippage, tick_size)
    return _ceil_step(tick.ask + slippage, tick_size)


def _exit_reason(
    *,
    side: TradeSide,
    executable_price: Decimal,
    stop_price: Decimal,
    target_price: Decimal,
) -> ExitReason | None:
    if side == TradeSide.LONG:
        if executable_price <= stop_price:
            return ExitReason.STOP
        if executable_price >= target_price:
            return ExitReason.TARGET
    else:
        if executable_price >= stop_price:
            return ExitReason.STOP
        if executable_price <= target_price:
            return ExitReason.TARGET
    return None


def _completed_result(
    *,
    plan: TradePlan,
    costs: SimulationCosts,
    specification: SymbolSpecification,
    entry_tick: HistoricalMarketTick,
    exit_tick: HistoricalMarketTick,
    entry_price: Decimal,
    exit_price: Decimal,
    stop_price: Decimal,
    target_price: Decimal,
    exit_reason: ExitReason,
    ticks_processed: int,
    mfe: Decimal,
    mae: Decimal,
) -> SimulationResult:
    price_change = (
        exit_price - entry_price
        if plan.side == TradeSide.LONG
        else entry_price - exit_price
    )
    gross_pnl = price_change / specification.tick_size * specification.tick_value * plan.volume
    commission = costs.commission_per_lot_per_side * plan.volume * Decimal("2")
    return SimulationResult(
        simulation_id=plan.simulation_id,
        source_run_id=plan.source_run_id,
        status=SimulationStatus.COMPLETED,
        exit_reason=exit_reason,
        side=plan.side,
        signal_time=plan.signal_time,
        volume=plan.volume,
        ticks_processed=ticks_processed,
        entry_time=entry_tick.event_time,
        exit_time=exit_tick.event_time,
        entry_price=entry_price,
        exit_price=exit_price,
        stop_price=stop_price,
        target_price=target_price,
        entry_spread_price=entry_tick.spread,
        actual_entry_latency_ms=int(
            (entry_tick.event_time - plan.signal_time).total_seconds() * 1000
        ),
        gross_pnl=gross_pnl,
        commission=commission,
        net_pnl=gross_pnl - commission,
        mfe_price=mfe,
        mae_price=mae,
    )


def _censored_result(
    plan: TradePlan,
    *,
    ticks_processed: int,
    entry_tick: HistoricalMarketTick | None,
    entry_price: Decimal | None,
    stop_price: Decimal | None,
    target_price: Decimal | None,
    observed_gap: Decimal,
) -> SimulationResult:
    return SimulationResult(
        simulation_id=plan.simulation_id,
        source_run_id=plan.source_run_id,
        status=SimulationStatus.CENSORED,
        exit_reason=ExitReason.DATA_GAP,
        side=plan.side,
        signal_time=plan.signal_time,
        volume=plan.volume,
        ticks_processed=ticks_processed,
        entry_time=entry_tick.event_time if entry_tick else None,
        entry_price=entry_price,
        stop_price=stop_price,
        target_price=target_price,
        entry_spread_price=entry_tick.spread if entry_tick else None,
        actual_entry_latency_ms=(
            int((entry_tick.event_time - plan.signal_time).total_seconds() * 1000)
            if entry_tick
            else None
        ),
        observed_gap_seconds=observed_gap,
    )


def _gap_seconds(
    previous: HistoricalMarketTick | None,
    current: HistoricalMarketTick,
) -> Decimal | None:
    if previous is None:
        return None
    return Decimal(str((current.event_time - previous.event_time).total_seconds()))


def _nearest_step(value: Decimal, step: Decimal) -> Decimal:
    return (value / step).to_integral_value() * step


def _ceil_step(value: Decimal, step: Decimal) -> Decimal:
    return (value / step).to_integral_value(rounding=ROUND_CEILING) * step


def _floor_step(value: Decimal, step: Decimal) -> Decimal:
    return (value / step).to_integral_value(rounding=ROUND_FLOOR) * step
