# Data Schema

## Core Return Inputs

The package includes the minimal Phase 1 feature panel required to reconstruct the independent risky sleeve:

```text
data/phase1/smooth_score_policy_v1/inputs/smooth_score_policy_v1_feature_panel.csv
```

The Phase 2 risky sleeve is:

```text
R = 0.5 * G + 0.5 * D
```

The scripts merge this return panel into the Phase 2 state panels and compute R-C labels.

## Mode Feature Panels

Mode feature panels are stored in:

```text
data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/inputs/
data/phase2/rc_vshape_smooth_brake_material_policy_v1/inputs/
```

These panels include state variables, expanding z-score components, interaction terms, future R-C labels, and realized return columns used by the strategy code.

## Daily Strategy Outputs

Mode and combined daily outputs include:

```text
date
validation_label or strategy label
r_return
cash_return
r_weight
cash_weight
gross_return
turnover
cost
net_return
```

The exact set of columns differs slightly by mode because each mode keeps its own diagnostics.
