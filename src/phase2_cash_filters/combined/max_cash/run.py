#!/usr/bin/env python3
"""Combine the two archived Phase 2 R-C cash filters by taking max cash weight.

The combined branch does not rescreen variables or reselect parameters. It
reads the selected daily weights from:

- slow-tail cash filter
- V-shape crash brake

For each common trading day:

    combined_cash_weight = max(slow_tail_cash_weight, vshape_cash_weight)
    combined_r_weight = min(slow_tail_r_weight, vshape_r_weight)

Returns for all compared strategies are recomputed on the common date window
with the same one-way R/C turnover cost convention:

    daily_turnover = abs(delta R_weight)
"""

from __future__ import annotations

import math
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


TRADING_DAYS = 252
PRIMARY_COST_BPS = 10
ACTIVE_THRESHOLD = 0.01

ROOT = Path(__file__).resolve().parents[4]
OUT_DIR = ROOT / "data" / "phase2" / "rc_combined_cash_max_policy_v1"
TABLE_DIR = OUT_DIR / "tables"
PLOT_DIR = OUT_DIR / "plots"
REPORT_DIR = OUT_DIR / "reports"

SLOW_DIR = ROOT / "data" / "phase2" / "rc_slow_tail_continuous_material_smooth_reentry_policy_v1"
VSHAPE_DIR = ROOT / "data" / "phase2" / "rc_vshape_smooth_brake_material_policy_v1"

SLOW_DAILY_PATH = (
    SLOW_DIR
    / "tables"
    / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_selected_daily_returns.csv"
)
VSHAPE_DAILY_PATH = (
    VSHAPE_DIR
    / "tables"
    / "phase2_rc_vshape_smooth_brake_material_policy_v1_selected_daily_returns.csv"
)
SLOW_OOS_PATH = (
    SLOW_DIR
    / "tables"
    / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_oos_returns.csv"
)
VSHAPE_OOS_PATH = (
    VSHAPE_DIR
    / "tables"
    / "phase2_rc_vshape_smooth_brake_material_policy_v1_oos_returns.csv"
)
SLOW_POST2022_OOS_PATH = (
    SLOW_DIR
    / "tables"
    / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_post2022_oos_returns.csv"
)
VSHAPE_POST2022_OOS_PATH = (
    VSHAPE_DIR
    / "tables"
    / "phase2_rc_vshape_smooth_brake_material_policy_v1_post2022_returns.csv"
)


def repo_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def ensure_dirs() -> None:
    for path in (TABLE_DIR, PLOT_DIR, REPORT_DIR):
        path.mkdir(parents=True, exist_ok=True)


def max_drawdown(returns: pd.Series) -> float:
    ret = returns.dropna()
    if ret.empty:
        return np.nan
    wealth = (1.0 + ret).cumprod()
    peak = wealth.cummax()
    return float((wealth / peak - 1.0).min())


def metrics(frame: pd.DataFrame) -> dict[str, float | int | str]:
    data = frame.dropna(subset=["net_return"]).sort_values("date")
    n = len(data)
    years = n / TRADING_DAYS if n else np.nan
    total = float((1.0 + data["net_return"]).prod() - 1.0) if n else np.nan
    cagr = float((1.0 + total) ** (1.0 / years) - 1.0) if years and years > 0 and total > -1 else np.nan
    daily_std = float(data["net_return"].std(ddof=0)) if n else np.nan
    sharpe = (
        float(data["net_return"].mean() / daily_std * math.sqrt(TRADING_DAYS))
        if daily_std and daily_std > 1e-12
        else np.nan
    )
    mdd = max_drawdown(data["net_return"])
    return {
        "n_days": int(n),
        "start_date": data["date"].min().date().isoformat() if n else "",
        "end_date": data["date"].max().date().isoformat() if n else "",
        "total_return": total,
        "cagr": cagr,
        "ann_vol": float(daily_std * math.sqrt(TRADING_DAYS)) if daily_std and np.isfinite(daily_std) else np.nan,
        "sharpe": sharpe,
        "max_drawdown": mdd,
        "calmar": float(cagr / abs(mdd)) if mdd and mdd < 0 else np.nan,
        "annual_turnover": float(data["daily_turnover"].sum() / years) if years and years > 0 else 0.0,
        "avg_cash_weight": float(data["c_weight"].mean()) if n else np.nan,
        "max_cash_weight": float(data["c_weight"].max()) if n else np.nan,
        "active_share": float((data["c_weight"] > ACTIVE_THRESHOLD).mean()) if n else np.nan,
        "final_wealth": float((1.0 + data["net_return"]).cumprod().iloc[-1]) if n else np.nan,
    }


def compute_strategy_frame(
    base: pd.DataFrame,
    *,
    method: str,
    r_weight: pd.Series | np.ndarray | float,
    c_weight: pd.Series | np.ndarray | float | None = None,
) -> pd.DataFrame:
    out = base[["date", "r_return", "c_return_rf"]].copy()
    out["method"] = method
    if np.isscalar(r_weight):
        out["r_weight"] = float(r_weight)
    else:
        out["r_weight"] = np.asarray(r_weight, dtype=float)
    if c_weight is None:
        out["c_weight"] = 1.0 - out["r_weight"]
    elif np.isscalar(c_weight):
        out["c_weight"] = float(c_weight)
    else:
        out["c_weight"] = np.asarray(c_weight, dtype=float)
    out["gross_return"] = out["r_weight"] * out["r_return"] + out["c_weight"] * out["c_return_rf"]
    out["daily_turnover"] = out["r_weight"].diff().abs().fillna(0.0)
    out["net_return"] = out["gross_return"] - out["daily_turnover"] * (PRIMARY_COST_BPS / 10_000.0)
    return out


def read_inputs() -> pd.DataFrame:
    slow = pd.read_csv(SLOW_DAILY_PATH, encoding="utf-8-sig", parse_dates=["date"])
    vshape = pd.read_csv(VSHAPE_DAILY_PATH, encoding="utf-8-sig", parse_dates=["date"])
    vshape = vshape[vshape["cost_bps"].eq(PRIMARY_COST_BPS)].copy()

    slow_cols = slow[
        [
            "date",
            "risk_weight",
            "cash_weight",
        ]
    ].rename(columns={"risk_weight": "slow_r_weight", "cash_weight": "slow_c_weight"})
    vshape_cols = vshape[
        [
            "date",
            "r_return",
            "c_return_rf",
            "r_weight",
            "c_weight",
        ]
    ].rename(columns={"r_weight": "vshape_r_weight", "c_weight": "vshape_c_weight"})

    panel = slow_cols.merge(vshape_cols, on="date", how="inner").sort_values("date").reset_index(drop=True)
    panel["combined_c_weight"] = np.maximum(panel["slow_c_weight"], panel["vshape_c_weight"])
    panel["combined_r_weight"] = 1.0 - panel["combined_c_weight"]
    panel["cash_source"] = np.select(
        [
            panel["slow_c_weight"] > panel["vshape_c_weight"],
            panel["vshape_c_weight"] > panel["slow_c_weight"],
        ],
        ["slow_tail", "vshape"],
        default="tie",
    )
    return panel


def build_daily_returns(panel: pd.DataFrame) -> pd.DataFrame:
    frames = [
        compute_strategy_frame(panel, method="combined_max_cash", r_weight=panel["combined_r_weight"], c_weight=panel["combined_c_weight"]),
        compute_strategy_frame(panel, method="slow_tail_recomputed", r_weight=panel["slow_r_weight"], c_weight=panel["slow_c_weight"]),
        compute_strategy_frame(panel, method="vshape_recomputed", r_weight=panel["vshape_r_weight"], c_weight=panel["vshape_c_weight"]),
        compute_strategy_frame(panel, method="benchmark_100_r", r_weight=1.0),
        compute_strategy_frame(panel, method="benchmark_50_50_rc", r_weight=0.5),
        compute_strategy_frame(panel, method="benchmark_100_c", r_weight=0.0),
    ]
    return pd.concat(frames, ignore_index=True)


def build_summary(daily: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for method, group in daily.groupby("method", sort=False):
        row = {"method": method}
        row.update(metrics(group))
        rows.append(row)
    out = pd.DataFrame(rows)
    bench = out[out["method"].eq("benchmark_100_r")].iloc[0]
    out["cagr_diff_vs_100_r"] = out["cagr"] - float(bench["cagr"])
    out["mdd_improvement_vs_100_r"] = out["max_drawdown"] - float(bench["max_drawdown"])
    return out.sort_values(["method"]).reset_index(drop=True)


def build_group_summary(daily: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    rows = []
    for keys, group in daily.groupby(group_cols + ["method"], sort=False):
        keys_tuple = keys if isinstance(keys, tuple) else (keys,)
        row = {col: value for col, value in zip(group_cols + ["method"], keys_tuple)}
        row.update(metrics(group))
        rows.append(row)
    out = pd.DataFrame(rows)
    for keys, group in out.groupby(group_cols, sort=False):
        keys_tuple = keys if isinstance(keys, tuple) else (keys,)
        mask = pd.Series(True, index=out.index)
        for col, value in zip(group_cols, keys_tuple):
            mask &= out[col].eq(value)
        bench = out.loc[mask & out["method"].eq("benchmark_100_r")]
        if bench.empty:
            continue
        bench_cagr = float(bench["cagr"].iloc[0])
        bench_mdd = float(bench["max_drawdown"].iloc[0])
        out.loc[mask, "cagr_diff_vs_100_r"] = out.loc[mask, "cagr"] - bench_cagr
        out.loc[mask, "mdd_improvement_vs_100_r"] = out.loc[mask, "max_drawdown"] - bench_mdd
    return out


def wealth_curve(group: pd.DataFrame) -> pd.Series:
    data = group.sort_values("date")
    return (1.0 + data["net_return"].fillna(0.0)).cumprod()


def save_wealth_curve_plot(
    data: pd.DataFrame,
    *,
    title: str,
    output_name: str,
    methods: list[str],
    labels: dict[str, str],
    filters: dict[str, str] | None = None,
) -> None:
    plot_data = data.copy()
    filters = filters or {}
    for col, value in filters.items():
        plot_data = plot_data[plot_data[col].eq(value)]

    plt.figure(figsize=(12, 6))
    for method in methods:
        sub = plot_data[plot_data["method"].eq(method)].sort_values("date")
        if sub.empty:
            continue
        plt.plot(sub["date"], wealth_curve(sub), label=labels.get(method, method), linewidth=2.0)

    plt.title(title)
    plt.xlabel("Date")
    plt.ylabel("Wealth, rebased to 1")
    plt.grid(True, alpha=0.25)
    plt.legend()
    plt.tight_layout()
    plt.savefig(PLOT_DIR / output_name, dpi=180)
    plt.close()


def build_wealth_curve_plots(daily: pd.DataFrame, oos_daily: pd.DataFrame) -> None:
    selected_methods = [
        "combined_max_cash",
        "slow_tail_recomputed",
        "vshape_recomputed",
        "benchmark_100_r",
        "benchmark_50_50_rc",
        "benchmark_100_c",
    ]
    selected_labels = {
        "combined_max_cash": "Combined max-cash",
        "slow_tail_recomputed": "Slow-tail",
        "vshape_recomputed": "V-shape",
        "benchmark_100_r": "100% R",
        "benchmark_50_50_rc": "50/50 R-C",
        "benchmark_100_c": "100% C",
    }
    save_wealth_curve_plot(
        daily,
        title="Selected-weight full common window: combined filters vs baselines",
        output_name="phase2_rc_combined_cash_max_policy_v1_selected_full_common_wealth_curves.png",
        methods=selected_methods,
        labels=selected_labels,
    )

    oos_baseline = oos_daily[
        (oos_daily["validation_mode"].eq("expanding"))
        & (oos_daily["method"].isin(["benchmark_100_r", "benchmark_50_50_rc", "benchmark_100_c"]))
    ].copy()
    oos_compare = pd.concat(
        [
            oos_daily[
                oos_daily["method"].eq("combined_oos_max_cash")
                & oos_daily["validation_mode"].isin(["expanding", "rolling"])
            ].assign(method=lambda x: "combined_" + x["validation_mode"]),
            oos_baseline,
        ],
        ignore_index=True,
    )
    oos_methods = [
        "combined_expanding",
        "combined_rolling",
        "benchmark_100_r",
        "benchmark_50_50_rc",
        "benchmark_100_c",
    ]
    oos_labels = {
        "combined_expanding": "Combined OOS expanding",
        "combined_rolling": "Combined OOS rolling",
        "benchmark_100_r": "100% R",
        "benchmark_50_50_rc": "50/50 R-C",
        "benchmark_100_c": "100% C",
    }
    save_wealth_curve_plot(
        oos_compare,
        title="Main OOS full window: expanding/rolling combined filters vs baselines",
        output_name="phase2_rc_combined_cash_max_policy_v1_main_oos_expanding_rolling_baseline_wealth_curves.png",
        methods=oos_methods,
        labels=oos_labels,
        filters={"oos_window": "main_oos"},
    )
    save_wealth_curve_plot(
        oos_compare,
        title="Post-2022 OOS window: expanding/rolling combined filters vs baselines",
        output_name="phase2_rc_combined_cash_max_policy_v1_post2022_oos_expanding_rolling_baseline_wealth_curves.png",
        methods=oos_methods,
        labels=oos_labels,
        filters={"oos_window": "post2022_oos"},
    )


def build_period_summary(daily: pd.DataFrame) -> pd.DataFrame:
    periods = [
        ("full_common", None, None),
        ("main_from_2018_06_28", "2018-06-28", None),
        ("covid_2020_crash", "2020-02-19", "2020-03-23"),
        ("covid_2020_crash_plus_recovery", "2020-02-19", "2020-04-30"),
        ("calendar_2022", "2022-01-03", "2022-12-30"),
        ("slow_2022_window", "2022-08-25", "2022-09-26"),
        ("apr_2025_crash", "2025-03-25", "2025-04-08"),
        ("apr_2025_crash_plus_recovery", "2025-03-25", "2025-04-30"),
    ]
    rows = []
    for period, start, end in periods:
        data = daily.copy()
        if start is not None:
            data = data[data["date"] >= pd.Timestamp(start)]
        if end is not None:
            data = data[data["date"] <= pd.Timestamp(end)]
        for method, group in data.groupby("method", sort=False):
            row = {"period": period, "method": method}
            row.update(metrics(group))
            rows.append(row)
    out = pd.DataFrame(rows)
    for period, group in out.groupby("period"):
        bench = group[group["method"].eq("benchmark_100_r")]
        if bench.empty:
            continue
        bench_cagr = float(bench["cagr"].iloc[0])
        bench_mdd = float(bench["max_drawdown"].iloc[0])
        mask = out["period"].eq(period)
        out.loc[mask, "cagr_diff_vs_100_r"] = out.loc[mask, "cagr"] - bench_cagr
        out.loc[mask, "mdd_improvement_vs_100_r"] = out.loc[mask, "max_drawdown"] - bench_mdd
    return out


def build_overlap_summary(panel: pd.DataFrame) -> pd.DataFrame:
    slow_active = panel["slow_c_weight"] > ACTIVE_THRESHOLD
    vshape_active = panel["vshape_c_weight"] > ACTIVE_THRESHOLD
    combined_active = panel["combined_c_weight"] > ACTIVE_THRESHOLD
    rows = [
        {
            "bucket": "slow_only_active",
            "n_days": int((slow_active & ~vshape_active).sum()),
            "share": float((slow_active & ~vshape_active).mean()),
            "avg_combined_cash": float(panel.loc[slow_active & ~vshape_active, "combined_c_weight"].mean()),
        },
        {
            "bucket": "vshape_only_active",
            "n_days": int((vshape_active & ~slow_active).sum()),
            "share": float((vshape_active & ~slow_active).mean()),
            "avg_combined_cash": float(panel.loc[vshape_active & ~slow_active, "combined_c_weight"].mean()),
        },
        {
            "bucket": "both_active",
            "n_days": int((slow_active & vshape_active).sum()),
            "share": float((slow_active & vshape_active).mean()),
            "avg_combined_cash": float(panel.loc[slow_active & vshape_active, "combined_c_weight"].mean()),
        },
        {
            "bucket": "combined_active",
            "n_days": int(combined_active.sum()),
            "share": float(combined_active.mean()),
            "avg_combined_cash": float(panel.loc[combined_active, "combined_c_weight"].mean()),
        },
    ]
    return pd.DataFrame(rows)


def read_benchmark_returns(oos: pd.DataFrame) -> pd.DataFrame:
    r = (
        oos[oos["validation_label"].eq("100% R")][["date", "net_return"]]
        .rename(columns={"net_return": "r_return"})
        .copy()
    )
    c = (
        oos[oos["validation_label"].eq("100% C")][["date", "net_return"]]
        .rename(columns={"net_return": "c_return_rf"})
        .copy()
    )
    return r.merge(c, on="date", how="inner")


def combine_oos_weights(
    slow_path: Path,
    vshape_path: Path,
    *,
    window: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    slow = pd.read_csv(slow_path, encoding="utf-8-sig", parse_dates=["date"])
    vshape = pd.read_csv(vshape_path, encoding="utf-8-sig", parse_dates=["date"])
    benchmarks = read_benchmark_returns(vshape)
    pieces = []

    for validation_label, mode in [("WF Expanding", "expanding"), ("WF Rolling", "rolling")]:
        slow_w = (
            slow[slow["validation_label"].eq(validation_label)][["date", "risk_weight", "cash_weight"]]
            .rename(columns={"risk_weight": "slow_r_weight", "cash_weight": "slow_c_weight"})
            .copy()
        )
        vshape_w = (
            vshape[vshape["validation_label"].eq(validation_label)][["date", "r_weight", "c_weight"]]
            .rename(columns={"r_weight": "vshape_r_weight", "c_weight": "vshape_c_weight"})
            .copy()
        )
        panel = (
            slow_w.merge(vshape_w, on="date", how="inner")
            .merge(benchmarks, on="date", how="inner")
            .sort_values("date")
            .reset_index(drop=True)
        )
        panel["combined_c_weight"] = np.maximum(panel["slow_c_weight"], panel["vshape_c_weight"])
        panel["combined_r_weight"] = 1.0 - panel["combined_c_weight"]

        method_specs = [
            ("combined_oos_max_cash", panel["combined_r_weight"], panel["combined_c_weight"]),
            ("slow_tail_oos_recomputed", panel["slow_r_weight"], panel["slow_c_weight"]),
            ("vshape_oos_recomputed", panel["vshape_r_weight"], panel["vshape_c_weight"]),
            ("benchmark_100_r", 1.0, 0.0),
            ("benchmark_50_50_rc", 0.5, 0.5),
            ("benchmark_100_c", 0.0, 1.0),
        ]
        for method, r_weight, c_weight in method_specs:
            frame = compute_strategy_frame(panel, method=method, r_weight=r_weight, c_weight=c_weight)
            frame["oos_window"] = window
            frame["validation_mode"] = mode
            pieces.append(frame)

    daily = pd.concat(pieces, ignore_index=True)
    summary = build_group_summary(daily, ["oos_window", "validation_mode"])
    return daily, summary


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
    summary: pd.DataFrame,
    period_summary: pd.DataFrame,
    overlap: pd.DataFrame,
    oos_summary: pd.DataFrame,
) -> None:
    report_path = REPORT_DIR / "phase2_rc_combined_cash_max_policy_v1_report.md"
    pct_cols = {
        "total_return",
        "cagr",
        "cagr_diff_vs_100_r",
        "max_drawdown",
        "mdd_improvement_vs_100_r",
        "annual_turnover",
        "avg_cash_weight",
        "max_cash_weight",
        "active_share",
        "share",
        "avg_combined_cash",
    }
    num_cols = {"sharpe", "calmar", "final_wealth", "n_days"}
    main_cols = [
        "method",
        "start_date",
        "end_date",
        "n_days",
        "cagr",
        "cagr_diff_vs_100_r",
        "max_drawdown",
        "mdd_improvement_vs_100_r",
        "annual_turnover",
        "avg_cash_weight",
        "max_cash_weight",
        "final_wealth",
    ]
    period_cols = [
        "period",
        "method",
        "cagr",
        "cagr_diff_vs_100_r",
        "max_drawdown",
        "mdd_improvement_vs_100_r",
        "total_return",
        "avg_cash_weight",
    ]
    oos_cols = [
        "oos_window",
        "validation_mode",
        "method",
        "start_date",
        "end_date",
        "n_days",
        "cagr",
        "cagr_diff_vs_100_r",
        "max_drawdown",
        "mdd_improvement_vs_100_r",
        "annual_turnover",
        "avg_cash_weight",
        "max_cash_weight",
        "final_wealth",
    ]
    key_periods = period_summary[
        period_summary["period"].isin(
            [
                "full_common",
                "main_from_2018_06_28",
                "covid_2020_crash",
                "calendar_2022",
                "slow_2022_window",
                "apr_2025_crash",
            ]
        )
        & period_summary["method"].isin(["combined_max_cash", "benchmark_100_r", "slow_tail_recomputed", "vshape_recomputed"])
    ].copy()
    lines = [
        "# Phase 2 R-C Combined Cash-Max Policy v1",
        "",
        "## 1. Rule",
        "",
        "- Risky sleeve definition: `R_return = 0.5 * G_equal_weight_return + 0.5 * D_equal_weight_return`; no Phase 1 dynamic G/D weight is used.",
        "- This branch combines the already selected slow-tail and V-shape Phase 2 R-C filters.",
        "- It does not rescreen variables or reselect parameters.",
        "- Daily combined cash is `max(slow_tail_cash, vshape_cash)`.",
        "- Daily combined R weight is `min(slow_tail_R, vshape_R)`.",
        "- Returns for all compared methods are recomputed on the common date window using one-way R/C turnover: `abs(delta R)`.",
        "",
        "## 2. Full Common Window",
        "",
    ]
    lines.extend(markdown_table(summary[main_cols], main_cols, pct_cols, num_cols))
    lines.extend(["", "## 3. Key Period Checks", ""])
    lines.extend(markdown_table(key_periods[period_cols], period_cols, pct_cols, num_cols))
    lines.extend(["", "## 4. Trigger Overlap", ""])
    lines.extend(markdown_table(overlap, ["bucket", "n_days", "share", "avg_combined_cash"], pct_cols, num_cols))
    lines.extend(["", "## 5. Combined From Substrategy OOS Weights", ""])
    lines.append(
        "This check combines each sub-strategy's walk-forward OOS weights, not the full-sample selected weights."
    )
    lines.append("")
    lines.extend(
        [
            "Wealth-curve figures compare the selected full-common result and the stricter OOS expanding/rolling combinations against the same baselines.",
            "",
            f"- Selected full common window: `{repo_path(PLOT_DIR / 'phase2_rc_combined_cash_max_policy_v1_selected_full_common_wealth_curves.png')}`",
            f"- Main OOS expanding/rolling versus baselines: `{repo_path(PLOT_DIR / 'phase2_rc_combined_cash_max_policy_v1_main_oos_expanding_rolling_baseline_wealth_curves.png')}`",
            f"- Post-2022 OOS expanding/rolling versus baselines: `{repo_path(PLOT_DIR / 'phase2_rc_combined_cash_max_policy_v1_post2022_oos_expanding_rolling_baseline_wealth_curves.png')}`",
            "",
        ]
    )
    oos_view = oos_summary[
        oos_summary["method"].isin(
            [
                "combined_oos_max_cash",
                "slow_tail_oos_recomputed",
                "vshape_oos_recomputed",
                "benchmark_100_r",
            ]
        )
    ].copy()
    lines.extend(markdown_table(oos_view[oos_cols], oos_cols, pct_cols, num_cols))
    lines.extend(
        [
            "",
            "## 6. Output Files",
            "",
            f"- Daily returns: `{repo_path(TABLE_DIR / 'phase2_rc_combined_cash_max_policy_v1_daily_returns.csv')}`",
            f"- Common signal panel: `{repo_path(TABLE_DIR / 'phase2_rc_combined_cash_max_policy_v1_signal_panel.csv')}`",
            f"- Summary: `{repo_path(TABLE_DIR / 'phase2_rc_combined_cash_max_policy_v1_summary.csv')}`",
            f"- Period summary: `{repo_path(TABLE_DIR / 'phase2_rc_combined_cash_max_policy_v1_period_summary.csv')}`",
            f"- Trigger overlap: `{repo_path(TABLE_DIR / 'phase2_rc_combined_cash_max_policy_v1_trigger_overlap.csv')}`",
            f"- OOS combined daily returns: `{repo_path(TABLE_DIR / 'phase2_rc_combined_cash_max_policy_v1_oos_from_substrategy_oos_weights_daily_returns.csv')}`",
            f"- OOS combined summary: `{repo_path(TABLE_DIR / 'phase2_rc_combined_cash_max_policy_v1_oos_from_substrategy_oos_weights_summary.csv')}`",
            f"- Selected full-common wealth curves: `{repo_path(PLOT_DIR / 'phase2_rc_combined_cash_max_policy_v1_selected_full_common_wealth_curves.png')}`",
            f"- Main OOS expanding/rolling wealth curves: `{repo_path(PLOT_DIR / 'phase2_rc_combined_cash_max_policy_v1_main_oos_expanding_rolling_baseline_wealth_curves.png')}`",
            f"- Post-2022 OOS expanding/rolling wealth curves: `{repo_path(PLOT_DIR / 'phase2_rc_combined_cash_max_policy_v1_post2022_oos_expanding_rolling_baseline_wealth_curves.png')}`",
        ]
    )
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ensure_dirs()
    panel = read_inputs()
    daily = build_daily_returns(panel)
    summary = build_summary(daily)
    period_summary = build_period_summary(daily)
    overlap = build_overlap_summary(panel)
    main_oos_daily, main_oos_summary = combine_oos_weights(
        SLOW_OOS_PATH,
        VSHAPE_OOS_PATH,
        window="main_oos",
    )
    post2022_oos_daily, post2022_oos_summary = combine_oos_weights(
        SLOW_POST2022_OOS_PATH,
        VSHAPE_POST2022_OOS_PATH,
        window="post2022_oos",
    )
    oos_daily = pd.concat([main_oos_daily, post2022_oos_daily], ignore_index=True)
    oos_summary = pd.concat([main_oos_summary, post2022_oos_summary], ignore_index=True)

    panel.to_csv(TABLE_DIR / "phase2_rc_combined_cash_max_policy_v1_signal_panel.csv", index=False, encoding="utf-8-sig")
    daily.to_csv(TABLE_DIR / "phase2_rc_combined_cash_max_policy_v1_daily_returns.csv", index=False, encoding="utf-8-sig")
    summary.to_csv(TABLE_DIR / "phase2_rc_combined_cash_max_policy_v1_summary.csv", index=False, encoding="utf-8-sig")
    period_summary.to_csv(TABLE_DIR / "phase2_rc_combined_cash_max_policy_v1_period_summary.csv", index=False, encoding="utf-8-sig")
    overlap.to_csv(TABLE_DIR / "phase2_rc_combined_cash_max_policy_v1_trigger_overlap.csv", index=False, encoding="utf-8-sig")
    oos_daily.to_csv(
        TABLE_DIR / "phase2_rc_combined_cash_max_policy_v1_oos_from_substrategy_oos_weights_daily_returns.csv",
        index=False,
        encoding="utf-8-sig",
    )
    oos_summary.to_csv(
        TABLE_DIR / "phase2_rc_combined_cash_max_policy_v1_oos_from_substrategy_oos_weights_summary.csv",
        index=False,
        encoding="utf-8-sig",
    )
    build_wealth_curve_plots(daily, oos_daily)
    write_report(summary, period_summary, overlap, oos_summary)

    combined = summary[summary["method"].eq("combined_max_cash")].iloc[0]
    bench = summary[summary["method"].eq("benchmark_100_r")].iloc[0]
    print(f"Common window: {combined['start_date']} to {combined['end_date']}")
    print(f"Combined CAGR: {combined['cagr']:.4%}")
    print(f"100% R CAGR: {bench['cagr']:.4%}")
    print(f"Combined MDD: {combined['max_drawdown']:.4%}")
    print(f"100% R MDD: {bench['max_drawdown']:.4%}")
    print(f"Report: {repo_path(REPORT_DIR / 'phase2_rc_combined_cash_max_policy_v1_report.md')}")


if __name__ == "__main__":
    main()
