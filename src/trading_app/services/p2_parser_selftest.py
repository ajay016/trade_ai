"""Saved, inspectable synthetic parser smoke; no credentials or network needed."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from trading_app.p2.config import local_path
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.synthetic import CHAT, PROVIDER, cases
from trading_app.p2.storage.journal import Journal, atomic_json, utcnow


def run_selftest():
    start = perf_counter()
    fixtures = cases()
    with TemporaryDirectory(prefix="p2_parser_synthetic_") as temporary:
        path = Path(temporary) / "journal.jsonl"
        journal = Journal(path, {CHAT: PROVIDER})
        journal.commit([event for _, event, _, _ in fixtures])
        summary = parse_journal(journal, PROVIDER)
        # Reopen actual durable bytes, then assert fixed expectations. These are
        # invented examples; saved details are safe to inspect in agent context.
        reopened = Journal(path, {CHAT: PROVIDER})
        by_id = {r["observation"]["message_id"]: r for r in reopened.rows.values()}
        samples = []
        for name, event, status, action in fixtures:
            parsed = by_id[event.message_id]["signal_parse"]
            assert (parsed["status"], parsed["action"]) == (status, action), name
            assert parsed["execution_eligible"] is False
            samples.append({"fixture": name, "synthetic_text": event.text or event.caption,
                            "result": parsed})
        assert parse_journal(reopened, PROVIDER)["results_written"] == 0
        reopened.purge_provider(PROVIDER)
        erased = Journal(path, {}, maintenance=True)
        assert not erased.rows and "signal_parse" not in path.read_text()
    return {"status": "P2_PARSER_SYNTHETIC_OK", "generated_at": utcnow().isoformat(),
            "synthetic_only": True, "fixture_count": len(fixtures),
            "elapsed_seconds": round(perf_counter() - start, 4), "parse_summary": summary,
            "durable_replay_verified": True, "repeat_writes": 0,
            "purge_removed_source_and_parses": True, "samples": samples}


def main():
    report = run_selftest()
    path = local_path(Path.cwd().resolve(), "data/p2/reports/parser_selftest.json")
    atomic_json(path, report)
    print(json.dumps({key: value for key, value in report.items() if key != "samples"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
