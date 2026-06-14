# Data Schema

The package expects local input data and writes regenerated outputs under
`data/phase2`.

## Required Input Files

`data/phase2/source_state_panel/inputs/phase2_rc_state_panel.csv`

Required columns include:

```text
date
c_return_rf
cash_yield_ann
cash_yield_change_21d
tnx_change_21d
yield_curve_10y_3m
r_drawdown
vix_percentile_756d
vix_change_21d
hyg_shy_rel_21d
baa_aaa_change_21d
r_trailing_63d
r_trailing_126d
r_vol_63d
```

`data/phase1/smooth_score_policy_v1/inputs/smooth_score_policy_v1_feature_panel.csv`

Required columns:

```text
date
g_return
d_return
```

The scripts recompute:

```text
r_return = 0.5 * g_return + 0.5 * d_return
rc_return = r_return - c_return_rf
```

## Generated Output

Each mode writes:

```text
inputs/
tables/
plots/
reports/
```

These outputs are generated artifacts and are intentionally excluded from the
code package by default.
