"""Replay a single channel export offline, or measure real API usage without trading."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
import json
from pathlib import Path
import sys
from threading import Event

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "web")]

from operations.fallback_api import FallbackFailure, propose
from trading_app.p2.signals.fallback import gold_weekend_closed, model_text, observation, route
from trading_app.p2.signals.workflow import understand


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipts", type=Path)
    parser.add_argument("--chat-id", required=True, type=int)
    parser.add_argument("--provider", default="fxtradingvision_vip")
    parser.add_argument("--paid-report", type=Path, help="Enable paid calls and create a new JSON-lines usage report.")
    args = parser.parse_args()
    rows = json.loads(args.receipts.read_text(encoding="utf-8-sig"))
    seen, parents, counts, jobs = set(), {}, Counter(), []
    for row in sorted(rows, key=lambda row: row["sequence"]):
        p = row["payload"]
        event = observation(p, args.chat_id)
        revision = tuple(p[k] for k in ("message_id", "kind", "published_at", "edited_at", "reply_to", "reply_to_chat_id", "text"))
        if revision in seen:
            counts["duplicate"] += 1
            continue
        seen.add(revision)
        state = route(event, args.provider, now=datetime.fromisoformat(row["received_at"]))
        counts[state] += 1
        if state == "candidate":
            jobs.append((row["sequence"], event.message_id, model_text(event.text), parents.get(event.reply_to_message_id)))
        entries = [op for op in understand(event, args.provider).operations if op.action == "ENTRY"]
        parents[event.message_id] = {"trade_entry_side": entries[0].side} if len(entries) == 1 else None
    print(json.dumps(dict(receipts=len(rows), routes=counts)), flush=True)
    if not args.paid_report:
        return
    from config.settings import SIGNAL_FALLBACK_API_KEY, SIGNAL_FALLBACK_MODEL
    if not SIGNAL_FALLBACK_API_KEY or gold_weekend_closed(datetime.now(UTC)):
        raise SystemExit("Replay unavailable: missing key or gold weekend closure.")
    stop = Event()

    def measure(job):
        seq, mid, text, context = job
        result = dict(sequence=seq, message_id=mid, model=SIGNAL_FALLBACK_MODEL)
        if stop.is_set() or gold_weekend_closed(datetime.now(UTC)):
            return dict(result, state="skipped")
        try:
            answer = propose(text, context, SIGNAL_FALLBACK_API_KEY, SIGNAL_FALLBACK_MODEL, 30,
                             record_usage=lambda usage: result.update(usage=usage))
            result["state"] = answer["outcome"]
        except FallbackFailure as exc:
            result["state"] = str(exc)
            if str(exc) in {"invalid_key", "permission_denied", "quota_or_rate_limit", "insufficient_quota", "unavailable"}:
                stop.set()
        return result

    outcomes = Counter()
    with args.paid_report.open("x", encoding="utf-8") as report, ThreadPoolExecutor(max_workers=3) as pool:
        for row in pool.map(measure, jobs):
            outcomes[row["state"]] += 1
            report.write(json.dumps(row) + "\n")
            report.flush()
    print(json.dumps(outcomes))


if __name__ == "__main__":
    main()
