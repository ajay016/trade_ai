"""Download/resume bounded historical windows; inspect offline without connections."""

import argparse
from collections import Counter
from dataclasses import replace
from datetime import date, timedelta
import json
from pathlib import Path
import re
import uuid

from trading_app.config import load_settings
from trading_app.p2.config import load_retention_days, local_path
from trading_app.p2.shadow.history import (VERSION, MAX_RUN_ROWS, MAX_EXTENDED_RUN_ROWS, HistoricalSource, load_window,
                                          pages_for, read_page, review_window, write_page, compare_reference)
from trading_app.p2.shadow.quote_capture import materialize
from trading_app.p2.shadow.inputs import fingerprint, timestamp
from trading_app.p2.signals.lifecycle import build_lifecycle, verify_saved_lifecycle
from trading_app.p2.signals.parser import PROFILES
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.storage.journal import Journal, WriterLock, atomic_json, utcnow
from trading_app.services.p2_capture import selected_run


def validate_publication_date(value):
    if value is not None:
        try:
            if date.fromisoformat(value).isoformat()!=value:
                raise ValueError()
        except (TypeError,ValueError):
            raise ValueError('P2_HISTORY_PUBLICATION_DATE_INVALID') from None
    return value


def choose(journal, lifecycle, count, skip_signals=0, publication_date=None):
    validate_publication_date(publication_date)
    if type(skip_signals) is not int or not 0 <= skip_signals <= 10000:
        raise ValueError("P2_HISTORY_OFFSET_INVALID")
    roots = {}
    for event in lifecycle["events"]:
        if event["action"] == "NEW_SIGNAL" and event["status"] == "APPLIED":
            roots.setdefault(event["signal_key"], journal.rows[event["source_revision"]])
    # Selection uses recency only, never target claims, outcome or price movement.
    rows = sorted(roots.values(), key=lambda r: (timestamp(r["observation"]["published_at"]), r["key"]), reverse=True)
    if publication_date is not None:
        # Filter by source publication in UTC, never by local retrieval day or
        # target claims. The date is saved in the manifest before price retrieval.
        rows=[r for r in rows if timestamp(r['observation']['published_at']).date().isoformat()==publication_date]
    return rows[skip_signals:skip_signals+count], len(rows)


def directory_for(root, run_id):
    base = local_path(root, "data/p2/market/history")
    if run_id == "latest":
        run_id = json.loads((base/"latest.json").read_text())["run_id"]
    if not re.fullmatch(r"\d{8}T\d{6}Z-[a-f0-9]{8}", run_id):
        raise ValueError("P2_HISTORY_RUN_ID_INVALID")
    return local_path(root, "data/p2/market/history/"+run_id)


def review_records(directory, selected, before_seconds, after_seconds):
    records = {}
    for index, row in enumerate(selected):
        cutoff = timestamp(row["observation"]["published_at"])
        quotes, coverage = load_window(directory, index, cutoff-timedelta(seconds=before_seconds),
                                        cutoff+timedelta(seconds=after_seconds))
        records[row["key"]] = {"source_revision": row["revision"], **review_window(
            quotes, coverage, cutoff, row["signal_parse"], before_seconds)}
    return records


def validate_bounds(signals, before, after, extended=False):
    ceiling = 21600 if extended else 7200
    if (type(signals) is not int or not 1 <= signals <= 5 or type(before) is not int or
            type(after) is not int or not 1 <= before <= 1800 or
            not 1 <= after <= ceiling or before+after > ceiling):
        raise ValueError("P2_HISTORY_BOUNDS_INVALID")


def run(root, provider, *, command, signals=3, before_seconds=300, after_seconds=1800,
        run_id=None, terminal_path=None, expected_server=None, source_clock="utc", reference_capture_run=None,
        source_factory=HistoricalSource, skip_signals=0, extend_from=None, max_new_pages=180, publication_date=None):
    validate_publication_date(publication_date)
    if not (root/"pyproject.toml").is_file():
        raise ValueError("P2_RUN_FROM_REPOSITORY_ROOT")
    if type(skip_signals) is not int or not 0 <= skip_signals <= 10000:
        raise ValueError("P2_HISTORY_OFFSET_INVALID")
    if type(max_new_pages) is not int or not 1 <= max_new_pages <= 360:
        raise ValueError("P2_HISTORY_PAGE_BUDGET_INVALID")
    if extend_from and (run_id or command != "collect"):
        raise ValueError("P2_HISTORY_EXTENSION_ARGUMENTS_INVALID")
    validate_bounds(signals,before_seconds,after_seconds,bool(extend_from))
    path = local_path(root, "data/p2/raw/journal.jsonl")
    if not path.is_file():
        raise ValueError("P2_NO_RECORDED_DATA")
    if command == "reference" and (not run_id or not reference_capture_run):
        raise ValueError("P2_HISTORY_REFERENCE_RUN_REQUIRED")
    with WriterLock(local_path(root, ".secrets/p2/quotes.lock")), \
            WriterLock(local_path(root, ".secrets/p2/process.lock")):
        journal = Journal(path, {}, maintenance=True)
        expired = journal.expire(load_retention_days(root))
        parse_journal(journal, provider)
        lifecycle = build_lifecycle(journal, provider)
        if run_id:
            directory = directory_for(root, run_id)
            wrapper = json.loads((directory/"manifest.json").read_text())
            manifest = wrapper["manifest"]
            if wrapper["digest"] != fingerprint(manifest) or manifest["version"] != VERSION:
                raise ValueError("P2_HISTORY_HASH_MISMATCH")
            if manifest["source_fingerprint"] != journal.source_fingerprint() or manifest["provider"] != provider:
                raise ValueError("P2_HISTORY_SOURCE_CHANGED")
            signals, before_seconds, after_seconds = (manifest[k] for k in ("signals", "before_seconds", "after_seconds"))
            # Older manifests start at zero; resume uses the saved selection.
            skip_signals = manifest.get("skip_signals", 0)
            if publication_date is not None and publication_date!=manifest.get('publication_date_utc'):
                raise ValueError('P2_HISTORY_SELECTION_OVERRIDE_FORBIDDEN')
            publication_date=manifest.get('publication_date_utc')
            source_clock = manifest["source_clock"]
            validate_bounds(signals,before_seconds,after_seconds,"extended_from" in manifest)
            if source_clock not in {"utc", "icmarkets-server"}:
                raise ValueError("P2_HISTORY_BOUNDS_INVALID")
        else:
            if command != "collect":
                raise ValueError("P2_HISTORY_RUN_REQUIRED")
            parent = None
            if extend_from:
                parent = directory_for(root,extend_from)
                parent_wrapper = json.loads((parent/"manifest.json").read_text())
                prior = parent_wrapper["manifest"]
                if fingerprint(prior)!=parent_wrapper["digest"] or prior["version"]!=VERSION:
                    raise ValueError("P2_HISTORY_HASH_MISMATCH")
                if prior["provider"]!=provider or prior["source_fingerprint"]!=journal.source_fingerprint():
                    raise ValueError("P2_HISTORY_SOURCE_CHANGED")
                if after_seconds <= prior["after_seconds"]:
                    raise ValueError("P2_HISTORY_EXTENSION_MUST_GROW")
                signals,before_seconds,skip_signals,source_clock = (prior["signals"],prior["before_seconds"],
                    prior.get("skip_signals",0),prior["source_clock"])
                if publication_date is not None and publication_date!=prior.get('publication_date_utc'):
                    raise ValueError('P2_HISTORY_SELECTION_OVERRIDE_FORBIDDEN')
                publication_date=prior.get('publication_date_utc')
                validate_bounds(signals,before_seconds,after_seconds,True)
            if not choose(journal,lifecycle,signals,skip_signals,publication_date)[0]:
                # A mistyped/empty day must not replace the latest valid run pointer.
                raise ValueError('P2_HISTORY_NO_PARSED_SIGNALS')
            directory = directory_for(root, utcnow().strftime("%Y%m%dT%H%M%SZ")+"-"+uuid.uuid4().hex[:8])
            directory.mkdir(parents=True, exist_ok=False)
            manifest = {"version": VERSION, "provider": provider, "source_fingerprint": journal.source_fingerprint(),
                        "signals": signals, "before_seconds": before_seconds, "after_seconds": after_seconds,
                        "source_clock": source_clock, "skip_signals": skip_signals, "created_at": utcnow().isoformat()}
            if publication_date is not None:
                manifest['publication_date_utc']=publication_date
            if parent:
                # Create a new run: never rewrite the shorter source manifest/pages.
                manifest.update(extended_from=parent.name,parent_manifest_digest=parent_wrapper["digest"])
            atomic_json(directory/"manifest.json", {"manifest": manifest, "digest": fingerprint(manifest)})
            atomic_json(directory.parent/"latest.json", {"run_id": directory.name})
        selected, universe = choose(journal, lifecycle, signals, skip_signals, publication_date)
        if not selected:
            raise ValueError("P2_HISTORY_NO_PARSED_SIGNALS")
        parent = directory_for(root,manifest["extended_from"]) if "extended_from" in manifest else None
        if parent:
            wrapper = json.loads((parent/"manifest.json").read_text())
            if wrapper["digest"]!=manifest["parent_manifest_digest"] or fingerprint(wrapper["manifest"])!=wrapper["digest"]:
                raise ValueError("P2_HISTORY_HASH_MISMATCH")
        source = None
        downloaded = reused = inherited = total = 0
        try:
            for index, row in enumerate(selected):
                cutoff = timestamp(row["observation"]["published_at"])
                start, end = cutoff-timedelta(seconds=before_seconds), cutoff+timedelta(seconds=after_seconds)
                if end > utcnow():
                    raise ValueError("P2_HISTORY_WINDOW_NOT_FINISHED")
                for page_index, (left, right) in enumerate(pages_for(start, end)):
                    page_path = directory/f"w{index:02d}-p{page_index:03d}.json"
                    if not page_path.exists() and parent and (parent/page_path.name).exists():
                        prior_page,_ = read_page(parent/page_path.name)
                        if (prior_page["start"],prior_page["end"])==(left.isoformat(),right.isoformat()):
                            # Reuse exact whole pages, preserving their real receipt.
                            write_page(page_path,prior_page)
                            inherited += 1
                    if page_path.exists():
                        page, _ = read_page(page_path)
                        reused += 1
                    else:
                        if command in {"inspect", "reference"}:
                            raise ValueError("P2_HISTORY_INCOMPLETE_RESUME_REQUIRED")
                        if downloaded >= max_new_pages:
                            report = {"status":"P2_HISTORY_PARTIAL","state":"PAUSED_PAGE_BUDGET",
                                "run_id":directory.name,"pages_downloaded":downloaded,"pages_reused":reused,
                                "pages_inherited":inherited,"raw_rows_checked":total,
                                "resume_required":True,"saved_review_verified":False,"orders_enabled":False,
                                "heartbeat_at":utcnow().isoformat()}
                            atomic_json(directory/"status.json",report)
                            atomic_json(local_path(root,"data/p2/reports/history_summary.json"),report)
                            return report  # finally closes the terminal; no partial outcome projection.
                        if source is None:
                            settings = load_settings(root/".env")
                            settings = replace(settings, mt5_terminal_path=Path(terminal_path) if terminal_path else settings.mt5_terminal_path,
                                               broker_server=expected_server or settings.broker_server)
                            source = source_factory(settings, source_clock=source_clock)
                            source.initialize()
                            # Current facts are recorded as current, never applied as historical rules.
                            atomic_json(directory/"current_symbol_facts.json", source.specification())
                        for attempt in range(3):
                            try:
                                page = source.read_page(left, right)
                                break
                            except RuntimeError as error:
                                if str(error) != "P2_HISTORY_REQUEST_FAILED" or attempt == 2:
                                    raise
                                source.close()
                                source.initialize()
                        write_page(page_path, page)
                        downloaded += 1
                    if (page["start"], page["end"]) != (left.isoformat(), right.isoformat()):
                        raise ValueError("P2_HISTORY_WINDOW_MISMATCH")
                    total += len(page["rows"])
                    # Each window is independently bounded by load_window. A
                    # multi-signal batch must not inherit the one-window ceiling.
                    # Keep the existing absolute 1.25M-row batch safety ceiling.
                    limit = MAX_EXTENDED_RUN_ROWS if parent else min(MAX_EXTENDED_RUN_ROWS, MAX_RUN_ROWS * signals)
                    if total > limit:
                        raise ValueError("P2_HISTORY_RUN_LIMIT")
                    atomic_json(directory/"status.json", {"state": "READING", "pages_checked": reused+downloaded,
                                "raw_rows": total, "heartbeat_at": utcnow().isoformat(), "orders_enabled": False})
        except BaseException:
            atomic_json(directory/"status.json", {"state": "INTERRUPTED_OR_FAILED", "pages_downloaded": downloaded,
                        "heartbeat_at": utcnow().isoformat(), "orders_enabled": False})
            raise
        finally:
            if source is not None:
                source.close()
        reference_path = directory/"clock_reference_validation.json"
        if command == "reference":
            ref_dir = selected_run(root, reference_capture_run)
            ref_capture = materialize(ref_dir)
            if not ref_capture["quotes_exported"]:
                raise ValueError("P2_HISTORY_REFERENCE_CAPTURE_INVALID")
            reference_quotes = [json.loads(line) for line in (ref_dir/"quotes.jsonl").read_text().splitlines()]
            left = timestamp(reference_quotes[0]["received_at"]).replace(microsecond=0)
            right = left+timedelta(seconds=60)
            ref_page_path = directory/"clock_reference_page.json"
            if ref_page_path.exists():
                ref_page, _ = read_page(ref_page_path)
                if (ref_page["start"],ref_page["end"]) != (left.isoformat(),right.isoformat()):
                    raise ValueError("P2_HISTORY_REFERENCE_WINDOW_MISMATCH")
            else:
                settings = load_settings(root/".env")
                settings = replace(settings, mt5_terminal_path=Path(terminal_path) if terminal_path else settings.mt5_terminal_path,
                                   broker_server=expected_server or settings.broker_server)
                source = source_factory(settings, source_clock=source_clock)
                try:
                    source.initialize()
                    ref_page = source.read_page(left,right)
                    write_page(ref_page_path,ref_page)
                finally:
                    source.close()
            atomic_json(reference_path, {"reference_capture": ref_dir.name})
        reference = None
        if reference_path.exists():
            ref_id = json.loads(reference_path.read_text())["reference_capture"]
            ref_dir = selected_run(root, ref_id)
            ref_capture = materialize(ref_dir)
            if not ref_capture["quotes_exported"]:
                raise ValueError("P2_HISTORY_REFERENCE_CAPTURE_INVALID")
            ref_page, ref_hash = read_page(directory/"clock_reference_page.json")
            reference = compare_reference(ref_page, [json.loads(line) for line in (ref_dir/"quotes.jsonl").read_text().splitlines()])
            reference.update(reference_capture=ref_id, historical_page_digest=ref_hash,
                             live_capture_digest=ref_capture["capture_digest"])
            atomic_json(reference_path, reference)
        atomic_json(directory/"status.json", {"state": "DOWNLOADED_AWAITING_REVIEW", "pages_checked": reused+downloaded,
                                             "heartbeat_at": utcnow().isoformat(), "orders_enabled": False})
        records = review_records(directory, selected, before_seconds, after_seconds)
        result = {"version": VERSION, "run_id": directory.name, "source_fingerprint": journal.source_fingerprint(),
                  "manifest_digest": fingerprint(manifest), "reference_validation": reference,
                  "records": records, "execution_eligible": False}
        old = journal.lifecycle or {}
        extras = {k: old[k] for k in ("shadow_replay", "market_context") if k in old} if all(
            old.get(k) == v for k,v in lifecycle.items()) else {}
        if old.get("history_review") == result and "historical_replay" in old:
            extras["historical_replay"] = old["historical_replay"]
        written = journal.save_lifecycle(lifecycle | extras | {"history_review": result})
        saved = Journal(path, {}, maintenance=True)
        verify_saved_lifecycle(saved)
        saved_selected, _ = choose(saved, lifecycle, signals, skip_signals, publication_date)
        if saved.lifecycle["history_review"] != result or \
                review_records(directory, saved_selected, before_seconds, after_seconds) != records:
            raise ValueError("P2_HISTORY_SAVED_VERIFICATION_FAILED")
        values = list(records.values())
        report = {"status": "P2_HISTORY_REVIEW_OK", "run_id": directory.name, "signals_available": universe,
                  "quote_provenance": "HISTORICAL_BACKFILL", "source_clock": source_clock,
                  "receipt_basis": "ACTUAL_BATCH_RETRIEVAL_NOT_ORIGINAL_TICK_RECEIPT",
                  "signals_reviewed": len(values), "signals_not_selected": universe-len(values),
                  "skip_signals": skip_signals,
                  "publication_date_utc":publication_date,
                  "selection": "LATEST_PUBLICATION_NOT_OUTCOME_SELECTED", "before_seconds": before_seconds,
                  "after_seconds": after_seconds, "pages_downloaded": downloaded, "pages_reused": reused,
                  "pages_inherited": inherited, "extended_from":manifest.get("extended_from"),
                  "raw_rows": total, "distinct_quotes": sum(r["coverage"]["quotes"] for r in values),
                  "context_statuses": dict(Counter(r["context"]["status"] for r in values)),
                  "pre_signal_directions": dict(Counter(r["context"].get("metrics", {}).get("direction", "UNKNOWN")
                      if r["context"].get("metrics") else "UNKNOWN" for r in values)),
                  "path_statuses": dict(Counter(r["initial_level_path"]["status"] for r in values)),
                  "target_observations": {str(i): dict(Counter(t["order_vs_initial_sl"] for r in values
                      for t in r["initial_level_path"]["targets"] if t["target"] == i)) for i in (1,2)},
                  "quality_issues": dict(sum((Counter(r["coverage"]["issues"]) for r in values), Counter())),
                  "reference_validation": reference,
                  "snapshot_written": written, "saved_review_verified": True, "expired_messages": expired,
                  "win_rate": None, "net_pnl": None, "orders_enabled": False, "ml_training_performed": False,
                  "interpretation": "HISTORICAL_INITIAL_LEVEL_OBSERVATIONS_NOT_EXECUTABLE_PERFORMANCE",
                  "generated_at": utcnow().isoformat()}
        report_path = local_path(root, "data/p2/reports/history_summary.json")
        atomic_json(report_path, report)
        if json.loads(report_path.read_text()) != report:
            raise ValueError("P2_HISTORY_SAVED_VERIFICATION_FAILED")
        atomic_json(directory/"status.json", {"state": "STOPPED", "heartbeat_at": utcnow().isoformat(),
                                             "pages_checked": reused+downloaded, "orders_enabled": False})
        return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Bounded read-only P2 historical quote review")
    parser.add_argument("command", choices=("collect", "inspect", "reference"))
    parser.add_argument("--provider", required=True, choices=sorted(PROFILES))
    parser.add_argument("--run-id", help="Resume or inspect an existing run; supports latest")
    parser.add_argument("--signals", type=int, default=3)
    parser.add_argument("--skip-signals", type=int, default=0, help="Skip newest recognized signals before selecting this bounded batch")
    parser.add_argument('--publication-date-utc',dest='publication_date',help='Select publications on this YYYY-MM-DD UTC date; persisted for resume/replay')
    parser.add_argument("--extend-from", help="Create a longer run using the same saved selection; supply --after-seconds")
    parser.add_argument("--max-new-pages", type=int, default=180, help="Pause after this many new one-minute pages (1..360); resume the run")
    parser.add_argument("--before-seconds", type=int, default=300)
    parser.add_argument("--after-seconds", type=int, default=1800)
    parser.add_argument("--terminal-path")
    parser.add_argument("--expected-server")
    parser.add_argument("--source-clock", choices=("utc", "icmarkets-server"), default="utc")
    parser.add_argument("--reference-capture-run", help="Compare a saved live capture with one historical minute")
    args = parser.parse_args(argv)
    try:
        print("P2_HISTORY_STARTING: bounded read-only history; saved pages support resume.", flush=True)
        print(json.dumps(run(Path.cwd().resolve(), **vars(args)), indent=2))
        return 0
    except KeyboardInterrupt:
        print("P2_HISTORY_INTERRUPTED: completed pages retained; resume with --run-id latest")
        return 130
    except Exception as error:
        code = str(error).partition(":")[0]
        if not re.fullmatch(r"P2_[A-Z0-9_]{1,70}", code):
            code = "P2_HISTORY_LOCAL_FAILURE"
        print(f"{code}: see docs/p2_history.md; private details suppressed")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
