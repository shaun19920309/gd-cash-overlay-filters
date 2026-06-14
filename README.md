# G/D Cash Overlay Filters

This repository packages the code for a modular cash-overlay study on a
two-layer allocation problem:

```text
R = 50% G + 50% D
C = interest-bearing cash
Decision = allocate between R and C
```

The risky sleeve is independent of any dynamic G/D allocator. In the current
version, G and D returns are read from the supplied Phase 1 feature panel and
combined as a static equal sleeve:

```text
r_return = 0.5 * g_return + 0.5 * d_return
```

The repository is intentionally code-first. Paper artifacts, PDFs, and large
generated result tables are excluded from the GitHub package.

## Layout

```text
src/phase2_cash_filters/
  modes/
    slow_tail/       # slow compensation/tail cash filter
    vshape/          # fast V-shape crash-brake filter
  combined/
    max_cash/        # max-cash combination layer

scripts/
  run_slow_tail.py
  run_vshape.py
  run_combined_max_cash.py

docs/
  ARCHITECTURE.md
  DATA_SCHEMA.md
  EXTENDING_MODES.md
```

## Required Inputs

Place the two input tables below before running the scripts:

```text
data/phase2/source_state_panel/inputs/phase2_rc_state_panel.csv
data/phase1/smooth_score_policy_v1/inputs/smooth_score_policy_v1_feature_panel.csv
```

The first file contains the R-C state variables. The second file supplies
`g_return` and `d_return`; the scripts build the independent risky sleeve from
those two columns.

## Methods

The project has two independent cash filters and one fixed combination layer.

- `slow_tail`: a direct slow-tail compensation brake. It uses continuous
  expanding-standardized compensation, rate-headwind, risk-premium compression,
  and rate-path stress components. The score is mapped into a continuous cash
  target, with a material-cash activation threshold at 30%.
- `vshape`: a fast crash-brake mode. It uses continuous VIX, rate, credit, and
  drawdown/re-entry components to detect sudden risk shocks and release cash
  as stress normalizes.
- `combined/max_cash`: a no-fit aggregation layer. It takes the larger cash
  weight requested by the two filters on each common trading day.

Both filters use expanding state construction and walk-forward parameter
selection. The selection score ranks configurations by CAGR improvement,
drawdown improvement, Calmar, Sharpe, lower turnover, and lower average cash
usage.

## Result Snapshot

Current selected-weight common-window results, net of a 10 bps one-way R/C
turnover cost convention:

| Method | Window | CAGR | Max drawdown | Avg cash | Max cash |
| --- | --- | ---: | ---: | ---: | ---: |
| 100% R | 2017-07-19 to 2026-04-30 | 16.62% | -33.59% | 0.00% | 0.00% |
| Slow-tail recomputed | 2017-07-19 to 2026-04-30 | 17.63% | -33.59% | 1.96% | 48.33% |
| V-shape recomputed | 2017-07-19 to 2026-04-30 | 17.63% | -23.77% | 3.65% | 74.88% |
| Combined max-cash | 2017-07-19 to 2026-04-30 | 18.83% | -18.05% | 5.56% | 74.88% |

Main walk-forward OOS combination:

| Mode | Window | CAGR | Max drawdown | CAGR diff vs 100% R | MDD improvement |
| --- | --- | ---: | ---: | ---: | ---: |
| Expanding | 2019-07-01 to 2026-04-30 | 19.35% | -22.05% | +1.76pp | +11.53pp |
| Rolling | 2019-07-01 to 2026-04-30 | 18.50% | -22.05% | +0.90pp | +11.53pp |

## Reproduce

Create an environment and install dependencies:

```bash
python -m pip install -r requirements.txt
```

Run the two independent modes:

```bash
python scripts/run_slow_tail.py
python scripts/run_vshape.py
```

Run the combination layer after both mode outputs exist:

```bash
python scripts/run_combined_max_cash.py
```

Outputs are written under:

```text
data/phase2/rc_direct_slow_tail_compensation_brake_etf_v1/
data/phase2/rc_vshape_smooth_brake_material_policy_v1/
data/phase2/rc_direct_slow_tail_vshape_combined_cash_max_etf_v1/
```

Generated outputs are reproducible artifacts, not source files.

## Research Use

This is empirical research code. It is not investment advice. Results depend on
data definitions, transaction costs, walk-forward windows, state construction,
and sample period choices.
