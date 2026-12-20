"""P1 development-only comparisons. No terminal, Telegram, training or order access."""

from collections import Counter, defaultdict

from . import entry_coverage, entry_timing, s01_comparison, s05_replay as native
from . import s05_stops, source_entries as cards, source_quotes, strategy_shapes as shapes
from ..simulator import trade_groups as engine

CACHE_DIGEST = "e5b51bcbd8dea21981e72ba012b45170702e9a5b4d995a73a8366ce0268a37c7"
LEGACY = (*shapes.FAMILIES, *("S01_"+a for a in s01_comparison.ARMS),
          *("S05_"+a for a in native.TAGS))
ALL = (*cards.RULES, *LEGACY)
SPLITS = {"2": (6, 4), "3": (6, 2, 2)}
PLANS = {f"{n}_{k}": engine.Plan(lots, (100*k, 1000, 1500)[:len(lots)])
         for n, lots in SPLITS.items() for k in (4, 5, 6)}


def legacy(data, chunks, fixed):
    """Reconstruct each archived stop anchor without consulting subsequent candles."""
    events = s01_comparison.scan(data, chunks)
    # This frozen subset is for comparison to 4.1 ONLY. Never use its outcome-
    # dependent de-overlap mask to select a source strategy or new inputs.
    old = [dict(row, end=fixed[row["start"], row["side"], "two"]["evidence_end_ms"])
           for row in events["setups"]]
    selected, _ = entry_coverage.separated(old)
    selected = {r["id"]: r for r in selected}
    for seed in native.groups.candidates(data, chunks):
        at, side = s05_stops.key(seed)
        i, j = seed["shape_row"], shapes.SIDES.index(side)
        prices = [entry_timing.points(float(x)) for x in data["ohlc"][i]]
        c = dict(zip(("open", "high", "low", "close"), prices, strict=True),
                 start=at-cards.FIVE, end=at)
        for family in seed["families"]:
            tags = [family]
            if family in ("S02", "S03"):
                trace = data["trace"][i, j, shapes.FAMILIES.index(family)]
                if not 0 < trace[4]*1000 < at:
                    raise ValueError("unavailable zone")
                anchor = entry_timing.points(float(trace[2 if side == cards.BUY else 3]))
            else:
                anchor = cards.adverse(c, side)
            match = selected.get(f"{at//1000}:{side}")
            if family == "S01" and match:
                tags.extend("S01_"+arm for arm in s01_comparison.ARMS
                            if s01_comparison.accepts(match, arm))
            yield dict(cards.idea(family, c, side, anchor), tags=tags, decision_ms=at)


def controls(maps, seeds):
    for seed in s05_stops.plans(maps, seeds):
        side, at = seed["side"], seed["decision_ms"]
        name = "S05_"+seed["tag"]
        yield dict(cards.idea(name, seed["formation"][0], side, seed["stop"]+cards.SIGN[side]),
                   tags=[name], decision_ms=at)


def resolve(items, parents, q, rules, audits):
    for item in items:
        at, reason = cards.trigger(item, q)
        name = item["rule"]
        if at is not None and name in cards.BOOKS and not cards.window(name, at):
            at, reason = None, "OUTSIDE_WINDOW"
        if at is None:
            audits[name][reason] += 1
            continue
        yield dict(item, decision_ms=at, tags=[name], trigger=reason)
    for prior in parents:
        p = prior["parent"]
        diag = entry_coverage.diagnose(prior, q, rules)
        for arm, name in (("A", "V27_return"), ("B", "V27_V29_break")):
            decision = diag["diagnostic"][arm]
            at = decision["decision"]
            if at is None:
                audits[name][decision["reason"]] += 1
                continue
            side = p["side"]
            yield dict(cards.idea(name, p["formation"][-1], side, cards.adverse(p["block"], side),
                                  wait="block", parent=p["id"], block=p["block"]["end"]),
                       tags=[name], decision_ms=at, trigger=arm)


def unique(rows, audits):
    seen, counts = set(), Counter()
    for r in sorted(rows, key=lambda r: (*s05_stops.key(r), r["rule"], -r["known"])):
        name, at = r["rule"], r["decision_ms"]
        key = (name, at, r["side"])
        date = (name, (at+330*cards.MIN)//cards.DAY)
        if key in seen:
            audits[name]["SAME_CLOCK"] += 1
            continue
        seen.add(key)
        if name in cards.BOOKS and counts[date] >= 2:
            audits[name]["DAILY_CAP"] += 1
            continue
        counts[date] += 1
        audits[name]["SIGNAL"] += 1
        yield r


def weeks(chunks):
    """Only split at actual breaks in the source, never at an artificial time horizon."""
    batch = []
    for c in chunks:
        if batch and c[2] != batch[-1][3]:
            yield batch
            batch = []
        batch.append(c)
    if batch:
        yield batch


def replay(rows, blocks, rules):
    """Share identical paths across rules. Sizing never affects fills on this simulation."""
    if (rules.minimum != 1 or rules.maximum < 7 or rules.step != 1
            or rules.commission_cents_per_lot_side != 0):
        raise ValueError("volume reweighting not supported for these rules")
    keys = set()
    for row in rows:
        at, side = s05_stops.key(row)
        keys.add((at, side, 0))
        if row["wait"] is None and cards.SIGN[side]*(row["formation"][-1]["close"]-row["stop"]) <= 0:
            continue
        keys.add((at, side, row["stop"]))
    seeds = [dict(decision_ms=at, side=side, stop=stop) for at, side, stop in sorted(keys)]
    paths = defaultdict(dict)
    for seed, profile, result in native.groups.replay(
            seeds, blocks, rules, plans=PLANS, inert_ties=True,
            initial_stop_for=lambda r: r["stop"] or None):
        paths[(*s05_stops.key(seed), seed["stop"])][profile] = result
    if set(paths) != keys or any(set(r) != set(PLANS) for r in paths.values()):
        raise ValueError("missing replay result")
    for row in rows:
        k = s05_stops.key(row)
        yield dict(card=row, fixed=paths[(*k, 0)], chart=paths.get((*k, row["stop"])))


def simulate(root, chunks, digests, rules, frozen, items, pairs, audits):
    days = defaultdict(list)
    for item in items:
        days[item["known"]//cards.DAY].append(item)
    for i, batch in enumerate(weeks(chunks), 1):
        start, end = batch[0][2], batch[-1][3]
        rows = [x for x in frozen if start <= x["decision_ms"] < end]
        blocks = []
        for chunk in batch:
            a, q = source_quotes.read(root, chunk, digests[chunk[2]])
            blocks.append((a, q))
            parents = [p for p in pairs if a <= p["parent"]["known_ms"] < q.coverage_end]
            pending = days.pop(a//cards.DAY, [])
            if any(not a <= c["known"] < q.coverage_end for c in pending):
                raise ValueError("wrong chunk for trigger")
            rows.extend(resolve(pending, parents, q, rules, audits))
        signals = list(unique(rows, audits))
        print(f"Window {i}: {len(signals)} rule cases", flush=True)
        yield from replay(signals, blocks, rules)
        blocks.clear()
    for remainder in days.values():
        for card in remainder:
            audits[card["rule"]]["NO_WINDOW"] += 1


def net(path, percent):
    """Only for the verified zero-fee centilot grid. Reweight *actual* fills."""
    if not path or path["status"] != "SETTLED":
        return None
    if percent == 60:
        return path["group_net_cents"]
    if percent != 70:
        raise ValueError("unknown allocation")
    weights = (7, 3) if len(path["legs"]) == 2 else (7, 2, 1)
    return cards.SIGN[path["side"]]*sum((leg["fill"]-leg["entry"])*weight
                                       for leg, weight in zip(path["legs"], weights, strict=True))


def comparison(rows, tp=5, percent=60):
    """Report both individual and paired denominators, including partial information."""
    result = {}
    for n in SPLITS:
        key = f"{n}_{tp}"
        pairs = [(x["fixed"][key], x["chart"][key] if x["chart"] else None) for x in rows]
        arm = {}
        for j, label in enumerate(("fixed", "chart")):
            paths = [pair[j] for pair in pairs if pair[j]]
            legs = [p["legs"] for p in paths if p["legs"]]
            cash = [v for p in paths if (v := net(p, percent)) is not None]
            arm[label] = dict(filled=len(legs), invalid=len(rows)-len(paths),
                              no_fill=len(paths)-len(legs), unresolved=len(legs)-len(cash),
                              settled=len(cash), winners=sum(v > 0 for v in cash),
                              net=sum(cash) if cash else None,
                              first=dict(Counter(l[0]["reason"] or "UNKNOWN" for l in legs)),
                              runners=[dict(Counter(l[k]["reason"] or "UNKNOWN" for l in legs
                                                    if l[0]["reason"] == "TARGET"))
                                       for k in range(1, int(n))],
                              protected=sum(any(l["protected_ms"] for l in group) for group in legs))
        both = [(a, b) for a, b in pairs if b and a["status"] == b["status"] == "SETTLED"]
        arm["pairs"] = len(both)
        for j, name in enumerate(("fixed", "chart")):
            arm[name]["matched"] = sum(net(p[j], percent) for p in both) if both else None
            arm[name]["matched_r"] = (sum(net(p[j], percent)/s05_stops.risk(p[j])
                                          for p in both)/len(both) if both else None)
        result[n] = arm
    joint = [r["chart"] for r in rows if r["chart"] and
             all(r["chart"][f"{n}_{tp}"]["status"] == "SETTLED" for n in SPLITS)]
    result["joint"] = dict(count=len(joint), **{
        n: sum(net(x[f"{n}_{tp}"], percent) for x in joint) if joint else None for n in SPLITS})
    return result


def check(row, rules=ALL):
    c = row["card"]
    at, side = s05_stops.key(c)
    if (c["rule"] not in rules or c["tags"][0] != c["rule"] or c["known"] > at
            or c["anchor"]-cards.SIGN[side]*c["pad"] != c["stop"] or c["stop"] <= 0):
        raise ValueError("wrong stop or timing")
    invalid = c["wait"] is None and cards.SIGN[side]*(c["formation"][-1]["close"]-c["stop"]) <= 0
    if (row["chart"] is None) != invalid:
        raise ValueError("invalid decision classification")
    # A pre-fill cancellation can remove a case, but neither the SL nor
    # the TP grid is allowed to improve the fill of an observed pair.
    entries = set()
    for arm in ("fixed", "chart"):
        if arm == "chart" and invalid:
            continue
        if set(row[arm]) != set(PLANS):
            raise ValueError("wrong target grid")
        for name, plan in PLANS.items():
            path = row[arm][name]
            legs = path["legs"]
            if (s05_stops.key(path) != (at, side) or path["status"] not in ("SETTLED","NO_FILL","UNRESOLVED")
                    or bool(legs) == (path["status"] == "NO_FILL")):
                raise ValueError("inconsistent result")
            if not legs:
                continue
            entry = legs[0]["entry"]
            entries.add((path["entry_ms"],entry))
            if len(entries) != 1:
                raise ValueError("entry changed between comparisons")
            stop = c["stop"] if arm == "chart" else entry-cards.SIGN[side]*plan.stop
            for leg, weight, target in zip(legs, plan.lots_100, plan.targets, strict=True):
                if (leg["entry"] != entry or leg["volume_100"] != weight or leg["original_sl"] != stop
                        or leg["tp"] != entry+cards.SIGN[side]*target or (leg["protected_ms"] and
                        (legs[0]["reason"] != "TARGET" or leg["protected_ms"] < legs[0]["exit_ms"]+250))):
                    raise ValueError("group mismatch")
            cash = sum(x["net_cents"] for x in legs) if all(x["reason"] for x in legs) else None
            if cash != path["group_net_cents"] or (cash is None) == (path["status"] == "SETTLED"):
                raise ValueError("bad cash")


def summarize(records, audits, rules=ALL):
    samples, seen = defaultdict(list), set()
    for row in records:
        check(row, rules)
        c = row["card"]
        for tag in c["tags"]:
            key = (tag, *s05_stops.key(c))
            if key in seen or tag not in rules:
                raise ValueError("duplicate or unregistered decision")
            samples[tag].append(row)
            seen.add(key)
    totals = {}
    for name in rules:
        rows = samples[name]
        split = entry_coverage.BOUNDARY
        groups = {"early": [x for x in rows if x["card"]["decision_ms"] < split],
                  "later": [x for x in rows if x["card"]["decision_ms"] >= split]}
        for side in shapes.SIDES:
            groups[side] = [x for x in rows if x["card"]["side"] == side]
        totals[name] = dict(signals=len(rows), resolutions=audits.get(name, {}),
                            profiles={f"{tp}_{pct}": comparison(rows, tp, pct)
                                      for tp in (4, 5, 6) for pct in (60, 70)},
                            primary_by_group={k: dict(count=len(v), **comparison(v)) for k,v in groups.items()})
    return totals
