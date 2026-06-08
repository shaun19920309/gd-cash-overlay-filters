# Phase 2 R-C V-Shape Smooth Brake Material Policy v1

Archived on 2026-06-07.

This experiment is a pure second-layer R-C drawdown brake. The risky sleeve is
an independent static G/D equal-weight sleeve:

```text
R_return = 0.5 * G_equal_weight_return + 0.5 * D_equal_weight_return
```

No Phase 1 dynamic G/D weight or Phase 1 state variable is used in this rerun.
Final weights are only:

```text
R_final = R_weight
C_final = 1 - R_weight
```

Core policy design:

```text
brake_score -> brake_z -> cash_raw

cash_raw >= 0.30:
    material brake active
    enter cash immediately toward cash_raw

cash_raw < 0.30:
    exit cash brake
    return to R smoothly
```

Only one policy gate is retained:

```text
material_cash_threshold = 0.30
```

The previous z-score entry, re-entry, and release gates were removed. The
diagnostic `reentry_score` remains in outputs, but it is not a policy gate in
this archived version.

Parameter-selection design:

- Base state variables use expanding z-score normalization.
- The main grid selects score parameters and position parameters.
- OOS expanding / rolling validation re-selects the whole parameter set from
  past data.

Key archived result, 10 bps cost, selected config:

```text
brake_av0.50_lr0.25_lc0.25_cash0.75_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25
```

Main aligned comparison:

- Selected CAGR: 17.32%
- 100% R CAGR: 16.62%
- Selected max drawdown: -23.77%
- 100% R max drawdown: -33.59%
- Average cash weight: 3.65%
- Annual turnover: 532.41%

Event diagnostics:

- 2020 crash: selected -14.66% vs 100% R -33.17%, max cash 74.88%
- 2025 April crash: selected -10.17% vs 100% R -14.40%, max cash 74.32%
- 2022 slow drawdown: no material brake trigger; behaves like 100% R

OOS validation:

- WF expanding CAGR: 15.59%, max drawdown -25.98%
- WF rolling CAGR: 14.88%, max drawdown -26.37%
- 100% R over same OOS window: CAGR 16.09%, max drawdown -33.59%

Important tradeoff:

- The design strongly improves crash-window drawdown.
- It gives up part of the fast recovery because returning to R is smoothed.
- It is useful as a V-shape crash brake, not as a 2022-style slow-regime cash
  filter.

Archived files:

- Report: `reports/phase2_rc_vshape_smooth_brake_material_policy_v1_report.md`
- Selected returns: `tables/phase2_rc_vshape_smooth_brake_material_policy_v1_selected_daily_returns.csv`
- Grid metrics: `tables/phase2_rc_vshape_smooth_brake_material_policy_v1_grid_metrics.csv`
- Event diagnostics: `tables/phase2_rc_vshape_smooth_brake_material_policy_v1_event_diagnostics.csv`
- Script snapshot: `src/phase2_cash_filters/modes/vshape/run.py`
