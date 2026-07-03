"""Run the paired price-plus-macro lifecycle logistic experiment."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from trading_app.services.lifecycle_logistic_research import (
    HORIZONS,
    _float_values,
    run_lifecycle_logistic_research,
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--macro-features", type=Path, required=True)
    parser.add_argument("--price-only-artifact", type=Path, required=True)
    parser.add_argument("--research-id", required=True)
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("data/models/xauusd/lifecycle_macro_logistic"),
    )
    parser.add_argument("--l2-strengths", default="0.0001,0.001,0.01")
    parser.add_argument("--confidence-thresholds", default="0.5,0.55,0.6")
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--learning-rate", type=float, default=0.01)
    parser.add_argument("--batch-size", type=int, default=4096)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        manifest_path = run_lifecycle_logistic_research(
            lifecycle_dataset=args.dataset,
            macro_feature_dataset=args.macro_features,
            paired_price_only_artifact=args.price_only_artifact,
            output_root=args.output_root,
            research_id=args.research_id,
            l2_strengths=_float_values(args.l2_strengths),
            confidence_thresholds=_float_values(args.confidence_thresholds),
            epochs=args.epochs,
            learning_rate=args.learning_rate,
            batch_size=args.batch_size,
        )
        report = json.loads(
            (manifest_path.parent / "report.json").read_text(encoding="utf-8")
        )
    except (FileExistsError, KeyError, OSError, TypeError, ValueError) as error:
        print(f"lifecycle macro logistic research failed safely: {error}", file=sys.stderr)
        return 2
    comparison = report["paired_price_only_comparison"]
    print("paired lifecycle macro logistic results")
    for horizon in HORIZONS:
        selected = report["horizons"][str(horizon)]["selected"]
        paired = comparison["horizons"][str(horizon)]["test"]
        print(
            f"horizon={horizon}m l2={selected['l2_strength']} "
            f"threshold={selected['confidence_threshold']} "
            f"test_macro={paired['macro_ticks_per_row']} "
            f"test_price_only={paired['price_only_ticks_per_row']} "
            f"test_delta={paired['delta_ticks_per_row']}"
        )
    print(
        f"improved_all={comparison['test_utility_improved_all_horizons']} "
        f"positive_all={comparison['test_utility_positive_all_horizons']} "
        "holdout_opened=False automatic_promotion=False"
    )
    print(f"wrote lifecycle macro logistic artifact {manifest_path.parent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
