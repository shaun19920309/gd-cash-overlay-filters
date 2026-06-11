#!/usr/bin/env python3
"""Backtest Phase 2 R-C V-shape smooth brake material policy v1.

This policy is a second-layer drawdown brake, not a standalone alpha engine.
It starts from the continuous V-shape candidate screen, builds separate
brake and diagnostic re-entry scores, temporarily moves the risky sleeve R into
cash when the continuous cash_raw target becomes economically material, and
smoothly restores R when cash_raw falls below the material threshold.

The final output is a direct R/C allocation:

    R_final = R_weight
    C_final = 1 - R_weight

All score inputs are signed continuous expanding z-scores. No positive-part
max(x, 0) clipping is used.
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "src"))

from phase2_cash_filters.risk_sleeves import load_qqq_schd_divo_risk_sleeve

PANEL_PATH = (
    ROOT
    / "data"
    / "phase2"
    / "rc_vshape_continuous_crash_brake_screen_v1"
    / "inputs"
    / "phase2_rc_vshape_continuous_crash_brake_screen_v1_feature_panel.csv"
)
OUT_DIR = ROOT / "data" / "phase2" / "rc_vshape_smooth_brake_material_policy_v1"
INPUT_DIR = OUT_DIR / "inputs"
TABLE_DIR = OUT_DIR / "tables"
PLOT_DIR = OUT_DIR / "plots"
REPORT_DIR = OUT_DIR / "reports"
FEATURE_PANEL_PATH = INPUT_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_feature_panel.csv"
ARCHIVE_FEATURE_PANEL_PATH = (
    ROOT
    / "data"
    / "phase2"
    / "archive"
    / "rc_vshape_smooth_brake_material_policy_v1"
    / "inputs"
    / "phase2_rc_vshape_smooth_brake_material_policy_v1_feature_panel.csv"
)

TRADING_DAYS = 252
PRIMARY_COST_BPS = 10
TRANSACTION_COST_BPS = (0, 5, 10, 20)
VALIDATION_INITIAL_TRAIN_WINDOW = 252
VALIDATION_TEST_BLOCK = 63
ROLLING_TRAIN_WINDOW = 756
OOS_START_DATE = "2018-06-28"
POST_2022_START_DATE = "2022-01-03"

ENTRY_CANDIDATES = (
    "vix_level_z",
    "vix_spike_10d_z",
    "rate_relief_shock_21d_z_x_r_loss_10d_z_x_vix_level_z",
    "vix_spike_10d_z_x_credit_widening_21d_z",
    "rate_relief_shock_21d_z_x_credit_riskoff_21d_z",
)

REENTRY_CANDIDATES = (
    "oversold_drawdown_vix_level_z",
    "vix_relief_5d_z_x_credit_appetite_5d_z",
    "r_drawdown_depth_z_x_vix_relief_5d_z",
    "vix_level_z_x_vix_relief_5d_z_x_credit_appetite_5d_z",
    "r_drawdown_depth_z_x_vix_relief_5d_z_x_credit_appetite_5d_z",
)

ALPHA_VIX = (0.50, 0.67)
LAMBDA_RATE = (0.25, 0.50)
LAMBDA_CREDIT = (0.00, 0.25)
MAX_CASH_TILT = (0.50, 0.75, 1.00)
TAU_BRAKE = (0.50, 0.75, 1.00)
CASH_CONVEXITY = (3.0, 4.0, 5.0)
MATERIAL_CASH_THRESHOLD = 0.30
ETA_ENTER = 1.00
ETA_EXIT = 0.25

EVENTS = {
    "covid_2020": ("2020-02-19", "2020-03-23"),
    "apr_2025": ("2025-03-25", "2025-04-08"),
    "slow_2022": ("2022-08-25", "2022-09-26"),
}
RAW_PANEL_PATH = (
    ROOT
    / "data"
    / "phase2"
    / "rc_slow_tail_continuous_material_smooth_reentry_policy_v1"
    / "inputs"
    / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_feature_panel.csv"
)
RAW_ARCHIVE_PANEL_PATH = (
    ROOT
    / "data"
    / "phase2"
    / "archive"
    / "rc_slow_tail_continuous_material_smooth_reentry_policy_v1"
    / "inputs"
    / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_feature_panel.csv"
)
PHASE1_FEATURE_PANEL_PATH = ROOT / "data" / "phase1" / "smooth_score_policy_v1" / "inputs" / "smooth_score_policy_v1_feature_panel.csv"
VSHAPE_EVENTS = {
    "covid_2020": EVENTS["covid_2020"],
    "apr_2025": EVENTS["apr_2025"],
}
RECOVERY_EVENTS = {
    "covid_2020_recovery": ("2020-03-23", "2020-04-30"),
    "apr_2025_recovery": ("2025-04-08", "2025-04-30"),
}


def repo_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def ensure_dirs() -> None:
    for directory in (INPUT_DIR, TABLE_DIR, PLOT_DIR, REPORT_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def read_panel() -> pd.DataFrame:
    for path in (RAW_PANEL_PATH, RAW_ARCHIVE_PANEL_PATH, PANEL_PATH, FEATURE_PANEL_PATH, ARCHIVE_FEATURE_PANEL_PATH):
        if path.exists():
            panel = pd.read_csv(path, encoding="utf-8-sig", parse_dates=["date"])
            panel = panel.sort_values("date").drop_duplicates("date", keep="last").reset_index(drop=True)
            return prepare_independent_r_panel(panel)
    raise FileNotFoundError("No Phase 2 V-shape input panel or archived feature panel found.")


def expanding_z(series: pd.Series, min_periods: int = 2) -> pd.Series:
    values = series.astype(float)
    mean = values.expanding(min_periods=min_periods).mean()
    std = values.expanding(min_periods=min_periods).std(ddof=0)
    return (values - mean) / std.replace(0, np.nan)


def rolling_cum_return(series: pd.Series, window: int) -> pd.Series:
    return (1.0 + series.astype(float)).rolling(window, min_periods=window).apply(np.prod, raw=True) - 1.0


def drawdown_series(returns: pd.Series) -> pd.Series:
    wealth = (1.0 + returns.astype(float)).cumprod()
    return wealth / wealth.cummax() - 1.0


def prepare_independent_r_panel(panel: pd.DataFrame) -> pd.DataFrame:
    """Use a static 50/50 G/D risky sleeve with G=QQQ and D=50/50 SCHD/DIVO."""
    out = panel.copy()
    sleeve = load_qqq_schd_divo_risk_sleeve(ROOT)
    return_cols = ("qqq_return", "schd_return", "divo_return", "g_return", "d_return", "r_return")
    out = out.drop(columns=[c for c in return_cols if c in out.columns], errors="ignore")
    out = out.merge(sleeve[["date", *return_cols]], on="date", how="left")
    out["g_return"] = out["qqq_return"].astype(float)
    out["d_return"] = 0.5 * out["schd_return"].astype(float) + 0.5 * out["divo_return"].astype(float)
    out["r_return"] = 0.5 * out["g_return"].astype(float) + 0.5 * out["d_return"].astype(float)
    out["rc_return"] = out["r_return"] - out["c_return_rf"].astype(float)
    out["r_drawdown"] = drawdown_series(out["r_return"])

    vix_change_10d = out["vix"].astype(float).pct_change(10) if "vix" in out.columns else out.get("vix_change_21d", pd.Series(np.nan, index=out.index))
    vix_relief_5d = -out["vix"].astype(float).pct_change(5) if "vix" in out.columns else -out.get("vix_change_21d", pd.Series(np.nan, index=out.index))
    hyg_5d = rolling_cum_return(out["HYG"], 5) if "HYG" in out.columns else pd.Series(np.nan, index=out.index)
    shy_5d = rolling_cum_return(out["SHY"], 5) if "SHY" in out.columns else pd.Series(np.nan, index=out.index)
    r_loss_10d = -rolling_cum_return(out["r_return"], 10)
    r_drawdown_depth = -out["r_drawdown"]
    vix_level_raw = out["vix_percentile_756d"] if "vix_percentile_756d" in out.columns else out.get("vix", pd.Series(np.nan, index=out.index))
    rate_relief_raw = -out["tnx_change_21d"] if "tnx_change_21d" in out.columns else -out.get("tnx", pd.Series(np.nan, index=out.index)).diff(21)
    credit_widening_raw = out["baa_aaa_change_21d"] if "baa_aaa_change_21d" in out.columns else pd.Series(np.nan, index=out.index)
    credit_riskoff_raw = -out["hyg_shy_rel_21d"] if "hyg_shy_rel_21d" in out.columns else -(hyg_5d - shy_5d)
    credit_appetite_raw = hyg_5d - shy_5d

    out["vix_level_z"] = expanding_z(vix_level_raw)
    out["vix_spike_10d_z"] = expanding_z(vix_change_10d)
    out["rate_relief_shock_21d_z"] = expanding_z(rate_relief_raw)
    out["r_loss_10d_z"] = expanding_z(r_loss_10d)
    out["credit_widening_21d_z"] = expanding_z(credit_widening_raw)
    out["credit_riskoff_21d_z"] = expanding_z(credit_riskoff_raw)
    out["r_drawdown_depth_z"] = expanding_z(r_drawdown_depth)
    out["vix_relief_5d_z"] = expanding_z(vix_relief_5d)
    out["credit_appetite_5d_z"] = expanding_z(credit_appetite_raw)

    out["rate_relief_shock_21d_z_x_r_loss_10d_z_x_vix_level_z"] = (
        out["rate_relief_shock_21d_z"] * out["r_loss_10d_z"] * out["vix_level_z"]
    )
    out["vix_spike_10d_z_x_credit_widening_21d_z"] = out["vix_spike_10d_z"] * out["credit_widening_21d_z"]
    out["rate_relief_shock_21d_z_x_credit_riskoff_21d_z"] = (
        out["rate_relief_shock_21d_z"] * out["credit_riskoff_21d_z"]
    )
    out["oversold_drawdown_vix_level_z"] = out["r_drawdown_depth_z"] * out["vix_level_z"]
    out["vix_relief_5d_z_x_credit_appetite_5d_z"] = out["vix_relief_5d_z"] * out["credit_appetite_5d_z"]
    out["r_drawdown_depth_z_x_vix_relief_5d_z"] = out["r_drawdown_depth_z"] * out["vix_relief_5d_z"]
    out["vix_level_z_x_vix_relief_5d_z_x_credit_appetite_5d_z"] = (
        out["vix_level_z"] * out["vix_relief_5d_z"] * out["credit_appetite_5d_z"]
    )
    out["r_drawdown_depth_z_x_vix_relief_5d_z_x_credit_appetite_5d_z"] = (
        out["r_drawdown_depth_z"] * out["vix_relief_5d_z"] * out["credit_appetite_5d_z"]
    )
    return out.replace([np.inf, -np.inf], np.nan)


def future_cum_return(series: pd.Series, horizon: int) -> pd.Series:
    values = series.to_numpy(dtype=float)
    out: list[float] = []
    for idx in range(len(values)):
        window = values[idx + 1 : idx + horizon + 1]
        if len(window) < horizon or np.isnan(window).any():
            out.append(np.nan)
        else:
            out.append(float(np.prod(1.0 + window) - 1.0))
    return pd.Series(out, index=series.index)


def build_feature_panel(panel: pd.DataFrame) -> pd.DataFrame:
    needed = [
        "date",
        "g_return",
        "d_return",
        "r_return",
        "c_return_rf",
        *ENTRY_CANDIDATES,
        *REENTRY_CANDIDATES,
    ]
    out = panel[needed].replace([np.inf, -np.inf], np.nan).copy()
    out["rc_return"] = out["r_return"] - out["c_return_rf"]
    for horizon in (21, 63):
        out[f"future_rc_return_{horizon}d"] = future_cum_return(out["rc_return"], horizon)

    for col in (*ENTRY_CANDIDATES, *REENTRY_CANDIDATES):
        out[f"ez_{col}"] = expanding_z(out[col])

    out["brake_vix_level"] = out["ez_vix_level_z"]
    out["brake_vix_spike"] = out["ez_vix_spike_10d_z"]
    out["brake_rate_panic"] = 0.5 * (
        out["ez_rate_relief_shock_21d_z_x_r_loss_10d_z_x_vix_level_z"]
        + out["ez_rate_relief_shock_21d_z_x_credit_riskoff_21d_z"]
    )
    out["brake_credit_panic"] = out["ez_vix_spike_10d_z_x_credit_widening_21d_z"]

    out["reentry_oversold"] = out["ez_oversold_drawdown_vix_level_z"]
    out["reentry_relief"] = (
        out["ez_vix_relief_5d_z_x_credit_appetite_5d_z"]
        + out["ez_r_drawdown_depth_z_x_vix_relief_5d_z"]
        + out["ez_vix_level_z_x_vix_relief_5d_z_x_credit_appetite_5d_z"]
        + out["ez_r_drawdown_depth_z_x_vix_relief_5d_z_x_credit_appetite_5d_z"]
    ) / 4.0
    return out.replace([np.inf, -np.inf], np.nan)


def generate_config_grid() -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for alpha_vix in ALPHA_VIX:
        for lambda_rate in LAMBDA_RATE:
            for lambda_credit in LAMBDA_CREDIT:
                for max_cash_tilt in MAX_CASH_TILT:
                    for tau_brake in TAU_BRAKE:
                        for cash_convexity in CASH_CONVEXITY:
                            config_id = (
                                f"brake_av{alpha_vix:.2f}"
                                f"_lr{lambda_rate:.2f}_lc{lambda_credit:.2f}"
                                f"_cash{max_cash_tilt:.2f}_tau{tau_brake:.2f}"
                                f"_pow{cash_convexity:.1f}_mat{MATERIAL_CASH_THRESHOLD:.2f}"
                                f"_ee{ETA_ENTER:.2f}_ex{ETA_EXIT:.2f}"
                            )
                            rows.append(
                                {
                                    "method": "rc_vshape_smooth_brake_material_policy",
                                    "config_id": config_id,
                                    "alpha_vix": alpha_vix,
                                    "lambda_rate": lambda_rate,
                                    "lambda_credit": lambda_credit,
                                    "max_cash_tilt": max_cash_tilt,
                                    "tau_brake": tau_brake,
                                    "cash_convexity": cash_convexity,
                                    "material_cash_threshold": MATERIAL_CASH_THRESHOLD,
                                    "eta_enter": ETA_ENTER,
                                    "eta_exit": ETA_EXIT,
                                }
                            )
    return pd.DataFrame(rows)


def scores_from_config(features: pd.DataFrame, config: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series, pd.Series]:
    vix_core = (
        config["alpha_vix"] * features["brake_vix_level"]
        + (1.0 - config["alpha_vix"]) * features["brake_vix_spike"]
    )
    brake_score = (
        vix_core
        + config["lambda_rate"] * features["brake_rate_panic"]
        + config["lambda_credit"] * features["brake_credit_panic"]
    )
    reentry_score = 0.8 * features["reentry_relief"] + 0.2 * features["reentry_oversold"]
    return brake_score, reentry_score, expanding_z(brake_score), expanding_z(reentry_score)


def cash_raw_from_brake_z(brake_z: pd.Series, config: pd.Series) -> pd.Series:
    scaled = 1.0 / (1.0 + np.exp(-(brake_z.astype(float) / float(config["tau_brake"]))))
    cash_raw = float(config["max_cash_tilt"]) * (scaled ** float(config["cash_convexity"]))
    return cash_raw.clip(lower=0.0, upper=float(config["max_cash_tilt"]))


def r_weight_from_cash_raw(cash_raw: pd.Series, config: pd.Series) -> tuple[pd.Series, pd.Series]:
    cash_weights: list[float] = []
    active = False
    prev_cash = 0.0
    threshold = float(config["material_cash_threshold"])
    for raw_value in cash_raw:
        if pd.isna(raw_value):
            cash_weights.append(np.nan)
            continue

        raw_cash = max(0.0, min(float(config["max_cash_tilt"]), float(raw_value)))
        if active:
            if raw_cash < threshold:
                target_cash = 0.0
                active = False
            else:
                target_cash = raw_cash
        elif raw_cash >= threshold:
            target_cash = raw_cash
            active = True
        else:
            target_cash = 0.0

        eta = float(config["eta_enter"]) if target_cash > prev_cash else float(config["eta_exit"])
        cash = (1.0 - eta) * prev_cash + eta * target_cash
        cash = max(0.0, min(float(config["max_cash_tilt"]), cash))
        cash_weights.append(cash)
        prev_cash = cash

    c_weight = pd.Series(cash_weights, index=cash_raw.index)
    return 1.0 - c_weight, c_weight


def build_policy_frame(features: pd.DataFrame, config: pd.Series, cost_bps: int) -> pd.DataFrame:
    brake_score, reentry_score, brake_z, reentry_z = scores_from_config(features, config)
    cash_raw = cash_raw_from_brake_z(brake_z, config)
    r_signal, c_signal = r_weight_from_cash_raw(cash_raw, config)
    out = features[["date", "r_return", "c_return_rf"]].copy()
    out["method"] = config["method"]
    out["config_id"] = config["config_id"]
    out["cost_bps"] = int(cost_bps)
    out["r_weight_signal"] = r_signal
    out["c_weight_signal"] = c_signal
    out["brake_score"] = brake_score
    out["reentry_score"] = reentry_score
    out["brake_z"] = brake_z
    out["reentry_z"] = reentry_z
    out["cash_raw"] = cash_raw

    out["r_weight"] = out["r_weight_signal"].shift(1)
    out["c_weight"] = 1.0 - out["r_weight"]
    out["gross_return"] = out["r_weight"] * out["r_return"] + out["c_weight"] * out["c_return_rf"]
    out["daily_turnover"] = (out["r_weight"].diff().abs() + out["c_weight"].diff().abs()).fillna(0.0)
    out["net_return"] = out["gross_return"] - out["daily_turnover"] * (int(cost_bps) / 10_000.0)
    return out.dropna(subset=["net_return", "r_weight", "c_weight"]).reset_index(drop=True)


def build_benchmark_frame(features: pd.DataFrame, r_weight: float, method: str, cost_bps: int) -> pd.DataFrame:
    out = features[["date", "r_return", "c_return_rf"]].copy()
    out["method"] = method
    out["config_id"] = method
    out["cost_bps"] = int(cost_bps)
    out["r_weight_signal"] = r_weight
    out["c_weight_signal"] = 1.0 - r_weight
    out["brake_score"] = np.nan
    out["reentry_score"] = np.nan
    out["brake_z"] = np.nan
    out["reentry_z"] = np.nan
    out["r_weight"] = r_weight
    out["c_weight"] = 1.0 - r_weight
    out["gross_return"] = out["r_weight"] * out["r_return"] + out["c_weight"] * out["c_return_rf"]
    out["daily_turnover"] = (out["r_weight"].diff().abs() + out["c_weight"].diff().abs()).fillna(0.0)
    out["net_return"] = out["gross_return"] - out["daily_turnover"] * (int(cost_bps) / 10_000.0)
    return out.dropna(subset=["net_return", "r_weight", "c_weight"]).reset_index(drop=True)


def build_all_benchmarks(features: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for cost_bps in TRANSACTION_COST_BPS:
        rows.extend(
            [
                build_benchmark_frame(features, 1.00, "benchmark_100_r", cost_bps),
                build_benchmark_frame(features, 0.75, "benchmark_75_25_rc", cost_bps),
                build_benchmark_frame(features, 0.50, "benchmark_50_50_rc", cost_bps),
                build_benchmark_frame(features, 0.00, "benchmark_100_c", cost_bps),
            ]
        )
    return pd.concat(rows, ignore_index=True)


def max_drawdown(returns: pd.Series) -> float:
    wealth = (1.0 + returns.fillna(0.0)).cumprod()
    drawdown = wealth / wealth.cummax() - 1.0
    return float(drawdown.min()) if len(drawdown) else np.nan


def performance_metrics(
    returns: pd.Series,
    turnover: pd.Series | None = None,
    r_weight: pd.Series | None = None,
    c_weight: pd.Series | None = None,
) -> dict[str, float | int | str]:
    returns = returns.dropna()
    n = len(returns)
    years = n / TRADING_DAYS if n else np.nan
    total = float((1.0 + returns).prod() - 1.0) if n else np.nan
    cagr = float((1.0 + total) ** (1.0 / years) - 1.0) if years and years > 0 and total > -1 else np.nan
    daily_std = float(returns.std(ddof=0)) if n else np.nan
    ann_vol = float(daily_std * math.sqrt(TRADING_DAYS)) if n else np.nan
    sharpe = float(returns.mean() / daily_std * math.sqrt(TRADING_DAYS)) if n and daily_std > 1e-8 else np.nan
    mdd = max_drawdown(returns) if n else np.nan
    annual_turnover = float(turnover.reindex(returns.index).fillna(0.0).sum() / years) if turnover is not None and years and years > 0 else 0.0
    avg_r_weight = float(r_weight.reindex(returns.index).mean()) if r_weight is not None and r_weight.notna().any() else np.nan
    avg_cash_weight = float(c_weight.reindex(returns.index).mean()) if c_weight is not None and c_weight.notna().any() else np.nan
    return {
        "n_days": int(n),
        "start_date": returns.index.min().date().isoformat() if isinstance(returns.index, pd.DatetimeIndex) and n else "",
        "end_date": returns.index.max().date().isoformat() if isinstance(returns.index, pd.DatetimeIndex) and n else "",
        "total_return": total,
        "cagr": cagr,
        "ann_vol": ann_vol,
        "sharpe": sharpe,
        "max_drawdown": mdd,
        "calmar": float(cagr / abs(mdd)) if mdd and mdd < 0 else np.nan,
        "annual_turnover": annual_turnover,
        "avg_r_weight": avg_r_weight,
        "avg_cash_weight": avg_cash_weight,
        "final_wealth": float((1.0 + returns).cumprod().iloc[-1]) if n else np.nan,
    }


def metrics_from_frame(frame: pd.DataFrame) -> dict[str, float | int | str]:
    data = frame.sort_values("date").copy()
    data["date"] = pd.to_datetime(data["date"])
    ret = pd.Series(data["net_return"].to_numpy(), index=data["date"])
    turnover = pd.Series(data["daily_turnover"].to_numpy(), index=data["date"])
    r_weight = pd.Series(data["r_weight"].to_numpy(), index=data["date"])
    c_weight = pd.Series(data["c_weight"].to_numpy(), index=data["date"])
    return performance_metrics(ret, turnover=turnover, r_weight=r_weight, c_weight=c_weight)


def event_cum_return(frame: pd.DataFrame, start: str, end: str) -> float:
    data = frame[(pd.to_datetime(frame["date"]) >= pd.Timestamp(start)) & (pd.to_datetime(frame["date"]) <= pd.Timestamp(end))]
    return float((1.0 + data["net_return"].fillna(0.0)).prod() - 1.0) if len(data) else np.nan


def event_diff(frame: pd.DataFrame, benchmark: pd.DataFrame, events: dict[str, tuple[str, str]]) -> float:
    diffs: list[float] = []
    for start, end in events.values():
        left = event_cum_return(frame, start, end)
        right = event_cum_return(benchmark, start, end)
        if not pd.isna(left) and not pd.isna(right):
            diffs.append(left - right)
    return float(np.mean(diffs)) if diffs else np.nan


def rank_or_neutral(series: pd.Series, ascending: bool = True) -> pd.Series:
    if series.notna().sum() <= 1:
        return pd.Series(0.5, index=series.index)
    return series.rank(pct=True, ascending=ascending)


def add_brake_selection_score(metrics: pd.DataFrame, benchmark_metrics: pd.Series) -> pd.DataFrame:
    out = metrics.copy()
    out["cagr_diff_vs_100r"] = out["cagr"] - float(benchmark_metrics["cagr"])
    out["mdd_improvement_vs_100r"] = out["max_drawdown"] - float(benchmark_metrics["max_drawdown"])
    out["calmar_diff_vs_100r"] = out["calmar"] - float(benchmark_metrics["calmar"])
    out["selection_score"] = (
        0.25 * rank_or_neutral(out["mdd_improvement_vs_100r"])
        + 0.20 * rank_or_neutral(out["crash_loss_reduction_vs_100r"])
        + 0.15 * rank_or_neutral(out["calmar"])
        + 0.15 * rank_or_neutral(out["cagr_diff_vs_100r"])
        + 0.10 * rank_or_neutral(out["recovery_return_diff_vs_100r"])
        + 0.10 * rank_or_neutral(-out["annual_turnover"])
        + 0.05 * rank_or_neutral(-out["avg_cash_weight"])
    )
    return out


def build_config_results(features: pd.DataFrame, config_grid: pd.DataFrame, benchmark_100r: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, np.ndarray | list[str] | list[pd.Timestamp]]]:
    rows: list[dict[str, object]] = []
    returns_list: list[np.ndarray] = []
    turnover_list: list[np.ndarray] = []
    r_weight_list: list[np.ndarray] = []
    c_weight_list: list[np.ndarray] = []
    config_ids: list[str] = []
    dates: list[pd.Timestamp] | None = None
    bench_primary = benchmark_100r[benchmark_100r["cost_bps"] == PRIMARY_COST_BPS].copy()
    bench_metrics = pd.Series(metrics_from_frame(bench_primary))

    for _, config in config_grid.iterrows():
        frame = build_policy_frame(features, config, PRIMARY_COST_BPS)
        if dates is None:
            dates = pd.to_datetime(frame["date"]).tolist()
        row = {"method": config["method"], "config_id": config["config_id"], "cost_bps": PRIMARY_COST_BPS}
        row.update(metrics_from_frame(frame))
        row["crash_loss_reduction_vs_100r"] = event_diff(frame, bench_primary, VSHAPE_EVENTS)
        row["recovery_return_diff_vs_100r"] = event_diff(frame, bench_primary, RECOVERY_EVENTS)
        rows.append(row)
        config_ids.append(str(config["config_id"]))
        returns_list.append(frame["net_return"].to_numpy(dtype=float))
        turnover_list.append(frame["daily_turnover"].to_numpy(dtype=float))
        r_weight_list.append(frame["r_weight"].to_numpy(dtype=float))
        c_weight_list.append(frame["c_weight"].to_numpy(dtype=float))

    metrics = add_brake_selection_score(pd.DataFrame(rows), bench_metrics)
    matrix = {
        "dates": dates or [],
        "config_ids": config_ids,
        "returns": np.vstack(returns_list),
        "turnover": np.vstack(turnover_list),
        "r_weight": np.vstack(r_weight_list),
        "c_weight": np.vstack(c_weight_list),
    }
    return metrics.sort_values("selection_score", ascending=False), matrix


def matrix_metrics(
    returns: np.ndarray,
    turnover: np.ndarray,
    r_weight: np.ndarray,
    c_weight: np.ndarray,
    dates: list[pd.Timestamp],
    benchmark_returns: np.ndarray,
) -> pd.DataFrame:
    valid = ~np.isnan(returns)
    n = valid.sum(axis=1).astype(float)
    safe_returns = np.where(valid, returns, 0.0)
    years = n / TRADING_DAYS
    total = np.prod(1.0 + safe_returns, axis=1) - 1.0
    cagr = np.where((years > 0) & (total > -1.0), (1.0 + total) ** (1.0 / years) - 1.0, np.nan)
    mean = np.divide(safe_returns.sum(axis=1), n, out=np.full(len(n), np.nan), where=n > 0)
    centered = np.where(valid, returns - mean[:, None], 0.0)
    std = np.sqrt(np.divide((centered**2).sum(axis=1), n, out=np.full(len(n), np.nan), where=n > 0))
    sharpe = np.where(std > 1e-8, mean / std * math.sqrt(TRADING_DAYS), np.nan)
    wealth = np.cumprod(1.0 + safe_returns, axis=1)
    peak = np.maximum.accumulate(wealth, axis=1)
    drawdown = np.where(valid, wealth / peak - 1.0, np.nan)
    mdd = np.nanmin(drawdown, axis=1)
    calmar = np.where(mdd < 0, cagr / np.abs(mdd), np.nan)
    annual_turnover = np.divide(np.nansum(turnover, axis=1), years, out=np.full(len(n), np.nan), where=years > 0)
    avg_r_weight = np.nanmean(r_weight, axis=1)
    avg_cash_weight = np.nanmean(c_weight, axis=1)

    bench_series = pd.Series(benchmark_returns, index=dates)
    bench_metrics = pd.Series(
        performance_metrics(bench_series, turnover=pd.Series(0.0, index=dates), r_weight=pd.Series(1.0, index=dates), c_weight=pd.Series(0.0, index=dates))
    )
    out = pd.DataFrame(
        {
            "cagr": cagr,
            "sharpe": sharpe,
            "max_drawdown": mdd,
            "calmar": calmar,
            "annual_turnover": annual_turnover,
            "avg_r_weight": avg_r_weight,
            "avg_cash_weight": avg_cash_weight,
            "crash_loss_reduction_vs_100r": np.nan,
            "recovery_return_diff_vs_100r": np.nan,
        }
    )
    return add_brake_selection_score(out, bench_metrics)


def select_best_matrix(matrix: dict[str, np.ndarray | list[str] | list[pd.Timestamp]], train_idx: np.ndarray, benchmark: pd.DataFrame) -> tuple[int, pd.Series]:
    dates_all: list[pd.Timestamp] = matrix["dates"]  # type: ignore[assignment]
    train_dates = [dates_all[i] for i in train_idx]
    bench = benchmark[(benchmark["cost_bps"] == PRIMARY_COST_BPS)].copy()
    bench = bench.set_index(pd.to_datetime(bench["date"])).reindex(train_dates)
    metrics = matrix_metrics(
        np.asarray(matrix["returns"])[:, train_idx],
        np.asarray(matrix["turnover"])[:, train_idx],
        np.asarray(matrix["r_weight"])[:, train_idx],
        np.asarray(matrix["c_weight"])[:, train_idx],
        train_dates,
        bench["net_return"].to_numpy(dtype=float),
    )
    best_idx = int(metrics["selection_score"].idxmax())
    return best_idx, metrics.iloc[best_idx]


def rows_from_matrix(
    matrix: dict[str, np.ndarray | list[str] | list[pd.Timestamp]],
    config_idx: int,
    test_idx: np.ndarray,
    method: str,
    config_id: str,
    validation_label: str,
    selected_config_id: str,
) -> pd.DataFrame:
    dates_all: list[pd.Timestamp] = matrix["dates"]  # type: ignore[assignment]
    return pd.DataFrame(
        {
            "date": [dates_all[i] for i in test_idx],
            "method": method,
            "config_id": config_id,
            "cost_bps": PRIMARY_COST_BPS,
            "r_weight": np.asarray(matrix["r_weight"])[config_idx, test_idx],
            "c_weight": np.asarray(matrix["c_weight"])[config_idx, test_idx],
            "daily_turnover": np.asarray(matrix["turnover"])[config_idx, test_idx],
            "gross_return": np.asarray(matrix["returns"])[config_idx, test_idx],
            "net_return": np.asarray(matrix["returns"])[config_idx, test_idx],
            "validation_label": validation_label,
            "selected_config_id": selected_config_id,
        }
    )


def walk_forward_validation(
    matrix: dict[str, np.ndarray | list[str] | list[pd.Timestamp]],
    benchmark: pd.DataFrame,
    start_date: str,
    mode: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    dates: list[pd.Timestamp] = matrix["dates"]  # type: ignore[assignment]
    config_ids: list[str] = matrix["config_ids"]  # type: ignore[assignment]
    start_idx = next(i for i, date in enumerate(dates) if date >= pd.Timestamp(start_date))
    blocks: list[pd.DataFrame] = []
    selections: list[dict[str, object]] = []
    for test_start_idx in range(start_idx, len(dates), VALIDATION_TEST_BLOCK):
        train_end_idx = test_start_idx
        train_start_idx = 0 if mode == "expanding" else max(0, train_end_idx - ROLLING_TRAIN_WINDOW)
        if train_end_idx - train_start_idx < VALIDATION_INITIAL_TRAIN_WINDOW:
            continue
        test_end_idx = min(test_start_idx + VALIDATION_TEST_BLOCK, len(dates))
        train_idx = np.arange(train_start_idx, train_end_idx)
        test_idx = np.arange(test_start_idx, test_end_idx)
        best_idx, best = select_best_matrix(matrix, train_idx, benchmark)
        selected_config_id = config_ids[best_idx]
        blocks.append(
            rows_from_matrix(
                matrix,
                best_idx,
                test_idx,
                method=f"wf_{mode}",
                config_id=f"wf_{mode}",
                validation_label=f"WF {mode.title()}",
                selected_config_id=selected_config_id,
            )
        )
        selections.append(
            {
                "validation_label": f"WF {mode.title()}",
                "train_start": dates[train_start_idx].date().isoformat(),
                "train_end": dates[train_end_idx - 1].date().isoformat(),
                "test_start": dates[test_start_idx].date().isoformat(),
                "test_end": dates[test_end_idx - 1].date().isoformat(),
                "selected_config_id": selected_config_id,
                "train_selection_score": float(best["selection_score"]),
                "train_cagr": float(best["cagr"]),
                "train_sharpe": float(best["sharpe"]),
                "train_max_drawdown": float(best["max_drawdown"]),
                "train_turnover": float(best["annual_turnover"]),
            }
        )
    return (pd.concat(blocks, ignore_index=True) if blocks else pd.DataFrame(), pd.DataFrame(selections))


def validation_summary(validation_returns: list[pd.DataFrame], benchmark: pd.DataFrame, start_date: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    pieces = [df for df in validation_returns if not df.empty]
    if not pieces:
        return pd.DataFrame(), pd.DataFrame()
    validations = pd.concat(pieces, ignore_index=True)
    bench = benchmark[
        (benchmark["cost_bps"] == PRIMARY_COST_BPS)
        & (benchmark["method"].isin(["benchmark_100_r", "benchmark_50_50_rc", "benchmark_100_c"]))
        & (pd.to_datetime(benchmark["date"]) >= pd.Timestamp(start_date))
    ].copy()
    bench["validation_label"] = bench["method"].map(
        {
            "benchmark_100_r": "100% R",
            "benchmark_50_50_rc": "50/50 R-C",
            "benchmark_100_c": "100% C",
        }
    )
    all_rows = pd.concat([validations, bench], ignore_index=True)
    labels = all_rows["validation_label"].dropna().unique().tolist()
    date_sets = [set(all_rows[all_rows["validation_label"] == label]["date"]) for label in labels]
    common_dates = set.intersection(*date_sets) if date_sets else set()
    common = all_rows[all_rows["date"].isin(common_dates)].copy()
    rows = []
    for label, group in common.groupby("validation_label", sort=False):
        row = {"validation_label": label}
        row.update(metrics_from_frame(group))
        rows.append(row)
    return common, pd.DataFrame(rows)


def summary_for_display(returns: pd.DataFrame, display: dict[tuple[str, str], str]) -> pd.DataFrame:
    primary = returns[returns["cost_bps"] == PRIMARY_COST_BPS].copy()
    date_sets = []
    for method, config_id in display:
        dates = set(primary[(primary["method"] == method) & (primary["config_id"] == config_id)]["date"])
        if dates:
            date_sets.append(dates)
    common_dates = set.intersection(*date_sets) if date_sets else set()
    rows = []
    for method, config_id in display:
        group = primary[
            (primary["method"] == method)
            & (primary["config_id"] == config_id)
            & (primary["date"].isin(common_dates))
        ].copy()
        row = {"display_name": display[(method, config_id)], "method": method, "config_id": config_id, "cost_bps": PRIMARY_COST_BPS}
        row.update(metrics_from_frame(group))
        rows.append(row)
    return pd.DataFrame(rows)


def aligned_comparison(returns: pd.DataFrame, left: tuple[str, str], right: tuple[str, str], label: str) -> dict[str, object] | None:
    primary = returns[returns["cost_bps"] == PRIMARY_COST_BPS]
    left_df = primary[(primary["method"] == left[0]) & (primary["config_id"] == left[1])][["date", "net_return", "daily_turnover"]].rename(
        columns={"net_return": "left_return", "daily_turnover": "left_turnover"}
    )
    right_df = primary[(primary["method"] == right[0]) & (primary["config_id"] == right[1])][["date", "net_return", "daily_turnover"]].rename(
        columns={"net_return": "right_return", "daily_turnover": "right_turnover"}
    )
    merged = left_df.merge(right_df, on="date", how="inner")
    if merged.empty:
        return None
    excess = merged["left_return"] - merged["right_return"]
    years = len(merged) / TRADING_DAYS
    tracking_error = float(excess.std(ddof=0) * math.sqrt(TRADING_DAYS))
    ann_excess = float(excess.mean() * TRADING_DAYS)
    return {
        "comparison": label,
        "start_date": pd.to_datetime(merged["date"]).min().date().isoformat(),
        "end_date": pd.to_datetime(merged["date"]).max().date().isoformat(),
        "n_days": int(len(merged)),
        "annualized_excess_return": ann_excess,
        "tracking_error": tracking_error,
        "information_ratio": float(ann_excess / tracking_error) if tracking_error > 0 else np.nan,
        "max_dd_diff": max_drawdown(merged["left_return"]) - max_drawdown(merged["right_return"]),
        "turnover_diff": float((merged["left_turnover"].sum() - merged["right_turnover"].sum()) / years) if years > 0 else np.nan,
    }


def event_diagnostics(selected: pd.DataFrame, benchmark: pd.DataFrame) -> pd.DataFrame:
    risky = benchmark[(benchmark["method"] == "benchmark_100_r") & (benchmark["cost_bps"] == PRIMARY_COST_BPS)]
    cash = benchmark[(benchmark["method"] == "benchmark_100_c") & (benchmark["cost_bps"] == PRIMARY_COST_BPS)]
    rows: list[dict[str, object]] = []
    for group_name, events in [("crash", EVENTS), ("recovery", RECOVERY_EVENTS)]:
        for event_name, (start, end) in events.items():
            sel = selected[(pd.to_datetime(selected["date"]) >= pd.Timestamp(start)) & (pd.to_datetime(selected["date"]) <= pd.Timestamp(end))]
            rsk = risky[(pd.to_datetime(risky["date"]) >= pd.Timestamp(start)) & (pd.to_datetime(risky["date"]) <= pd.Timestamp(end))]
            csh = cash[(pd.to_datetime(cash["date"]) >= pd.Timestamp(start)) & (pd.to_datetime(cash["date"]) <= pd.Timestamp(end))]
            rows.append(
                {
                    "event_group": group_name,
                    "event": event_name,
                    "start": start,
                    "end": end,
                    "n_days": int(len(sel)),
                    "strategy_cum_return": float((1.0 + sel["net_return"].fillna(0.0)).prod() - 1.0) if len(sel) else np.nan,
                    "r_cum_return": float((1.0 + rsk["net_return"].fillna(0.0)).prod() - 1.0) if len(rsk) else np.nan,
                    "cash_cum_return": float((1.0 + csh["net_return"].fillna(0.0)).prod() - 1.0) if len(csh) else np.nan,
                    "excess_vs_100r": (
                        float((1.0 + sel["net_return"].fillna(0.0)).prod() - (1.0 + rsk["net_return"].fillna(0.0)).prod())
                        if len(sel) and len(rsk)
                        else np.nan
                    ),
                    "avg_r_weight": float(sel["r_weight"].mean()) if len(sel) else np.nan,
                    "avg_cash_weight": float(sel["c_weight"].mean()) if len(sel) else np.nan,
                    "max_cash_weight": float(sel["c_weight"].max()) if len(sel) else np.nan,
                }
            )
    return pd.DataFrame(rows)


def score_diagnostics(features: pd.DataFrame, best_config: pd.Series) -> pd.DataFrame:
    _, _, brake_z, reentry_z = scores_from_config(features, best_config)
    data = features[["date", "future_rc_return_21d", "future_rc_return_63d"]].copy()
    data["brake_z"] = brake_z
    data["reentry_z"] = reentry_z
    rows: list[dict[str, object]] = []
    for score_col in ("brake_z", "reentry_z"):
        sample = data.dropna(subset=[score_col, "future_rc_return_63d"]).copy()
        sample["bucket"] = pd.qcut(sample[score_col], q=5, labels=["Q1", "Q2", "Q3", "Q4", "Q5"], duplicates="drop")
        for bucket, group in sample.groupby("bucket", observed=True):
            rows.append(
                {
                    "score": score_col,
                    "bucket": str(bucket),
                    "n": int(len(group)),
                    "mean_future_rc_21d": float(group["future_rc_return_21d"].mean()),
                    "mean_future_rc_63d": float(group["future_rc_return_63d"].mean()),
                    "win_rate_63d": float((group["future_rc_return_63d"] > 0).mean()),
                }
            )
    return pd.DataFrame(rows)


def build_equity_curves(returns: pd.DataFrame, label_col: str, out_name: str) -> pd.DataFrame:
    data = returns.copy()
    data["date"] = pd.to_datetime(data["date"])
    curves: list[pd.DataFrame] = []
    plt.figure(figsize=(10, 6))
    for label, group in data.groupby(label_col, sort=False):
        group = group.sort_values("date")
        wealth = (1.0 + group["net_return"].fillna(0.0)).cumprod()
        frame = pd.DataFrame({"date": group["date"], "label": label, "equity": wealth / wealth.iloc[0]})
        curves.append(frame)
        plt.plot(frame["date"], frame["equity"], label=str(label), linewidth=1.8)
    plt.title(out_name.replace("_", " ").replace(".png", ""))
    plt.xlabel("Date")
    plt.ylabel("Rebased equity")
    plt.grid(True, alpha=0.25)
    plt.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(PLOT_DIR / out_name, dpi=160)
    plt.close()
    return pd.concat(curves, ignore_index=True) if curves else pd.DataFrame()


def yearly_metrics(returns: pd.DataFrame, selected_keys: set[tuple[str, str]]) -> pd.DataFrame:
    data = returns[
        (returns["cost_bps"] == PRIMARY_COST_BPS)
        & returns.apply(lambda row: (row["method"], row["config_id"]) in selected_keys, axis=1)
    ].copy()
    data["date"] = pd.to_datetime(data["date"])
    data["year"] = data["date"].dt.year
    rows = []
    for (method, config_id, year), group in data.groupby(["method", "config_id", "year"], sort=True):
        row = {"method": method, "config_id": config_id, "year": int(year)}
        row.update(metrics_from_frame(group))
        rows.append(row)
    return pd.DataFrame(rows)


def fmt_pct(value: float) -> str:
    return "" if pd.isna(value) else f"{value * 100:.2f}%"


def fmt_pp(value: float) -> str:
    return "" if pd.isna(value) else f"{value * 100:+.2f}pp"


def fmt_num(value: float) -> str:
    return "" if pd.isna(value) else f"{value:.2f}"


def markdown_table(
    df: pd.DataFrame,
    columns: list[str],
    pct_cols: set[str] | None = None,
    num_cols: set[str] | None = None,
    max_rows: int | None = None,
) -> list[str]:
    pct_cols = pct_cols or set()
    num_cols = num_cols or set()
    if df.empty:
        return ["No available rows."]
    data = df.head(max_rows) if max_rows else df
    lines = ["| " + " | ".join(columns) + " |", "| " + " | ".join(["---"] * len(columns)) + " |"]
    for row in data[columns].to_dict("records"):
        values = []
        for col in columns:
            value = row[col]
            if col in pct_cols:
                values.append(fmt_pct(float(value)))
            elif col in num_cols:
                values.append(fmt_num(float(value)))
            else:
                values.append("" if pd.isna(value) else str(value))
        lines.append("| " + " | ".join(values) + " |")
    return lines


def write_report(
    config_grid: pd.DataFrame,
    best_config: pd.Series,
    grid_metrics: pd.DataFrame,
    selected_summary: pd.DataFrame,
    comparisons: pd.DataFrame,
    cost_sensitivity: pd.DataFrame,
    event_diag: pd.DataFrame,
    oos_summary: pd.DataFrame,
    post2022_summary: pd.DataFrame,
    score_diag: pd.DataFrame,
    yearly: pd.DataFrame,
) -> None:
    report_path = REPORT_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_report.md"
    top = grid_metrics.head(10).merge(config_grid, on=["method", "config_id"], how="left")
    selected_row = selected_summary[selected_summary["display_name"] == "V-Shape Smooth Brake Material Selected"].iloc[0]
    risky_row = selected_summary[selected_summary["display_name"] == "100% R"].iloc[0]
    lines: list[str] = [
        "# Phase 2 R-C V-Shape Smooth Brake Material Policy v1",
        "",
        "## 1. Direct conclusion",
        "",
        f"- Selected config: `{best_config['config_id']}`.",
        f"- Main aligned CAGR `{fmt_pct(selected_row['cagr'])}` vs 100% R `{fmt_pct(risky_row['cagr'])}`; delta `{fmt_pp(selected_row['cagr'] - risky_row['cagr'])}`.",
        f"- Main aligned max drawdown `{fmt_pct(selected_row['max_drawdown'])}` vs 100% R `{fmt_pct(risky_row['max_drawdown'])}`; improvement `{fmt_pp(selected_row['max_drawdown'] - risky_row['max_drawdown'])}`.",
        f"- Main aligned Calmar `{fmt_num(selected_row['calmar'])}` vs 100% R `{fmt_num(risky_row['calmar'])}`.",
        f"- Average cash weight `{fmt_pct(selected_row['avg_cash_weight'])}`, annual turnover `{fmt_pct(selected_row['annual_turnover'])}`.",
        "- Verdict lens: this branch is evaluated as a drawdown brake. CAGR is a guardrail, not the sole acceptance criterion.",
        "",
        "## 2. Policy definition",
        "",
        "```text",
        "R_return     = 0.5 * G_equal_weight_return + 0.5 * D_equal_weight_return",
        "",
        "brake_score  = VIX level/spike core",
        "             + rate panic interactions",
        "             + credit/vol panic interaction",
        "",
        "brake_z = expanding_z(brake_score)",
        "",
        "cash_raw = max_cash_tilt",
        "         * sigmoid(brake_z / tau_brake) ^ cash_convexity",
        "",
        "if cash_raw >= material_cash_threshold:",
        "    material brake is active",
        "    immediately move R -> C toward cash_raw",
        "",
        "if cash_raw < material_cash_threshold:",
        "    smoothly move C -> R",
        "",
        "cash_weight_t = (1-eta) * cash_weight_{t-1} + eta * target_cash",
        "",
        "reentry_score is kept as a diagnostic, not a policy gate in this material version.",
        "",
        "R_final = R_weight",
        "C_final = 1 - R_weight",
        "```",
        "",
        "## 3. Parameter grid",
        "",
        f"- Total configs: `{len(config_grid)}`.",
        "- Base state variables use expanding z-score normalization.",
        "- The main grid selects score parameters (`alpha_vix`, `lambda_rate`, `lambda_credit`) and position-mapping parameters (`max_cash_tilt`, `tau_brake`, `cash_convexity`).",
        "- No Phase 1 dynamic G/D weight or Phase 1 state variable is used in this rerun.",
        "- Selection score prioritizes MDD improvement, crash-window loss reduction, Calmar, CAGR guardrail, recovery participation, low turnover, and low cash usage.",
        "",
        "### 3.1 Top 10 configs",
        "",
    ]
    lines.extend(
        markdown_table(
            top,
            [
                "config_id",
                "alpha_vix",
                "lambda_rate",
                "lambda_credit",
                "max_cash_tilt",
                "tau_brake",
                "cash_convexity",
                "material_cash_threshold",
                "cagr",
                "max_drawdown",
                "calmar",
                "avg_cash_weight",
                "annual_turnover",
                "mdd_improvement_vs_100r",
                "selection_score",
            ],
            pct_cols={"max_cash_tilt", "cagr", "max_drawdown", "avg_cash_weight", "annual_turnover", "mdd_improvement_vs_100r"},
            num_cols={"alpha_vix", "lambda_rate", "lambda_credit", "tau_brake", "cash_convexity", "material_cash_threshold", "calmar", "selection_score"},
            max_rows=10,
        )
    )
    lines.extend(["", "## 4. Main aligned comparison", ""])
    summary_cols = [
        "display_name",
        "start_date",
        "end_date",
        "n_days",
        "cagr",
        "ann_vol",
        "sharpe",
        "max_drawdown",
        "calmar",
        "annual_turnover",
        "avg_cash_weight",
        "final_wealth",
    ]
    lines.extend(
        markdown_table(
            selected_summary,
            summary_cols,
            pct_cols={"cagr", "ann_vol", "max_drawdown", "annual_turnover", "avg_cash_weight"},
            num_cols={"n_days", "sharpe", "calmar", "final_wealth"},
        )
    )
    lines.extend(["", "### 4.1 Incremental comparison", ""])
    comp_cols = ["comparison", "annualized_excess_return", "tracking_error", "information_ratio", "max_dd_diff", "turnover_diff"]
    lines.extend(
        markdown_table(
            comparisons,
            comp_cols,
            pct_cols={"annualized_excess_return", "tracking_error", "max_dd_diff", "turnover_diff"},
            num_cols={"information_ratio"},
        )
    )
    lines.extend(["", "## 5. Event diagnostics", ""])
    event_cols = [
        "event_group",
        "event",
        "strategy_cum_return",
        "r_cum_return",
        "cash_cum_return",
        "excess_vs_100r",
        "avg_r_weight",
        "avg_cash_weight",
        "max_cash_weight",
    ]
    lines.extend(markdown_table(event_diag, event_cols, pct_cols=set(event_cols) - {"event_group", "event"}))
    lines.extend(["", "## 6. Cost sensitivity", ""])
    lines.extend(
        markdown_table(
            cost_sensitivity,
            ["cost_bps", "cagr", "sharpe", "max_drawdown", "calmar", "annual_turnover", "final_wealth"],
            pct_cols={"cagr", "max_drawdown", "annual_turnover"},
            num_cols={"cost_bps", "sharpe", "calmar", "final_wealth"},
        )
    )
    lines.extend(["", "## 7. OOS validation", ""])
    lines.append("Each test block re-selects the full parameter set from past data only. `WF Expanding` uses all past data; `WF Rolling` uses the most recent 756 trading days.")
    lines.append("")
    val_cols = ["validation_label", "start_date", "end_date", "n_days", "cagr", "sharpe", "max_drawdown", "calmar", "annual_turnover", "avg_cash_weight", "final_wealth"]
    lines.extend(
        markdown_table(
            oos_summary,
            val_cols,
            pct_cols={"cagr", "max_drawdown", "annual_turnover", "avg_cash_weight"},
            num_cols={"n_days", "sharpe", "calmar", "final_wealth"},
        )
    )
    lines.extend(["", "## 8. Post-2022 validation", ""])
    lines.extend(
        markdown_table(
            post2022_summary,
            val_cols,
            pct_cols={"cagr", "max_drawdown", "annual_turnover", "avg_cash_weight"},
            num_cols={"n_days", "sharpe", "calmar", "final_wealth"},
        )
    )
    lines.extend(["", "## 9. Score diagnostics", ""])
    lines.extend(
        markdown_table(
            score_diag,
            ["score", "bucket", "n", "mean_future_rc_21d", "mean_future_rc_63d", "win_rate_63d"],
            pct_cols={"mean_future_rc_21d", "mean_future_rc_63d", "win_rate_63d"},
            num_cols={"n"},
        )
    )
    lines.extend(["", "## 10. Yearly performance", ""])
    yearly_view = yearly.merge(
        pd.DataFrame(
            [
                {"method": "rc_vshape_smooth_brake_material_policy", "config_id": best_config["config_id"], "display_name": "V-Shape Smooth Brake Material Selected"},
                {"method": "benchmark_100_r", "config_id": "benchmark_100_r", "display_name": "100% R"},
            ]
        ),
        on=["method", "config_id"],
        how="left",
    )
    lines.extend(
        markdown_table(
            yearly_view,
            ["display_name", "year", "cagr", "sharpe", "max_drawdown", "annual_turnover", "avg_cash_weight"],
            pct_cols={"cagr", "max_drawdown", "annual_turnover", "avg_cash_weight"},
            num_cols={"year", "sharpe"},
            max_rows=30,
        )
    )
    lines.extend(
        [
            "",
            "## 11. Output files",
            "",
            f"- Feature panel: `{repo_path(INPUT_DIR / 'phase2_rc_vshape_smooth_brake_material_policy_v1_feature_panel.csv')}`",
            f"- Config grid: `{repo_path(TABLE_DIR / 'phase2_rc_vshape_smooth_brake_material_policy_v1_config_grid.csv')}`",
            f"- Grid metrics: `{repo_path(TABLE_DIR / 'phase2_rc_vshape_smooth_brake_material_policy_v1_grid_metrics.csv')}`",
            f"- Selected daily returns and weights: `{repo_path(TABLE_DIR / 'phase2_rc_vshape_smooth_brake_material_policy_v1_selected_daily_returns.csv')}`",
            f"- Main comparison: `{repo_path(TABLE_DIR / 'phase2_rc_vshape_smooth_brake_material_policy_v1_selected_summary.csv')}`",
            f"- Event diagnostics: `{repo_path(TABLE_DIR / 'phase2_rc_vshape_smooth_brake_material_policy_v1_event_diagnostics.csv')}`",
            f"- OOS summary: `{repo_path(TABLE_DIR / 'phase2_rc_vshape_smooth_brake_material_policy_v1_oos_summary.csv')}`",
            f"- Post-2022 summary: `{repo_path(TABLE_DIR / 'phase2_rc_vshape_smooth_brake_material_policy_v1_post2022_summary.csv')}`",
        ]
    )
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ensure_dirs()
    raw_panel = read_panel()
    features = build_feature_panel(raw_panel)
    config_grid = generate_config_grid()
    benchmarks = build_all_benchmarks(features)
    benchmark_100r = benchmarks[benchmarks["method"] == "benchmark_100_r"].copy()
    grid_metrics, matrix = build_config_results(features, config_grid, benchmark_100r)

    best_config_id = str(grid_metrics.iloc[0]["config_id"])
    best_config = config_grid[config_grid["config_id"] == best_config_id].iloc[0]

    selected_cost_frames = [build_policy_frame(features, best_config, cost_bps) for cost_bps in TRANSACTION_COST_BPS]
    selected_returns_all_costs = pd.concat(selected_cost_frames, ignore_index=True)
    primary_selected = selected_returns_all_costs[
        (selected_returns_all_costs["cost_bps"] == PRIMARY_COST_BPS)
        & (selected_returns_all_costs["config_id"] == best_config_id)
    ].copy()
    all_primary = pd.concat([primary_selected, benchmarks[benchmarks["cost_bps"] == PRIMARY_COST_BPS]], ignore_index=True)

    display = {
        ("rc_vshape_smooth_brake_material_policy", best_config_id): "V-Shape Smooth Brake Material Selected",
        ("benchmark_100_r", "benchmark_100_r"): "100% R",
        ("benchmark_75_25_rc", "benchmark_75_25_rc"): "75/25 R-C",
        ("benchmark_50_50_rc", "benchmark_50_50_rc"): "50/50 R-C",
        ("benchmark_100_c", "benchmark_100_c"): "100% C",
    }
    selected_summary = summary_for_display(pd.concat([selected_returns_all_costs, benchmarks], ignore_index=True), display)
    comparisons = pd.DataFrame(
        [
            row
            for row in [
                aligned_comparison(all_primary, ("rc_vshape_smooth_brake_material_policy", best_config_id), ("benchmark_100_r", "benchmark_100_r"), "Selected - 100% R"),
                aligned_comparison(all_primary, ("rc_vshape_smooth_brake_material_policy", best_config_id), ("benchmark_75_25_rc", "benchmark_75_25_rc"), "Selected - 75/25 R-C"),
                aligned_comparison(all_primary, ("rc_vshape_smooth_brake_material_policy", best_config_id), ("benchmark_50_50_rc", "benchmark_50_50_rc"), "Selected - 50/50 R-C"),
                aligned_comparison(all_primary, ("rc_vshape_smooth_brake_material_policy", best_config_id), ("benchmark_100_c", "benchmark_100_c"), "Selected - 100% C"),
            ]
            if row is not None
        ]
    )
    cost_sensitivity = pd.DataFrame(
        [
            {"cost_bps": cost_bps, **metrics_from_frame(selected_returns_all_costs[selected_returns_all_costs["cost_bps"] == cost_bps])}
            for cost_bps in TRANSACTION_COST_BPS
        ]
    )
    event_diag = event_diagnostics(primary_selected, benchmarks)

    wf_exp, sel_exp = walk_forward_validation(matrix, benchmark_100r, OOS_START_DATE, "expanding")
    wf_roll, sel_roll = walk_forward_validation(matrix, benchmark_100r, OOS_START_DATE, "rolling")
    oos_common, oos_summary = validation_summary([wf_exp, wf_roll], benchmarks, OOS_START_DATE)

    post_exp, post_sel_exp = walk_forward_validation(matrix, benchmark_100r, POST_2022_START_DATE, "expanding")
    post_roll, post_sel_roll = walk_forward_validation(matrix, benchmark_100r, POST_2022_START_DATE, "rolling")
    post_common, post2022_summary = validation_summary([post_exp, post_roll], benchmarks, POST_2022_START_DATE)

    score_diag = score_diagnostics(features, best_config)
    yearly = yearly_metrics(pd.concat([primary_selected, benchmarks[benchmarks["cost_bps"] == PRIMARY_COST_BPS]], ignore_index=True), {("rc_vshape_smooth_brake_material_policy", best_config_id), ("benchmark_100_r", "benchmark_100_r")})

    equity = build_equity_curves(
        selected_summary_to_returns(pd.concat([primary_selected, benchmarks[benchmarks["cost_bps"] == PRIMARY_COST_BPS]], ignore_index=True), display),
        "display_name",
        "phase2_rc_vshape_smooth_brake_material_policy_v1_main_equity_curves.png",
    )
    oos_equity = build_equity_curves(oos_common, "validation_label", "phase2_rc_vshape_smooth_brake_material_policy_v1_oos_equity_curves.png") if not oos_common.empty else pd.DataFrame()
    post_equity = build_equity_curves(post_common, "validation_label", "phase2_rc_vshape_smooth_brake_material_policy_v1_post2022_equity_curves.png") if not post_common.empty else pd.DataFrame()

    features.to_csv(INPUT_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_feature_panel.csv", index=False, encoding="utf-8-sig")
    config_grid.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_config_grid.csv", index=False, encoding="utf-8-sig")
    grid_metrics.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_grid_metrics.csv", index=False, encoding="utf-8-sig")
    selected_returns_all_costs.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_selected_daily_returns.csv", index=False, encoding="utf-8-sig")
    benchmarks.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_benchmark_daily_returns.csv", index=False, encoding="utf-8-sig")
    selected_summary.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_selected_summary.csv", index=False, encoding="utf-8-sig")
    comparisons.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_incremental_comparison.csv", index=False, encoding="utf-8-sig")
    cost_sensitivity.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_cost_sensitivity.csv", index=False, encoding="utf-8-sig")
    event_diag.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_event_diagnostics.csv", index=False, encoding="utf-8-sig")
    pd.concat([sel_exp, sel_roll], ignore_index=True).to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_oos_selections.csv", index=False, encoding="utf-8-sig")
    oos_summary.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_oos_summary.csv", index=False, encoding="utf-8-sig")
    oos_common.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_oos_returns.csv", index=False, encoding="utf-8-sig")
    pd.concat([post_sel_exp, post_sel_roll], ignore_index=True).to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_post2022_selections.csv", index=False, encoding="utf-8-sig")
    post2022_summary.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_post2022_summary.csv", index=False, encoding="utf-8-sig")
    post_common.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_post2022_returns.csv", index=False, encoding="utf-8-sig")
    score_diag.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_score_diagnostics.csv", index=False, encoding="utf-8-sig")
    yearly.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_yearly_metrics.csv", index=False, encoding="utf-8-sig")
    equity.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_main_equity_curves.csv", index=False, encoding="utf-8-sig")
    oos_equity.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_oos_equity_curves.csv", index=False, encoding="utf-8-sig")
    post_equity.to_csv(TABLE_DIR / "phase2_rc_vshape_smooth_brake_material_policy_v1_post2022_equity_curves.csv", index=False, encoding="utf-8-sig")

    write_report(
        config_grid,
        best_config,
        grid_metrics,
        selected_summary,
        comparisons,
        cost_sensitivity,
        event_diag,
        oos_summary,
        post2022_summary,
        score_diag,
        yearly,
    )

    selected_row = selected_summary[selected_summary["display_name"] == "V-Shape Smooth Brake Material Selected"].iloc[0]
    risky_row = selected_summary[selected_summary["display_name"] == "100% R"].iloc[0]
    print(f"Configs tested: {len(config_grid)}")
    print(f"Selected config: {best_config_id}")
    print(f"Selected CAGR: {selected_row['cagr']:.4%}")
    print(f"100% R CAGR: {risky_row['cagr']:.4%}")
    print(f"Selected MDD: {selected_row['max_drawdown']:.4%}")
    print(f"100% R MDD: {risky_row['max_drawdown']:.4%}")
    print(f"Report: {repo_path(REPORT_DIR / 'phase2_rc_vshape_smooth_brake_material_policy_v1_report.md')}")


def selected_summary_to_returns(returns: pd.DataFrame, display: dict[tuple[str, str], str]) -> pd.DataFrame:
    primary = returns[returns["cost_bps"] == PRIMARY_COST_BPS].copy()
    frames: list[pd.DataFrame] = []
    date_sets = []
    for method, config_id in display:
        dates = set(primary[(primary["method"] == method) & (primary["config_id"] == config_id)]["date"])
        if dates:
            date_sets.append(dates)
    common_dates = set.intersection(*date_sets) if date_sets else set()
    for method, config_id in display:
        frame = primary[
            (primary["method"] == method)
            & (primary["config_id"] == config_id)
            & (primary["date"].isin(common_dates))
        ].copy()
        frame["display_name"] = display[(method, config_id)]
        frames.append(frame)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


if __name__ == "__main__":
    main()
