#!/usr/bin/env python3
"""Rebuild Phase 2 paper tables and figures."""

from __future__ import annotations

import runpy
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PAPER_DIR = ROOT / "paper" / "phase2_rc_modular_cash_filters"

for script_name in (
    "build_phase2_paper_assets.py",
    "build_phase2_screen_tables.py",
    "build_phase2_start_date_sensitivity.py",
    "build_phase2_walkforward_diagnostics.py",
):
    runpy.run_path(str(PAPER_DIR / script_name), run_name="__main__")
