# Architecture

The method is implemented as a modular R/C allocation stack.

## Layer 1: Independent Mode Engines

Each mode owns its feature construction, parameter grid, walk-forward selection, backtest, diagnostics, and report output.

Current modes:

- `slow_tail`: slow deterioration and low-compensation cash filter.
- `vshape`: fast crash-brake and re-entry filter.

Mode engines write their artifacts under:

```text
data/phase2/<mode_name>/
  inputs/
  tables/
  plots/
  reports/
```

The expected selected daily table includes at least `date`, `r_weight`, `cash_weight`, `r_return`, `cash_return`, and a strategy return column.

## Layer 2: Combination Engines

Combination engines consume mode-level outputs.  They should not rescreen variables, rebuild mode scores, or modify mode parameters.

The current `max_cash` combiner implements:

```text
combined_cash_weight = max(slow_tail_cash_weight, vshape_cash_weight)
combined_r_weight = min(slow_tail_r_weight, vshape_r_weight)
```

This means a defensive mode can only increase cash relative to another mode, and recovery is governed by the more conservative remaining cash allocation.

## Layer 3: Diagnostics Artifacts

Mode and combination engines write diagnostics under `data/phase2/<module>/reports` and `data/phase2/<module>/tables`.  These artifacts are kept separate from strategy engines so downstream analysis can inspect results without changing backtest logic.
