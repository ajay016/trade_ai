"""Research governance and prospective evaluation helpers."""

from trading_app.research.bar_resampling import (
    SUPPORTED_TIMEFRAMES,
    DerivedMarketBar,
    ResampleResult,
    resample_complete_m1_bars,
)
from trading_app.research.barrier_labels import (
    DEFAULT_BARRIER_CANDIDATES,
    BarrierCandidate,
    BarrierCensorReason,
    BarrierOutcome,
    generate_barrier_label_rows,
)
from trading_app.research.features import (
    DEFAULT_FEATURE_VERSION,
    DEFAULT_FEATURE_WINDOWS,
    M1FeatureSeries,
    feature_names,
    generate_m1_feature_rows,
)
from trading_app.research.dataset_folds import (
    ChronologicalBoundaries,
    ChronologicalSplitConfig,
    DatasetSplit,
    assign_purged_split,
    calculate_chronological_boundaries,
)
from trading_app.research.holdout import (
    ProspectiveHoldoutReport,
    ProspectiveRunEvaluation,
    evaluate_prospective_holdout,
    run_protocol_holdout_collection,
)
from trading_app.research.lifecycle_logistic import (
    BinaryLifecycleModel,
    BinaryStandardizer,
    LifecycleMatrix,
    LifecycleTrainingConfig,
    evaluate_lifecycle_model,
    fit_binary_standardizer,
    lifecycle_references,
    train_binary_lifecycle_model,
)
from trading_app.research.macro_features import (
    MACRO_FEATURE_NAMES,
    MacroFeatureStats,
    generate_macro_feature_rows,
)
from trading_app.research.protocol import (
    build_prospective_protocol,
    load_and_verify_protocol,
    write_locked_protocol,
)
from trading_app.research.native_bar_comparison import (
    NATIVE_TIMEFRAME_MINUTES,
    NativeBarMatch,
    NativeTimeframeComparison,
    compare_native_bars_to_m1,
)
from trading_app.research.session_resampling import (
    SESSION_TIMEFRAME_MINUTES,
    SessionDerivedBar,
    SessionResampleResult,
    resample_icmarkets_session_bars,
)
from trading_app.research.path_labels import (
    DEFAULT_LABEL_HORIZONS,
    LabelCensorReason,
    LabelCostAssumptions,
    M1BarSeries,
    generate_horizon_path_labels,
)
from trading_app.research.position_lifecycle_protocol import (
    PositionLifecycleProtocolConfig,
    build_position_lifecycle_protocol,
    validate_position_lifecycle_protocol,
)
from trading_app.research.position_lifecycle import (
    FeatureCheckpoint,
    LifecycleBuildStats,
    generate_position_lifecycle_rows,
)

__all__ = [
    "SUPPORTED_TIMEFRAMES",
    "NATIVE_TIMEFRAME_MINUTES",
    "DEFAULT_LABEL_HORIZONS",
    "DEFAULT_FEATURE_VERSION",
    "DEFAULT_FEATURE_WINDOWS",
    "DEFAULT_BARRIER_CANDIDATES",
    "SESSION_TIMEFRAME_MINUTES",
    "BarrierCandidate",
    "BarrierCensorReason",
    "BarrierOutcome",
    "BinaryLifecycleModel",
    "BinaryStandardizer",
    "ChronologicalBoundaries",
    "ChronologicalSplitConfig",
    "DatasetSplit",
    "DerivedMarketBar",
    "NativeBarMatch",
    "NativeTimeframeComparison",
    "LabelCensorReason",
    "LabelCostAssumptions",
    "M1FeatureSeries",
    "M1BarSeries",
    "SessionDerivedBar",
    "SessionResampleResult",
    "ProspectiveHoldoutReport",
    "ProspectiveRunEvaluation",
    "PositionLifecycleProtocolConfig",
    "FeatureCheckpoint",
    "LifecycleBuildStats",
    "LifecycleMatrix",
    "LifecycleTrainingConfig",
    "MACRO_FEATURE_NAMES",
    "MacroFeatureStats",
    "ResampleResult",
    "build_prospective_protocol",
    "build_position_lifecycle_protocol",
    "assign_purged_split",
    "calculate_chronological_boundaries",
    "compare_native_bars_to_m1",
    "feature_names",
    "generate_barrier_label_rows",
    "generate_horizon_path_labels",
    "generate_m1_feature_rows",
    "generate_macro_feature_rows",
    "generate_position_lifecycle_rows",
    "load_and_verify_protocol",
    "evaluate_prospective_holdout",
    "evaluate_lifecycle_model",
    "fit_binary_standardizer",
    "lifecycle_references",
    "run_protocol_holdout_collection",
    "resample_complete_m1_bars",
    "resample_icmarkets_session_bars",
    "write_locked_protocol",
    "train_binary_lifecycle_model",
    "validate_position_lifecycle_protocol",
]
