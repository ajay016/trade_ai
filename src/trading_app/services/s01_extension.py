"""P1 S01 historical extension. Fixed offline sources only; no broker client."""

import argparse
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes import (
    chart_dataset, s01_comparison as study, s01_extension as ext, shape_dataset,
    tick_source, trade_group_labels as groups,
)
from trading_app.decision_episodes.artifacts import _contained, read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.chart_features import utc
from trading_app.decision_episodes.protocol import content_hash
from trading_app.decision_episodes.tick_outcomes import QuoteWindow, iso, ms
from trading_app.services import s01_comparison as prior, s01_evidence as audit
from trading_app.services import trade_group_labels as labels

OUTPUT = Path("data/research/xauusd/s01_extension/icmarkets-xauusd-s01-extension-01")
TICKS = Path("data/raw/mt5/xauusd/tick_history/icmarkets-icmarkets-demo-xauusd")
DATASET = "icmarkets-xauusd-standard-s01-20240101-20251228-01"
CLOCK = "5128e2c9d52ccf100a4dc09a495370976b4bf8b669568fe47b2815cf0ec06f3a"
SMOKE_START = ms(datetime(2026, 7, 2, tzinfo=UTC))
SOURCES = dict(labels.SOURCES, tick_dataset=DATASET, clock=CLOCK)
STAGES = ("screen", "admit", "replay")


def codes():
    return {**prior.codes(), **labels.codes(), **{
        p.parent.name + "/" + p.name: file_hash(p)
        for p in (Path(__file__), Path(ext.__file__), Path(chart_dataset.__file__))}}


def local(root, relative):
    # Never accept an export that redirects to another broker or a sealed archive.
    path = root.resolve() / relative
    if _contained(root, path) != path:
        raise ValueError("redirected extension path")
    return path


def shapes(root):
    folder = shape_dataset.dataset_path(root, labels.SHAPES)
    if file_hash(local(folder, "manifest.json")) != labels.SHAPE_HASH:
        raise ValueError("wrong development shape archive")
    return shape_dataset.inspect(root, labels.SHAPES)[1]


def candles(root, start, end):
    protocol = shape_dataset._protocol(root)
    cutoff = utc(protocol["specification"]["cutoff_exclusive"])
    chunks = chart_dataset.source_chunks(root, protocol)
    rules = groups.rules_from(chunks)
    relevant = [(f, m) for f, m in chunks
                if ms(utc(m["requested_end"])) > start and ms(utc(m["requested_start"])) < end]
    return ext.index_bars(chart_dataset.iter_bars(relevant, cutoff), start, end), rules


def screen(events, bars):
    calendar = {d: len(v) for d, v in bars.items()}
    required = ext.mandatory_minutes(events["setups"])
    if any(not minutes.issubset(bars.get(d, {})) for d, minutes in required.items()):
        raise ValueError("M1 missing a confirmation minute")
    return dict(calendar=calendar, events_sha256=content_hash(events),
                confirmation_minutes=sum(map(len, required.values())),
                **ext.capacity(events, calendar))


def inventory(root, calendar, *, smoke=False):
    """Only the new expected native export or the pinned, separate one-day fixture."""
    dataset = audit.SMOKE if smoke else DATASET
    start, end = (SMOKE_START, SMOKE_START + ext.DAY) if smoke else (ext.START, ext.END)
    base = TICKS / dataset
    request = local(root, base/"request.json")
    if not request.is_file():
        raise FileNotFoundError(f"no separate export: {base}/request.json")
    data, digest, _ = read_metadata(request)
    expected = dict(dataset_id=dataset, requested_start=iso(start), requested_end=iso(end),
                    broker_server="ICMarkets-Demo", timestamp_audit_content_sha256=CLOCK,
                    compression="gzip", chunk_unit="UTC_CALENDAR_DAY")
    if (any(data.get(k) != v for k, v in expected.items()) or data["orders_enabled"] is not False
            or (smoke and digest != audit.SOURCES["smoke"])):
        raise ValueError("wrong export, date range or timestamp audit")
    dates = {p.name for p in local(root, base/"chunks").iterdir()}
    if dates != calendar.keys():
        raise ValueError(f"UTC inventory: missing {len(calendar.keys()-dates)}, "
                         f"unexpected {len(dates-calendar.keys())} days")
    manifests = []
    for d in sorted(calendar):
        relative = Path("chunks")/d/"manifest.json"
        chunk, sha, _ = read_metadata(local(root, base/relative))
        midnight = ms(utc(d+"T00:00:00+00:00"))
        if (not start <= midnight < end or ext.day(midnight).weekday() >= 5
                or chunk["requested_start"] != iso(midnight)
                or chunk["requested_end"] != iso(midnight + ext.DAY)
                or (smoke and sha != audit.SOURCES["smoke_chunk"])):
            raise ValueError(f"wrong daily export: {d}")
        local(root, base/relative.parent/"ticks.jsonl.gz")
        manifests.append(dict(path=relative.as_posix(), sha256=sha))
    source = dict(root=base.as_posix(), request_sha256=digest, manifests=manifests)
    binding = dict(binding=dict(sources=dict(ticks=source)),
                   specification=dict(cutoff_exclusive=iso(end)))
    # The shared reader verifies native identity, chronology, manifests and payloads.
    return source, tick_source.tick_chunks(root, binding)


def verify(chunks, bars, setups, progress=None):
    required = ext.mandatory_minutes(setups)
    if not required.keys() <= bars.keys():
        raise ValueError("missing confirmation date")
    checks = {}
    for chunk in chunks:
        _, manifest, start, end = chunk
        date = manifest["chunk_id"]
        window = QuoteWindow(*tick_source.read_tick_chunk(chunk), coverage_end=end)
        check = ext.alignment(bars[date], window, required.get(date, set()))
        if not check["passed"]:
            raise ValueError(f"{date} M1 mismatch: {check['matched']}/{check['union']}, "
                             f"{len(check['failed_required'])} required minutes differ")
        checks[date] = check
        if progress:
            progress(f"matched {date} ({len(checks)}/{len(chunks)})")
    if len(checks) != len(chunks) or checks.keys() != bars.keys():
        raise ValueError("incomplete alignment")
    return checks


def verify_day(root):
    """Compatibility check only. No simulator and no path to an admission receipt."""
    start, end = SMOKE_START, SMOKE_START + ext.DAY
    bars, _ = candles(root, start, end)
    _, chunks = inventory(root, bars, smoke=True)
    setups = study.scan(shapes(root), chunks)["setups"]
    return verify(chunks, bars, setups)


def replay(events, calendar, blocks, rules):
    if ext.capacity(events, calendar)["failed"]:
        raise ValueError("cannot replay after failed capacity")
    seeds = [dict(decision_ms=r["start"], side=r["side"], shape_row=r["shape_row"],
                  families=["S01"]) for r in events["setups"]]
    paths = groups.replay(seeds, blocks, rules, plans={"two": groups.PLANS["two"]}, inert_ties=True)
    observed = study.attach(events["setups"], (dict(candidate=c, profile=p, result=r)
                                              for c, p, r in paths))
    return dict(observations=observed, **ext.compare(events, calendar, observed))


def flags(stage):
    return dict(prior.FLAGS, collected_ticks=False, new_quotes_read=stage != "screen",
                pnl_calculated=stage == "replay")


def inspect(folder, stage):
    manifest = read_metadata(local(folder, "manifest.json"))[0]
    report, digest, _ = read_metadata(local(folder, "report.json"))
    if (manifest.pop("manifest_sha256") != content_hash(manifest)
            or manifest["stage"] != stage or manifest["design"] != ext.DESIGN
            or manifest["sources"] != SOURCES or manifest["flags"] != flags(stage)
            or manifest["report_sha256"] != digest):
        raise ValueError("extension manifest or report changed")
    return report


def publish(folder, stage, report, original):
    if folder.exists():
        raise FileExistsError(f"{stage} exists; use inspect")
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".extension-", dir=folder.parent) as work:
        tmp = Path(work)
        _write_json(tmp/"report.json", report)
        m = dict(stage=stage, created_at=datetime.now(UTC).isoformat(), design=ext.DESIGN,
                 sources=SOURCES, code=original, flags=flags(stage),
                 report_sha256=file_hash(tmp/"report.json"))
        _write_json(tmp/"manifest.json", dict(m, manifest_sha256=content_hash(m)))
        if inspect(tmp, stage) != report or original != codes():
            raise ValueError("report or code changed during extension")
        tmp.rename(folder)
    return report


def progress(line):
    print(line, flush=True)


def run(root, stage):
    if stage not in STAGES:
        raise ValueError("unknown extension stage")
    target = local(root, OUTPUT/stage)
    if target.exists():
        raise FileExistsError(f"{stage} exists; use inspect")
    original = codes()
    if stage == "screen":
        events = ext.opportunities(shapes(root))
        bars, _ = candles(root, ext.START, ext.END)
        return publish(target, stage, screen(events, bars), original)

    saved = inspect(local(root, OUTPUT/"screen"), "screen")
    if saved["failed"]:
        raise ValueError("failed count gate; keep S01 parked")
    if stage == "replay":
        receipt = inspect(local(root, OUTPUT/"admit"), "admit")
        if receipt["screen_sha256"] != content_hash(saved):
            raise ValueError("admission belongs to another screen")
    source, chunks = inventory(root, saved["calendar"])
    if stage == "replay" and source != receipt["source"]:
        raise ValueError("export changed after admission")
    events = ext.opportunities(shapes(root))
    bars, rules = candles(root, ext.START, ext.END)
    if screen(events, bars) != saved:
        raise ValueError("count screen no longer reproduces")
    if stage == "admit":
        checks = verify(chunks, bars, events["setups"], progress)
        result = dict(source=source, checks=checks, screen_sha256=content_hash(saved))
    else:
        result = replay(events, saved["calendar"], groups.quote_blocks(chunks, progress), rules)
        result["admission_sha256"] = content_hash(receipt)
    return publish(target, stage, result, original)


def display(root):
    result = inspect(local(root, OUTPUT/"screen"), "screen")
    for year, part in result["periods"].items():
        print(year, "UTC weekdays", part["days"], "M1 bars", part["bars"])
        for sample in ("all", "repeated"):
            part_sample = part[sample]
            arms = part_sample["arms"]
            print(" ", sample, {k: arms[k]["total"] for k in ext.ARMS},
                  "D sides", arms["D"]["sides"], "B only", part_sample["b_only"])
    print("Count gate:", result["failed"] or "PASS", "| candidate setups, not trades")
    if result["failed"]:
        print("STOP_AT_COUNTS")
        return
    if not local(root, OUTPUT/"admit").exists():
        print("PARK_S01 |", "unverified export" if local(root, TICKS/DATASET/"request.json").is_file()
              else "missing separate quotes", "| no extension P&L")
        return
    admission = inspect(local(root, OUTPUT/"admit"), "admit")
    if admission["screen_sha256"] != content_hash(result):
        raise ValueError("inconsistent screen and admission")
    print("Admitted UTC dates:", len(admission["checks"]))
    if local(root, OUTPUT/"replay").exists():
        scored = inspect(local(root, OUTPUT/"replay"), "replay")
        if scored["admission_sha256"] != content_hash(admission):
            raise ValueError("inconsistent admission and replay")
        for key, table in scored["results"].items():
            print(key, "settled / fills, simulated USD")
            for arm, x in table["arms"].items():
                print(arm, x["settled"], "/", x["fills"], prior.money(x["net_cents"]))
            print("D minus B", prior.money(table["d_vs_b"]["delta_cents"]))
        print(scored["verdicts"], "| no trading approval")
    else:
        print("No replay yet")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=(*STAGES, "inspect", "verify-day"))
    args = parser.parse_args()
    root = Path.cwd()
    try:
        if args.action == "verify-day":
            print("Duplicate day only; no scoring:", verify_day(root))
            return
        if args.action != "inspect":
            run(root, args.action)
        display(root)
    except (ValueError, OSError, TypeError, KeyError, EOFError) as exc:
        parser.exit(1, f"S01 extension stopped safely: {exc}\n")


if __name__ == "__main__":
    main()
