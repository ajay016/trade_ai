"""Explicitly approved, single demo pair. Only this module submits P3 orders."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Event
from time import sleep
from uuid import uuid4

from trading_app.p2.demo.native_broker import signed
from trading_app.p2.demo.quote_guard import require_fresh_snapshot
from trading_app.p2.shadow.inputs import number

from .strategy import MAGIC, SIZES
from .terminal import require

APPROVAL = "EXNESS-DEMO-ONE-PAIR"
CONFIRMATIONS = {"0.10": APPROVAL, "0.05": "EXNESS-DEMO-ONE-PAIR-005",
                 "0.20": "EXNESS-DEMO-ONE-PAIR-020"}
# These responses explicitly refused a request. A timeout is never a rejection.
REFUSED = {10004, 10006, 10013, 10014, 10015, 10016, 10017, 10018, 10019, 10030}


def _send(source, native):
    volume = number(native["volume"], positive=True)
    require(volume in map(Decimal, SIZES), "Invalid pilot size.")
    user = source.check_identity()
    terminal = source.module.terminal_info()
    require(user.trade_mode == 0 and user.trade_allowed and user.trade_expert
            and terminal.trade_allowed and not terminal.tradeapi_disabled,
            "Demo permissions unavailable.")
    start = source.clock()
    result = source.module.order_send(native)
    end = source.clock()
    if result is None:
        return {"status": "UNKNOWN"}
    code = result.retcode
    status = ("FILLED" if code == 10009 and result.deal and result.order
              and signed(result.volume) == volume
              else "REJECTED" if code in REFUSED and not result.deal and not result.order
              else "UNKNOWN")
    return dict(status=status, code=code, deal=result.deal, order=result.order,
                sent_at=start.isoformat(), returned_at=end.isoformat())


def enter_once(checks, records, approval):
    require(approval == CONFIRMATIONS[str(checks.volume)], "Confirm the selected demo size.")
    source = checks.source
    records.bind(source)
    state = records.admit(source)
    key = uuid4().hex[:16]
    facts, requests, snap = checks.preview(key, broker_check=True)
    native = [checks.native(req, snap) for req in requests]
    attempt = dict(status="INTENT", created=source.clock().isoformat(), key=key,
                   facts=facts, orders=native, replies=[None, None])
    state["attempts"].append(attempt)
    # A crash after this commit is ambiguous. Recovery can inspect but never resubmit it.
    ready = Event()
    dispatch = False

    def worker(order):
        ready.wait()
        if not dispatch:
            return None
        try:
            if records.halt.exists():
                return {"status": "REJECTED"}
            require_fresh_snapshot(snap, checks.settings, source.clock())
            return _send(source, order)
        except Exception:
            return {"status": "UNKNOWN"}

    with ThreadPoolExecutor(max_workers=2) as pool:
        try:
            jobs = [pool.submit(worker, order) for order in native]
            current = checks.snapshot()
            require(not current["positions"] and not current["pending_orders"]
                    and current["trade_allowed"], "Exposure or permission changed.")
            require(all(current[k] == snap[k] for k in ("ask", "bid", "margin_free")),
                    "Price or free margin changed. No orders sent.")
            require_fresh_snapshot(snap, checks.settings, source.clock())
            require(not records.halt.exists(), "Demo entries paused.")
            records.save(state)
            dispatch = True
        finally:
            ready.set()
        for i, job in enumerate(jobs):
            attempt["replies"][i] = job.result()
            records.save(state)
    return reconcile(checks, records, unwind=True)


def _leg(source, order, reply):
    m = source.module
    # Reconcile the recorded size even if the operator selected a different one later.
    volume = number(order["volume"], positive=True)
    require(volume in map(Decimal, SIZES), "Unrecognized recorded volume.")
    if not reply or reply["status"] == "UNKNOWN":
        return {"status": "UNKNOWN"}
    if reply["status"] == "REJECTED":
        return {"status": "REJECTED"}
    # Some MT5 builds resolve ticket= by deal ID, others by originating order.
    # Both identifiers must match, even if a lookup returns an unrelated trade.
    fill = None
    for ticket in dict.fromkeys((reply["deal"], reply["order"])):
        fills = m.history_deals_get(ticket=ticket) or ()
        if len(fills) == 1 and fills[0].ticket == reply["deal"] and fills[0].order == reply["order"]:
            fill = fills[0]
            break
    if fill is None:
        return {"status": "UNKNOWN"}
    require(fill.magic == MAGIC and fill.comment == order["comment"]
            and fill.symbol == order["symbol"] and fill.entry == 0 and fill.type == order["type"]
            and signed(fill.volume) == volume and fill.position_id > 0,
            "Unverified deal ownership. Inspect the P3 demo terminal.")
    sign = 1 if order["type"] == 0 else -1
    info = dict(position=fill.position_id, volume=order["volume"],
                fill_time_msc=fill.time_msc, price=fill.price,
                slippage=str(sign * (signed(fill.price) - signed(order["price"]))))
    positions = m.positions_get(symbol=order["symbol"])
    require(positions is not None, "Unable to verify demo positions.")
    position = next((p for p in positions if p.identifier == fill.position_id), None)
    if position:
        require(position.magic == MAGIC and position.type == order["type"]
                and position.symbol == order["symbol"] and signed(position.volume) == volume,
                "Position changed. Inspect the P3 demo terminal.")
        protected = all(signed(getattr(position, k)) == signed(order[k]) for k in ("sl", "tp"))
        return dict(info, status="OPEN" if protected else "UNPROTECTED", ticket=position.ticket)
    deals = m.history_deals_get(position=fill.position_id)
    if not deals or len(deals) != 2:
        return dict(info, status="UNKNOWN")
    by_id = {d.ticket: d for d in deals}
    if fill.ticket not in by_id or len(by_id) != 2:
        return dict(info, status="UNKNOWN")
    del by_id[fill.ticket]
    close = next(iter(by_id.values()))
    require(close.entry == 1 and close.type != fill.type and close.symbol == fill.symbol
            and close.position_id == fill.position_id and signed(close.volume) == volume,
            "Unexpected exit deal. Review the pilot.")
    # P/L from fills already contains the spread. Subtract no estimated costs here.
    net = sum(signed(getattr(d, k)) for d in deals for k in ("profit", "commission", "swap", "fee"))
    return dict(info, status="CLOSED", exit_price=close.price, reason=close.reason,
                gross_usd=str(signed(fill.profit) + signed(close.profit)),
                net_usd=str(net), commission=str(sum(signed(d.commission) for d in deals)))


def reconcile(checks, records, *, unwind=False):
    source = checks.source
    records.bind(source)
    state = records.read()
    require(state["attempts"], "No demo pair to reconcile.")
    a = state["attempts"][-1]
    if a["status"] == "CLOSED":
        # An intermittent history outage must not undo an already proven close.
        return {k: a[k] for k in ("status", "legs", "fill_gap_ms", "net_usd")}
    for attempt in range(11):
        legs = [_leg(source, order, reply)
                for order, reply in zip(a["orders"], a["replies"], strict=True)]
        # A filled order can appear in MT5 history after its acknowledgement.
        # Retry only the evidence read, never the order itself.
        delayed = any(reply and reply["status"] == "FILLED" and leg["status"] == "UNKNOWN"
                      for reply, leg in zip(a["replies"], legs, strict=True))
        if not unwind or not delayed or attempt == 10:
            break
        sleep(.2)
        source.check_identity()
    source.check_identity()
    statuses = {leg["status"] for leg in legs}
    a["legs"] = legs
    if statuses == {"CLOSED"}:
        a["status"] = "CLOSED"
        a["net_usd"] = str(sum(Decimal(leg["net_usd"]) for leg in legs))
        a["fill_gap_ms"] = abs(legs[0]["fill_time_msc"] - legs[1]["fill_time_msc"])
    elif statuses <= {"OPEN", "CLOSED"}:
        a["status"] = "OPEN"
    else:
        a["status"] = "REVIEW"
    records.save(state)
    # An explicitly rejected second leg or missing stops requires flattening
    # only the proven P3 tickets. No account-wide close or automatic retries.
    if unwind and a["status"] == "REVIEW" and "unwind" not in a:
        targets = [leg for leg in legs if leg["status"] in {"OPEN", "UNPROTECTED"}]
        if targets:
            a["unwind"] = {}
            records.save(state)
            for leg in targets:
                ticket = leg["ticket"]
                source.check_identity()
                m = source.module
                current = m.positions_get(ticket=ticket)
                require(current and len(current) == 1, "Check the unresolved demo position.")
                pos = current[0]
                require(pos.identifier == leg["position"] and pos.ticket == ticket
                        and pos.magic == MAGIC and pos.symbol == checks.settings.broker_symbol
                        and signed(pos.volume) == signed(leg["volume"]) and pos.type in (0, 1),
                        "Refusing to manage an unverified position.")
                quote = checks.quote_snapshot()
                price = number(quote["bid" if pos.type == 0 else "ask"], positive=True)
                request = dict(a["orders"][0], type=1 - pos.type, price=float(price),
                               volume=leg["volume"],
                               position=ticket, comment="p3:exit:" + a["key"])
                del request["sl"], request["tp"]
                require(getattr(m.order_check(request), "retcode", None) == 0,
                        "Exit check failed. Inspect the isolated demo now.")
                a["unwind"][str(ticket)] = _send(source, request)
                records.save(state)
    return {k: a[k] for k in ("status", "legs", "fill_gap_ms", "net_usd", "unwind") if k in a}
