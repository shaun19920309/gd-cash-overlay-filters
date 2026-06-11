"""Risk-sleeve return loaders for cash-overlay experiments."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def load_qqq_schd_divo_risk_sleeve(root: Path) -> pd.DataFrame:
    """Load the QQQ/SCHD/DIVO experiment sleeve.

    The experiment defines G as QQQ and D as an equal-weight SCHD/DIVO basket.
    R remains the same top-level 50/50 G/D sleeve used by the policy code.
    """
    path = root / "data" / "risk_sleeves" / "qqq_schd_divo_daily_returns.csv"
    if not path.exists():
        raise FileNotFoundError(f"Missing risk-sleeve return file: {path}")

    data = pd.read_csv(path, encoding="utf-8-sig", parse_dates=["date"])
    required = {"date", "qqq_return", "schd_return", "divo_return", "g_return", "d_return", "r_return"}
    missing = sorted(required.difference(data.columns))
    if missing:
        raise ValueError(f"Risk-sleeve return file is missing columns: {missing}")

    return data.sort_values("date").drop_duplicates("date", keep="last").reset_index(drop=True)
