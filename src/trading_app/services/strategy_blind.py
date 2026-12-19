"""Offline review: build, inspect, or reconcile two independently returned files."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.decision_episodes import blind_shapes as blind
from trading_app.decision_episodes.artifacts import _contained, read_metadata
from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.protocol import content_hash
from trading_app.decision_episodes.shape_agreement import evaluate, validate

TEMPLATE = Path(blind.__file__).with_name("shape_review.html")


def page(packet):
    template = TEMPLATE.read_text(encoding="utf-8")
    raw = json.dumps(packet, separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    if template.count("__BLIND_PACKET__") != 1:
        raise ValueError("missing or ambiguous packet marker")
    return template.replace("__BLIND_PACKET__", raw).encode()


def material(root):
    study, packets = blind.packets(*blind.source(root))
    pages = {f"review-{k}.html": page(v) for k, v in packets.items()}
    # Bind the exact survey delivered, as well as the underlying chart data.
    study["pages"] = {k: hashlib.sha256(v).hexdigest() for k, v in pages.items()}
    return study, packets, pages


def check(folder, study):
    private, _, _ = read_metadata(_contained(folder, folder / "private.json"))
    if content_hash(private) != content_hash(study):
        raise ValueError("study changed; do not mix batches")
    for name, expected in study["pages"].items():
        if file_hash(_contained(folder, folder / name)) != expected:
            raise ValueError("review packet hash mismatch")


def build(root):
    folder = _contained(root, root / blind.OUTPUT)
    if folder.exists():
        raise FileExistsError("study exists; use status instead")
    study, _, pages = material(root)
    folder.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder.parent, prefix=".review-") as name:
        temp = Path(name)
        (temp / "returns").mkdir()
        _write_json(temp / "private.json", study)
        for filename, payload in pages.items():
            (temp / filename).write_bytes(payload)
        check(temp, study)
        temp.rename(folder)
    return folder


def review(root, *, score=False):
    folder = _contained(root, root / blind.OUTPUT)
    if not folder.is_dir():
        raise ValueError("blind study missing; check root and build once")
    study, packets, _ = material(root)
    check(folder, study)
    responses, digests = {}, {}
    for slot in blind.REVIEWERS:
        path = _contained(folder, folder / "returns" / f"review-{slot}.json")
        if path.exists():
            data, digest, _ = read_metadata(path)
            validate(packets[slot], data)
            responses[slot] = data
            digests[slot] = digest

    dest = _contained(folder, folder / "assessment")
    result = dict(study=blind.STUDY, binding=study["binding"], sample=study["summary"],
                  charts=len(study["rows"]), received=list(responses),
                  ml_training_performed=False, orders_enabled=False)
    if len(responses) < len(blind.REVIEWERS):
        if dest.exists():
            raise ValueError("a scored review is now missing")
        if score:
            raise ValueError("two complete independent reviews required; no labels written")
        return dict(**result, status="WAITING_FOR_INDEPENDENT_REVIEWS", agreement=None)
    report, labels = evaluate(study, packets, responses)
    report["response_sha256"] = digests
    report["labels_sha256"] = content_hash(labels)
    # An assessment is append-only. A status check can detect edits to either
    # vote file or the resulting artifact; it never publishes labels.
    files = {"report.json": report, "labels.json": {"labels": labels}}
    if score:
        if dest.exists():
            raise FileExistsError("assessment exists; use status instead")
        with TemporaryDirectory(dir=folder, prefix=".assessment-") as name:
            temp = Path(name)
            for key, value in files.items():
                _write_json(temp / key, value)
            temp.rename(dest)
    if not dest.exists():
        return dict(**result, status="READY_TO_SCORE", agreement=None)
    for key, value in files.items():
        if content_hash(read_metadata(_contained(dest, dest / key))[0]) != content_hash(value):
            raise ValueError("assessment or returned reviews changed")
    return dict(**result, status=report["status"], agreement=report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "status", "score"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    root = Path.cwd().resolve()
    try:
        if args.action == "build":
            build(root)
        info = review(root, score=args.action == "score")
    except (OSError, KeyError, ValueError) as exc:
        parser.exit(1, f"Blind review stopped: {exc}\n")
    if args.json:
        print(json.dumps(info, indent=2, allow_nan=False))
        return
    print(info["status"], blind.STUDY)
    for role, sample in info["sample"].items():
        print(role, "charts:", sample["charts"], "all 112 inputs:", sample["all_inputs_present"])
    print("Charts per reviewer:", info["charts"], "complete reviews:", len(info["received"]), "/ 2")
    print("Review folder:", blind.OUTPUT)
    if info["agreement"]:
        report = info["agreement"]
        print("Eligible for recognition pilot only:", report["eligible"])
        for family, metrics in report["metrics"].items():
            for role, values in metrics.items():
                print(family, role, "agreed:", values["agreed"], "kappa:", values["kappa"],
                      "failures:", values["failures"])
    else:
        print("No measured agreement yet.")
    print("No training, trade outcomes or orders.")


if __name__ == "__main__":
    main()
