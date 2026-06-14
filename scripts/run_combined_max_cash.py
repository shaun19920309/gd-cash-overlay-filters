#!/usr/bin/env python3
"""Run the max-cash combination layer after both mode outputs exist."""

from __future__ import annotations

import runpy
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "src" / "phase2_cash_filters" / "combined" / "max_cash" / "run.py"

runpy.run_path(str(SCRIPT), run_name="__main__")
