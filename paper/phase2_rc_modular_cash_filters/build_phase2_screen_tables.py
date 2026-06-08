from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
PAPER_DIR = Path(__file__).resolve().parent
TABLE_DIR = PAPER_DIR / "tables"

SLOW_PANEL = (
    ROOT
    / "data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/inputs/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_feature_panel.csv"
)
VSHAPE_PANEL = (
    ROOT
    / "data/phase2/rc_vshape_smooth_brake_material_policy_v1/inputs/phase2_rc_vshape_smooth_brake_material_policy_v1_feature_panel.csv"
)


def ols_hac(y: np.ndarray, x: np.ndarray, lag: int) -> tuple[float, float, int]:
    mask = np.isfinite(y) & np.isfinite(x)
    y = y[mask].astype(float)
    x = x[mask].astype(float)
    n = int(len(y))
    if n < 30 or np.nanstd(x) == 0:
        return np.nan, np.nan, n

    X = np.column_stack([np.ones(n), x])
    xtx_inv = np.linalg.pinv(X.T @ X)
    beta = xtx_inv @ X.T @ y
    resid = y - X @ beta
    xe = X * resid[:, None]
    s = xe.T @ xe
    max_lag = int(min(max(lag, 0), n - 1))
    for ll in range(1, max_lag + 1):
        weight = 1.0 - ll / (max_lag + 1.0)
        gamma = xe[ll:].T @ xe[:-ll]
        s += weight * (gamma + gamma.T)
    cov = xtx_inv @ s @ xtx_inv
    se = float(np.sqrt(max(cov[1, 1], 0.0)))
    t = float(beta[1] / se) if se > 0 else np.nan
    return float(beta[1]), t, n


def ols_plain_t(y: np.ndarray, x: np.ndarray) -> tuple[float, float, int]:
    mask = np.isfinite(y) & np.isfinite(x)
    y = y[mask].astype(float)
    x = x[mask].astype(float)
    n = int(len(y))
    if n < 12 or np.nanstd(x) == 0:
        return np.nan, np.nan, n
    X = np.column_stack([np.ones(n), x])
    beta = np.linalg.pinv(X.T @ X) @ X.T @ y
    resid = y - X @ beta
    sigma2 = float((resid @ resid) / max(n - 2, 1))
    cov = sigma2 * np.linalg.pinv(X.T @ X)
    se = float(np.sqrt(max(cov[1, 1], 0.0)))
    return float(beta[1]), float(beta[1] / se) if se > 0 else np.nan, n


def screen(
    df: pd.DataFrame,
    variables: list[tuple[str, str, str]],
    horizons: tuple[int, ...],
    prefix: str,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for label, column, role in variables:
        if column not in df.columns:
            continue
        row: dict[str, object] = {"variable": label, "column": column, "role": role}
        x = df[column].to_numpy(dtype=float)
        for horizon in horizons:
            y_col = f"future_rc_return_{horizon}d"
            if y_col not in df.columns:
                continue
            y = df[y_col].to_numpy(dtype=float)
            coef, t_hac, n = ols_hac(y, x, lag=horizon)
            row[f"coef_{horizon}d_pct"] = coef * 100.0 if np.isfinite(coef) else np.nan
            row[f"hac_t_{horizon}d"] = t_hac
            row[f"n_{horizon}d"] = n
            if horizon == 63:
                valid = df[[column, y_col]].replace([np.inf, -np.inf], np.nan).dropna()
                non = valid.iloc[::horizon]
                b_non, t_non, n_non = ols_plain_t(non[y_col].to_numpy(), non[column].to_numpy())
                row["nonoverlap_coef_63d_pct"] = b_non * 100.0 if np.isfinite(b_non) else np.nan
                row["nonoverlap_t_63d"] = t_non
                row["nonoverlap_n_63d"] = n_non
        rows.append(row)
    out = pd.DataFrame(rows)
    out.to_csv(TABLE_DIR / f"{prefix}.csv", index=False, encoding="utf-8-sig")
    return out


def main() -> None:
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    slow = pd.read_csv(SLOW_PANEL, encoding="utf-8-sig")
    vshape = pd.read_csv(VSHAPE_PANEL, encoding="utf-8-sig")

    main_effects = [
        ("Cash yield high", "cash_high_smooth", "cash compensation"),
        ("Cash yield rising", "cash_rising_smooth", "cash compensation"),
        ("Rate headwind", "rate_headwind_smooth", "rate path"),
        ("Curve inversion", "curve_inversion_smooth", "rate path"),
        ("Risky drawdown", "drawdown_smooth", "risk stress"),
        ("High VIX", "high_vix_smooth", "risk stress"),
        ("VIX spike", "vix_spike_smooth", "risk stress"),
        ("Credit risk-off", "credit_riskoff_smooth", "credit stress"),
        ("Credit widening", "credit_widening_smooth", "credit stress"),
        ("R strength", "r_strength_smooth", "risk momentum"),
        ("R underwater", "r_underwater_smooth", "risk stress"),
        ("Low volatility", "low_vol_smooth", "calm regime"),
    ]
    screen(slow, main_effects, (21, 63, 126), "phase2_paper_main_effect_screen")

    slow_interactions = [
        ("Cash rising", "all_v4_cash_rising_smooth_z", "main effect"),
        ("R strength x low vol", "all_v4_r_strength_smooth_x_low_vol_smooth_z", "two-way"),
        ("R strength x low vol x low VIX", "all_v4_r_strength_smooth_x_low_vol_smooth_x_low_vix_smooth_z", "three-way"),
        ("R strength x low VIX", "all_v4_r_strength_smooth_x_low_vix_smooth_z", "two-way"),
        ("Cash high x R strength x low VIX", "all_v4_cash_high_smooth_x_r_strength_smooth_x_low_vix_smooth_z", "three-way"),
        ("Cash high x R strength x low vol", "all_v4_cash_high_smooth_x_r_strength_smooth_x_low_vol_smooth_z", "three-way"),
        ("Rate headwind", "all_v4_rate_headwind_smooth_z", "main effect"),
        ("Rate headwind x VIX spike", "all_v4_rate_headwind_smooth_x_vix_spike_smooth_z", "two-way"),
        ("Rate headwind x credit risk-off", "all_v4_rate_headwind_smooth_x_credit_riskoff_smooth_z", "two-way"),
        ("Rate headwind x R underwater", "all_v4_rate_headwind_smooth_x_r_underwater_smooth_z", "two-way"),
        ("Drawdown x rate headwind x credit risk-off", "all_v4_drawdown_smooth_x_rate_headwind_smooth_x_credit_riskoff_smooth_z", "three-way"),
        ("All-v4 bad score", "bad_score_all_v4", "aggregate score"),
    ]
    screen(slow, slow_interactions, (21, 63, 126), "phase2_paper_slow_tail_component_screen")

    vshape_components = [
        ("VIX level", "brake_vix_level", "brake main"),
        ("VIX spike", "brake_vix_spike", "brake main"),
        ("Rate panic", "brake_rate_panic", "brake interaction"),
        ("Credit panic", "brake_credit_panic", "brake interaction"),
        ("Reentry oversold", "reentry_oversold", "reentry diagnostic"),
        ("Reentry relief", "reentry_relief", "reentry diagnostic"),
    ]
    screen(vshape, vshape_components, (21, 63), "phase2_paper_vshape_component_screen")
    print(f"Wrote screening tables to {TABLE_DIR}")


if __name__ == "__main__":
    main()
