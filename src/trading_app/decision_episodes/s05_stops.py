"""Absolute, pre-entry invalidation prices for S05.2a. All simulated prices in ticks."""

from collections import Counter
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from statistics import median

from . import s05_replay as native

DESIGN = dict(protocol="52335e1", tick="0.01", outward_ticks=1, fixed_ticks=500,
              profile="two", development_only=True, execution_authorized=False)


def level(price, side):
    """Round away from the zone before adding one tick. Never round back inside."""
    value = Decimal(str(price))
    if side not in ("LONG", "SHORT") or not value.is_finite() or value <= 0:
        raise ValueError("bad structural boundary or side")
    scaled = value / Decimal(DESIGN["tick"])
    direction = 1 if side == "LONG" else -1
    rounding = ROUND_FLOOR if direction == 1 else ROUND_CEILING
    stop = int(scaled.to_integral_value(rounding=rounding)) - direction * DESIGN["outward_ticks"]
    if stop <= 0:
        raise ValueError("nonpositive structural stop")
    return stop


def anchor(row, name, signal):
    """Use only the trigger's own formation, never a subsequent wick or another tag."""
    at, side, start = signal["at"], row["side"], row["start"]
    zone = row["zone"]
    if (row["role"] not in ("touch", "break") or at < start or signal["reason"] != "ENTER"
            or max(row["h1"] + zone["anchors"]) + 120 > start - 5):
        raise ValueError("unavailable setup or future H1 pivot")
    tag = row["role"]+"_now" if name == "immediate" else name
    if name == "immediate" and at == start:
        kind, area = "H1_ZONE", [zone["low"], zone["high"]]
    elif name == "sweep":
        kind, area = "SWEEP_WICK", [signal["wick_extreme"]]*2
    elif name in ("retest", "gap", "gap_context", "block"):
        if not start <= signal["formed"] < at:
            raise ValueError("return must follow formation")
        if name == "block" and signal["origin"] >= signal["formed"]:
            raise ValueError("future order block")
        area = signal["area"]
        kind = {"gap": "FVG", "gap_context": "FVG", "block": "BLOCK", "retest": "RETEST"}[name]
        if name == "retest" and area != [zone["low"], zone["high"]]:
            raise ValueError("retest is not the original zone")
    else:
        raise ValueError("no stop definition for entry")
    if len(area) != 2 or not 0 < area[0] <= area[1] < float("inf"):
        raise ValueError("invalid stop area")
    boundary = area[0 if side == "LONG" else 1]
    return dict(tag=tag, kind=kind, boundary=boundary, stop=level(boundary, side))


def plans(maps, seeds):
    """Separate stop hypotheses on coincident clocks; only one fixed control per clock."""
    by_key = {}
    for row in maps:
        for name, signal in row["signals"].items():
            if signal["reason"] != "ENTER":
                continue
            spec = anchor(row, name, signal)
            key = (signal["at"]*60_000, row["side"], spec["tag"])
            if key in by_key:
                raise ValueError("ambiguous source for structural stop")
            by_key[key] = spec
    for seed in seeds:
        t, side = seed["decision_ms"], seed["side"]
        bar, = seed["formation"]
        if t != bar["end"] or bar["start"] != t-300_000:
            raise ValueError("wrong decision candle")
        for tag in seed["tags"]:
            spec = by_key.pop((t, side, tag))
            if tag == "sweep":
                extreme = bar["low" if side == "LONG" else "high"]
                if native.entry_timing.points(spec["boundary"]) != extreme:
                    raise ValueError("wick does not belong to trigger candle")
            yield dict(seed, **spec)
    if by_key:
        raise ValueError("unmatched structural clocks")


def key(seed):
    return seed["decision_ms"], seed["side"]


def compare(maps, seeds, blocks, rules, windows):
    """One ordered quote stream, identical execution rules, distinct initial stops."""
    cases = list(plans(maps, seeds))
    fixed, structural = {}, {}
    ready = list(seeds)
    for seed in cases:
        sign = 1 if seed["side"] == "LONG" else -1
        if sign*(seed["formation"][0]["close"]-seed["stop"]) <= 0:
            structural[(*key(seed), seed["tag"])] = dict(status="INVALID_AT_DECISION")
        else:
            ready.append(seed)
    ready.sort(key=key)
    for record in native.replay(ready, blocks, rules, windows,
                                initial_stop_for=lambda x: x["stop"] if "tag" in x else None):
        seed = record["seed"]
        if "tag" not in seed:
            fixed[key(seed)] = record
        else:
            structural[(*key(seed), seed["tag"])] = {k: v for k, v in record.items() if k != "seed"}
    pairs = [dict(seed=seed, fixed=fixed[key(seed)]["result"],
                  structural=structural[(*key(seed), seed["tag"])]) for seed in cases]
    return list(fixed.values()), pairs


def risk(result):
    """Initial nominal USD cents, before gap/slippage. Not an actual loss cap."""
    return sum(abs(leg["entry"]-leg["original_sl"])*leg["volume_100"] for leg in result["legs"])


def stats(rows):
    pairs = [(item["fixed"], item["structural"].get("result")) for item in rows]
    both = [(f, s) for f, s in pairs if s and f["status"] == s["status"] == "SETTLED"]
    filled = [s for _, s in pairs if s and s["legs"]]
    distances = [abs(s["legs"][0]["entry"]-s["legs"][0]["original_sl"]) for s in filled]
    counts = Counter(s["legs"][0]["reason"] or "UNKNOWN" for s in filled)
    runners = Counter(s["legs"][1]["reason"] or "UNKNOWN"
                      for s in filled if s["legs"][0]["reason"] == "TARGET")
    out = dict(signals=len(rows), filled=len(filled), first=dict(counts), after_tp1=dict(runners),
               statuses=dict(Counter(r["structural"]["status"] for r in rows)),
               reasons=dict(Counter(s["reason"] for _, s in pairs if s and s["reason"])),
               settled_pairs=len(both), wider=sum(x > DESIGN["fixed_ticks"] for x in distances),
               median_distance_ticks=median(distances) if filled else None,
               maximum_risk_cents=max(map(risk, filled), default=None))
    for i, name in enumerate(("fixed", "structural")):
        settled = [pair[i] for pair in both]
        out[name] = dict(net_cents=sum(r["group_net_cents"] for r in settled) if both else None,
                         mean_r=sum(r["group_net_cents"]/risk(r) for r in settled)/len(both)
                         if both else None,
                         tp1=sum(r["legs"][0]["reason"] == "TARGET" for r in settled))
    changes = Counter((f["legs"][0]["reason"], s["legs"][0]["reason"]) for f, s in both)
    out["saved"] = changes["ORIGINAL_SL", "TARGET"]
    out["lost"] = changes["TARGET", "ORIGINAL_SL"]
    return out


def summarize(pairs):
    seen = set()
    for row in pairs:
        seed, control, structural = row["seed"], row["fixed"], row["structural"]
        k = (*key(seed), seed["tag"])
        if k in seen or k[2] not in native.TAGS or level(seed["boundary"], k[1]) != seed["stop"]:
            raise ValueError("invalid structural comparison key or price")
        seen.add(k)
        if key(control) != key(seed):
            raise ValueError("wrong control clock")
        sign = 1 if k[1] == "LONG" else -1
        actionable = sign*(seed["formation"][0]["close"]-seed["stop"]) > 0
        result = structural.get("result")
        if not result:
            if actionable or structural["status"] != "INVALID_AT_DECISION":
                raise ValueError("missing aligned native evidence")
            continue
        if (not actionable or result["status"] != structural["status"] or key(result) != key(seed)
                or result["status"] not in ("NO_FILL", "UNRESOLVED", "SETTLED")
                or (result["status"] == "NO_FILL") != (not result["legs"])
                or (result["status"] == "SETTLED") != (result["group_net_cents"] is not None)):
            raise ValueError("wrong comparison clock")
        if result["legs"]:
            if result["entry_ms"] != control["entry_ms"] or len(result["legs"]) != 2:
                raise ValueError("unmatched structural fill")
            for f, s in zip(control["legs"], result["legs"], strict=True):
                if (sign*(f["entry"]-f["original_sl"]) != DESIGN["fixed_ticks"]
                        or s["original_sl"] != seed["stop"] or sign*(s["entry"]-seed["stop"]) <= 0
                        or any(s[x] != f[x] for x in ("volume_100", "entry", "tp"))):
                    raise ValueError("entry, stop or target mismatch")
    return {tag: stats([item for item in pairs if item["seed"]["tag"] == tag]) for tag in native.TAGS}
