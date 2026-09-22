"""Version-one builder specification, frozen before development labels are read.

These are algorithm definitions, not feature/label implementations. Changes to
any definition require a new protocol version rather than silently changing rows.
"""

from copy import deepcopy

SPECIFICATION = {
    "version": "graph_episode_build_v1",
    "sides": ["LONG", "SHORT"],
    "entry_horizons_minutes": [2, 5, 10, 15, 30, 60, 240],
    "supervision_horizons_minutes": [2, 5, 10, 15, 30, 60],
    "cutoff_exclusive": "2026-07-03T00:00:00+00:00",
    "historical_role": "PREVIOUSLY_INSPECTED_DEVELOPMENT_ONLY",
    "scope": {
        "broker": "ICMarkets", "pricing_type": "STANDARD", "symbol": "XAUUSD",
        "account_type": "demo", "commission_per_lot_per_side": 0,
        "current_terminal_account_is_irrelevant": True,
        "events": "DEFERRED_NO_BOUND_EVENT_SOURCE; do not create placeholder event outcomes",
        "telegram_data": "EXCLUDED",
        "test_holdout_prospective": "SEALED_NO_READ",
    },
    "sampling": {
        "flat": "one row at each UTC minute divisible by 5 with preceding five M1 bars",
        "hourly_seed": "each eligible flat checkpoint at UTC minute 0; independent sides",
        "supervision": "each completed M1 after fill until stop, invalid path or 240m",
        "window_bound": "240m is research censor boundary, not a required live exit",
        "feature_cutoff": "bar end <= checkpoint; tick time < checkpoint; no future revisions",
        "ordering": "checkpoint, side LONG then SHORT, geometry order below, elapsed minute",
        "missing_context": "nullable values plus reason; never zero-fill missing indicators",
        "eligibility": "no mandatory setup, trend, news or higher-timeframe agreement filter",
    },
    "features": {
        "timeframes": ["M1", "M5", "M15", "M30", "H1", "H4", "D1"],
        "bar_boundaries": (
            "M1/M5/M15/M30/H1 UTC-aligned. H4/D1 broker wall-clock midnight with "
            "ICMARKETS_US_DST (UTC+2 winter/+3 US DST); freeze interval endpoints "
            "before aggregation. Only end<=checkpoint; never label these UTC-native H4/D1."
        ),
        "context_completeness": (
            "Use recorded calendar metadata to distinguish expected closures from missing "
            "tradable M1 minutes. No synthetic bars. Unknown calendar or any missing expected "
            "minute makes that context bucket missing. Higher-frame missingness does not "
            "erase otherwise valid M1/M5 checkpoints."
        ),
        "windows": [5, 20, 60],
        "raw": (
            "per timeframe: close return over 1/5/20/60 bars; body=close-open; range=high-low; "
            "upper wick=high-max(open,close); lower wick=min(open,close)-low; gap=open-prev_close; "
            "efficiency=abs(close-close_n)/sum(abs(diff(close)),n), null if denominator=0"
        ),
        "scale": (
            "TR=max(high-low,abs(high-prev_close),abs(low-prev_close)); ATR20=simple mean "
            "of last20 completed TR; V=max(ATR20,median(last20 recorded spreads),tick_size); "
            "all price distances divided by V; raw values retained; no fold-fitted statistics here"
        ),
        "pivots": (
            "for k=2,5: strict high greater than all k left and k right highs, strict low less "
            "than all k left/right lows; ties produce no pivot. Available at rightmost bar end, "
            "never pivot time. Retain last20 confirmed pivots per kind/timeframe."
        ),
        "developing_turn": (
            "distance to rolling prior20 high/low (exclude current bar), signed returns over "
            "1/3 completed bars, return1-return3/3, body/range and upper/lower wick/range; "
            "null ratios for zero range. Do not call a candidate a confirmed pivot."
        ),
        "structure": (
            "last two confirmed highs/lows; differences >0.1V are HH/HL, <-0.1V LH/LL, "
            "otherwise equal. Up=HH+HL, down=LH+LL, else mixed. Close beyond latest confirmed "
            "high/low by0.1V is a break. Record confirmation ages and pivot spacing."
        ),
        "zones": (
            "Process confirmed pivots oldest first separately for highs/lows. Assign to nearest "
            "existing center within0.25V at pivot confirmation (tie oldest), else create. "
            "Center=running arithmetic mean; retain20 pivots and rebuild deterministically "
            "at each checkpoint using only then-available pivots. Zone band=center+/-0.25V. "
            "Contact is bar intersection with band. A new touch requires >=3 bars since last "
            "touch and an intervening close >=0.5V outside band. Count and age touches; "
            "third-touch flag=count>=3, not hindsight third-turn confirmation."
        ),
        "reference_levels": (
            "previous completed broker day/week and fixed UTC sessions ASIA00-08, LONDON08-13, "
            "OVERLAP13-17, NEW_YORK17-22; these are fixed research buckets, not DST claims. "
            "Record high/low and distance only when calendar coverage is complete."
        ),
        "channels": (
            "OLS high line through last3 confirmed highs and low line through last3 lows "
            "using bar ordinal; need3 of each. Evaluate current/previous width, slopes, "
            "distances/V. Width<=0 invalid. Touch=within0.25V, same separated-touch rule; "
            "no line refit with future pivots and no retrospective feature revision."
        ),
        "ranges": (
            "prior20 Donchian high/low excluding current bar; position=(close-low)/(high-low); "
            "compression=range20/range60, null denominator0. Expansion=TR/ATR20. Break=close "
            "outside prior boundary by0.1V. Freeze crossed boundary and V at break for retest."
        ),
        "transforms": (
            "SMA20/60; EMA20/60 seeded by first n-bar SMA then alpha=2/(n+1); distance/V "
            "and one-bar slope/V. RSI14 uses Wilder averages seeded by14 changes (flat50, "
            "gain-only100, loss-only0); one-bar slope. Bollinger20 uses population SD, "
            "+/-2SD, width/V and position. Donchian20 above. Pivot RSI divergence compares "
            "last2 confirmed same-kind pivots with RSI as known at each pivot, emitted only "
            "at second confirmation. Incomplete history is null, not a guessed seed."
        ),
        "execution_context": (
            "spread/V, spread points, last20 spread mean/max; tick count and rate in past1/5m "
            "only where tick coverage verified; M1 tick volume is broker activity not global "
            "volume; UTC session/hour/weekday and missing-context flags"
        ),
        "availability": (
            "Each feature family records available_at, input_end and missing_reason. "
            "Appending future bars must not change earlier feature or setup rows."
        ),
    },
    "setups": {
        "timeframes": ["M5", "M15", "M30", "H1", "H4", "D1"],
        "sides": "evaluate both independently; mirror comparisons for SHORT",
        "states": ["ABSENT", "FORMING", "TRIGGERED", "FAILED", "INVALIDATED", "EXPIRED"],
        "definitions_for_long": {
            "TREND_PULLBACK": "HH+HL context; contact latest confirmed low support band; trigger bullish rejection",
            "ZONE_OR_CHANNEL_REJECTION": "contact support zone with>=2 earlier touches or lower channel; trigger bullish rejection",
            "BREAKOUT_RETEST": "close above prior20 high+0.1V; within next5 bars contact frozen boundary band then close above it",
            "FAILED_BREAK_RECLAIM": "low below prior20 low-0.1V then within3 bars close above frozen boundary+0.1V",
            "RANGE_REVERSAL": "mixed structure and abs(EMA20-EMA60)<=0.5V; contact prior20 low band then bullish rejection",
            "STRUCTURAL_TRANSITION": "previous down structure; close above last confirmed high+0.1V then within5 bars bullish retest",
        },
        "bullish_rejection": "close>open and close>band_center and lower_wick>=body; reverse for bearish",
        "origin": "first bar satisfying forming condition; freeze level, V, origin time and invalidation",
        "invalidation": "LONG level-1V, SHORT level+1V; completed close through boundary invalidates",
        "lifetime_bars": 10,
        "transition_precedence": (
            "terminal state lasts one bar then reset; active invalidation first, age>=10 expires, "
            "TRIGGERED crossing back through frozen level is FAILED, then trigger, then FORMING. "
            "An expired3/5-bar trigger window is FAILED. Missing required context emits ABSENT "
            "with missing reason, never a fabricated strength. Preserve TRIGGERED until terminal."
        ),
        "strength_fields": ["distance_V", "touch_count", "age_bars", "rejection_wick_fraction", "break_distance_V"],
        "policy": "descriptive only; no learned probabilities or automatic orders; ABSENT does not block broad model",
    },
    "labels": {
        "latency_ms": 250,
        "base_slippage_points_per_side": 1,
        "cost_multipliers": [1, 1.5, 2],
        "cost_stress": "hold observed prices/path fixed; multiply observed spread charge and slippage only; no double spread",
        "m1_proxy": (
            "At checkpoint t, use next M1 open whose start>=t+250ms (usually t+1m); "
            "bid=open; ask=open+recorded spread*point. Mark M1_PROXY, not an executable fill. "
            "Record actual proxy entry_time; horizons measured from fill, not signal."
        ),
        "ticks": (
            "TICK_VERIFIED subset: first quote>=t+250ms within5s; reject crossed/nonpositive "
            "quotes; max internal quote gap5s; mark censor on any longer gap. Long entry ask "
            "plus slip, exits bid minus slip; SHORT opposite. Keep separate linked tier rows."
        ),
        "proxy_ask": "M1 bid OHLC+that bar's recorded spread*point; variable intrabar spread is unknown",
        "path": (
            "endpoint at fill+horizon using executable side; MFE=max(exit_side-entry) and "
            "MAE=max(entry-exit_side) for LONG, reverse SHORT, floored0, earliest event tie. "
            "M1 endpoint=last complete bar close at boundary, event times interval-censored; "
            "tick endpoint=last quote<=boundary aged<=5s. Express ticks via source tick_size."
        ),
        "stops": ["STRUCTURE_20", "VOL_1_0", "VOL_1_5", "VOL_2_0"],
        "geometry": (
            "Freeze past-only V and prior20 extremes at decision. STRUCTURE_20 below bid low "
            "for LONG/above reconstructed ask high for SHORT plus one base slippage buffer; "
            "VOL distance=1/1.5/2*V from side-correct reference at decision. Tick-grid round "
            "stops away from reference, zones away in favorable direction. Deduplicate equal "
            "stop prices by listed geometry order. Validate positive distance at actual fill. "
            "Zones=1/2/3 times entry-to-stop distance; diagnostic, never forced live exits."
        ),
        "wait": (
            "pullback and continuation at0.25V from decision reference ASK for LONG/BID for "
            "SHORT; expiry15m; no fill from before latency. M1 intrabar trigger gives interval "
            "censor if ordering unknown, never exact limit fill. No hindsight-best wait label."
        ),
        "supervision": (
            "hourly two-sided seeds; canonical stop distance=max(STRUCTURE_20,1.5V) capped2V; "
            "missing structure permits1.5V with flag. No rows after first hard-stop touch; "
            "remaining labels end at stop or source/censor/240m boundary. Immediate close and "
            "incremental remaining net movement are separate; do not charge entry costs twice."
        ),
        "censoring": [
            "MISSING_EXECUTABLE_MINUTE", "STALE_OR_CROSSED_QUOTE", "AMBIGUOUS_M1_BARRIER_ORDER",
            "SCHEDULED_MARKET_CLOSURE", "SOURCE_END", "FOLD_BOUNDARY_CROSSING",
            "HARD_STOP_ALREADY_ENDED_EPISODE", "MISSING_REQUIRED_SWAP_OR_BROKER_RULE",
        ],
        "censor_policy": (
            "per side/geometry/horizon; same-M1 stop+zone is censored unless bound ticks resolve "
            "ordering. No interpolation across closures or outages, no post-stop recovery, "
            "no wins/losses assigned to censor. Do not impute current broker rules historically. "
            "Unavailable rules block executable geometry claims; descriptive paths stay separate."
        ),
        "no_hindsight_actions": True,
        "no_1440m_labels": "daily closures require a future explicit carry/swap contract",
    },
    "outputs": {
        "features.jsonl.gz": ["checkpoint_id", "checkpoint_utc", "available_at", "feature_version", "values", "quality", "missing_reasons"],
        "setups.jsonl.gz": ["checkpoint_id", "side", "timeframe", "family", "state", "origin_at", "available_at", "level", "invalidation", "strengths", "missing_reason"],
        "paths.jsonl.gz": ["checkpoint_id", "side", "fidelity", "entry_time", "horizon_minutes", "endpoint_net_ticks", "mfe_ticks", "mae_ticks", "event_interval", "censor_reason", "label_end"],
        "geometry.jsonl.gz": ["checkpoint_id", "side", "geometry_id", "fidelity", "stop", "zones", "first_event", "event_interval", "feasibility", "censor_reason", "label_end"],
        "wait.jsonl.gz": ["checkpoint_id", "side", "probe_id", "fidelity", "fill_or_expiry", "entry_time", "horizon_minutes", "path_values", "censor_reason", "label_end"],
        "supervision.jsonl.gz": ["episode_id", "checkpoint_utc", "side", "fidelity", "headroom_ticks", "immediate_close_net_ticks", "remaining_path", "censor_reason", "label_end"],
        "folds.json": "explicit development FIT/CALIBRATION/VALIDATION intervals; no TEST partition",
        "quality_report.json": "counts by month/session/side/family/tier/horizon and missing/censor reason; invariant failures",
        "manifest.json": "protocol/source hashes, row/file hashes, code revision, schemas, bounds, quality status",
        "types": (
            "UTC ISO timestamps; IDs strings from canonical SHA256 identity tuples; enums per "
            "spec; finite numeric values or null with reason; path_values/remaining_path keyed "
            "by declared horizon; event_interval=[earliest,latest]; no NaN/Infinity"
        ),
        "identity": "ICMarkets_STANDARD,XAUUSD,checkpoint; append side,geometry,entry_mode for episodes",
        "physical_layout": "separate monthly gzip tables, deterministic gzip mtime=0; no future targets in feature files",
    },
    "fold_rules": {
        "minimum_fit_months": 12, "calibration_months": 1, "validation_months": 1,
        "step_months": 1, "purge_minutes": 1440, "embargo_minutes": 1440,
        "purge_reason": "retain conservative parent contract gap, covers waited/supervision paths too",
        "row_admission": (
            "half-open decision interval plus label_end strictly before interval end; "
            "keep whole episode in one role, never split overlapping episodes across roles; "
            "earlier validation may enter later FIT, only chronological development evidence"
        ),
        "fitting": "scalers/regimes/selection fit on FIT only; calibrate on later CALIBRATION; no fitting now",
    },
    "ablations": [
        "RAW_PATH_COST_TIME", "ADD_STRUCTURE_ZONES_CHANNELS", "ADD_COMPACT_TRANSFORMS",
        "ADD_EXECUTION_SESSION_QUALITY", "SETUPS_ALONE", "BROAD_PLUS_SETUP_STATES",
        "LEAVE_ONE_SETUP_FAMILY_OUT", "SETUPS_WITHOUT_TRANSFORMS", "SETUPS_WITHOUT_EXECUTION_CONTEXT",
    ],
    "deferred": "event/macro ablation until independently bound as-of source; model grid and ML protocol later",
    "quality": {
        "hard_fail": [
            "SOURCE_HASH_OR_IDENTITY_CHANGED", "DUPLICATE_OR_UNORDERED_KEYS", "FEATURE_AVAILABLE_AFTER_DECISION",
            "FUTURE_APPEND_CHANGED_PAST", "LABEL_IN_FEATURE_FILE", "FOLD_OR_EPISODE_LEAKAGE",
            "INVALID_SIDE_COST_ACCOUNTING", "ROW_COUNT_DOES_NOT_RECONCILE", "SEALED_SOURCE_OPENED",
        ],
        "diagnostics_not_profitability_gates": [
            "warmup/missing higher-frame rows", "censor distribution", "setup counts",
            "tick versus proxy disagreement", "capacity versus realized output counts",
        ],
        "publication": "atomic new directory; refuse overwrite; manifest last; partial output not consumable",
    },
    "next_action": "BUILD_DECISION_EPISODE_DEVELOPMENT_DATASET",
}


def builder_specification() -> dict:
    """Return an independent copy so callers cannot mutate the frozen defaults."""
    return deepcopy(SPECIFICATION)
