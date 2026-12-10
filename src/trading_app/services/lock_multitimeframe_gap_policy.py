"""Supersede the XAUUSD candidate with a no-outcome execution-aware gap policy."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Mapping

from trading_app.data_storage.multitimeframe_candidate_protocols import (
    load_multitimeframe_candidate_protocol,
    write_multitimeframe_candidate_protocol,
)
from trading_app.research.multitimeframe_candidate_protocol import (
    supersede_with_execution_aware_gap_policy,
)

_FORBIDDEN_RESULT_KEYS = {
    "pnl", "net_pnl", "expectancy", "profit_factor", "entry_price",
    "exit_price", "stop_price", "win_rate", "trade_returns",
}


def lock_gap_policy(
    *, base_protocol_path: Path, gap_audit: Path, output_root: Path,
    protocol_id: str,
) -> Path:
    """Verify timestamp-only evidence and write one immutable successor."""

    base = load_multitimeframe_candidate_protocol(base_protocol_path)
    manifest_path = gap_audit / "manifest.json"
    manifest = _read_json(manifest_path)
    if manifest.get("source") != "xauusd_multitimeframe_quote_gap_feasibility":
        raise ValueError("source is not a quote-gap feasibility audit")
    report_path = _verified_report(gap_audit, manifest)
    report = _read_json(report_path)
    if report.get("protocol_id") != base.get("protocol_id"):
        raise ValueError("gap audit does not belong to the base protocol")
    # The legacy real artifact lacks explicit provenance flags. Fail closed on
    # any outcome-like result field and record that limitation in the successor.
    present_keys = {str(key).lower() for key in _walk_keys(report)}
    forbidden = sorted(present_keys & _FORBIDDEN_RESULT_KEYS)
    if forbidden:
        raise ValueError(f"gap audit contains forbidden outcome fields: {forbidden}")
    for key in (
        "price_values_used", "outcome_files_opened", "holdout_file_opened",
        "prospective_outcomes_opened", "ml_training_performed", "orders_enabled",
    ):
        if key in manifest and manifest[key] is not False:
            raise ValueError(f"unsafe gap-audit manifest flag: {key}")

    protocol = supersede_with_execution_aware_gap_policy(
        base,
        protocol_id=protocol_id,
        gap_audit=str(gap_audit),
        gap_manifest_sha256=_sha256(manifest_path),
        gap_report_sha256=_sha256(report_path),
        gap_report=report,
    )
    return write_multitimeframe_candidate_protocol(
        output_root=output_root, protocol=protocol
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-protocol", type=Path, required=True)
    parser.add_argument("--gap-audit", type=Path, required=True)
    parser.add_argument("--protocol-id", required=True)
    parser.add_argument(
        "--output-root", type=Path,
        default=Path("data/research_protocols/xauusd/multitimeframe_candidates"),
    )
    args = parser.parse_args(argv)
    try:
        manifest = lock_gap_policy(
            base_protocol_path=args.base_protocol,
            gap_audit=args.gap_audit,
            output_root=args.output_root,
            protocol_id=args.protocol_id,
        )
        protocol = load_multitimeframe_candidate_protocol(manifest.parent)
    except (FileExistsError, KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"execution-aware gap policy lock failed safely: {exc}", file=sys.stderr)
        return 2
    policy = protocol["execution_assumptions"]["gap_policy"]
    print(
        f"locked execution-aware gap policy entry_freshness_s="
        f"{policy['entry_quote_freshness_seconds']} in_position_gap_s="
        f"{policy['in_position_max_unobserved_seconds']} minimum_positions="
        f"{protocol['one_time_acceptance_gate']['minimum_independent_positions']}"
    )
    print("outcomes_opened=False training=False shadow=False orders=False")
    print(f"wrote superseding candidate protocol {manifest.parent}")
    return 0


def _verified_report(root: Path, manifest: Mapping[str, Any]) -> Path:
    files = manifest.get("files", {})
    record = files.get("report.json") or files.get("report")
    if not isinstance(record, Mapping):
        raise ValueError("gap-audit manifest has no report record")
    path = root / str(record.get("path", ""))
    if not path.is_file() or _sha256(path) != str(record.get("sha256")):
        raise ValueError("gap-audit report is missing or has a hash mismatch")
    return path


def _walk_keys(value: object):
    if isinstance(value, Mapping):
        for key, item in value.items():
            yield key
            yield from _walk_keys(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk_keys(item)


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"JSON root must be an object: {path}")
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
