# rc_slow_tail_continuous_material_smooth_reentry_policy_v1

Archived Phase 2 R-C slow-tail cash filter.

Purpose:
- Capture 2022-style slow deterioration / low R-C compensation regimes.
- Not intended to solve fast V-shape crash drawdowns such as 2020.

Policy shape:
- Risky sleeve is independent static G/D equal weight:
  `R_return = 0.5 * G_equal_weight_return + 0.5 * D_equal_weight_return`.
- No Phase 1 dynamic G/D weight, Phase 1 state variable, or Phase 1 weight
  interaction is used in this rerun.
- Continuous softplus main effects and interactions.
- Base state variables use expanding z-score normalization.
- Continuous bad_score historical tail-mean estimate for future 63d R-C.
- Continuous cash_raw from estimated R-C mean, trend, and acceleration.
- Main grid selects score parameters and position parameters, not train windows.
- OOS expanding / rolling validation re-selects the whole parameter set from past data.
- Only hard strategy gate: material_cash_threshold = 30%.
- cash_raw >= 30% enters C immediately.
- cash_raw < 30% starts smooth re-entry to R with eta_exit = 0.25.

Selected config:
- rcstcmr_all_v4_n40_sm21_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25

Key result, 10 bps cost:
- Full sample CAGR: 19.83% versus 16.69% for 100% R.
- Full sample max drawdown: -33.59% versus -33.59% for 100% R.
- Calendar 2022 CAGR: 2.42% versus -17.12% for 100% R.
- Calendar 2022 max drawdown: -13.55% versus -23.78% for 100% R.
- Calendar 2022 drawdown improvement: +10.22 percentage points.
- OOS WF expanding CAGR: 18.81% versus 16.69% for 100% R.
- OOS WF rolling CAGR: 18.36% versus 16.69% for 100% R.
- Post-2022 WF expanding CAGR: 16.22% versus 12.47% for 100% R.
- Post-2022 WF rolling CAGR: 15.42% versus 12.47% for 100% R.

Archived files:
- inputs/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_feature_panel.csv
- reports/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_report.md
- tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_*.csv
- src/phase2_cash_filters/modes/slow_tail/run.py
