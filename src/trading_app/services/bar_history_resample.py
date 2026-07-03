"""CLI for immutable multi-timeframe derivation from native M1 history."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from trading_app.config import load_settings
from trading_app.data_storage.derived_bars import (
    discover_m1_chunk_manifests,
    load_verified_m1_chunk,
    prepare_derivation_request,
    verify_existing_derived_chunk,
    write_derived_chunk,
)
from trading_app.research.bar_resampling import (
    SUPPORTED_TIMEFRAMES,
    resample_complete_m1_bars,
)


@dataclass(frozen=True, slots=True)
class DerivationSummary:
    source_chunks: int
    written_chunks: int
    skipped_existing_chunks: int
    complete_bars: int
    incomplete_buckets: int
    ignored_m1_bars: int
    output_root: Path


def derive_bar_history(
    *,
    source_dataset_root: Path,
    normalized_data_root: Path,
    derivation_id: str,
    timeframes: tuple[str, ...],
) -> DerivationSummary:
    """Derive selected complete UTC intraday bars chunk by chunk."""

    normalized = tuple(value.upper() for value in timeframes)
    if not normalized or len(set(normalized)) != len(normalized):
        raise ValueError("timeframes must be non-empty and unique")
    unsupported = sorted(set(normalized) - set(SUPPORTED_TIMEFRAMES))
    if unsupported:
        raise ValueError(f"unsupported derived timeframes: {', '.join(unsupported)}")
    manifests = discover_m1_chunk_manifests(source_dataset_root)
    derivation_root = prepare_derivation_request(
        dataset_root=source_dataset_root,
        output_root=normalized_data_root,
        derivation_id=derivation_id,
        timeframes=normalized,
    )
    written = 0
    skipped = 0
    complete = 0
    incomplete = 0
    ignored = 0
    previous_end = None
    for source_manifest_path in manifests:
        source_manifest, bars = load_verified_m1_chunk(source_manifest_path)
        start = source_manifest["requested_start"]
        end = source_manifest["requested_end"]
        if previous_end is not None and start != previous_end:
            raise ValueError("source chunk requests are not contiguous")
        previous_end = end
        target_manifest = (
            derivation_root
            / "chunks"
            / str(source_manifest["chunk_id"])
            / "manifest.json"
        )
        if target_manifest.exists():
            verify_existing_derived_chunk(
                target_manifest,
                source_manifest_path=source_manifest_path,
            )
            payload = json.loads(target_manifest.read_text(encoding="utf-8"))
            results = payload["results"]
            skipped += 1
            complete += sum(int(row["complete_bucket_count"]) for row in results)
            incomplete += sum(int(row["incomplete_bucket_count"]) for row in results)
            ignored += sum(int(row["ignored_source_bar_count"]) for row in results)
            continue
        results = tuple(
            resample_complete_m1_bars(bars, timeframe)
            for timeframe in normalized
        )
        write_derived_chunk(
            derivation_root=derivation_root,
            source_manifest=source_manifest,
            source_manifest_path=source_manifest_path,
            results=results,
        )
        written += 1
        complete += sum(row.complete_bucket_count for row in results)
        incomplete += sum(row.incomplete_bucket_count for row in results)
        ignored += sum(row.ignored_source_bar_count for row in results)
    return DerivationSummary(
        source_chunks=len(manifests),
        written_chunks=written,
        skipped_existing_chunks=skipped,
        complete_bars=complete,
        incomplete_buckets=incomplete,
        ignored_m1_bars=ignored,
        output_root=derivation_root,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Derive complete UTC intraday bars from native M1 history."
    )
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--derivation-id", required=True)
    parser.add_argument(
        "--timeframes",
        default=",".join(SUPPORTED_TIMEFRAMES),
        help="comma-separated M3,M5,M10,M15,M30,M45,H1,H4",
    )
    args = parser.parse_args(argv)
    try:
        settings = load_settings(env_file=args.env_file)
        summary = derive_bar_history(
            source_dataset_root=args.input,
            normalized_data_root=(
                settings.data_dir / "normalized" / "mt5" / "xauusd" / "bar_history"
            ),
            derivation_id=args.derivation_id,
            timeframes=tuple(
                value.strip()
                for value in args.timeframes.split(",")
                if value.strip()
            ),
        )
    except (FileExistsError, OSError, ValueError) as exc:
        print(f"bar-history resampling failed safely: {exc}", file=sys.stderr)
        return 2
    print(
        "bar-history resampling summary "
        f"source_chunks={summary.source_chunks} "
        f"written={summary.written_chunks} "
        f"skipped_existing={summary.skipped_existing_chunks} "
        f"complete_bars={summary.complete_bars} "
        f"incomplete_buckets={summary.incomplete_buckets} "
        f"ignored_m1_bars={summary.ignored_m1_bars} "
        f"output={summary.output_root}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
