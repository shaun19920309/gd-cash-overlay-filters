#!/usr/bin/env python3
"""Build Phase 2 start-date sensitivity assets for the paper.

The production Phase 2 strategy scripts already implement expanding/rolling
walk-forward parameter selection for the two component filters.  This paper
helper reuses those implementations across multiple requested validation start
dates and then combines the resulting OOS weights with the same max-cash rule
used by the archived combined policy.
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
PAPER_DIR = Path(__file__).resolve().parent
TABLE_DIR = PAPER_DIR / "tables"
FIGURE_DIR = PAPER_DIR / "figures"
SRC_DIR = ROOT / "src" / "phase2_cash_filters"

REQUESTED_STARTS = [
    "2018-06-28",
    "2018-07-30",
    "2018-08-29",
    "2018-10-29",
    "2019-01-02",
    "2020-01-02",
    "2022-01-03",
]
COMMON_WINDOW_START = "2022-01-03"
METHOD_ORDER = [
    "combined_oos_max_cash",
    "slow_tail_oos_recomputed",
    "vshape_oos_recomputed",
    "benchmark_100_r",
    "benchmark_50_50_rc",
    "benchmark_100_c",
]
DISPLAY_NAME = {
    "combined_oos_max_cash": "Max-cash OOS",
    "slow_tail_oos_recomputed": "Slow-tail OOS",
    "vshape_oos_recomputed": "V-shape OOS",
    "benchmark_100_r": "100% R",
    "benchmark_50_50_rc": "50/50 R-C",
    "benchmark_100_c": "100% C",
}


def load_module(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


slow_mod = load_module(
    SRC_DIR / "modes" / "slow_tail" / "run.py",
    "phase2_slow_tail_policy",
)
vshape_mod = load_module(
    SRC_DIR / "modes" / "vshape" / "run.py",
    "phase2_vshape_policy",
)
combined_mod = load_module(
    SRC_DIR / "combined" / "max_cash" / "run.py",
    "phase2_combined_cash_max_policy",
)


def ensure_dirs() -> None:
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)


def prepare_slow_assets() -> dict[str, Any]:
    panel = slow_mod.read_panel()
    features = slow_mod.build_feature_panel(panel)
    features = slow_mod.add_dynamic_estimates(features)
    configs = slow_mod.config_grid()
    returns_cache = slow_mod.build_returns_cache(features, configs)
    returns_matrix = slow_mod.build_returns_matrix(returns_cache, configs)
    benchmark_100r = slow_mod.benchmark_returns(features, cost_bps=slow_mod.PRIMARY_COST_BPS)
    benchmark_100r = benchmark_100r[benchmark_100r["config_id"].eq("benchmark_100_r")].copy()
    return {
        "features": features,
        "configs": configs,
        "returns_cache": returns_cache,
        "returns_matrix": returns_matrix,
        "benchmark_100r": benchmark_100r,
    }


def prepare_vshape_assets() -> dict[str, Any]:
    panel = vshape_mod.read_panel()
    features = vshape_mod.build_feature_panel(panel)
    config_grid = vshape_mod.generate_config_grid()
    benchmarks = vshape_mod.build_all_benchmarks(features)
    benchmark_100r = benchmarks[
        benchmarks["method"].eq("benchmark_100_r")
        & benchmarks["cost_bps"].eq(vshape_mod.PRIMARY_COST_BPS)
    ].copy()
    metrics, matrix = vshape_mod.build_config_results(features, config_grid, benchmark_100r)
    return {
        "features": features,
        "config_grid": config_grid,
        "benchmarks": benchmarks,
        "benchmark_100r": benchmark_100r,
        "metrics": metrics,
        "matrix": matrix,
    }


def benchmark_returns_from_vshape_common(vshape_common: pd.DataFrame) -> pd.DataFrame:
    r = (
        vshape_common[vshape_common["validation_label"].eq("100% R")][["date", "net_return"]]
        .rename(columns={"net_return": "r_return"})
        .copy()
    )
    c = (
        vshape_common[vshape_common["validation_label"].eq("100% C")][["date", "net_return"]]
        .rename(columns={"net_return": "c_return_rf"})
        .copy()
    )
    return r.merge(c, on="date", how="inner")


def combine_component_weights(
    slow_returns: pd.DataFrame,
    vshape_returns: pd.DataFrame,
    benchmark_returns: pd.DataFrame,
    *,
    requested_start: str,
    mode: str,
) -> pd.DataFrame:
    validation_label = f"WF {mode.title()}"
    slow_w = (
        slow_returns[slow_returns["validation_label"].eq(validation_label)][["date", "risk_weight", "cash_weight"]]
        .rename(columns={"risk_weight": "slow_r_weight", "cash_weight": "slow_c_weight"})
        .copy()
    )
    vshape_w = (
        vshape_returns[vshape_returns["validation_label"].eq(validation_label)][["date", "r_weight", "c_weight"]]
        .rename(columns={"r_weight": "vshape_r_weight", "c_weight": "vshape_c_weight"})
        .copy()
    )
    panel = (
        slow_w.merge(vshape_w, on="date", how="inner")
        .merge(benchmark_returns, on="date", how="inner")
        .sort_values("date")
        .reset_index(drop=True)
    )
    panel["combined_c_weight"] = np.maximum(panel["slow_c_weight"], panel["vshape_c_weight"])
    panel["combined_r_weight"] = 1.0 - panel["combined_c_weight"]
    specs = [
        ("combined_oos_max_cash", panel["combined_r_weight"], panel["combined_c_weight"]),
        ("slow_tail_oos_recomputed", panel["slow_r_weight"], panel["slow_c_weight"]),
        ("vshape_oos_recomputed", panel["vshape_r_weight"], panel["vshape_c_weight"]),
        ("benchmark_100_r", 1.0, 0.0),
        ("benchmark_50_50_rc", 0.5, 0.5),
        ("benchmark_100_c", 0.0, 1.0),
    ]
    frames = []
    for method, r_weight, c_weight in specs:
        frame = combined_mod.compute_strategy_frame(panel, method=method, r_weight=r_weight, c_weight=c_weight)
        frame["requested_start"] = requested_start
        frame["validation_mode"] = mode
        frame["display_name"] = DISPLAY_NAME[method]
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def summarize_daily(daily: pd.DataFrame, *, period: str, start_date: str | None = None) -> pd.DataFrame:
    data = daily.copy()
    if start_date is not None:
        data = data[pd.to_datetime(data["date"]) >= pd.Timestamp(start_date)].copy()
    rows = []
    for (requested_start, validation_mode, method), group in data.groupby(
        ["requested_start", "validation_mode", "method"], sort=False
    ):
        row = {
            "period": period,
            "requested_start": requested_start,
            "validation_mode": validation_mode,
            "method": method,
            "display_name": DISPLAY_NAME.get(method, method),
        }
        row.update(combined_mod.metrics(group))
        rows.append(row)
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    for (period_label, requested_start, validation_mode), group in out.groupby(
        ["period", "requested_start", "validation_mode"], sort=False
    ):
        bench = group[group["method"].eq("benchmark_100_r")]
        if bench.empty:
            continue
        bench_cagr = float(bench["cagr"].iloc[0])
        bench_dd = float(bench["max_drawdown"].iloc[0])
        mask = (
            out["period"].eq(period_label)
            & out["requested_start"].eq(requested_start)
            & out["validation_mode"].eq(validation_mode)
        )
        out.loc[mask, "cagr_diff_vs_100_r"] = out.loc[mask, "cagr"] - bench_cagr
        out.loc[mask, "mdd_improvement_vs_100_r"] = out.loc[mask, "max_drawdown"] - bench_dd
    return out


def summarize_selection(selections: pd.DataFrame, *, component: str, requested_start: str, mode: str) -> dict[str, Any]:
    if selections.empty:
        return {
            "component": component,
            "requested_start": requested_start,
            "validation_mode": mode,
            "blocks": 0,
            "unique_configs": 0,
            "top_config_share": np.nan,
            "median_train_cagr": np.nan,
            "median_train_sharpe": np.nan,
            "median_train_max_drawdown": np.nan,
            "median_train_turnover": np.nan,
        }
    counts = selections["selected_config_id"].value_counts()
    return {
        "component": component,
        "requested_start": requested_start,
        "validation_mode": mode,
        "blocks": int(len(selections)),
        "unique_configs": int(selections["selected_config_id"].nunique()),
        "top_config_id": str(counts.index[0]),
        "top_config_share": float(counts.iloc[0] / len(selections)),
        "median_train_cagr": float(selections["train_cagr"].median()),
        "median_train_sharpe": float(selections["train_sharpe"].median()),
        "median_train_max_drawdown": float(selections["train_max_drawdown"].median()),
        "median_train_turnover": float(selections["train_turnover"].median()),
    }


def wealth_frame(group: pd.DataFrame) -> pd.DataFrame:
    out = group.sort_values("date").copy()
    out["wealth"] = (1.0 + out["net_return"]).cumprod()
    return out


def plot_start_to_end_bars(summary: pd.DataFrame, mode: str) -> None:
    target = summary[
        summary["validation_mode"].eq(mode)
        & summary["period"].eq("start_to_end")
        & summary["method"].isin(["combined_oos_max_cash", "benchmark_100_r"])
    ].copy()
    if target.empty:
        return
    starts = REQUESTED_STARTS
    combined = target[target["method"].eq("combined_oos_max_cash")].set_index("requested_start").reindex(starts)
    bench = target[target["method"].eq("benchmark_100_r")].set_index("requested_start").reindex(starts)
    x = np.arange(len(starts))
    width = 0.36
    fig, ax = plt.subplots(figsize=(11, 5.5))
    ax.bar(x - width / 2, combined["cagr"] * 100.0, width, label="Max-cash OOS", color="#315f72")
    ax.bar(x + width / 2, bench["cagr"] * 100.0, width, label="100% R", color="#a65f3d")
    ax.set_xticks(x)
    ax.set_xticklabels(starts, rotation=30, ha="right")
    ax.set_ylabel("CAGR (%)")
    ax.set_title(f"Phase 2 {mode.title()} Start-Date Sensitivity: Start-to-End CAGR")
    ax.grid(axis="y", alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURE_DIR / f"phase2_{mode}_start_date_cagr_bar.png", dpi=200)
    plt.close(fig)


def plot_common_window_bars(summary: pd.DataFrame, mode: str) -> None:
    target = summary[
        summary["validation_mode"].eq(mode)
        & summary["period"].eq("common_2022")
        & summary["method"].isin(["combined_oos_max_cash", "benchmark_100_r", "benchmark_50_50_rc", "benchmark_100_c"])
    ].copy()
    if target.empty:
        return
    piv = target.pivot_table(index="requested_start", columns="method", values="cagr").reindex(REQUESTED_STARTS)
    x = np.arange(len(piv.index))
    fig, ax = plt.subplots(figsize=(11, 5.5))
    ax.plot(x, piv["combined_oos_max_cash"] * 100.0, marker="o", label="Max-cash OOS", color="#315f72")
    ax.plot(x, piv["benchmark_100_r"] * 100.0, marker="o", label="100% R", color="#a65f3d")
    ax.plot(x, piv["benchmark_50_50_rc"] * 100.0, marker="o", label="50/50 R-C", color="#6d6d6d")
    ax.plot(x, piv["benchmark_100_c"] * 100.0, marker="o", label="100% C", color="#4a7c59")
    ax.set_xticks(x)
    ax.set_xticklabels(piv.index, rotation=30, ha="right")
    ax.set_ylabel("CAGR on 2022 common window (%)")
    ax.set_title(f"Phase 2 {mode.title()} Common-Window Sensitivity")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(ncol=2)
    fig.tight_layout()
    fig.savefig(FIGURE_DIR / f"phase2_{mode}_common_window_cagr.png", dpi=200)
    plt.close(fig)


def plot_common_window_wealth(daily: pd.DataFrame, mode: str) -> None:
    target = daily[
        daily["validation_mode"].eq(mode)
        & daily["method"].isin(["combined_oos_max_cash", "benchmark_100_r"])
        & (pd.to_datetime(daily["date"]) >= pd.Timestamp(COMMON_WINDOW_START))
    ].copy()
    if target.empty:
        return
    fig, ax = plt.subplots(figsize=(11, 6))
    for requested_start, group in target[target["method"].eq("combined_oos_max_cash")].groupby("requested_start"):
        wf = wealth_frame(group)
        ax.plot(pd.to_datetime(wf["date"]), wf["wealth"], alpha=0.65, linewidth=1.2, label=requested_start)
    bench = target[target["method"].eq("benchmark_100_r")]
    if not bench.empty:
        bench_group = bench[bench["requested_start"].eq(REQUESTED_STARTS[0])]
        wf_bench = wealth_frame(bench_group)
        ax.plot(pd.to_datetime(wf_bench["date"]), wf_bench["wealth"], color="#111111", linewidth=2.2, label="100% R")
    ax.set_title(f"Phase 2 {mode.title()} Start-Date Variants on the 2022 Common Window")
    ax.set_ylabel("Wealth, normalized to 1")
    ax.grid(alpha=0.25)
    ax.legend(ncol=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURE_DIR / f"phase2_{mode}_common_window_equity_curves.png", dpi=200)
    plt.close(fig)


def build_assets() -> None:
    ensure_dirs()
    slow_assets = prepare_slow_assets()
    vshape_assets = prepare_vshape_assets()

    daily_pieces = []
    selection_rows = []
    for requested_start in REQUESTED_STARTS:
        for mode in ["expanding", "rolling"]:
            slow_ret, slow_sel = slow_mod.walk_forward_validation(
                slow_assets["returns_matrix"],
                slow_assets["benchmark_100r"],
                start_date=requested_start,
                mode=mode,
            )
            vshape_ret, vshape_sel = vshape_mod.walk_forward_validation(
                vshape_assets["matrix"],
                vshape_assets["benchmark_100r"],
                requested_start,
                mode,
            )
            slow_common, _ = slow_mod.validation_summary(slow_assets["features"], [slow_ret], requested_start)
            vshape_common, _ = vshape_mod.validation_summary([vshape_ret], vshape_assets["benchmarks"], requested_start)
            benchmark_returns = benchmark_returns_from_vshape_common(vshape_common)
            combined = combine_component_weights(
                slow_common,
                vshape_common,
                benchmark_returns,
                requested_start=requested_start,
                mode=mode,
            )
            daily_pieces.append(combined)
            selection_rows.append(summarize_selection(slow_sel, component="slow_tail", requested_start=requested_start, mode=mode))
            selection_rows.append(summarize_selection(vshape_sel, component="vshape", requested_start=requested_start, mode=mode))

    daily = pd.concat(daily_pieces, ignore_index=True)
    start_to_end = summarize_daily(daily, period="start_to_end")
    common_2022 = summarize_daily(daily, period="common_2022", start_date=COMMON_WINDOW_START)
    summary = pd.concat([start_to_end, common_2022], ignore_index=True)
    selections = pd.DataFrame(selection_rows)

    daily.to_csv(TABLE_DIR / "phase2_paper_start_date_sensitivity_daily.csv", index=False, encoding="utf-8-sig")
    summary.to_csv(TABLE_DIR / "phase2_paper_start_date_sensitivity_summary.csv", index=False, encoding="utf-8-sig")
    selections.to_csv(TABLE_DIR / "phase2_paper_start_date_selection_stability.csv", index=False, encoding="utf-8-sig")

    for mode in ["expanding", "rolling"]:
        plot_start_to_end_bars(summary, mode)
        plot_common_window_bars(summary, mode)
        plot_common_window_wealth(daily, mode)

    print(f"Wrote {len(daily):,} daily rows")
    print(f"Wrote {len(summary):,} summary rows")
    print(f"Wrote {len(selections):,} selection rows")


if __name__ == "__main__":
    build_assets()
