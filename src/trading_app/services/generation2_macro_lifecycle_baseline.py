"""Run the paired generation-two price-plus-macro lifecycle experiment."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from trading_app.services.generation2_lifecycle_baseline import (
    FOLDS,
    HORIZONS,
    run_generation2_lifecycle_baseline,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Train paired point-in-time macro lifecycle baselines."
    )
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--macro-snapshot", type=Path, required=True)
    parser.add_argument("--price-only-artifact", type=Path, required=True)
    parser.add_argument("--research-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/models/xauusd/generation2_lifecycle_macro_logistic"),
    )
    parser.add_argument("--l2-strength", type=float, default=0.001)
    parser.add_argument("--confidence-threshold", type=float, default=0.55)
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--learning-rate", type=float, default=0.01)
    parser.add_argument("--batch-size", type=int, default=4096)
    args = parser.parse_args(argv)
    try:
        manifest_path = run_generation2_lifecycle_baseline(
            dataset=args.dataset,
            macro_snapshot=args.macro_snapshot,
            paired_price_only_artifact=args.price_only_artifact,
            output_root=args.output_root,
            research_id=args.research_id,
            l2_strength=args.l2_strength,
            confidence_threshold=args.confidence_threshold,
            epochs=args.epochs,
            learning_rate=args.learning_rate,
            batch_size=args.batch_size,
        )
        report = json.loads(
            (manifest_path.parent / "report.json").read_text(encoding="utf-8")
        )
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as exc:
        print(f"generation-two macro lifecycle baseline failed safely: {exc}", file=sys.stderr)
        return 2
    print("generation-two paired price-plus-macro lifecycle baseline")
    paired = report["paired_price_only_comparison"]
    for fold in FOLDS:
        for horizon in HORIZONS:
            item = paired["folds"][fold][str(horizon)]
            print(
                f"{fold} horizon={horizon}m "
                f"macro={item['macro_ticks_per_row']} "
                f"price_only={item['price_only_ticks_per_row']} "
                f"delta={item['macro_minus_price_ticks_per_row']}"
            )
    summary = report["promotion_summary"]
    print(f"promotion={summary['status']} reason={summary['reason']}")
    print("holdout opened=False orders=False")
    print(f"wrote generation-two macro artifact {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
