from __future__ import annotations

import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
PAPER_DIR = Path(__file__).resolve().parent
FIG_DIR = PAPER_DIR / "figures"

SLOW = ROOT / "data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1"
VSHAPE = ROOT / "data/phase2/rc_vshape_smooth_brake_material_policy_v1"
COMBINED = ROOT / "data/phase2/rc_combined_cash_max_policy_v1"


def _read_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"])
    return df


def _wealth(ret: pd.Series) -> pd.Series:
    return (1.0 + ret.fillna(0.0)).cumprod()


def _save(fig: plt.Figure, name: str) -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIG_DIR / name, dpi=170, bbox_inches="tight")
    plt.close(fig)


def plot_slow_tail() -> None:
    daily = _read_csv(
        SLOW
        / "tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_selected_daily_returns.csv"
    )
    panel = _read_csv(
        SLOW
        / "inputs/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_feature_panel.csv"
    )
    merged = daily.merge(panel[["date", "r_return", "c_return_rf"]], on="date", how="left")
    merged = merged[merged["date"] >= pd.Timestamp("2018-06-28")].copy()
    merged["slow_tail"] = _wealth(merged["net_return"])
    merged["benchmark_100R"] = _wealth(merged["r_return"])
    merged["cash"] = _wealth(merged["c_return_rf"])

    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    ax.plot(merged["date"], merged["slow_tail"], label="Slow-tail filter", lw=1.8)
    ax.plot(merged["date"], merged["benchmark_100R"], label="100% R", lw=1.3)
    ax.plot(merged["date"], merged["cash"], label="100% C", lw=1.0, alpha=0.75)
    ax.set_title("Slow-tail compensation filter: full-sample selected specification")
    ax.set_ylabel("Growth of $1")
    ax.grid(True, alpha=0.25)
    ax.legend(frameon=False)
    _save(fig, "slow_tail_equity_curves.png")

    fig, ax = plt.subplots(figsize=(9.5, 3.4))
    ax.plot(merged["date"], merged["cash_weight"], color="#8b1e3f", lw=1.2)
    ax.axhline(0.30, color="black", ls="--", lw=0.8, alpha=0.65)
    ax.set_title("Slow-tail cash weight and material-cash threshold")
    ax.set_ylabel("Cash weight")
    ax.set_ylim(-0.02, 1.02)
    ax.grid(True, alpha=0.25)
    _save(fig, "slow_tail_cash_weight.png")

    oos = _read_csv(
        SLOW
        / "tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_oos_returns.csv"
    )
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    labels = {
        "WF Expanding": "Expanding OOS",
        "WF Rolling": "Rolling OOS",
        "100% R": "100% R",
        "50/50 R-C": "50/50 R-C",
        "100% C": "100% C",
    }
    for validation_label, label in labels.items():
        g = oos[oos["validation_label"] == validation_label].copy()
        if not g.empty:
            ax.plot(g["date"], _wealth(g["net_return"]), label=label, lw=1.25)
    ax.set_title("Slow-tail compensation filter: expanding and rolling OOS validation")
    ax.set_ylabel("Growth of $1")
    ax.grid(True, alpha=0.25)
    ax.legend(frameon=False, ncol=2)
    _save(fig, "slow_tail_oos_equity_curves.png")

    post = _read_csv(
        SLOW
        / "tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_post2022_oos_returns.csv"
    )
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    for validation_label, label in labels.items():
        g = post[post["validation_label"] == validation_label].copy()
        if not g.empty:
            ax.plot(g["date"], _wealth(g["net_return"]), label=label, lw=1.25)
    ax.set_title("Slow-tail compensation filter: post-2022 OOS validation")
    ax.set_ylabel("Growth of $1")
    ax.grid(True, alpha=0.25)
    ax.legend(frameon=False, ncol=2)
    _save(fig, "slow_tail_post2022_oos_equity_curves.png")


def copy_vshape_plots() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    copies = {
        "phase2_rc_vshape_smooth_brake_material_policy_v1_main_equity_curves.png": "vshape_main_equity_curves.png",
        "phase2_rc_vshape_smooth_brake_material_policy_v1_oos_equity_curves.png": "vshape_oos_equity_curves.png",
        "phase2_rc_vshape_smooth_brake_material_policy_v1_post2022_equity_curves.png": "vshape_post2022_equity_curves.png",
    }
    for src_name, dst_name in copies.items():
        src = VSHAPE / "plots" / src_name
        if src.exists():
            shutil.copyfile(src, FIG_DIR / dst_name)


def plot_combined() -> None:
    daily = _read_csv(COMBINED / "tables/phase2_rc_combined_cash_max_policy_v1_daily_returns.csv")
    panel = _read_csv(COMBINED / "tables/phase2_rc_combined_cash_max_policy_v1_signal_panel.csv")
    daily = daily[daily["date"] >= pd.Timestamp("2017-07-18")].copy()

    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    labels = {
        "combined_max_cash": "Combined max-cash",
        "slow_tail_recomputed": "Slow-tail component",
        "vshape_recomputed": "V-shape component",
        "benchmark_100_r": "100% R",
    }
    for method, label in labels.items():
        g = daily[daily["method"] == method].copy()
        if not g.empty:
            ax.plot(g["date"], _wealth(g["net_return"]), label=label, lw=1.4)
    ax.set_title("Combined max-cash policy: selected-weight comparison")
    ax.set_ylabel("Growth of $1")
    ax.grid(True, alpha=0.25)
    ax.legend(frameon=False)
    _save(fig, "combined_selected_weight_equity_curves.png")

    fig, ax = plt.subplots(figsize=(9.5, 3.4))
    panel = panel[panel["date"] >= pd.Timestamp("2017-07-18")].copy()
    ax.plot(panel["date"], panel["slow_c_weight"], label="Slow-tail cash", lw=1.0)
    ax.plot(panel["date"], panel["vshape_c_weight"], label="V-shape cash", lw=1.0)
    ax.plot(panel["date"], panel["combined_c_weight"], label="Combined cash", lw=1.45, color="black")
    ax.axhline(0.30, color="black", ls="--", lw=0.8, alpha=0.55)
    ax.set_title("Combined max-cash policy: component and final cash weights")
    ax.set_ylabel("Cash weight")
    ax.set_ylim(-0.02, 1.02)
    ax.grid(True, alpha=0.25)
    ax.legend(frameon=False, ncol=3)
    _save(fig, "combined_cash_weights.png")

    oos = _read_csv(
        COMBINED
        / "tables/phase2_rc_combined_cash_max_policy_v1_oos_from_substrategy_oos_weights_daily_returns.csv"
    )
    oos = oos[oos["oos_window"] == "main_oos"].copy()
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    for mode in ["expanding", "rolling"]:
        for method, label in [
            ("combined_oos_max_cash", f"{mode.title()} combined"),
            ("benchmark_100_r", f"{mode.title()} 100% R"),
        ]:
            g = oos[(oos["validation_mode"] == mode) & (oos["method"] == method)].copy()
            if not g.empty:
                ax.plot(g["date"], _wealth(g["net_return"]), label=label, lw=1.3)
    ax.set_title("Combined max-cash policy: OOS weights on main validation window")
    ax.set_ylabel("Growth of $1")
    ax.grid(True, alpha=0.25)
    ax.legend(frameon=False, ncol=2)
    _save(fig, "combined_oos_equity_curves.png")

    post = _read_csv(
        COMBINED
        / "tables/phase2_rc_combined_cash_max_policy_v1_oos_from_substrategy_oos_weights_daily_returns.csv"
    )
    post = post[post["oos_window"] == "post2022_oos"].copy()
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    for mode in ["expanding", "rolling"]:
        for method, label in [
            ("combined_oos_max_cash", f"{mode.title()} combined"),
            ("benchmark_100_r", f"{mode.title()} 100% R"),
        ]:
            g = post[(post["validation_mode"] == mode) & (post["method"] == method)].copy()
            if not g.empty:
                ax.plot(g["date"], _wealth(g["net_return"]), label=label, lw=1.3)
    ax.set_title("Combined max-cash policy: post-2022 OOS weights")
    ax.set_ylabel("Growth of $1")
    ax.grid(True, alpha=0.25)
    ax.legend(frameon=False, ncol=2)
    _save(fig, "combined_post2022_oos_equity_curves.png")


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    plot_slow_tail()
    copy_vshape_plots()
    plot_combined()
    print(f"Wrote figures to {FIG_DIR}")


if __name__ == "__main__":
    main()
