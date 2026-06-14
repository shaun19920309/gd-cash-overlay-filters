#!/usr/bin/env python3
"""Run the V-shape R/C crash-brake filter."""

from __future__ import annotations

import runpy
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "src" / "phase2_cash_filters" / "modes" / "vshape" / "run.py"

runpy.run_path(str(SCRIPT), run_name="__main__")
