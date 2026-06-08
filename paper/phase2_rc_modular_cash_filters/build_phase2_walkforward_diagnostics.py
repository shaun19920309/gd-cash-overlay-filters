from __future__ import annotations

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
PAPER_DIR = Path(__file__).resolve().parent
TABLE_DIR = PAPER_DIR / "tables"

SLOW = ROOT / "data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/tables"
VSHAPE = ROOT / "data/phase2/rc_vshape_smooth_brake_material_policy_v1/tables"
COMBINED = ROOT / "data/phase2/rc_combined_cash_max_policy_v1/tables"


def summarize_selections(module: str, oos_window: str, path: Path) -> list[dict[str, object]]:
    df = pd.read_csv(path, parse_dates=["train_start", "train_end", "test_start", "test_end"])
    rows: list[dict[str, object]] = []
    for label, group in df.groupby("validation_label", sort=False):
        counts = group["selected_config_id"].value_counts()
        top_config = str(counts.index[0])
        rows.append(
            {
                "module": module,
                "oos_window": oos_window,
                "mode": "expanding" if "Expanding" in label else "rolling",
                "n_blocks": int(len(group)),
                "first_test_start": group["test_start"].min().date().isoformat(),
                "last_test_end": group["test_end"].max().date().isoformat(),
                "train_start_min": group["train_start"].min().date().isoformat(),
                "train_start_max": group["train_start"].max().date().isoformat(),
                "train_end_min": group["train_end"].min().date().isoformat(),
                "train_end_max": group["train_end"].max().date().isoformat(),
                "unique_configs": int(group["selected_config_id"].nunique()),
                "top_config": top_config,
                "top_config_blocks": int(counts.iloc[0]),
                "top_config_share": float(counts.iloc[0] / len(group)),
                "median_train_cagr": float(group["train_cagr"].median()),
                "median_train_mdd": float(group["train_max_drawdown"].median()),
                "median_train_turnover": float(group["train_turnover"].median()),
            }
        )
    return rows


def build_selection_diagnostics() -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    rows.extend(
        summarize_selections(
            "slow-tail",
            "main_oos",
            SLOW / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_oos_selections.csv",
        )
    )
    rows.extend(
        summarize_selections(
            "slow-tail",
            "post2022_oos",
            SLOW / "phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_post2022_oos_selections.csv",
        )
    )
    rows.extend(
        summarize_selections(
            "v-shape",
            "main_oos",
            VSHAPE / "phase2_rc_vshape_smooth_brake_material_policy_v1_oos_selections.csv",
        )
    )
    rows.extend(
        summarize_selections(
            "v-shape",
            "post2022_oos",
            VSHAPE / "phase2_rc_vshape_smooth_brake_material_policy_v1_post2022_selections.csv",
        )
    )
    return pd.DataFrame(rows)


def build_combined_oos_matrix() -> pd.DataFrame:
    summary = pd.read_csv(
        COMBINED / "phase2_rc_combined_cash_max_policy_v1_oos_from_substrategy_oos_weights_summary.csv"
    )
    keep_methods = {
        "combined_oos_max_cash": "max-cash",
        "slow_tail_oos_recomputed": "slow-tail",
        "vshape_oos_recomputed": "v-shape",
        "benchmark_100_r": "100% R",
    }
    out = summary[summary["method"].isin(keep_methods)].copy()
    out["method_label"] = out["method"].map(keep_methods)
    return out[
        [
            "oos_window",
            "validation_mode",
            "method_label",
            "start_date",
            "end_date",
            "n_days",
            "cagr",
            "max_drawdown",
            "annual_turnover",
            "avg_cash_weight",
            "max_cash_weight",
            "cagr_diff_vs_100_r",
            "mdd_improvement_vs_100_r",
        ]
    ]


def main() -> None:
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    selection = build_selection_diagnostics()
    selection.to_csv(TABLE_DIR / "phase2_paper_walkforward_selection_diagnostics.csv", index=False)
    combined = build_combined_oos_matrix()
    combined.to_csv(TABLE_DIR / "phase2_paper_combined_oos_complete_matrix.csv", index=False)
    print(f"Wrote walk-forward diagnostics to {TABLE_DIR}")


if __name__ == "__main__":
    main()
