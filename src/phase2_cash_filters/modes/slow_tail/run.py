#!/usr/bin/env python3
"""Direct slow-tail compensation brake for the original ETF G/D risk sleeve.

This version forms the filter directly from the screened continuous slow-tail
components:

    component expanding z-scores -> family score -> expanding score z-score
    -> continuous cash weight -> material 30% cash gate.

The risk sleeve is the original static ETF sleeve:

    R = 50% G_equal_weight + 50% D_equal_weight
"""

from __future__ import annotations

import itertools
import math
import os
import warnings
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)


ROOT = Path(__file__).resolve().parents[4]


def rank_or_neutral(series: pd.Series, ascending: bool = True) -> pd.Series:
    numeric = pd.to_numeric(series, errors="coerce")
    if numeric.notna().sum() <= 1:
        return pd.Series(0.5, index=series.index)
    return numeric.rank(pct=True, ascending=ascending, na_option="bottom")


def add_unified_selection_score(
    metrics: pd.DataFrame,
    *,
    cagr_diff_col: str,
    mdd_improvement_col: str,
) -> pd.DataFrame:
    out = metrics.copy()
    out["selection_score"] = (
        0.30 * rank_or_neutral(out[cagr_diff_col])
        + 0.25 * rank_or_neutral(out[mdd_improvement_col])
        + 0.20 * rank_or_neutral(out["calmar"])
        + 0.10 * rank_or_neutral(out["sharpe"])
        + 0.10 * rank_or_neutral(-out["annual_turnover"])
        + 0.05 * rank_or_neutral(-out["avg_cash_weight"])
    )
    return out


TRADING_DAYS = 252
PRIMARY_COST_BPS = 10
MATERIAL_CASH_THRESHOLD = 0.30
EXIT_SMOOTHING_ALPHA = 0.25
ACTIVE_THRESHOLD = 0.01
SIGNAL_Z_MIN_PERIODS = 252

MAIN_START_DATE = "2018-06-28"
POST_2022_START_DATE = "2022-01-03"
VALIDATION_INITIAL_TRAIN_WINDOW = 252
VALIDATION_TEST_BLOCK = 63
ROLLING_TRAIN_WINDOW = 756

ALPHA_COMP_GRID = [0.50, 0.67]
LAMBDA_RATE_GRID = [0.25, 0.50]
LAMBDA_PATH_GRID = [0.25, 0.50]
MAX_CASH_GRID = [0.50, 0.75, 1.00]
TAU_GRID = [0.75, 1.00, 1.25]
POWER_GRID = [2.0, 3.0, 4.0]

OUT_NAME = "rc_direct_slow_tail_compensation_brake_etf_v1"
FILE_PREFIX = "phase2_rc_direct_slow_tail_compensation_brake_etf_v1"
OUT_DIR = ROOT / "data" / "phase2" / OUT_NAME
INPUT_DIR = OUT_DIR / "inputs"
TABLE_DIR = OUT_DIR / "tables"
PLOT_DIR = OUT_DIR / "plots"
REPORT_DIR = OUT_DIR / "reports"

SOURCE_PANEL_PATH = ROOT / "data" / "phase2" / "source_state_panel" / "inputs" / "phase2_rc_state_panel.csv"
FALLBACK_PANEL_PATHS: list[Path] = []
GD_RETURN_PANEL_PATH = ROOT / "data" / "phase1" / "smooth_score_policy_v1" / "inputs" / "smooth_score_policy_v1_feature_panel.csv"

LOW_COMP_COMPONENTS = [
    "r_strength_smooth_x_low_vol_smooth",
    "r_strength_smooth_x_low_vol_smooth_x_low_vix_smooth",
    "r_strength_smooth_x_low_vix_smooth",
    "cash_high_smooth_x_r_strength_smooth_x_low_vix_smooth",
    "cash_high_smooth_x_r_strength_smooth_x_low_vol_smooth",
]
RATE_PATH_COMPONENTS = [
    "rate_headwind_smooth_x_vix_spike_smooth",
    "rate_headwind_smooth_x_credit_riskoff_smooth",
    "rate_headwind_smooth_x_r_underwater_smooth",
    "drawdown_smooth_x_rate_headwind_smooth_x_credit_riskoff_smooth",
]
DIRECT_COMPONENTS = ["cash_rising_smooth", *LOW_COMP_COMPONENTS, "rate_headwind_smooth", *RATE_PATH_COMPONENTS]


def repo_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def ensure_dirs() -> None:
    for path in (INPUT_DIR, TABLE_DIR, PLOT_DIR, REPORT_DIR):
        path.mkdir(parents=True, exist_ok=True)


def read_panel() -> pd.DataFrame:
    candidates = [SOURCE_PANEL_PATH, *FALLBACK_PANEL_PATHS]
    for path in candidates:
        if path.exists():
            panel = pd.read_csv(path, encoding="utf-8-sig", parse_dates=["date"])
            panel = clean_old_derived_columns(panel)
            return panel.sort_values("date").drop_duplicates("date", keep="last").reset_index(drop=True)
    raise FileNotFoundError("Missing state panel input. Checked: " + ", ".join(repo_path(p) for p in candidates))


def clean_old_derived_columns(panel: pd.DataFrame) -> pd.DataFrame:
    raw_keep = {
        "date",
        "r_return",
        "c_return_rf",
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
    }
    old_prefixes = (
        "cash_high",
        "cash_rising",
        "rate_headwind",
        "curve_inversion",
        "drawdown",
        "high_vix",
        "low_vix",
        "vix_spike",
        "credit_riskoff",
        "credit_widening",
        "r_strength",
        "r_underwater",
        "low_vol",
        "slow_",
        "ez_",
        "future_rc_",
        "cash_raw_",
        "cash_target_",
    )
    drop_cols = [col for col in panel.columns if col not in raw_keep and col.startswith(old_prefixes)]
    return panel.drop(columns=drop_cols, errors="ignore")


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


def prepare_independent_r_panel(panel: pd.DataFrame) -> pd.DataFrame:
    """Use the original static 50/50 G/D ETF risky sleeve."""
    gd_returns = pd.read_csv(
        GD_RETURN_PANEL_PATH,
        encoding="utf-8-sig",
        parse_dates=["date"],
        usecols=["date", "g_return", "d_return"],
    )
    out = panel.drop(columns=["r_return", "g_return", "d_return", "rc_return"], errors="ignore").merge(
        gd_returns, on="date", how="inner"
    )
    if "c_return_rf" not in out.columns:
        out["c_return_rf"] = out["cash_yield_ann"].shift(1) / TRADING_DAYS
    out["r_return"] = 0.5 * out["g_return"].astype(float) + 0.5 * out["d_return"].astype(float)
    out["rc_return"] = out["r_return"] - out["c_return_rf"].astype(float)
    out["r_drawdown"] = drawdown_series(out["r_return"])
    for horizon in (21, 63, 126, 252):
        out[f"r_trailing_{horizon}d"] = rolling_cum_return(out["r_return"], horizon)
        out[f"rc_trailing_{horizon}d"] = rolling_cum_return(out["rc_return"], horizon)
    out["r_vol_63d"] = out["r_return"].rolling(63, min_periods=63).std(ddof=0) * math.sqrt(TRADING_DAYS)
    out["rc_vol_63d"] = out["rc_return"].rolling(63, min_periods=63).std(ddof=0) * math.sqrt(TRADING_DAYS)
    return out.sort_values("date").reset_index(drop=True)


def winsorize(s: pd.Series, lower: float = 0.01, upper: float = 0.99) -> pd.Series:
    numeric = pd.to_numeric(s, errors="coerce")
    lo = numeric.quantile(lower)
    hi = numeric.quantile(upper)
    return numeric.clip(lo, hi)


def expanding_z(s: pd.Series, min_periods: int = SIGNAL_Z_MIN_PERIODS) -> pd.Series:
    numeric = pd.to_numeric(s, errors="coerce")
    mean = numeric.expanding(min_periods=min_periods).mean().shift(1)
    std = numeric.expanding(min_periods=min_periods).std(ddof=0).shift(1)
    return (numeric - mean) / std.replace(0, np.nan)


def row_mean_complete(frame: pd.DataFrame, columns: list[str]) -> pd.Series:
    subset = frame[columns]
    return subset.mean(axis=1).where(subset.notna().all(axis=1))


def add_future_returns(panel: pd.DataFrame) -> pd.DataFrame:
    out = panel.copy()
    excess = out["r_return"] - out["c_return_rf"]
    for horizon in [21, 63, 126]:
        out[f"future_rc_return_{horizon}d"] = (
            excess.shift(-1).rolling(horizon, min_periods=horizon).sum().shift(-(horizon - 1))
        )
    return out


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
        if col not in out.columns:
            raise ValueError(f"Feature panel is missing required column: {col}")
        out[col] = winsorize(out[col])

    out["cash_high_smooth"] = expanding_z(out["cash_yield_ann"])
    out["cash_rising_smooth"] = expanding_z(out["cash_yield_change_21d"])
    out["rate_headwind_smooth"] = expanding_z(out["tnx_change_21d"])
    out["curve_inversion_smooth"] = expanding_z(-out["yield_curve_10y_3m"])
    out["drawdown_smooth"] = expanding_z(-out["r_drawdown"])
    out["high_vix_smooth"] = expanding_z(out["vix_percentile_756d"])
    out["low_vix_smooth"] = expanding_z(-out["vix_percentile_756d"])
    out["vix_spike_smooth"] = expanding_z(out["vix_change_21d"])
    out["credit_riskoff_smooth"] = expanding_z(-out["hyg_shy_rel_21d"])
    out["credit_widening_smooth"] = expanding_z(out["baa_aaa_change_21d"])
    out["r_strength_smooth"] = expanding_z(0.5 * out["r_trailing_63d"] + 0.5 * out["r_trailing_126d"])
    out["r_underwater_smooth"] = expanding_z(-(0.5 * out["r_trailing_63d"] + 0.5 * out["r_trailing_126d"]))
    out["low_vol_smooth"] = expanding_z(-out["r_vol_63d"])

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
    out["rate_headwind_smooth_x_r_underwater_smooth"] = out["rate_headwind_smooth"] * out["r_underwater_smooth"]
    out["drawdown_smooth_x_rate_headwind_smooth_x_credit_riskoff_smooth"] = (
        out["drawdown_smooth"] * out["rate_headwind_smooth"] * out["credit_riskoff_smooth"]
    )

    for component in DIRECT_COMPONENTS:
        out[f"ez_{component}"] = expanding_z(out[component])

    out["slow_cash_rise"] = out["ez_cash_rising_smooth"]
    out["slow_compressed_risk_premium"] = row_mean_complete(out, [f"ez_{col}" for col in LOW_COMP_COMPONENTS])
    out["slow_rate_headwind"] = out["ez_rate_headwind_smooth"]
    out["slow_rate_path_stress"] = row_mean_complete(out, [f"ez_{col}" for col in RATE_PATH_COMPONENTS])
    return add_future_returns(out)


def config_grid() -> pd.DataFrame:
    rows = []
    for i, values in enumerate(
        itertools.product(ALPHA_COMP_GRID, LAMBDA_RATE_GRID, LAMBDA_PATH_GRID, MAX_CASH_GRID, TAU_GRID, POWER_GRID),
        start=1,
    ):
        alpha_comp, lambda_rate, lambda_path, max_cash, tau, power = values
        rows.append(
            {
                "config_id": f"direct_slow_{i:03d}",
                "alpha_comp": alpha_comp,
                "lambda_rate": lambda_rate,
                "lambda_path": lambda_path,
                "max_cash": max_cash,
                "tau": tau,
                "power": power,
                "material_cash_threshold": MATERIAL_CASH_THRESHOLD,
                "exit_smoothing_alpha": EXIT_SMOOTHING_ALPHA,
            }
        )
    return pd.DataFrame(rows)


def scores_from_config(features: pd.DataFrame, config: pd.Series) -> pd.DataFrame:
    comp_core = (
        float(config["alpha_comp"]) * features["slow_cash_rise"]
        + (1.0 - float(config["alpha_comp"])) * features["slow_compressed_risk_premium"]
    )
    slow_score = (
        comp_core
        + float(config["lambda_rate"]) * features["slow_rate_headwind"]
        + float(config["lambda_path"]) * features["slow_rate_path_stress"]
    )
    slow_z = expanding_z(slow_score)
    cash_raw = float(config["max_cash"]) * np.power(
        1.0 / (1.0 + np.exp(-(slow_z / float(config["tau"])))), float(config["power"])
    )
    return pd.DataFrame(
        {
            "comp_core": comp_core,
            "slow_score": slow_score,
            "slow_z": slow_z,
            "cash_raw": cash_raw.clip(lower=0.0, upper=float(config["max_cash"])),
        },
        index=features.index,
    )


def material_cash_weights(cash_raw: pd.Series) -> pd.DataFrame:
    cash_signal: list[float] = []
    active = False
    previous_cash = 0.0
    for value in cash_raw:
        raw = 0.0 if pd.isna(value) else float(value)
        raw = min(max(raw, 0.0), 1.0)
        if raw >= MATERIAL_CASH_THRESHOLD:
            active = True
            target_cash = raw
            next_cash = target_cash
        else:
            target_cash = 0.0
            if active:
                next_cash = previous_cash + EXIT_SMOOTHING_ALPHA * (target_cash - previous_cash)
                if next_cash < 0.01:
                    next_cash = 0.0
                    active = False
            else:
                next_cash = 0.0
        next_cash = min(max(next_cash, 0.0), 1.0)
        cash_signal.append(next_cash)
        previous_cash = next_cash

    out = pd.DataFrame({"cash_weight_signal": cash_signal}, index=cash_raw.index)
    out["risk_weight_signal"] = 1.0 - out["cash_weight_signal"]
    out["cash_weight"] = out["cash_weight_signal"].shift(1).fillna(0.0)
    out["risk_weight"] = 1.0 - out["cash_weight"]
    out["daily_turnover"] = out["risk_weight"].diff().abs().fillna(0.0)
    return out


def build_policy_frame(features: pd.DataFrame, config: pd.Series, cost_bps: float) -> pd.DataFrame:
    signals = scores_from_config(features, config)
    weights = material_cash_weights(signals["cash_raw"])
    out = features[
        [
            "date",
            "r_return",
            "c_return_rf",
            "g_return",
            "d_return",
            "future_rc_return_63d",
        ]
    ].copy()
    out = pd.concat([out, signals, weights], axis=1)
    out["method"] = "direct_slow_tail_compensation_brake"
    out["config_id"] = config["config_id"]
    out["cost_bps"] = cost_bps
    out["gross_return"] = out["risk_weight"] * out["r_return"] + out["cash_weight"] * out["c_return_rf"]
    out["net_return"] = out["gross_return"] - out["daily_turnover"] * (cost_bps / 10_000.0)
    return out


def build_benchmark_frames(features: pd.DataFrame, cost_bps: float) -> pd.DataFrame:
    base = features[["date", "r_return", "c_return_rf"]].copy()
    frames = []
    specs = [
        ("100% R", 1.0, 0.0),
        ("50/50 R-C", 0.5, 0.5),
        ("100% C", 0.0, 1.0),
    ]
    for label, r_weight, c_weight in specs:
        frame = base.copy()
        frame["method"] = "benchmark"
        frame["validation_label"] = label
        frame["config_id"] = label
        frame["cost_bps"] = cost_bps
        frame["risk_weight"] = r_weight
        frame["cash_weight"] = c_weight
        frame["gross_return"] = r_weight * frame["r_return"] + c_weight * frame["c_return_rf"]
        frame["daily_turnover"] = 0.0
        frame["net_return"] = frame["gross_return"]
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def max_drawdown(returns: pd.Series) -> float:
    data = returns.dropna()
    if data.empty:
        return np.nan
    wealth = (1.0 + data).cumprod()
    return float((wealth / wealth.cummax() - 1.0).min())


def performance_metrics(frame: pd.DataFrame, start_date: str | None = None, end_date: str | None = None) -> dict[str, float | int | str]:
    data = frame.copy()
    if start_date is not None:
        data = data[data["date"] >= pd.Timestamp(start_date)]
    if end_date is not None:
        data = data[data["date"] <= pd.Timestamp(end_date)]
    data = data.dropna(subset=["net_return"]).sort_values("date")
    n = len(data)
    years = n / TRADING_DAYS if n else np.nan
    total_return = float((1.0 + data["net_return"]).prod() - 1.0) if n else np.nan
    cagr = (
        float((1.0 + total_return) ** (1.0 / years) - 1.0)
        if years and years > 0 and total_return > -1
        else np.nan
    )
    daily_std = float(data["net_return"].std(ddof=0)) if n else np.nan
    sharpe = (
        float(data["net_return"].mean() / daily_std * math.sqrt(TRADING_DAYS))
        if daily_std and daily_std > 1e-12
        else np.nan
    )
    mdd = max_drawdown(data["net_return"])
    cash = data.get("cash_weight", pd.Series(dtype=float))
    turnover = data.get("daily_turnover", pd.Series(dtype=float))
    return {
        "n_days": int(n),
        "start_date": data["date"].min().date().isoformat() if n else "",
        "end_date": data["date"].max().date().isoformat() if n else "",
        "total_return": total_return,
        "cagr": cagr,
        "ann_vol": float(daily_std * math.sqrt(TRADING_DAYS)) if daily_std and np.isfinite(daily_std) else np.nan,
        "sharpe": sharpe,
        "max_drawdown": mdd,
        "calmar": float(cagr / abs(mdd)) if mdd and mdd < 0 else np.nan,
        "annual_turnover": float(turnover.sum() / years) if years and years > 0 and not turnover.empty else 0.0,
        "avg_cash_weight": float(cash.mean()) if not cash.empty else np.nan,
        "max_cash_weight": float(cash.max()) if not cash.empty else np.nan,
        "active_share": float((cash > ACTIVE_THRESHOLD).mean()) if not cash.empty else np.nan,
        "entry_count": int(((cash > MATERIAL_CASH_THRESHOLD) & (cash.shift(1).fillna(0.0) <= MATERIAL_CASH_THRESHOLD)).sum())
        if not cash.empty
        else 0,
        "final_wealth": float((1.0 + data["net_return"]).cumprod().iloc[-1]) if n else np.nan,
    }


def selected_period_metrics(frame: pd.DataFrame, benchmark: pd.DataFrame, start_date: str, label: str) -> dict[str, object]:
    metrics = performance_metrics(frame, start_date=start_date)
    bench = performance_metrics(benchmark, start_date=start_date)
    metrics["period"] = label
    metrics["cagr_diff_vs_100_r"] = metrics["cagr"] - bench["cagr"]
    metrics["mdd_improvement_vs_100_r"] = metrics["max_drawdown"] - bench["max_drawdown"]
    return metrics


def matrix_metrics(
    returns_matrix: pd.DataFrame,
    cash_matrix: pd.DataFrame,
    turnover_matrix: pd.DataFrame,
    benchmark_returns: pd.Series,
) -> pd.DataFrame:
    rows = []
    bench_total = float((1.0 + benchmark_returns).prod() - 1.0)
    bench_years = len(benchmark_returns) / TRADING_DAYS if len(benchmark_returns) else np.nan
    bench_cagr = (
        float((1.0 + bench_total) ** (1.0 / bench_years) - 1.0)
        if bench_years and bench_years > 0 and bench_total > -1
        else np.nan
    )
    bench_mdd = max_drawdown(benchmark_returns)

    for config_id in returns_matrix.columns:
        ret = returns_matrix[config_id].dropna()
        if ret.empty:
            continue
        years = len(ret) / TRADING_DAYS
        total = float((1.0 + ret).prod() - 1.0)
        cagr = float((1.0 + total) ** (1.0 / years) - 1.0) if total > -1 else np.nan
        std = float(ret.std(ddof=0))
        cash = cash_matrix.loc[ret.index, config_id]
        turnover = turnover_matrix.loc[ret.index, config_id]
        mdd = max_drawdown(ret)
        rows.append(
            {
                "config_id": config_id,
                "n_days": int(len(ret)),
                "total_return": total,
                "cagr": cagr,
                "ann_vol": float(std * math.sqrt(TRADING_DAYS)),
                "sharpe": float(ret.mean() / std * math.sqrt(TRADING_DAYS)) if std > 1e-12 else np.nan,
                "max_drawdown": mdd,
                "calmar": float(cagr / abs(mdd)) if mdd and mdd < 0 else np.nan,
                "annual_turnover": float(turnover.sum() / years) if years > 0 else 0.0,
                "avg_cash_weight": float(cash.mean()),
                "max_cash_weight": float(cash.max()),
                "active_share": float((cash > ACTIVE_THRESHOLD).mean()),
                "entry_count": int(((cash > MATERIAL_CASH_THRESHOLD) & (cash.shift(1).fillna(0.0) <= MATERIAL_CASH_THRESHOLD)).sum()),
                "final_wealth": float((1.0 + ret).cumprod().iloc[-1]),
                "cagr_diff_vs_100_r": cagr - bench_cagr,
                "mdd_improvement_vs_100_r": mdd - bench_mdd,
                "active_policy": bool((cash > ACTIVE_THRESHOLD).any()),
            }
        )
    if not rows:
        return pd.DataFrame()
    out = pd.DataFrame(rows)
    return add_unified_selection_score(
        out,
        cagr_diff_col="cagr_diff_vs_100_r",
        mdd_improvement_col="mdd_improvement_vs_100_r",
    )


def choose_config(metrics: pd.DataFrame) -> str:
    active = metrics[metrics["active_policy"]].copy()
    pool = active if not active.empty else metrics.copy()
    chosen = pool.sort_values(["selection_score", "cagr", "calmar"], ascending=[False, False, False]).iloc[0]
    return str(chosen["config_id"])


def build_returns_matrices(features: pd.DataFrame, configs: pd.DataFrame, cost_bps: float) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    index = features.index
    returns_data: dict[str, np.ndarray] = {}
    cash_data: dict[str, np.ndarray] = {}
    turnover_data: dict[str, np.ndarray] = {}
    for _, config in configs.iterrows():
        policy = build_policy_frame(features, config, cost_bps)
        config_id = str(config["config_id"])
        returns_data[config_id] = policy["net_return"].to_numpy()
        cash_data[config_id] = policy["cash_weight"].to_numpy()
        turnover_data[config_id] = policy["daily_turnover"].to_numpy()
    returns = pd.DataFrame(returns_data, index=index)
    cash = pd.DataFrame(cash_data, index=index)
    turnover = pd.DataFrame(turnover_data, index=index)
    return returns, cash, turnover


def walk_forward_validation(
    features: pd.DataFrame,
    configs: pd.DataFrame,
    *,
    mode: str,
    cost_bps: float,
    start_date: str,
    label: str,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    data = features[features["date"] >= pd.Timestamp(start_date)].reset_index(drop=True)
    returns, cash, turnover = build_returns_matrices(data, configs, cost_bps)
    benchmark = data["r_return"].copy()
    selected_pieces = []
    selection_rows = []
    start = VALIDATION_INITIAL_TRAIN_WINDOW
    block_id = 0

    while start < len(data):
        end = min(start + VALIDATION_TEST_BLOCK, len(data))
        if mode == "rolling":
            train_start = max(0, start - ROLLING_TRAIN_WINDOW)
        else:
            train_start = 0
        train_idx = returns.index[train_start:start]
        test_idx = returns.index[start:end]
        if len(train_idx) < VALIDATION_INITIAL_TRAIN_WINDOW or len(test_idx) == 0:
            start = end
            continue

        train_metrics = matrix_metrics(
            returns.loc[train_idx],
            cash.loc[train_idx],
            turnover.loc[train_idx],
            benchmark.loc[train_idx],
        )
        selected_id = choose_config(train_metrics)
        test = data.loc[test_idx, ["date", "r_return", "c_return_rf"]].copy()
        test["net_return"] = returns.loc[test_idx, selected_id].to_numpy()
        test["risk_weight"] = 1.0 - cash.loc[test_idx, selected_id].to_numpy()
        test["cash_weight"] = cash.loc[test_idx, selected_id].to_numpy()
        test["daily_turnover"] = turnover.loc[test_idx, selected_id].to_numpy()
        test["gross_return"] = test["risk_weight"] * test["r_return"] + test["cash_weight"] * test["c_return_rf"]
        test["method"] = "direct_slow_tail_compensation_brake"
        test["validation_label"] = label
        test["validation_mode"] = mode
        test["config_id"] = selected_id
        test["cost_bps"] = cost_bps
        test["block_id"] = block_id
        selected_pieces.append(test)

        selection_rows.append(
            {
                "validation_label": label,
                "validation_mode": mode,
                "block_id": block_id,
                "train_start": data.loc[train_idx, "date"].min().date().isoformat(),
                "train_end": data.loc[train_idx, "date"].max().date().isoformat(),
                "test_start": data.loc[test_idx, "date"].min().date().isoformat(),
                "test_end": data.loc[test_idx, "date"].max().date().isoformat(),
                "selected_config_id": selected_id,
            }
        )
        block_id += 1
        start = end

    selected = pd.concat(selected_pieces, ignore_index=True) if selected_pieces else pd.DataFrame()
    benchmarks = build_benchmark_frames(data.iloc[VALIDATION_INITIAL_TRAIN_WINDOW:].reset_index(drop=True), cost_bps)
    benchmarks["validation_mode"] = mode
    benchmarks["block_id"] = -1
    benchmarks["validation_label"] = benchmarks["validation_label"].map(
        {"100% R": "100% R", "50/50 R-C": "50/50 R-C", "100% C": "100% C"}
    )
    daily = pd.concat([selected, benchmarks], ignore_index=True)

    summary_rows = []
    for validation_label, group in daily.groupby("validation_label", sort=False):
        row = {"validation_label": validation_label, "validation_mode": mode}
        row.update(performance_metrics(group))
        summary_rows.append(row)
    summary = pd.DataFrame(summary_rows)
    bench = summary[summary["validation_label"].eq("100% R")]
    if not bench.empty:
        bench_cagr = float(bench["cagr"].iloc[0])
        bench_mdd = float(bench["max_drawdown"].iloc[0])
        summary["cagr_diff_vs_100_r"] = summary["cagr"] - bench_cagr
        summary["mdd_improvement_vs_100_r"] = summary["max_drawdown"] - bench_mdd

    return daily, summary, pd.DataFrame(selection_rows)


def save_wealth_curve_plot(daily: pd.DataFrame, filename: str, title: str, label_col: str) -> None:
    plt.figure(figsize=(12, 6))
    for label, group in daily.groupby(label_col, sort=False):
        data = group.dropna(subset=["net_return"]).sort_values("date")
        if data.empty:
            continue
        wealth = (1.0 + data["net_return"]).cumprod()
        plt.plot(data["date"], wealth, label=str(label), linewidth=2.0)
    plt.title(title)
    plt.xlabel("Date")
    plt.ylabel("Wealth, rebased to 1")
    plt.grid(True, alpha=0.25)
    plt.legend()
    plt.tight_layout()
    plt.savefig(PLOT_DIR / filename, dpi=180)
    plt.close()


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


def markdown_table(df: pd.DataFrame, columns: list[str], pct_cols: set[str], num_cols: set[str] | None = None) -> list[str]:
    num_cols = num_cols or set()
    lines = ["| " + " | ".join(columns) + " |", "| " + " | ".join(["---"] * len(columns)) + " |"]
    for _, row in df.iterrows():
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


def write_report(
    configs: pd.DataFrame,
    selected_config: pd.Series,
    selected_daily: pd.DataFrame,
    summary: pd.DataFrame,
    period_summary: pd.DataFrame,
    oos_summary: pd.DataFrame,
    post2022_summary: pd.DataFrame,
    selections: pd.DataFrame,
) -> None:
    report = REPORT_DIR / f"{FILE_PREFIX}_report.md"
    lines = [
        "# Direct Slow-Tail Compensation Brake",
        "",
        "This run uses a direct continuous compensation score.",
        "The risk sleeve is the original ETF sleeve: R = 50% G_equal_weight + 50% D_equal_weight.",
        "",
        "## Signal Construction",
        "",
        "- CashRise = expanding-z(cash rising component).",
        "- CompressedRiskPremium = mean expanding-z of the five screened low-compensation components.",
        "- CompCore = alpha_comp * CashRise + (1 - alpha_comp) * CompressedRiskPremium.",
        "- RateHeadwind = expanding-z(rate headwind component).",
        "- RatePathStress = mean expanding-z of the four screened rate-path stress components.",
        "- SlowScore = CompCore + lambda_rate * RateHeadwind + lambda_path * RatePathStress.",
        "- SlowZ = expanding-z(SlowScore).",
        "- CashRaw = max_cash * sigmoid(SlowZ / tau) ** power.",
        "- A cash move is material only when CashRaw >= 30%; entry is immediate and exit is smoothed with alpha = 0.25.",
        "",
        "## Parameter Grid",
        "",
        f"The grid contains {len(configs)} combinations: alpha_comp {ALPHA_COMP_GRID}, lambda_rate {LAMBDA_RATE_GRID}, "
        f"lambda_path {LAMBDA_PATH_GRID}, max_cash {MAX_CASH_GRID}, tau {TAU_GRID}, power {POWER_GRID}.",
        "",
        "## Selected Full-Sample Configuration",
        "",
    ]
    selected_cols = [
        "config_id",
        "alpha_comp",
        "lambda_rate",
        "lambda_path",
        "max_cash",
        "tau",
        "power",
        "selection_score",
        "cagr",
        "max_drawdown",
        "cagr_diff_vs_100_r",
        "mdd_improvement_vs_100_r",
        "avg_cash_weight",
        "max_cash_weight",
        "entry_count",
    ]
    lines.extend(markdown_table(pd.DataFrame([selected_config]), selected_cols, {"cagr", "max_drawdown", "cagr_diff_vs_100_r", "mdd_improvement_vs_100_r", "avg_cash_weight", "max_cash_weight"}, {"selection_score"}))
    lines += ["", "## Main Full-Window Summary", ""]
    summary_cols = [
        "validation_label",
        "n_days",
        "start_date",
        "end_date",
        "cagr",
        "max_drawdown",
        "calmar",
        "sharpe",
        "annual_turnover",
        "avg_cash_weight",
        "max_cash_weight",
        "cagr_diff_vs_100_r",
        "mdd_improvement_vs_100_r",
    ]
    lines.extend(markdown_table(summary, summary_cols, {"cagr", "max_drawdown", "annual_turnover", "avg_cash_weight", "max_cash_weight", "cagr_diff_vs_100_r", "mdd_improvement_vs_100_r"}, {"calmar", "sharpe"}))
    lines += ["", "## Crash-Period Diagnostics", ""]
    period_cols = ["period", "validation_label", "n_days", "cagr", "max_drawdown", "final_wealth", "avg_cash_weight", "max_cash_weight"]
    lines.extend(markdown_table(period_summary, period_cols, {"cagr", "max_drawdown", "avg_cash_weight", "max_cash_weight"}, {"final_wealth"}))
    lines += ["", "## Walk-Forward OOS Summary", ""]
    oos_cols = ["validation_label", "validation_mode", "n_days", "start_date", "end_date", "cagr", "max_drawdown", "calmar", "sharpe", "avg_cash_weight", "max_cash_weight", "cagr_diff_vs_100_r", "mdd_improvement_vs_100_r"]
    lines.extend(markdown_table(oos_summary, oos_cols, {"cagr", "max_drawdown", "avg_cash_weight", "max_cash_weight", "cagr_diff_vs_100_r", "mdd_improvement_vs_100_r"}, {"calmar", "sharpe"}))
    lines += ["", "## Post-2022 OOS Summary", ""]
    lines.extend(markdown_table(post2022_summary, oos_cols, {"cagr", "max_drawdown", "avg_cash_weight", "max_cash_weight", "cagr_diff_vs_100_r", "mdd_improvement_vs_100_r"}, {"calmar", "sharpe"}))
    lines += ["", "## Reproducibility Artifacts", ""]
    for path in [
        INPUT_DIR / f"{FILE_PREFIX}_feature_panel.csv",
        TABLE_DIR / f"{FILE_PREFIX}_config_grid.csv",
        TABLE_DIR / f"{FILE_PREFIX}_metrics.csv",
        TABLE_DIR / f"{FILE_PREFIX}_selected_daily_returns.csv",
        TABLE_DIR / f"{FILE_PREFIX}_oos_returns.csv",
        TABLE_DIR / f"{FILE_PREFIX}_oos_selections.csv",
        PLOT_DIR / f"{FILE_PREFIX}_selected_wealth_curves.png",
        PLOT_DIR / f"{FILE_PREFIX}_main_oos_wealth_curves.png",
    ]:
        lines.append(f"- `{repo_path(path)}`")
    if not selections.empty:
        most_common = selections["selected_config_id"].value_counts().head(8).reset_index()
        most_common.columns = ["selected_config_id", "n_blocks"]
        lines += ["", "## Most Frequent OOS Selected Configurations", ""]
        lines.extend(markdown_table(most_common, ["selected_config_id", "n_blocks"], set(), set()))

    report.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ensure_dirs()
    panel = prepare_independent_r_panel(read_panel())
    features = build_feature_panel(panel)
    configs = config_grid()

    features.to_csv(INPUT_DIR / f"{FILE_PREFIX}_feature_panel.csv", index=False)
    configs.to_csv(TABLE_DIR / f"{FILE_PREFIX}_config_grid.csv", index=False)

    returns_matrix, cash_matrix, turnover_matrix = build_returns_matrices(features, configs, PRIMARY_COST_BPS)
    train_mask = features["date"] >= pd.Timestamp(MAIN_START_DATE)
    metrics = matrix_metrics(
        returns_matrix.loc[train_mask],
        cash_matrix.loc[train_mask],
        turnover_matrix.loc[train_mask],
        features.loc[train_mask, "r_return"],
    )
    metrics = metrics.merge(configs, on="config_id", how="left")
    metrics.to_csv(TABLE_DIR / f"{FILE_PREFIX}_metrics.csv", index=False)
    selected_id = choose_config(metrics)
    selected_config = metrics[metrics["config_id"].eq(selected_id)].iloc[0]
    selected_daily = build_policy_frame(features, configs[configs["config_id"].eq(selected_id)].iloc[0], PRIMARY_COST_BPS)

    benchmark = build_benchmark_frames(features, PRIMARY_COST_BPS)
    selected_daily["validation_label"] = "Direct slow-tail"
    selected_all = pd.concat(
        [
            selected_daily,
            benchmark,
        ],
        ignore_index=True,
        sort=False,
    )
    selected_all.to_csv(TABLE_DIR / f"{FILE_PREFIX}_selected_daily_returns.csv", index=False)

    summary_rows = []
    for validation_label, group in selected_all.groupby("validation_label", sort=False):
        row = {"validation_label": validation_label}
        row.update(performance_metrics(group, start_date=MAIN_START_DATE))
        summary_rows.append(row)
    summary = pd.DataFrame(summary_rows)
    bench = summary[summary["validation_label"].eq("100% R")].iloc[0]
    summary["cagr_diff_vs_100_r"] = summary["cagr"] - float(bench["cagr"])
    summary["mdd_improvement_vs_100_r"] = summary["max_drawdown"] - float(bench["max_drawdown"])
    summary.to_csv(TABLE_DIR / f"{FILE_PREFIX}_summary.csv", index=False)

    periods = [
        ("full_from_2018_06_28", MAIN_START_DATE, None),
        ("calendar_2022", "2022-01-03", "2022-12-30"),
        ("slow_2022_window", "2022-08-25", "2022-09-26"),
        ("covid_2020_crash", "2020-02-19", "2020-03-23"),
        ("apr_2025_crash", "2025-03-25", "2025-04-08"),
    ]
    period_rows = []
    for period, start, end in periods:
        for validation_label, group in selected_all.groupby("validation_label", sort=False):
            row = {"period": period, "validation_label": validation_label}
            row.update(performance_metrics(group, start_date=start, end_date=end))
            period_rows.append(row)
    period_summary = pd.DataFrame(period_rows)
    period_summary.to_csv(TABLE_DIR / f"{FILE_PREFIX}_period_summary.csv", index=False)

    save_wealth_curve_plot(
        selected_all[selected_all["date"] >= pd.Timestamp(MAIN_START_DATE)],
        f"{FILE_PREFIX}_selected_wealth_curves.png",
        "Direct slow-tail selected policy vs baselines",
        "validation_label",
    )

    oos_pieces = []
    oos_summary_pieces = []
    selection_pieces = []
    for mode in ["expanding", "rolling"]:
        daily, oos_summary, selections = walk_forward_validation(
            features,
            configs,
            mode=mode,
            cost_bps=PRIMARY_COST_BPS,
            start_date=MAIN_START_DATE,
            label=f"WF {mode.title()}",
        )
        oos_pieces.append(daily)
        oos_summary_pieces.append(oos_summary)
        selection_pieces.append(selections)
    oos_daily = pd.concat(oos_pieces, ignore_index=True)
    oos_summary = pd.concat(oos_summary_pieces, ignore_index=True)
    oos_selections = pd.concat(selection_pieces, ignore_index=True)
    oos_daily.to_csv(TABLE_DIR / f"{FILE_PREFIX}_oos_returns.csv", index=False)
    oos_summary.to_csv(TABLE_DIR / f"{FILE_PREFIX}_oos_summary.csv", index=False)
    oos_selections.to_csv(TABLE_DIR / f"{FILE_PREFIX}_oos_selections.csv", index=False)
    save_wealth_curve_plot(oos_daily, f"{FILE_PREFIX}_main_oos_wealth_curves.png", "Direct slow-tail main OOS", "validation_label")

    post_pieces = []
    post_summary_pieces = []
    post_selection_pieces = []
    for mode in ["expanding", "rolling"]:
        daily, post_summary, selections = walk_forward_validation(
            features,
            configs,
            mode=mode,
            cost_bps=PRIMARY_COST_BPS,
            start_date=POST_2022_START_DATE,
            label=f"WF {mode.title()}",
        )
        post_pieces.append(daily)
        post_summary_pieces.append(post_summary)
        post_selection_pieces.append(selections)
    post_daily = pd.concat(post_pieces, ignore_index=True)
    post_summary = pd.concat(post_summary_pieces, ignore_index=True)
    post_selections = pd.concat(post_selection_pieces, ignore_index=True)
    post_daily.to_csv(TABLE_DIR / f"{FILE_PREFIX}_post2022_oos_returns.csv", index=False)
    post_summary.to_csv(TABLE_DIR / f"{FILE_PREFIX}_post2022_oos_summary.csv", index=False)
    post_selections.to_csv(TABLE_DIR / f"{FILE_PREFIX}_post2022_oos_selections.csv", index=False)
    save_wealth_curve_plot(post_daily, f"{FILE_PREFIX}_post2022_oos_wealth_curves.png", "Direct slow-tail post-2022 OOS", "validation_label")

    write_report(configs, selected_config, selected_daily, summary, period_summary, oos_summary, post_summary, oos_selections)
    print(f"Wrote direct slow-tail results to {OUT_DIR}")
    print("Selected config:")
    print(selected_config[["config_id", "alpha_comp", "lambda_rate", "lambda_path", "max_cash", "tau", "power", "cagr", "max_drawdown", "avg_cash_weight", "max_cash_weight"]].to_string())


if __name__ == "__main__":
    main()
