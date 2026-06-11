#!/usr/bin/env python3
"""Backtest a continuous material-cash slow-tail filter for Phase 2 R-C.

Default allocation is a static equal-weight G/D risky sleeve R.  Each day estimates the
forward 63d R-C mean from historical analogs with at least as bad a continuous
score as today, using only labels that would have been fully realized by that
date.  The policy converts that estimate, its trend, and its acceleration into
a continuous cash_raw weight.  Cash only becomes active when cash_raw is at
least 30%; entry to C is immediate, while re-entry to R is smoothed.
"""

from __future__ import annotations

import math
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd


HORIZON = 63
MIN_TRAIN = 504
SIGNAL_Z_MIN_PERIODS = 63
TRADING_DAYS = 252
PRIMARY_COST_BPS = 10
TRANSACTION_COST_BPS = (0, 5, 10, 20)
MAIN_START_DATE = "2018-06-28"
POST_2022_START_DATE = "2022-01-03"
VALIDATION_INITIAL_TRAIN_WINDOW = 252
VALIDATION_TEST_BLOCK = 63
ROLLING_TRAIN_WINDOW = 756

TAIL_MIN_N = (20, 40, 63)
SMOOTH_SPANS = (5, 10, 21)
ACCEL_LOOKBACKS = (5, 10, 21)
MAX_CASH_TILT = (0.50, 0.75, 1.00)
CASH_TAU = (0.75, 1.00, 1.25)
CASH_CONVEXITY = (2.0, 3.0, 4.0)
MATERIAL_CASH_THRESHOLD = 0.30
ETA_EXIT = 0.25
COMPONENT_SETS = ("compact", "low_compensation", "all_v4", "rate_path")

COMPONENTS = {
    "all_v4": [
        "cash_rising_smooth",
        "r_strength_smooth_x_low_vol_smooth",
        "r_strength_smooth_x_low_vol_smooth_x_low_vix_smooth",
        "r_strength_smooth_x_low_vix_smooth",
        "cash_high_smooth_x_r_strength_smooth_x_low_vix_smooth",
        "cash_high_smooth_x_r_strength_smooth_x_low_vol_smooth",
        "rate_headwind_smooth",
        "rate_headwind_smooth_x_vix_spike_smooth",
        "rate_headwind_smooth_x_credit_riskoff_smooth",
        "rate_headwind_smooth_x_r_underwater_smooth",
        "drawdown_smooth_x_rate_headwind_smooth_x_credit_riskoff_smooth",
    ],
    "low_compensation": [
        "cash_rising_smooth",
        "r_strength_smooth_x_low_vol_smooth",
        "r_strength_smooth_x_low_vol_smooth_x_low_vix_smooth",
        "r_strength_smooth_x_low_vix_smooth",
        "cash_high_smooth_x_r_strength_smooth_x_low_vix_smooth",
        "cash_high_smooth_x_r_strength_smooth_x_low_vol_smooth",
    ],
    "rate_path": [
        "rate_headwind_smooth",
        "rate_headwind_smooth_x_vix_spike_smooth",
        "rate_headwind_smooth_x_credit_riskoff_smooth",
        "rate_headwind_smooth_x_r_underwater_smooth",
        "drawdown_smooth_x_rate_headwind_smooth_x_credit_riskoff_smooth",
    ],
    "compact": [
        "cash_rising_smooth",
        "r_strength_smooth_x_low_vol_smooth",
        "rate_headwind_smooth",
    ],
}

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "src"))

from phase2_cash_filters.risk_sleeves import load_qqq_schd_divo_risk_sleeve

OUT_DIR = ROOT / "data" / "phase2" / "rc_slow_tail_continuous_material_smooth_reentry_policy_v1"
INPUT_DIR = OUT_DIR / "inputs"
TABLE_DIR = OUT_DIR / "tables"
REPORT_DIR = OUT_DIR / "reports"
SOURCE_PANEL_PATH = (
    ROOT
    / "data"
    / "phase2"
    / "rc_candidate_structure_screen_v3"
    / "inputs"
    / "phase2_rc_state_panel.csv"
)
FEATURE_PANEL_PATH = INPUT_DIR / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_feature_panel.csv"
ARCHIVE_FEATURE_PANEL_PATH = (
    ROOT
    / "data"
    / "phase2"
    / "archive"
    / "rc_slow_tail_continuous_material_smooth_reentry_policy_v1"
    / "inputs"
    / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_feature_panel.csv"
)
PHASE1_FEATURE_PANEL_PATH = ROOT / "data" / "phase1" / "smooth_score_policy_v1" / "inputs" / "smooth_score_policy_v1_feature_panel.csv"

warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)


def repo_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def ensure_dirs() -> None:
    for path in (INPUT_DIR, TABLE_DIR, REPORT_DIR):
        path.mkdir(parents=True, exist_ok=True)


def read_panel() -> pd.DataFrame:
    for path in (SOURCE_PANEL_PATH, FEATURE_PANEL_PATH, ARCHIVE_FEATURE_PANEL_PATH):
        if path.exists():
            panel = pd.read_csv(path, encoding="utf-8-sig", parse_dates=["date"])
            panel = panel.sort_values("date").drop_duplicates("date", keep="last").reset_index(drop=True)
            return prepare_independent_r_panel(panel)
    raise FileNotFoundError("No Phase 2 slow-tail input panel or archived feature panel found.")


def rolling_cum_return(series: pd.Series, window: int) -> pd.Series:
    return (1.0 + series.astype(float)).rolling(window, min_periods=window).apply(np.prod, raw=True) - 1.0


def forward_cum_return(series: pd.Series, horizon: int) -> pd.Series:
    values = series.to_numpy(dtype=float)
    out = np.full(len(values), np.nan, dtype=float)
    for idx in range(len(values)):
        window = values[idx + 1 : idx + horizon + 1]
        if len(window) == horizon and np.isfinite(window).all():
            out[idx] = float(np.prod(1.0 + window) - 1.0)
    return pd.Series(out, index=series.index)


def drawdown_series(returns: pd.Series) -> pd.Series:
    wealth = (1.0 + returns.astype(float)).cumprod()
    return wealth / wealth.cummax() - 1.0


def clean_old_derived_columns(panel: pd.DataFrame) -> pd.DataFrame:
    drop_prefixes = (
        "phase1_",
        "z_",
        "all_v4_",
        "low_compensation_",
        "rate_path_",
        "compact_",
        "bad_score_",
        "dyn_",
    )
    drop_exact = {"rc_return", "r_return", "r_drawdown", "r_vol_63d", "rc_vol_63d"}
    drop_cols: list[str] = []
    for col in panel.columns:
        if col in drop_exact:
            drop_cols.append(col)
        elif col.startswith(drop_prefixes):
            drop_cols.append(col)
        elif col.startswith("future_r_") or col.startswith("future_rc_return_"):
            drop_cols.append(col)
        elif col.startswith("r_trailing_") or col.startswith("rc_trailing_"):
            drop_cols.append(col)
        elif col.endswith("_smooth") or "_smooth_x_" in col:
            drop_cols.append(col)
    return panel.drop(columns=[c for c in drop_cols if c in panel.columns], errors="ignore").copy()


def prepare_independent_r_panel(panel: pd.DataFrame) -> pd.DataFrame:
    """Use a static 50/50 G/D risky sleeve with G=QQQ and D=50/50 SCHD/DIVO."""
    out = clean_old_derived_columns(panel)
    sleeve = load_qqq_schd_divo_risk_sleeve(ROOT)
    return_cols = ("qqq_return", "schd_return", "divo_return", "g_return", "d_return", "r_return")
    out = out.drop(columns=[c for c in return_cols if c in out.columns], errors="ignore")
    out = out.merge(sleeve[["date", *return_cols]], on="date", how="left")
    out["g_return"] = out["qqq_return"].astype(float)
    out["d_return"] = 0.5 * out["schd_return"].astype(float) + 0.5 * out["divo_return"].astype(float)
    out["r_return"] = 0.5 * out["g_return"].astype(float) + 0.5 * out["d_return"].astype(float)
    out["rc_return"] = out["r_return"] - out["c_return_rf"].astype(float)
    out["r_drawdown"] = drawdown_series(out["r_return"])
    for horizon in (21, 63, 126, 252):
        out[f"r_trailing_{horizon}d"] = rolling_cum_return(out["r_return"], horizon)
        out[f"rc_trailing_{horizon}d"] = rolling_cum_return(out["rc_return"], horizon)
    out["r_vol_63d"] = out["r_return"].rolling(63, min_periods=63).std(ddof=0) * math.sqrt(TRADING_DAYS)
    out["rc_vol_63d"] = out["rc_return"].rolling(63, min_periods=63).std(ddof=0) * math.sqrt(TRADING_DAYS)
    for horizon in (21, 63, 126):
        out[f"future_r_{horizon}d"] = forward_cum_return(out["r_return"], horizon)
        out[f"future_rc_return_{horizon}d"] = forward_cum_return(out["rc_return"], horizon)
    return out.replace([np.inf, -np.inf], np.nan)


def max_drawdown(returns: pd.Series) -> float:
    ret = returns.dropna()
    if ret.empty:
        return np.nan
    wealth = (1.0 + ret).cumprod()
    peak = wealth.cummax()
    return float((wealth / peak - 1.0).min())


def performance_metrics(group: pd.DataFrame) -> dict[str, float | int | str]:
    group = group.dropna(subset=["net_return"]).sort_values("date")
    n = len(group)
    years = n / TRADING_DAYS if n else np.nan
    total = float((1.0 + group["net_return"]).prod() - 1.0) if n else np.nan
    cagr = float((1.0 + total) ** (1.0 / years) - 1.0) if years and years > 0 and total > -1 else np.nan
    daily_std = float(group["net_return"].std(ddof=0)) if n else np.nan
    ann_vol = float(daily_std * math.sqrt(TRADING_DAYS)) if n else np.nan
    sharpe = float(group["net_return"].mean() / daily_std * math.sqrt(TRADING_DAYS)) if daily_std and daily_std > 1e-12 else np.nan
    mdd = max_drawdown(group["net_return"])
    downside = group.loc[group["net_return"] < 0, "net_return"]
    downside_dev = float(downside.std(ddof=0) * math.sqrt(TRADING_DAYS)) if len(downside) else np.nan
    trigger_share = float((group["cash_weight"] > 0.01).mean()) if n else np.nan
    return {
        "n_days": int(n),
        "start_date": group["date"].min().date().isoformat() if n else "",
        "end_date": group["date"].max().date().isoformat() if n else "",
        "total_return": total,
        "cagr": cagr,
        "ann_vol": ann_vol,
        "sharpe": sharpe,
        "sortino": float(cagr / downside_dev) if downside_dev and downside_dev > 0 else np.nan,
        "max_drawdown": mdd,
        "calmar": float(cagr / abs(mdd)) if mdd and mdd < 0 else np.nan,
        "annual_turnover": float(group["daily_turnover"].sum() / years) if years and years > 0 else 0.0,
        "avg_risk_weight": float(group["risk_weight"].mean()) if n else np.nan,
        "avg_cash_weight": float(group["cash_weight"].mean()) if n else np.nan,
        "trigger_share": trigger_share,
        "final_wealth": float((1.0 + group["net_return"]).cumprod().iloc[-1]) if n else np.nan,
    }


def benchmark_returns(features: pd.DataFrame, cost_bps: float = PRIMARY_COST_BPS) -> pd.DataFrame:
    rows = []
    for name, risk_weight in {
        "benchmark_100_r": 1.0,
        "benchmark_50_50_rc": 0.5,
        "benchmark_100_c": 0.0,
    }.items():
        gross = risk_weight * features["r_return"].astype(float) + (1.0 - risk_weight) * features["c_return_rf"].astype(float)
        rows.append(
            pd.DataFrame(
                {
                    "date": features["date"],
                    "method": name,
                    "config_id": name,
                    "cost_bps": cost_bps,
                    "component_set": "benchmark",
                    "risk_weight": risk_weight,
                    "cash_weight": 1.0 - risk_weight,
                    "daily_turnover": 0.0,
                    "gross_return": gross,
                    "net_return": gross,
                }
            )
        )
    return pd.concat(rows, ignore_index=True)


def fmt_pct(value: object) -> str:
    try:
        val = float(value)
    except (TypeError, ValueError):
        return ""
    if not np.isfinite(val):
        return ""
    return f"{val:.2%}"


def fmt_num(value: object) -> str:
    try:
        val = float(value)
    except (TypeError, ValueError):
        return ""
    if not np.isfinite(val):
        return ""
    return f"{val:.2f}"


def markdown_table(
    df: pd.DataFrame,
    columns: list[str],
    *,
    pct_cols: set[str] | None = None,
    num_cols: set[str] | None = None,
    max_rows: int | None = None,
) -> list[str]:
    pct_cols = pct_cols or set()
    num_cols = num_cols or set()
    view = df.copy()
    if max_rows is not None:
        view = view.head(max_rows)
    lines = ["| " + " | ".join(columns) + " |", "| " + " | ".join(["---"] * len(columns)) + " |"]
    for _, row in view.iterrows():
        values = []
        for col in columns:
            value = row.get(col, "")
            if col in pct_cols:
                values.append(fmt_pct(value))
            elif col in num_cols:
                values.append(fmt_num(value))
            elif pd.isna(value):
                values.append("")
            else:
                values.append(str(value))
        lines.append("| " + " | ".join(values) + " |")
    return lines


def expanding_z(series: pd.Series, min_periods: int = 252) -> pd.Series:
    mean = series.expanding(min_periods=min_periods).mean()
    std = series.expanding(min_periods=min_periods).std(ddof=0)
    return (series - mean) / std.replace(0, np.nan)


def expanding_percentile(series: pd.Series, min_periods: int = 252) -> pd.Series:
    values = series.to_numpy(dtype=float)
    out = np.full(len(values), np.nan, dtype=float)
    for idx, value in enumerate(values):
        if not np.isfinite(value):
            continue
        hist = values[: idx + 1]
        hist = hist[np.isfinite(hist)]
        if len(hist) < min_periods:
            continue
        out[idx] = float(np.mean(hist <= value))
    return pd.Series(out, index=series.index)


def softplus(series: pd.Series, beta: float = 1.0) -> pd.Series:
    values = series.to_numpy(dtype=float)
    out = np.full(len(values), np.nan, dtype=float)
    mask = np.isfinite(values)
    out[mask] = np.logaddexp(0.0, beta * values[mask]) / beta
    return pd.Series(out, index=series.index)


def sigmoid(series: pd.Series) -> pd.Series:
    values = series.to_numpy(dtype=float)
    out = 1.0 / (1.0 + np.exp(-values))
    return pd.Series(out, index=series.index)


def build_feature_panel(panel: pd.DataFrame) -> pd.DataFrame:
    out = panel.copy()
    raw_cols = [
        "cash_yield_ann",
        "cash_yield_change_21d",
        "tnx_change_21d",
        "yield_curve_10y_3m",
        "r_drawdown",
        "vix_percentile_756d",
        "vix_change_21d",
        "hyg_shy_rel_21d",
        "baa_aaa_change_21d",
        "r_trailing_63d",
        "r_trailing_126d",
        "r_vol_63d",
    ]
    for col in raw_cols:
        out[f"z_{col}"] = expanding_z(out[col].astype(float))

    out["cash_high_smooth"] = softplus(out["z_cash_yield_ann"])
    out["cash_rising_smooth"] = softplus(out["z_cash_yield_change_21d"])
    out["rate_headwind_smooth"] = softplus(out["z_tnx_change_21d"])
    out["curve_inversion_smooth"] = softplus(-out["z_yield_curve_10y_3m"])
    out["drawdown_smooth"] = softplus(-out["z_r_drawdown"])
    out["high_vix_smooth"] = softplus(out["z_vix_percentile_756d"])
    out["low_vix_smooth"] = softplus(-out["z_vix_percentile_756d"])
    out["vix_spike_smooth"] = softplus(out["z_vix_change_21d"])
    out["credit_riskoff_smooth"] = softplus(-out["z_hyg_shy_rel_21d"])
    out["credit_widening_smooth"] = softplus(out["z_baa_aaa_change_21d"])
    out["r_strength_smooth"] = softplus(out["z_r_trailing_63d"])
    out["r_underwater_smooth"] = softplus(-out["z_r_trailing_63d"])
    out["low_vol_smooth"] = softplus(-out["z_r_vol_63d"])

    out["r_strength_smooth_x_low_vol_smooth"] = out["r_strength_smooth"] * out["low_vol_smooth"]
    out["r_strength_smooth_x_low_vol_smooth_x_low_vix_smooth"] = (
        out["r_strength_smooth"] * out["low_vol_smooth"] * out["low_vix_smooth"]
    )
    out["r_strength_smooth_x_low_vix_smooth"] = out["r_strength_smooth"] * out["low_vix_smooth"]
    out["cash_high_smooth_x_r_strength_smooth_x_low_vix_smooth"] = (
        out["cash_high_smooth"] * out["r_strength_smooth"] * out["low_vix_smooth"]
    )
    out["cash_high_smooth_x_r_strength_smooth_x_low_vol_smooth"] = (
        out["cash_high_smooth"] * out["r_strength_smooth"] * out["low_vol_smooth"]
    )
    out["rate_headwind_smooth_x_vix_spike_smooth"] = out["rate_headwind_smooth"] * out["vix_spike_smooth"]
    out["rate_headwind_smooth_x_credit_riskoff_smooth"] = (
        out["rate_headwind_smooth"] * out["credit_riskoff_smooth"]
    )
    out["rate_headwind_smooth_x_r_underwater_smooth"] = (
        out["rate_headwind_smooth"] * out["r_underwater_smooth"]
    )
    out["drawdown_smooth_x_rate_headwind_smooth_x_credit_riskoff_smooth"] = (
        out["drawdown_smooth"] * out["rate_headwind_smooth"] * out["credit_riskoff_smooth"]
    )

    for set_name, cols in COMPONENTS.items():
        component_zs = []
        for col in cols:
            component_z = expanding_z(out[col].astype(float))
            out[f"{set_name}_{col}_z"] = component_z
            out[f"{set_name}_{col}_pct"] = expanding_percentile(out[col].astype(float))
            component_zs.append(component_z)
        out[f"bad_score_{set_name}"] = pd.concat(component_zs, axis=1).mean(axis=1)
        out[f"bad_score_{set_name}_pct"] = expanding_percentile(out[f"bad_score_{set_name}"])
    return out


def historical_tail_mean(
    scores: pd.Series,
    labels: pd.Series,
    *,
    horizon: int,
    train_window: int | None,
    min_train: int,
    min_tail_n: int,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    score_values = scores.to_numpy(dtype=float)
    label_values = labels.to_numpy(dtype=float)
    out_mean = np.full(len(score_values), np.nan, dtype=float)
    out_n = np.full(len(score_values), np.nan, dtype=float)
    out_rank = np.full(len(score_values), np.nan, dtype=float)

    for idx, current_score in enumerate(score_values):
        if not np.isfinite(current_score):
            continue
        cutoff = idx - horizon
        if cutoff < 0:
            continue
        start = 0 if train_window is None else max(0, cutoff - train_window + 1)
        hist_scores = score_values[start : cutoff + 1]
        hist_labels = label_values[start : cutoff + 1]
        valid = np.isfinite(hist_scores) & np.isfinite(hist_labels)
        if int(valid.sum()) < min_train:
            continue
        hist_scores = hist_scores[valid]
        hist_labels = hist_labels[valid]

        out_rank[idx] = float(np.mean(hist_scores <= current_score))
        tail_mask = hist_scores >= current_score
        if int(tail_mask.sum()) >= min_tail_n:
            selected = hist_labels[tail_mask]
        else:
            order = np.argsort(hist_scores)[::-1]
            selected = hist_labels[order[: min(min_tail_n, len(order))]]
        if len(selected) == 0:
            continue
        out_mean[idx] = float(np.mean(selected))
        out_n[idx] = float(len(selected))

    return (
        pd.Series(out_mean, index=scores.index),
        pd.Series(out_n, index=scores.index),
        pd.Series(out_rank, index=scores.index),
    )


def add_dynamic_estimates(features: pd.DataFrame) -> pd.DataFrame:
    out = features.copy()
    extra_cols: dict[str, pd.Series] = {}
    label = out["future_rc_return_63d"].astype(float)
    for set_name in COMPONENT_SETS:
        score_col = f"bad_score_{set_name}"
        for min_tail_n in TAIL_MIN_N:
            prefix = f"dyn_{set_name}_n{min_tail_n}"
            mean, n_obs, rank = historical_tail_mean(
                out[score_col].astype(float),
                label,
                horizon=HORIZON,
                train_window=None,
                min_train=MIN_TRAIN,
                min_tail_n=min_tail_n,
            )
            extra_cols[f"{prefix}_rc_mean_63d"] = mean
            extra_cols[f"{prefix}_tail_n"] = n_obs
            extra_cols[f"{prefix}_score_rank"] = rank
    return pd.concat([out, pd.DataFrame(extra_cols, index=out.index)], axis=1).copy()


def config_grid() -> pd.DataFrame:
    rows = []
    for set_name in COMPONENT_SETS:
        for min_tail_n in TAIL_MIN_N:
            prefix = f"dyn_{set_name}_n{min_tail_n}"
            for smooth_span in SMOOTH_SPANS:
                for accel_lookback in ACCEL_LOOKBACKS:
                    for max_cash_tilt in MAX_CASH_TILT:
                        for cash_tau in CASH_TAU:
                            for cash_convexity in CASH_CONVEXITY:
                                config_id = (
                                    f"rcstcmr_{set_name}"
                                    f"_n{min_tail_n}_sm{smooth_span}_acc{accel_lookback}"
                                    f"_cash{max_cash_tilt:.2f}_tau{cash_tau:.2f}"
                                    f"_pow{cash_convexity:.1f}_mat{MATERIAL_CASH_THRESHOLD:.2f}"
                                    f"_re{ETA_EXIT:.2f}"
                                )
                                rows.append(
                                    {
                                        "method": "rc_slow_tail_continuous_material_smooth_reentry_policy",
                                        "config_id": config_id,
                                        "component_set": set_name,
                                        "min_tail_n": min_tail_n,
                                        "smooth_span": smooth_span,
                                        "accel_lookback": accel_lookback,
                                        "max_cash_tilt": max_cash_tilt,
                                        "cash_tau": cash_tau,
                                        "cash_convexity": cash_convexity,
                                        "material_cash_threshold": MATERIAL_CASH_THRESHOLD,
                                        "eta_exit": ETA_EXIT,
                                        "estimate_prefix": prefix,
                                    }
                                )
    return pd.DataFrame(rows)


def build_signals(features: pd.DataFrame, config: pd.Series) -> pd.DataFrame:
    mean_col = f"{config['estimate_prefix']}_rc_mean_63d"
    tail_n_col = f"{config['estimate_prefix']}_tail_n"
    rank_col = f"{config['estimate_prefix']}_score_rank"
    smooth_span = int(config["smooth_span"])
    accel_lookback = int(config["accel_lookback"])
    cash_tau = float(config["cash_tau"])
    cash_convexity = float(config["cash_convexity"])
    max_cash_tilt = float(config["max_cash_tilt"])
    material_threshold = float(config["material_cash_threshold"])

    rc_mean = features[mean_col].astype(float)
    smoothed = rc_mean.ewm(span=smooth_span, adjust=False, min_periods=smooth_span).mean()
    recent_delta = smoothed - smoothed.shift(accel_lookback)
    prior_delta = smoothed.shift(accel_lookback) - smoothed.shift(2 * accel_lookback)
    accel = recent_delta - prior_delta
    z_smoothed = expanding_z(smoothed, min_periods=SIGNAL_Z_MIN_PERIODS)
    z_recent_delta = expanding_z(recent_delta, min_periods=SIGNAL_Z_MIN_PERIODS)
    z_accel = expanding_z(accel, min_periods=SIGNAL_Z_MIN_PERIODS)
    cash_pressure = -z_smoothed - 0.5 * z_recent_delta - 0.5 * z_accel
    cash_raw = max_cash_tilt * sigmoid(cash_pressure / cash_tau).pow(cash_convexity)
    material_active = cash_raw >= material_threshold
    previous_active = material_active.shift(1, fill_value=False)
    entry_signal = material_active & ~previous_active
    exit_signal = ~material_active & previous_active

    return pd.DataFrame(
        {
            "date": features["date"],
            "rc_mean_est_63d": rc_mean,
            "rc_mean_smooth_63d": smoothed,
            "rc_mean_recent_delta": recent_delta,
            "rc_mean_accel": accel,
            "z_rc_mean_smooth_63d": z_smoothed,
            "z_rc_mean_recent_delta": z_recent_delta,
            "z_rc_mean_accel": z_accel,
            "cash_pressure": cash_pressure,
            "cash_raw": cash_raw,
            "material_active": material_active.astype(bool),
            "tail_n": features[tail_n_col].astype(float),
            "score_rank": features[rank_col].astype(float),
            "entry_signal": entry_signal.astype(bool),
            "exit_signal": exit_signal.astype(bool),
        }
    )


def material_cash_weight(cash_raw: pd.Series, config: pd.Series) -> tuple[np.ndarray, int, int]:
    threshold = float(config["material_cash_threshold"])
    eta_exit = float(config["eta_exit"])
    values = cash_raw.to_numpy(dtype=float)
    weights = np.zeros(len(values), dtype=float)
    previous_cash = 0.0
    previous_active = False
    entries = 0
    exits = 0

    for idx, raw in enumerate(values):
        active = bool(np.isfinite(raw) and raw >= threshold)
        if active and not previous_active:
            entries += 1
        if (not active) and previous_active:
            exits += 1
        if active:
            current_cash = float(raw)
        else:
            current_cash = (1.0 - eta_exit) * previous_cash
        weights[idx] = current_cash
        previous_cash = current_cash
        previous_active = active

    return weights, entries, exits


def build_returns_for_config(features: pd.DataFrame, config: pd.Series, cost_bps: float) -> pd.DataFrame:
    signals = build_signals(features, config)
    cash_weight_signal, entry_count, exit_count = material_cash_weight(signals["cash_raw"], config)
    target_weight = 1.0 - cash_weight_signal

    deployed = np.full(len(target_weight), np.nan, dtype=float)
    deployed[1:] = target_weight[:-1]
    r_return = features["r_return"].to_numpy(dtype=float)
    c_return = features["c_return_rf"].to_numpy(dtype=float)
    gross = deployed * r_return + (1.0 - deployed) * c_return
    turnover = np.abs(np.diff(deployed, prepend=np.nan))
    turnover = np.where(np.isfinite(turnover), turnover, 0.0)
    net = gross - turnover * (cost_bps / 10_000.0)

    out = signals.copy()
    out["method"] = "rc_slow_tail_continuous_material_smooth_reentry_policy"
    out["config_id"] = config["config_id"]
    out["cost_bps"] = cost_bps
    out["component_set"] = config["component_set"]
    out["cash_state"] = signals["material_active"].astype(bool)
    out["entry_count_total"] = entry_count
    out["exit_count_total"] = exit_count
    out["risk_weight_signal"] = target_weight
    out["cash_weight_signal"] = cash_weight_signal
    out["risk_weight"] = deployed
    out["cash_weight"] = 1.0 - deployed
    out["daily_turnover"] = turnover
    out["gross_return"] = gross
    out["net_return"] = net
    return out


def metrics_for_returns(
    returns: pd.DataFrame,
    config: pd.Series | None = None,
    *,
    start_date: str = MAIN_START_DATE,
    end_date: str | None = None,
) -> dict[str, object]:
    data = returns[pd.to_datetime(returns["date"]) >= pd.Timestamp(start_date)].copy()
    if end_date is not None:
        data = data[pd.to_datetime(data["date"]) <= pd.Timestamp(end_date)].copy()
    row: dict[str, object] = {}
    if config is not None:
        row.update(config.to_dict())
    row.update(performance_metrics(data))
    if "cash_state" in data:
        state = data["cash_state"].fillna(False).astype(int)
        previous = state.shift(1, fill_value=0)
        entries = int(((state == 1) & (previous == 0)).sum())
        exits = int(((state == 0) & (previous == 1)).sum())
        row.update(
            {
                "cash_state_share": float(data["cash_state"].mean()) if len(data) else np.nan,
                "entry_count": entries,
                "exit_count": exits,
                "entry_signal_count": int(data["entry_signal"].sum()) if "entry_signal" in data else 0,
                "exit_signal_count": int(data["exit_signal"].sum()) if "exit_signal" in data else 0,
                "avg_rc_mean_est_63d": float(data["rc_mean_est_63d"].mean()) if len(data) else np.nan,
                "min_rc_mean_est_63d": float(data["rc_mean_est_63d"].min()) if len(data) else np.nan,
                "avg_cash_raw": float(data["cash_raw"].mean()) if "cash_raw" in data and len(data) else np.nan,
                "max_cash_raw": float(data["cash_raw"].max()) if "cash_raw" in data and len(data) else np.nan,
            }
        )
    else:
        row.update(
            {
                "cash_state_share": np.nan,
                "entry_count": 0,
                "exit_count": 0,
                "entry_signal_count": 0,
                "exit_signal_count": 0,
                "avg_rc_mean_est_63d": np.nan,
                "min_rc_mean_est_63d": np.nan,
                "avg_cash_raw": np.nan,
                "max_cash_raw": np.nan,
            }
        )
    return row


def add_selection_score(metrics: pd.DataFrame) -> pd.DataFrame:
    out = metrics.copy()
    strategy = out["method"] == "rc_slow_tail_continuous_material_smooth_reentry_policy"
    out["selection_score"] = np.nan
    rank_source = out.loc[strategy].copy()
    if rank_source.empty:
        return out
    turnover_rank = (-rank_source["annual_turnover"]).rank(pct=True, na_option="bottom")
    score = (
        0.35 * rank_source["cagr"].rank(pct=True, na_option="bottom")
        + 0.25 * rank_source["cagr_diff_vs_100_r"].rank(pct=True, na_option="bottom")
        + 0.15 * rank_source["sharpe"].rank(pct=True, na_option="bottom")
        + 0.10 * rank_source["calmar"].rank(pct=True, na_option="bottom")
        + 0.10 * rank_source["max_dd_diff_vs_100_r"].rank(pct=True, na_option="bottom")
        + 0.05 * turnover_rank
    )
    out.loc[rank_source.index, "selection_score"] = score
    return out


def evaluate_configs(
    features: pd.DataFrame,
    configs: pd.DataFrame,
    *,
    start_date: str = MAIN_START_DATE,
    end_date: str | None = None,
    returns_cache: dict[str, pd.DataFrame] | None = None,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    benches = benchmark_returns(features, cost_bps=PRIMARY_COST_BPS)
    for (method, config_id), group in benches.groupby(["method", "config_id"], sort=False):
        row = {
            "method": method,
            "config_id": config_id,
            "cost_bps": PRIMARY_COST_BPS,
            "component_set": "benchmark",
            "min_tail_n": np.nan,
            "smooth_span": np.nan,
            "accel_lookback": np.nan,
            "max_cash_tilt": np.nan,
            "cash_tau": np.nan,
            "cash_convexity": np.nan,
            "material_cash_threshold": np.nan,
            "eta_exit": np.nan,
            "estimate_prefix": "",
        }
        row.update(metrics_for_returns(group, start_date=start_date, end_date=end_date))
        rows.append(row)

    for _, config in configs.iterrows():
        ret = (
            returns_cache[str(config["config_id"])]
            if returns_cache is not None and str(config["config_id"]) in returns_cache
            else build_returns_for_config(features, config, cost_bps=PRIMARY_COST_BPS)
        )
        rows.append(metrics_for_returns(ret, config, start_date=start_date, end_date=end_date))

    metrics = pd.DataFrame(rows)
    bench = metrics[metrics["config_id"] == "benchmark_100_r"].iloc[0]
    metrics["cagr_diff_vs_100_r"] = metrics["cagr"] - float(bench["cagr"])
    metrics["max_dd_diff_vs_100_r"] = metrics["max_drawdown"] - float(bench["max_drawdown"])
    metrics["active_policy"] = (
        (metrics["method"] == "rc_slow_tail_continuous_material_smooth_reentry_policy")
        & (metrics["entry_count"] > 0)
        & (metrics["avg_cash_weight"] > 0.001)
    )

    metrics = add_selection_score(metrics)
    return metrics.sort_values(["selection_score", "cagr"], ascending=False)


def choose_selected(metrics: pd.DataFrame) -> pd.Series:
    strategy = metrics[
        (metrics["method"] == "rc_slow_tail_continuous_material_smooth_reentry_policy")
        & metrics["active_policy"]
    ].copy()
    if strategy.empty:
        strategy = metrics[metrics["method"] == "rc_slow_tail_continuous_material_smooth_reentry_policy"].copy()
    feasible = strategy[strategy["cagr_diff_vs_100_r"] >= 0.0]
    if not feasible.empty:
        return feasible.sort_values(["selection_score", "cagr"], ascending=False).iloc[0]
    return strategy.sort_values(["cagr", "selection_score"], ascending=False).iloc[0]


def build_returns_cache(features: pd.DataFrame, configs: pd.DataFrame) -> dict[str, pd.DataFrame]:
    return {
        str(config["config_id"]): build_returns_for_config(features, config, cost_bps=PRIMARY_COST_BPS)
        for _, config in configs.iterrows()
    }


def build_returns_matrix(
    returns_cache: dict[str, pd.DataFrame],
    configs: pd.DataFrame,
) -> dict[str, object]:
    config_ids = [str(value) for value in configs["config_id"]]
    first = returns_cache[config_ids[0]].sort_values("date").reset_index(drop=True)
    dates = pd.to_datetime(first["date"]).to_numpy()
    fields = ["gross_return", "net_return", "daily_turnover", "risk_weight", "cash_weight"]
    arrays: dict[str, list[np.ndarray]] = {field: [] for field in fields}

    for config_id in config_ids:
        frame = returns_cache[config_id].sort_values("date").reset_index(drop=True)
        frame_dates = pd.to_datetime(frame["date"]).to_numpy()
        if len(frame_dates) != len(dates) or not np.array_equal(frame_dates, dates):
            raise ValueError(f"Return cache date alignment failed for {config_id}")
        for field in fields:
            arrays[field].append(frame[field].to_numpy(dtype=float))

    matrix: dict[str, object] = {
        "dates": dates,
        "config_ids": config_ids,
        "configs": configs.reset_index(drop=True).copy(),
    }
    for field in fields:
        matrix[field] = np.vstack(arrays[field])
    return matrix


def period_metrics_from_arrays(
    returns: np.ndarray,
    turnover: np.ndarray | None = None,
    risk_weight: np.ndarray | None = None,
    cash_weight: np.ndarray | None = None,
) -> dict[str, float | int | str]:
    valid = np.isfinite(returns)
    ret = returns[valid]
    n = len(ret)
    years = n / TRADING_DAYS if n else np.nan
    total = float(np.prod(1.0 + ret) - 1.0) if n else np.nan
    cagr = float((1.0 + total) ** (1.0 / years) - 1.0) if years and years > 0 and total > -1 else np.nan
    daily_std = float(np.std(ret, ddof=0)) if n else np.nan
    ann_vol = float(daily_std * math.sqrt(TRADING_DAYS)) if n else np.nan
    sharpe = float(np.mean(ret) / daily_std * math.sqrt(TRADING_DAYS)) if daily_std and daily_std > 1e-12 else np.nan
    if n:
        wealth = np.cumprod(1.0 + ret)
        peak = np.maximum.accumulate(wealth)
        mdd = float(np.min(wealth / peak - 1.0))
    else:
        mdd = np.nan
    downside = ret[ret < 0]
    downside_dev = float(np.std(downside, ddof=0) * math.sqrt(TRADING_DAYS)) if len(downside) else np.nan

    if turnover is not None:
        turn = turnover[np.isfinite(turnover)]
        annual_turnover = float(np.sum(turn) / years) if years and years > 0 else 0.0
    else:
        annual_turnover = 0.0
    avg_risk = float(np.nanmean(risk_weight)) if risk_weight is not None and np.isfinite(risk_weight).any() else np.nan
    avg_cash = float(np.nanmean(cash_weight)) if cash_weight is not None and np.isfinite(cash_weight).any() else np.nan
    trigger_share = (
        float(np.nanmean(cash_weight > 0.01))
        if cash_weight is not None and len(cash_weight)
        else np.nan
    )

    return {
        "n_days": int(n),
        "start_date": "",
        "end_date": "",
        "total_return": total,
        "cagr": cagr,
        "ann_vol": ann_vol,
        "sharpe": sharpe,
        "sortino": float(cagr / downside_dev) if downside_dev and downside_dev > 0 else np.nan,
        "max_drawdown": mdd,
        "calmar": float(cagr / abs(mdd)) if mdd and mdd < 0 else np.nan,
        "annual_turnover": annual_turnover,
        "avg_risk_weight": avg_risk,
        "avg_cash_weight": avg_cash,
        "trigger_share": trigger_share,
        "final_wealth": float(np.cumprod(1.0 + ret)[-1]) if n else np.nan,
    }


def matrix_metrics(
    matrix: dict[str, object],
    benchmark_100r: pd.DataFrame,
    train_start_idx: int,
    train_end_idx: int,
) -> pd.DataFrame:
    returns = np.asarray(matrix["net_return"], dtype=float)[:, train_start_idx:train_end_idx]
    turnover = np.asarray(matrix["daily_turnover"], dtype=float)[:, train_start_idx:train_end_idx]
    risk_weight = np.asarray(matrix["risk_weight"], dtype=float)[:, train_start_idx:train_end_idx]
    cash_weight = np.asarray(matrix["cash_weight"], dtype=float)[:, train_start_idx:train_end_idx]
    dates = pd.to_datetime(np.asarray(matrix["dates"])[train_start_idx:train_end_idx])
    configs = matrix["configs"].copy()

    valid = np.isfinite(returns)
    safe_returns = np.where(valid, returns, 0.0)
    n = valid.sum(axis=1)
    years = n / TRADING_DAYS
    total = np.prod(np.where(valid, 1.0 + returns, 1.0), axis=1) - 1.0
    with np.errstate(invalid="ignore", divide="ignore"):
        cagr = np.where((years > 0) & (total > -1.0), np.power(1.0 + total, 1.0 / years) - 1.0, np.nan)
        mean_ret = np.divide(np.sum(safe_returns, axis=1), n, out=np.full(len(n), np.nan), where=n > 0)
    std_ret = np.nanstd(np.where(valid, returns, np.nan), axis=1, ddof=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        sharpe = np.where(std_ret > 1e-12, mean_ret / std_ret * math.sqrt(TRADING_DAYS), np.nan)

    wealth = np.cumprod(np.where(valid, 1.0 + returns, 1.0), axis=1)
    peaks = np.maximum.accumulate(wealth, axis=1)
    drawdowns = wealth / peaks - 1.0
    max_drawdown_values = np.min(drawdowns, axis=1)
    max_drawdown_values = np.where(n > 0, max_drawdown_values, np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        calmar = np.where(max_drawdown_values < 0, cagr / np.abs(max_drawdown_values), np.nan)

    downside = np.where(returns < 0, returns, np.nan)
    downside_std = np.nanstd(downside, axis=1, ddof=0) * math.sqrt(TRADING_DAYS)
    with np.errstate(invalid="ignore", divide="ignore"):
        sortino = np.where(downside_std > 0, cagr / downside_std, np.nan)
        annual_turnover = np.divide(
            np.nansum(turnover, axis=1),
            years,
            out=np.zeros(len(n), dtype=float),
            where=years > 0,
        )

    cash_state = np.isfinite(cash_weight) & (cash_weight > 0.01)
    previous_cash_state = np.concatenate(
        [np.zeros((cash_state.shape[0], 1), dtype=bool), cash_state[:, :-1]],
        axis=1,
    )
    entry_count = ((cash_state) & (~previous_cash_state)).sum(axis=1)
    exit_count = ((~cash_state) & previous_cash_state).sum(axis=1)

    bench = benchmark_100r.sort_values("date").reset_index(drop=True)
    bench_dates = pd.to_datetime(bench["date"])
    bench_mask = bench_dates.isin(dates)
    bench_slice = bench.loc[bench_mask].copy()
    bench_stats = period_metrics_from_arrays(
        bench_slice["net_return"].to_numpy(dtype=float),
        bench_slice["daily_turnover"].to_numpy(dtype=float),
        bench_slice["risk_weight"].to_numpy(dtype=float),
        bench_slice["cash_weight"].to_numpy(dtype=float),
    )

    out = configs.copy()
    out.insert(0, "config_idx", np.arange(len(out), dtype=int))
    out["n_days"] = n.astype(int)
    out["start_date"] = dates.min().date().isoformat() if len(dates) else ""
    out["end_date"] = dates.max().date().isoformat() if len(dates) else ""
    out["total_return"] = total
    out["cagr"] = cagr
    out["ann_vol"] = std_ret * math.sqrt(TRADING_DAYS)
    out["sharpe"] = sharpe
    out["sortino"] = sortino
    out["max_drawdown"] = max_drawdown_values
    out["calmar"] = calmar
    out["annual_turnover"] = annual_turnover
    out["avg_risk_weight"] = np.nanmean(risk_weight, axis=1)
    out["avg_cash_weight"] = np.nanmean(cash_weight, axis=1)
    out["trigger_share"] = np.nanmean(cash_state, axis=1)
    out["final_wealth"] = np.where(n > 0, 1.0 + total, np.nan)
    out["cash_state_share"] = out["trigger_share"]
    out["entry_count"] = entry_count.astype(int)
    out["exit_count"] = exit_count.astype(int)
    out["entry_signal_count"] = out["entry_count"]
    out["exit_signal_count"] = out["exit_count"]
    out["avg_rc_mean_est_63d"] = np.nan
    out["min_rc_mean_est_63d"] = np.nan
    out["avg_cash_raw"] = np.nan
    out["max_cash_raw"] = np.nan
    out["cagr_diff_vs_100_r"] = out["cagr"] - float(bench_stats["cagr"])
    out["max_dd_diff_vs_100_r"] = out["max_drawdown"] - float(bench_stats["max_drawdown"])
    out["active_policy"] = (out["entry_count"] > 0) & (out["avg_cash_weight"] > 0.001)
    out = add_selection_score(out)
    return out.sort_values(["selection_score", "cagr"], ascending=False)


def matrix_rows_for_selection(
    matrix: dict[str, object],
    config_idx: int,
    test_start_idx: int,
    test_end_idx: int,
    *,
    method: str,
    validation_label: str,
    selected_config_id: str,
) -> pd.DataFrame:
    configs = matrix["configs"]
    config = configs.iloc[config_idx]
    idx = slice(test_start_idx, test_end_idx)
    return pd.DataFrame(
        {
            "date": pd.to_datetime(np.asarray(matrix["dates"])[idx]),
            "method": method,
            "config_id": method,
            "cost_bps": PRIMARY_COST_BPS,
            "component_set": config["component_set"],
            "risk_weight": np.asarray(matrix["risk_weight"], dtype=float)[config_idx, idx],
            "cash_weight": np.asarray(matrix["cash_weight"], dtype=float)[config_idx, idx],
            "daily_turnover": np.asarray(matrix["daily_turnover"], dtype=float)[config_idx, idx],
            "gross_return": np.asarray(matrix["gross_return"], dtype=float)[config_idx, idx],
            "net_return": np.asarray(matrix["net_return"], dtype=float)[config_idx, idx],
            "validation_label": validation_label,
            "selected_config_id": selected_config_id,
        }
    )


def fixed_holdout_validation(
    features: pd.DataFrame,
    configs: pd.DataFrame,
    returns_cache: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    train_start = MAIN_START_DATE
    train_end = "2021-12-31"
    holdout_start = "2022-01-03"
    train_metrics = evaluate_configs(
        features,
        configs,
        start_date=train_start,
        end_date=train_end,
        returns_cache=returns_cache,
    )
    train_selected = choose_selected(train_metrics)
    train_config = configs[configs["config_id"] == train_selected["config_id"]].iloc[0]
    selected_returns = returns_cache[str(train_config["config_id"])]
    benches = benchmark_returns(features, cost_bps=PRIMARY_COST_BPS)

    rows = []
    selected_train_row = metrics_for_returns(
        selected_returns,
        train_config,
        start_date=train_start,
        end_date=train_end,
    )
    selected_train_row["period"] = "train_2018_2021"
    selected_train_row["selection_role"] = "selected_on_train"
    selected_train_row["train_selected_config_id"] = train_selected["config_id"]
    rows.append(selected_train_row)

    selected_holdout_row = metrics_for_returns(selected_returns, train_config, start_date=holdout_start)
    selected_holdout_row["period"] = "holdout_post_2022"
    selected_holdout_row["selection_role"] = "fixed_from_train"
    selected_holdout_row["train_selected_config_id"] = train_selected["config_id"]
    rows.append(selected_holdout_row)

    for period, start_date, end_date in [
        ("train_2018_2021", train_start, train_end),
        ("holdout_post_2022", holdout_start, None),
    ]:
        bench_100r = benches[benches["config_id"] == "benchmark_100_r"].copy()
        bench_row = {
            "period": period,
            "selection_role": "benchmark",
            "train_selected_config_id": train_selected["config_id"],
            "method": "benchmark_100_r",
            "config_id": "benchmark_100_r",
            "cost_bps": PRIMARY_COST_BPS,
            "component_set": "benchmark",
        }
        bench_row.update(metrics_for_returns(bench_100r, start_date=start_date, end_date=end_date))
        rows.append(bench_row)

    out = pd.DataFrame(rows)
    for period, group in out.groupby("period"):
        bench_cagr = float(group.loc[group["config_id"].eq("benchmark_100_r"), "cagr"].iloc[0])
        bench_dd = float(group.loc[group["config_id"].eq("benchmark_100_r"), "max_drawdown"].iloc[0])
        mask = out["period"].eq(period)
        out.loc[mask, "cagr_diff_vs_100_r"] = out.loc[mask, "cagr"] - bench_cagr
        out.loc[mask, "max_dd_diff_vs_100_r"] = out.loc[mask, "max_drawdown"] - bench_dd
    return out


def walk_forward_validation(
    matrix: dict[str, object],
    benchmark_100r: pd.DataFrame,
    *,
    start_date: str,
    mode: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    dates = pd.Series(pd.to_datetime(np.asarray(matrix["dates"])))
    start_ts = pd.Timestamp(start_date)
    start_idx = int(dates[dates >= start_ts].index.min())
    if start_idx < VALIDATION_INITIAL_TRAIN_WINDOW:
        start_idx = VALIDATION_INITIAL_TRAIN_WINDOW

    pieces: list[pd.DataFrame] = []
    selections: list[dict[str, object]] = []
    for test_start_idx in range(start_idx, len(dates), VALIDATION_TEST_BLOCK):
        train_end_idx = test_start_idx
        train_start_idx = 0 if mode == "expanding" else max(0, train_end_idx - ROLLING_TRAIN_WINDOW)
        if train_end_idx - train_start_idx < VALIDATION_INITIAL_TRAIN_WINDOW:
            continue
        test_end_idx = min(test_start_idx + VALIDATION_TEST_BLOCK, len(dates))
        train_start = pd.Timestamp(dates.iloc[train_start_idx]).date().isoformat()
        train_end = pd.Timestamp(dates.iloc[train_end_idx - 1]).date().isoformat()
        test_start = pd.Timestamp(dates.iloc[test_start_idx]).date().isoformat()
        test_end = pd.Timestamp(dates.iloc[test_end_idx - 1]).date().isoformat()

        train_metrics = matrix_metrics(matrix, benchmark_100r, train_start_idx, train_end_idx)
        selected = choose_selected(train_metrics)
        config_id = str(selected["config_id"])
        config_idx = int(selected["config_idx"])
        test = matrix_rows_for_selection(
            matrix,
            config_idx,
            test_start_idx,
            test_end_idx,
            method=f"wf_{mode}",
            validation_label=f"WF {mode.title()}",
            selected_config_id=config_id,
        )
        if test.empty:
            continue
        pieces.append(test)
        selections.append(
            {
                "validation_label": f"WF {mode.title()}",
                "train_start": train_start,
                "train_end": train_end,
                "test_start": test_start,
                "test_end": test_end,
                "selected_config_id": config_id,
                "train_selection_score": float(selected["selection_score"]),
                "train_cagr": float(selected["cagr"]),
                "train_sharpe": float(selected["sharpe"]),
                "train_max_drawdown": float(selected["max_drawdown"]),
                "train_turnover": float(selected["annual_turnover"]),
            }
        )

    returns = pd.concat(pieces, ignore_index=True) if pieces else pd.DataFrame()
    return returns, pd.DataFrame(selections)


def validation_summary(features: pd.DataFrame, validation_returns: list[pd.DataFrame], start_date: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    pieces = [df for df in validation_returns if not df.empty]
    if not pieces:
        return pd.DataFrame(), pd.DataFrame()
    validations = pd.concat(pieces, ignore_index=True)
    benches = benchmark_returns(features, cost_bps=PRIMARY_COST_BPS)
    benches = benches[
        (pd.to_datetime(benches["date"]) >= pd.Timestamp(start_date))
        & (benches["config_id"].isin(["benchmark_100_r", "benchmark_50_50_rc", "benchmark_100_c"]))
    ].copy()
    benches["validation_label"] = benches["config_id"].map(
        {
            "benchmark_100_r": "100% R",
            "benchmark_50_50_rc": "50/50 R-C",
            "benchmark_100_c": "100% C",
        }
    )
    all_rows = pd.concat([validations, benches], ignore_index=True)
    labels = all_rows["validation_label"].dropna().unique().tolist()
    date_sets = [set(all_rows.loc[all_rows["validation_label"].eq(label), "date"]) for label in labels]
    common_dates = set.intersection(*date_sets) if date_sets else set()
    common = all_rows[all_rows["date"].isin(common_dates)].copy()
    rows = []
    for label, group in common.groupby("validation_label", sort=False):
        row = {"validation_label": label}
        row.update(metrics_for_returns(group, start_date=start_date))
        rows.append(row)
    summary = pd.DataFrame(rows)
    bench = summary[summary["validation_label"].eq("100% R")]
    if not bench.empty:
        bench_cagr = float(bench["cagr"].iloc[0])
        bench_dd = float(bench["max_drawdown"].iloc[0])
        summary["cagr_diff_vs_100_r"] = summary["cagr"] - bench_cagr
        summary["max_dd_diff_vs_100_r"] = summary["max_drawdown"] - bench_dd
    return common, summary


def cost_sensitivity(features: pd.DataFrame, selected_config: pd.Series) -> pd.DataFrame:
    rows = []
    for cost_bps in TRANSACTION_COST_BPS:
        selected_returns = build_returns_for_config(features, selected_config, cost_bps=cost_bps)
        row = metrics_for_returns(selected_returns, selected_config)
        row["cost_bps"] = cost_bps
        rows.append(row)
        bench = benchmark_returns(features, cost_bps=cost_bps)
        bench_100r = bench[bench["config_id"] == "benchmark_100_r"].copy()
        bench_row = {
            "method": "benchmark_100_r",
            "config_id": "benchmark_100_r",
            "cost_bps": cost_bps,
            "component_set": "benchmark",
        }
        bench_row.update(metrics_for_returns(bench_100r))
        rows.append(bench_row)
    out = pd.DataFrame(rows)
    for cost_bps, group in out.groupby("cost_bps"):
        bench_cagr = float(group.loc[group["config_id"].eq("benchmark_100_r"), "cagr"].iloc[0])
        bench_dd = float(group.loc[group["config_id"].eq("benchmark_100_r"), "max_drawdown"].iloc[0])
        mask = out["cost_bps"].eq(cost_bps)
        out.loc[mask, "cagr_diff_vs_100_r"] = out.loc[mask, "cagr"] - bench_cagr
        out.loc[mask, "max_dd_diff_vs_100_r"] = out.loc[mask, "max_drawdown"] - bench_dd
    return out


def period_summary(features: pd.DataFrame, selected_config: pd.Series) -> pd.DataFrame:
    selected_returns = build_returns_for_config(features, selected_config, cost_bps=PRIMARY_COST_BPS)
    benches = benchmark_returns(features, cost_bps=PRIMARY_COST_BPS)
    rows = []
    for label, start_date, end_date in [
        ("main_from_2018_06_28", MAIN_START_DATE, None),
        ("post_2020", "2020-01-02", None),
        ("calendar_2022", "2022-01-03", "2022-12-30"),
        ("post_2022", "2022-01-03", None),
    ]:
        selected_row = metrics_for_returns(
            selected_returns,
            selected_config,
            start_date=start_date,
            end_date=end_date,
        )
        selected_row["period"] = label
        selected_row["config_id"] = selected_config["config_id"]
        rows.append(selected_row)
        bench_100r = benches[benches["config_id"] == "benchmark_100_r"].copy()
        bench_row = {
            "period": label,
            "method": "benchmark_100_r",
            "config_id": "benchmark_100_r",
            "cost_bps": PRIMARY_COST_BPS,
            "component_set": "benchmark",
        }
        bench_row.update(metrics_for_returns(bench_100r, start_date=start_date, end_date=end_date))
        rows.append(bench_row)
    out = pd.DataFrame(rows)
    for period, group in out.groupby("period"):
        bench_cagr = float(group.loc[group["config_id"].eq("benchmark_100_r"), "cagr"].iloc[0])
        bench_dd = float(group.loc[group["config_id"].eq("benchmark_100_r"), "max_drawdown"].iloc[0])
        mask = out["period"].eq(period)
        out.loc[mask, "cagr_diff_vs_100_r"] = out.loc[mask, "cagr"] - bench_cagr
        out.loc[mask, "max_dd_diff_vs_100_r"] = out.loc[mask, "max_drawdown"] - bench_dd
    return out


def entry_diagnostics(features: pd.DataFrame, selected_returns: pd.DataFrame) -> pd.DataFrame:
    data = selected_returns.merge(
        features[["date", "future_rc_return_21d", "future_rc_return_63d", "future_rc_return_126d"]],
        on="date",
        how="left",
    )
    rows = []
    for label, mask in {
        "entry_days": data["entry_signal"].astype(bool),
        "material_active_days": data["material_active"].astype(bool),
        "cash_raw_above_30pct": data["cash_raw"] >= 0.30,
        "actual_cash_weight_days": data["cash_weight"] > 0.01,
    }.items():
        sub = data[mask].copy()
        rows.append(
            {
                "bucket": label,
                "n": int(len(sub)),
                "mean_future_rc_21d": float(sub["future_rc_return_21d"].mean()) if len(sub) else np.nan,
                "mean_future_rc_63d": float(sub["future_rc_return_63d"].mean()) if len(sub) else np.nan,
                "mean_future_rc_126d": float(sub["future_rc_return_126d"].mean()) if len(sub) else np.nan,
                "win_rate_63d": float((sub["future_rc_return_63d"] > 0).mean()) if len(sub) else np.nan,
                "avg_rc_mean_smooth_63d": float(sub["rc_mean_smooth_63d"].mean()) if len(sub) else np.nan,
                "avg_cash_raw": float(sub["cash_raw"].mean()) if len(sub) else np.nan,
                "avg_cash_weight": float(sub["cash_weight"].mean()) if len(sub) else np.nan,
            }
        )
    return pd.DataFrame(rows)


def write_report(
    metrics: pd.DataFrame,
    selected: pd.Series,
    selected_daily: pd.DataFrame,
    cost_metrics: pd.DataFrame,
    periods: pd.DataFrame,
    diagnostics: pd.DataFrame,
    fixed_holdout: pd.DataFrame,
    oos_summary: pd.DataFrame,
    post2022_oos_summary: pd.DataFrame,
) -> None:
    report_path = REPORT_DIR / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_report.md"
    bench = metrics[metrics["config_id"].isin(["benchmark_100_r", "benchmark_50_50_rc", "benchmark_100_c"])].copy()
    strategy = metrics[metrics["method"] == "rc_slow_tail_continuous_material_smooth_reentry_policy"].copy()
    top = strategy.head(12)
    top_cagr = strategy.sort_values("cagr", ascending=False).head(12)
    cagr_pass_n = int((strategy["cagr_diff_vs_100_r"] >= 0).sum())

    pct_cols = {
        "cagr",
        "cagr_diff_vs_100_r",
        "max_drawdown",
        "max_dd_diff_vs_100_r",
        "annual_turnover",
        "avg_cash_weight",
        "avg_cash_raw",
        "max_cash_raw",
        "trigger_share",
        "cash_state_share",
        "max_cash_tilt",
        "material_cash_threshold",
        "mean_future_rc_21d",
        "mean_future_rc_63d",
        "mean_future_rc_126d",
        "win_rate_63d",
        "avg_rc_mean_smooth_63d",
    }
    num_cols = {
        "sharpe",
        "calmar",
        "selection_score",
        "final_wealth",
        "entry_count",
        "exit_count",
        "entry_signal_count",
        "exit_signal_count",
        "min_tail_n",
        "smooth_span",
        "accel_lookback",
        "cash_tau",
        "cash_convexity",
        "eta_exit",
        "tail_n",
    }
    bench_cols = [
        "config_id",
        "cagr",
        "sharpe",
        "max_drawdown",
        "annual_turnover",
        "avg_cash_weight",
        "final_wealth",
    ]
    config_cols = [
        "config_id",
        "component_set",
        "min_tail_n",
        "smooth_span",
        "accel_lookback",
        "max_cash_tilt",
        "cash_tau",
        "cash_convexity",
        "material_cash_threshold",
        "eta_exit",
        "cagr",
        "cagr_diff_vs_100_r",
        "sharpe",
        "max_drawdown",
        "max_dd_diff_vs_100_r",
        "annual_turnover",
        "avg_cash_weight",
        "avg_cash_raw",
        "max_cash_raw",
        "cash_state_share",
        "entry_count",
        "selection_score",
    ]
    period_cols = [
        "period",
        "config_id",
        "cagr",
        "cagr_diff_vs_100_r",
        "sharpe",
        "max_drawdown",
        "max_dd_diff_vs_100_r",
        "annual_turnover",
        "avg_cash_weight",
        "avg_cash_raw",
        "entry_count",
    ]
    oos_cols = [
        "validation_label",
        "cagr",
        "cagr_diff_vs_100_r",
        "sharpe",
        "max_drawdown",
        "max_dd_diff_vs_100_r",
        "annual_turnover",
        "avg_cash_weight",
        "final_wealth",
    ]
    holdout_cols = [
        "period",
        "selection_role",
        "config_id",
        "cagr",
        "cagr_diff_vs_100_r",
        "sharpe",
        "max_drawdown",
        "max_dd_diff_vs_100_r",
        "annual_turnover",
        "avg_cash_weight",
        "avg_cash_raw",
        "entry_count",
    ]

    selected_cagr_diff = float(selected["cagr_diff_vs_100_r"])
    selected_dd_diff = float(selected["max_dd_diff_vs_100_r"])
    selected_msg = "passes the 100% R CAGR gate" if selected_cagr_diff >= 0 else "does not pass the 100% R CAGR gate"
    cal_2022 = periods[periods["period"].eq("calendar_2022")].copy()
    selected_2022 = cal_2022[cal_2022["config_id"].eq(str(selected["config_id"]))]
    bench_2022 = cal_2022[cal_2022["config_id"].eq("benchmark_100_r")]
    if not selected_2022.empty and not bench_2022.empty:
        selected_2022_dd = float(selected_2022["max_drawdown"].iloc[0])
        bench_2022_dd = float(bench_2022["max_drawdown"].iloc[0])
        selected_2022_cagr = float(selected_2022["cagr"].iloc[0])
        bench_2022_cagr = float(bench_2022["cagr"].iloc[0])
        selected_2022_cash = float(selected_2022["avg_cash_weight"].iloc[0])
        selected_2022_entries = int(selected_2022["entry_count"].iloc[0])
    else:
        selected_2022_dd = np.nan
        bench_2022_dd = np.nan
        selected_2022_cagr = np.nan
        bench_2022_cagr = np.nan
        selected_2022_cash = np.nan
        selected_2022_entries = 0
    lines = [
        "# Phase 2 R-C Slow Tail Continuous Material Smooth-Reentry Policy v1",
        "",
        "## 1. Rule definition",
        "",
        "- Risky sleeve definition: `R_return = 0.5 * G_equal_weight_return + 0.5 * D_equal_weight_return`; this is independent of Phase 1 dynamic G/D weights.",
        "- No Phase 1 state variable or Phase 1 weight interaction is used in this rerun.",
        "- Main effects and interactions are continuous softplus transforms; there is no hard positive-part max cutoff in feature construction.",
        "- Base state variables use expanding z-score normalization. No rolling/expanding score window is selected inside the main config.",
        "- Every day estimates forward 63d R-C mean from historical observations with continuous bad score at least as high as today.",
        "- The training set excludes the most recent 63 trading days, so only fully realized labels are used.",
        "- The main grid selects score parameters and position-mapping parameters. Expanding/Rolling windows are used only in OOS walk-forward parameter re-selection.",
        "- The smoothed R-C estimate, its recent change, and its acceleration are converted into continuous cash_raw.",
        "- The only hard strategy gate is material_cash_threshold = 30%: cash_raw >= 30% activates C; cash_raw < 30% starts re-entry to R.",
        "- Entry to C is immediate: active cash weight equals cash_raw. Re-entry to R is smoothed with eta_exit; execution is shifted by one day.",
        "",
        "## 2. Direct conclusion",
        "",
        f"- Configs tested: `{len(strategy)}`.",
        f"- Configs with CAGR >= 100% R after `{PRIMARY_COST_BPS}` bps turnover cost: `{cagr_pass_n}`.",
        f"- Selected config: `{selected['config_id']}`; it {selected_msg}.",
        f"- Selected CAGR `{fmt_pct(selected['cagr'])}`, difference versus 100% R `{fmt_pct(selected_cagr_diff)}`.",
        f"- Selected max drawdown `{fmt_pct(selected['max_drawdown'])}`, drawdown difference versus 100% R `{fmt_pct(selected_dd_diff)}`.",
        f"- Calendar 2022 is the target check: strategy max drawdown `{fmt_pct(selected_2022_dd)}` versus 100% R `{fmt_pct(bench_2022_dd)}`, improvement `{fmt_pct(selected_2022_dd - bench_2022_dd)}`.",
        f"- Calendar 2022 CAGR `{fmt_pct(selected_2022_cagr)}` versus 100% R `{fmt_pct(bench_2022_cagr)}`; average cash `{fmt_pct(selected_2022_cash)}`, entries `{selected_2022_entries}`.",
        f"- Average cash weight `{fmt_pct(selected['avg_cash_weight'])}`, max cash_raw `{fmt_pct(selected['max_cash_raw'])}`, material-active share `{fmt_pct(selected['cash_state_share'])}`, entries `{int(selected['entry_count'])}`.",
        "",
        "## 3. Benchmarks",
        "",
    ]
    lines.extend(markdown_table(bench[bench_cols], bench_cols, pct_cols=pct_cols, num_cols=num_cols))
    lines.extend(["", "## 4. Top selected-score configs", ""])
    lines.extend(markdown_table(top[config_cols], config_cols, pct_cols=pct_cols, num_cols=num_cols, max_rows=12))
    lines.extend(["", "## 5. Top CAGR configs", ""])
    lines.extend(markdown_table(top_cagr[config_cols], config_cols, pct_cols=pct_cols, num_cols=num_cols, max_rows=12))
    lines.extend(["", "## 6. Selected period checks", ""])
    lines.extend(markdown_table(periods[period_cols], period_cols, pct_cols=pct_cols, num_cols=num_cols))
    lines.extend(["", "## 7. Fixed holdout check", ""])
    lines.extend(markdown_table(fixed_holdout[holdout_cols], holdout_cols, pct_cols=pct_cols, num_cols=num_cols))
    lines.extend(["", "## 8. OOS validation: expanding / rolling parameter re-selection", ""])
    lines.append("Each test block re-selects the full parameter set from past data only. `WF Expanding` uses all past data; `WF Rolling` uses the most recent 756 trading days.")
    lines.append("")
    if not oos_summary.empty:
        lines.extend(markdown_table(oos_summary[oos_cols], oos_cols, pct_cols=pct_cols, num_cols=num_cols))
    lines.extend(["", "## 9. Post-2022 OOS validation", ""])
    if not post2022_oos_summary.empty:
        lines.extend(markdown_table(post2022_oos_summary[oos_cols], oos_cols, pct_cols=pct_cols, num_cols=num_cols))
    lines.extend(["", "## 10. Selected cost sensitivity", ""])
    cost_view = cost_metrics[
        cost_metrics["config_id"].isin([str(selected["config_id"]), "benchmark_100_r"])
    ].sort_values(["cost_bps", "config_id"])
    cost_cols = ["cost_bps", *period_cols[1:]]
    lines.extend(markdown_table(cost_view[cost_cols], cost_cols, pct_cols=pct_cols, num_cols=num_cols))
    lines.extend(["", "## 11. Selected signal diagnostics", ""])
    diag_cols = [
        "bucket",
        "n",
        "mean_future_rc_21d",
        "mean_future_rc_63d",
        "mean_future_rc_126d",
        "win_rate_63d",
        "avg_rc_mean_smooth_63d",
        "avg_cash_raw",
        "avg_cash_weight",
    ]
    lines.extend(markdown_table(diagnostics[diag_cols], diag_cols, pct_cols=pct_cols, num_cols=num_cols))
    lines.extend(
        [
            "",
            "## 12. Output files",
            "",
            f"- Feature panel: `{repo_path(INPUT_DIR / 'phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_feature_panel.csv')}`",
            f"- Config grid: `{repo_path(TABLE_DIR / 'phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_config_grid.csv')}`",
            f"- Metrics: `{repo_path(TABLE_DIR / 'phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_metrics.csv')}`",
            f"- Selected daily returns and signals: `{repo_path(TABLE_DIR / 'phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_selected_daily_returns.csv')}`",
            f"- Selected cost sensitivity: `{repo_path(TABLE_DIR / 'phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_cost_sensitivity.csv')}`",
            f"- Selected period checks: `{repo_path(TABLE_DIR / 'phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_period_summary.csv')}`",
            f"- Selected diagnostics: `{repo_path(TABLE_DIR / 'phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_entry_diagnostics.csv')}`",
            f"- Fixed holdout validation: `{repo_path(TABLE_DIR / 'phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_fixed_holdout.csv')}`",
            f"- OOS validation returns: `{repo_path(TABLE_DIR / 'phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_oos_returns.csv')}`",
            f"- OOS validation summary: `{repo_path(TABLE_DIR / 'phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_oos_summary.csv')}`",
            f"- OOS validation selections: `{repo_path(TABLE_DIR / 'phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_oos_selections.csv')}`",
            f"- Post-2022 OOS returns: `{repo_path(TABLE_DIR / 'phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_post2022_oos_returns.csv')}`",
            f"- Post-2022 OOS summary: `{repo_path(TABLE_DIR / 'phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_post2022_oos_summary.csv')}`",
            f"- Post-2022 OOS selections: `{repo_path(TABLE_DIR / 'phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_post2022_oos_selections.csv')}`",
        ]
    )
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ensure_dirs()
    panel = read_panel()
    features = build_feature_panel(panel)
    features = add_dynamic_estimates(features)
    configs = config_grid()
    returns_cache = build_returns_cache(features, configs)
    returns_matrix = build_returns_matrix(returns_cache, configs)
    benchmark_100r = benchmark_returns(features, cost_bps=PRIMARY_COST_BPS)
    benchmark_100r = benchmark_100r[benchmark_100r["config_id"].eq("benchmark_100_r")].copy()
    metrics = evaluate_configs(features, configs, returns_cache=returns_cache)
    selected = choose_selected(metrics)
    selected_config = configs[configs["config_id"] == selected["config_id"]].iloc[0]
    selected_daily = returns_cache[str(selected_config["config_id"])]
    cost_metrics = cost_sensitivity(features, selected_config)
    periods = period_summary(features, selected_config)
    diagnostics = entry_diagnostics(features, selected_daily)
    fixed_holdout = fixed_holdout_validation(features, configs, returns_cache)
    wf_exp, wf_exp_selections = walk_forward_validation(
        returns_matrix,
        benchmark_100r,
        start_date=MAIN_START_DATE,
        mode="expanding",
    )
    wf_roll, wf_roll_selections = walk_forward_validation(
        returns_matrix,
        benchmark_100r,
        start_date=MAIN_START_DATE,
        mode="rolling",
    )
    oos_returns, oos_summary = validation_summary(features, [wf_exp, wf_roll], MAIN_START_DATE)
    post_wf_exp, post_wf_exp_selections = walk_forward_validation(
        returns_matrix,
        benchmark_100r,
        start_date=POST_2022_START_DATE,
        mode="expanding",
    )
    post_wf_roll, post_wf_roll_selections = walk_forward_validation(
        returns_matrix,
        benchmark_100r,
        start_date=POST_2022_START_DATE,
        mode="rolling",
    )
    post_oos_returns, post_oos_summary = validation_summary(
        features,
        [post_wf_exp, post_wf_roll],
        POST_2022_START_DATE,
    )

    features.to_csv(
        INPUT_DIR / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_feature_panel.csv",
        index=False,
        encoding="utf-8-sig",
    )
    configs.to_csv(
        TABLE_DIR / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_config_grid.csv",
        index=False,
        encoding="utf-8-sig",
    )
    metrics.to_csv(
        TABLE_DIR / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_metrics.csv",
        index=False,
        encoding="utf-8-sig",
    )
    selected_daily.to_csv(
        TABLE_DIR / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_selected_daily_returns.csv",
        index=False,
        encoding="utf-8-sig",
    )
    cost_metrics.to_csv(
        TABLE_DIR / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_cost_sensitivity.csv",
        index=False,
        encoding="utf-8-sig",
    )
    periods.to_csv(
        TABLE_DIR / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_period_summary.csv",
        index=False,
        encoding="utf-8-sig",
    )
    diagnostics.to_csv(
        TABLE_DIR / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_entry_diagnostics.csv",
        index=False,
        encoding="utf-8-sig",
    )
    fixed_holdout.to_csv(
        TABLE_DIR / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_fixed_holdout.csv",
        index=False,
        encoding="utf-8-sig",
    )
    oos_returns.to_csv(
        TABLE_DIR / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_oos_returns.csv",
        index=False,
        encoding="utf-8-sig",
    )
    oos_summary.to_csv(
        TABLE_DIR / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_oos_summary.csv",
        index=False,
        encoding="utf-8-sig",
    )
    pd.concat([wf_exp_selections, wf_roll_selections], ignore_index=True).to_csv(
        TABLE_DIR / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_oos_selections.csv",
        index=False,
        encoding="utf-8-sig",
    )
    post_oos_returns.to_csv(
        TABLE_DIR / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_post2022_oos_returns.csv",
        index=False,
        encoding="utf-8-sig",
    )
    post_oos_summary.to_csv(
        TABLE_DIR / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_post2022_oos_summary.csv",
        index=False,
        encoding="utf-8-sig",
    )
    pd.concat([post_wf_exp_selections, post_wf_roll_selections], ignore_index=True).to_csv(
        TABLE_DIR / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_post2022_oos_selections.csv",
        index=False,
        encoding="utf-8-sig",
    )
    write_report(
        metrics,
        selected,
        selected_daily,
        cost_metrics,
        periods,
        diagnostics,
        fixed_holdout,
        oos_summary,
        post_oos_summary,
    )

    bench_cagr = metrics.loc[metrics["config_id"].eq("benchmark_100_r"), "cagr"].iloc[0]
    print(f"Configs tested: {len(configs)}")
    print(f"Selected config: {selected['config_id']}")
    print(f"Selected CAGR: {selected['cagr']:.4%}")
    print(f"100R CAGR: {bench_cagr:.4%}")
    print(f"CAGR diff: {selected['cagr_diff_vs_100_r']:.4%}")
    print(f"Entries: {int(selected['entry_count'])}")
    print(f"Report: {repo_path(REPORT_DIR / 'phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_report.md')}")


if __name__ == "__main__":
    main()
