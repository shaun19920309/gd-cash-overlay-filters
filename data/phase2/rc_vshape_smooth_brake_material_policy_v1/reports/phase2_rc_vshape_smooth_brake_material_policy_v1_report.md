# Phase 2 R-C V-Shape Smooth Brake Material Policy v1

## 1. Direct conclusion

- Selected config: `brake_av0.50_lr0.50_lc0.25_cash1.00_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25`.
- Main aligned CAGR `16.77%` vs 100% R `16.15%`; delta `+0.62pp`.
- Main aligned max drawdown `-24.24%` vs 100% R `-29.62%`; improvement `+5.38pp`.
- Main aligned Calmar `0.69` vs 100% R `0.55`.
- Average cash weight `5.48%`, annual turnover `690.25%`.
- Verdict lens: this branch is evaluated as a drawdown brake. CAGR is a guardrail, not the sole acceptance criterion.

## 2. Policy definition

```text
R_return     = 0.5 * G_equal_weight_return + 0.5 * D_equal_weight_return

brake_score  = VIX level/spike core
             + rate panic interactions
             + credit/vol panic interaction

brake_z = expanding_z(brake_score)

cash_raw = max_cash_tilt
         * sigmoid(brake_z / tau_brake) ^ cash_convexity

if cash_raw >= material_cash_threshold:
    material brake is active
    immediately move R -> C toward cash_raw

if cash_raw < material_cash_threshold:
    smoothly move C -> R

cash_weight_t = (1-eta) * cash_weight_{t-1} + eta * target_cash

reentry_score is kept as a diagnostic, not a policy gate in this material version.

R_final = R_weight
C_final = 1 - R_weight
```

## 3. Parameter grid

- Total configs: `216`.
- Base state variables use expanding z-score normalization.
- The main grid selects score parameters (`alpha_vix`, `lambda_rate`, `lambda_credit`) and position-mapping parameters (`max_cash_tilt`, `tau_brake`, `cash_convexity`).
- No Phase 1 dynamic G/D weight or Phase 1 state variable is used in this rerun.
- Selection score prioritizes MDD improvement, crash-window loss reduction, Calmar, CAGR guardrail, recovery participation, low turnover, and low cash usage.

### 3.1 Top 10 configs

| config_id | alpha_vix | lambda_rate | lambda_credit | max_cash_tilt | tau_brake | cash_convexity | material_cash_threshold | cagr | max_drawdown | calmar | avg_cash_weight | annual_turnover | mdd_improvement_vs_100r | selection_score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| brake_av0.50_lr0.50_lc0.25_cash1.00_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25 | 0.50 | 0.50 | 0.25 | 100.00% | 1.00 | 5.00 | 0.30 | 16.77% | -24.24% | 0.69 | 5.48% | 690.25% | 5.38% | 0.78 |
| brake_av0.50_lr0.25_lc0.25_cash0.75_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25 | 0.50 | 0.25 | 0.25 | 75.00% | 1.00 | 5.00 | 0.30 | 16.64% | -24.24% | 0.69 | 4.02% | 538.92% | 5.38% | 0.76 |
| brake_av0.67_lr0.50_lc0.25_cash1.00_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25 | 0.67 | 0.50 | 0.25 | 100.00% | 1.00 | 5.00 | 0.30 | 16.94% | -24.24% | 0.70 | 5.52% | 666.53% | 5.38% | 0.76 |
| brake_av0.50_lr0.25_lc0.25_cash0.50_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25 | 0.50 | 0.25 | 0.25 | 50.00% | 1.00 | 5.00 | 0.30 | 17.17% | -24.24% | 0.71 | 1.66% | 218.51% | 5.38% | 0.75 |
| brake_av0.67_lr0.25_lc0.25_cash0.50_tau1.00_pow4.0_mat0.30_ee1.00_ex0.25 | 0.67 | 0.25 | 0.25 | 50.00% | 1.00 | 4.00 | 0.30 | 17.11% | -24.24% | 0.71 | 2.04% | 263.30% | 5.38% | 0.75 |
| brake_av0.67_lr0.50_lc0.25_cash0.75_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25 | 0.67 | 0.50 | 0.25 | 75.00% | 1.00 | 5.00 | 0.30 | 17.09% | -24.24% | 0.71 | 3.51% | 423.12% | 5.38% | 0.75 |
| brake_av0.50_lr0.50_lc0.25_cash0.75_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25 | 0.50 | 0.50 | 0.25 | 75.00% | 1.00 | 5.00 | 0.30 | 17.09% | -24.24% | 0.70 | 3.59% | 449.64% | 5.38% | 0.74 |
| brake_av0.50_lr0.50_lc0.25_cash0.75_tau1.00_pow4.0_mat0.30_ee1.00_ex0.25 | 0.50 | 0.50 | 0.25 | 75.00% | 1.00 | 4.00 | 0.30 | 16.60% | -24.24% | 0.68 | 4.46% | 566.98% | 5.38% | 0.74 |
| brake_av0.67_lr0.50_lc0.25_cash0.50_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25 | 0.67 | 0.50 | 0.25 | 50.00% | 1.00 | 5.00 | 0.30 | 17.14% | -24.24% | 0.71 | 1.51% | 168.67% | 5.38% | 0.74 |
| brake_av0.50_lr0.50_lc0.25_cash0.75_tau0.75_pow5.0_mat0.30_ee1.00_ex0.25 | 0.50 | 0.50 | 0.25 | 75.00% | 0.75 | 5.00 | 0.30 | 16.33% | -24.24% | 0.67 | 5.37% | 679.10% | 5.38% | 0.74 |

## 4. Main aligned comparison

| display_name | start_date | end_date | n_days | cagr | ann_vol | sharpe | max_drawdown | calmar | annual_turnover | avg_cash_weight | final_wealth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V-Shape Smooth Brake Material Selected | 2018-06-18 | 2026-04-30 | 1978.00 | 16.77% | 15.15% | 1.10 | -24.24% | 0.69 | 690.25% | 5.48% | 3.38 |
| 100% R | 2018-06-18 | 2026-04-30 | 1978.00 | 16.15% | 18.84% | 0.89 | -29.62% | 0.55 | 0.00% | 0.00% | 3.24 |
| 75/25 R-C | 2018-06-18 | 2026-04-30 | 1978.00 | 13.04% | 14.13% | 0.94 | -22.71% | 0.57 | 0.00% | 25.00% | 2.62 |
| 50/50 R-C | 2018-06-18 | 2026-04-30 | 1978.00 | 9.77% | 9.42% | 1.04 | -15.42% | 0.63 | 0.00% | 50.00% | 2.08 |
| 100% C | 2018-06-18 | 2026-04-30 | 1978.00 | 2.82% | 0.13% | 21.15 | 0.00% |  | 0.00% | 100.00% | 1.24 |

### 4.1 Incremental comparison

| comparison | annualized_excess_return | tracking_error | information_ratio | max_dd_diff | turnover_diff |
| --- | --- | --- | --- | --- | --- |
| Selected - 100% R | -0.09% | 9.75% | -0.01 | 5.38% | 690.25% |
| Selected - 75/25 R-C | 3.40% | 7.88% | 0.43 | -1.53% | 690.25% |
| Selected - 50/50 R-C | 6.89% | 8.58% | 0.80 | -8.82% | 690.25% |
| Selected - 100% C | 13.88% | 15.15% | 0.92 | -24.24% | 690.25% |

## 5. Event diagnostics

| event_group | event | strategy_cum_return | r_cum_return | cash_cum_return | excess_vs_100r | avg_r_weight | avg_cash_weight | max_cash_weight |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| crash | covid_2020 | -7.32% | -29.12% | 0.24% | 21.80% | 20.89% | 79.11% | 99.89% |
| crash | apr_2025 | -7.89% | -13.15% | 0.22% | 5.26% | 74.34% | 25.66% | 98.32% |
| crash | slow_2022 | -11.07% | -11.07% | 0.22% | 0.00% | 100.00% | 0.00% | 0.00% |
| recovery | covid_2020_recovery | 17.58% | 27.26% | 0.07% | -9.68% | 83.61% | 16.39% | 87.34% |
| recovery | apr_2025_recovery | 3.43% | 8.85% | 0.32% | -5.42% | 47.68% | 52.32% | 98.32% |

## 6. Cost sensitivity

| cost_bps | cagr | sharpe | max_drawdown | calmar | annual_turnover | final_wealth |
| --- | --- | --- | --- | --- | --- | --- |
| 0.00 | 17.58% | 1.15 | -24.24% | 0.73 | 690.25% | 3.57 |
| 5.00 | 17.18% | 1.12 | -24.24% | 0.71 | 690.25% | 3.47 |
| 10.00 | 16.77% | 1.10 | -24.24% | 0.69 | 690.25% | 3.38 |
| 20.00 | 15.97% | 1.05 | -24.24% | 0.66 | 690.25% | 3.20 |

## 7. OOS validation

Each test block re-selects the full parameter set from past data only. `WF Expanding` uses all past data; `WF Rolling` uses the most recent 756 trading days.

| validation_label | start_date | end_date | n_days | cagr | sharpe | max_drawdown | calmar | annual_turnover | avg_cash_weight | final_wealth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WF Expanding | 2019-07-01 | 2026-04-30 | 1718.00 | 16.79% | 1.07 | -25.62% | 0.66 | 566.34% | 4.71% | 2.88 |
| WF Rolling | 2019-07-01 | 2026-04-30 | 1718.00 | 16.33% | 1.05 | -24.24% | 0.67 | 711.82% | 6.39% | 2.80 |
| 100% R | 2019-07-01 | 2026-04-30 | 1718.00 | 17.42% | 0.93 | -29.62% | 0.59 | 0.00% | 0.00% | 2.99 |
| 50/50 R-C | 2019-07-01 | 2026-04-30 | 1718.00 | 10.41% | 1.08 | -15.42% | 0.68 | 0.00% | 50.00% | 1.96 |
| 100% C | 2019-07-01 | 2026-04-30 | 1718.00 | 2.86% | 20.02 | 0.00% |  | 0.00% | 100.00% | 1.21 |

## 8. Post-2022 validation

| validation_label | start_date | end_date | n_days | cagr | sharpe | max_drawdown | calmar | annual_turnover | avg_cash_weight | final_wealth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WF Expanding | 2022-01-03 | 2026-04-30 | 1085.00 | 9.80% | 0.67 | -25.59% | 0.38 | 319.44% | 2.29% | 1.50 |
| WF Rolling | 2022-01-03 | 2026-04-30 | 1085.00 | 8.71% | 0.62 | -24.22% | 0.36 | 556.20% | 5.06% | 1.43 |
| 100% R | 2022-01-03 | 2026-04-30 | 1085.00 | 11.63% | 0.74 | -24.22% | 0.48 | 0.00% | 0.00% | 1.61 |
| 50/50 R-C | 2022-01-03 | 2026-04-30 | 1085.00 | 8.19% | 0.97 | -12.24% | 0.67 | 0.00% | 50.00% | 1.40 |
| 100% C | 2022-01-03 | 2026-04-30 | 1085.00 | 4.11% | 35.67 | 0.00% |  | 0.00% | 100.00% | 1.19 |

## 9. Score diagnostics

| score | bucket | n | mean_future_rc_21d | mean_future_rc_63d | win_rate_63d |
| --- | --- | --- | --- | --- | --- |
| brake_z | Q1 | 384.00 | 0.88% | 2.31% | 66.93% |
| brake_z | Q2 | 383.00 | 0.80% | 2.48% | 72.32% |
| brake_z | Q3 | 383.00 | 0.97% | 3.14% | 74.93% |
| brake_z | Q4 | 383.00 | 1.46% | 4.02% | 77.28% |
| brake_z | Q5 | 383.00 | 1.52% | 4.26% | 72.32% |
| reentry_z | Q1 | 385.00 | 0.87% | 3.32% | 76.62% |
| reentry_z | Q2 | 385.00 | 1.62% | 3.52% | 77.66% |
| reentry_z | Q3 | 385.00 | 0.78% | 3.11% | 72.73% |
| reentry_z | Q4 | 385.00 | 0.38% | 2.03% | 63.64% |
| reentry_z | Q5 | 385.00 | 1.96% | 4.24% | 73.77% |

## 10. Yearly performance

| display_name | year | cagr | sharpe | max_drawdown | annual_turnover | avg_cash_weight |
| --- | --- | --- | --- | --- | --- | --- |
| 100% R | 2018.00 | -8.20% | -0.41 | -19.04% | 0.00% | 0.00% |
| 100% R | 2019.00 | 32.58% | 2.20 | -8.08% | 0.00% | 0.00% |
| 100% R | 2020.00 | 30.65% | 0.99 | -29.62% | 0.00% | 0.00% |
| 100% R | 2021.00 | 27.32% | 1.93 | -5.53% | 0.00% | 0.00% |
| 100% R | 2022.00 | -18.50% | -0.74 | -24.22% | 0.00% | 0.00% |
| 100% R | 2023.00 | 28.57% | 2.01 | -9.44% | 0.00% | 0.00% |
| 100% R | 2024.00 | 20.09% | 1.57 | -8.17% | 0.00% | 0.00% |
| 100% R | 2025.00 | 16.20% | 0.94 | -17.68% | 0.00% | 0.00% |
| 100% R | 2026.00 | 34.34% | 2.48 | -6.56% | 0.00% | 0.00% |
| V-Shape Smooth Brake Material Selected | 2018.00 | -13.78% | -1.23 | -13.67% | 2610.50% | 22.82% |
| V-Shape Smooth Brake Material Selected | 2019.00 | 26.34% | 2.03 | -7.81% | 649.40% | 3.66% |
| V-Shape Smooth Brake Material Selected | 2020.00 | 51.98% | 2.24 | -9.65% | 745.60% | 10.46% |
| V-Shape Smooth Brake Material Selected | 2021.00 | 25.88% | 1.87 | -5.53% | 174.53% | 0.81% |
| V-Shape Smooth Brake Material Selected | 2022.00 | -18.50% | -0.74 | -24.21% | 0.38% | 0.00% |
| V-Shape Smooth Brake Material Selected | 2023.00 | 28.57% | 2.01 | -9.44% | 0.00% | 0.00% |
| V-Shape Smooth Brake Material Selected | 2024.00 | 15.64% | 1.34 | -7.21% | 917.67% | 4.53% |
| V-Shape Smooth Brake Material Selected | 2025.00 | 14.06% | 1.17 | -12.99% | 1129.01% | 8.89% |
| V-Shape Smooth Brake Material Selected | 2026.00 | 32.51% | 2.56 | -6.17% | 1224.72% | 7.27% |

## 11. Output files

- Feature panel: `data/phase2/rc_vshape_smooth_brake_material_policy_v1/inputs/phase2_rc_vshape_smooth_brake_material_policy_v1_feature_panel.csv`
- Config grid: `data/phase2/rc_vshape_smooth_brake_material_policy_v1/tables/phase2_rc_vshape_smooth_brake_material_policy_v1_config_grid.csv`
- Grid metrics: `data/phase2/rc_vshape_smooth_brake_material_policy_v1/tables/phase2_rc_vshape_smooth_brake_material_policy_v1_grid_metrics.csv`
- Selected daily returns and weights: `data/phase2/rc_vshape_smooth_brake_material_policy_v1/tables/phase2_rc_vshape_smooth_brake_material_policy_v1_selected_daily_returns.csv`
- Main comparison: `data/phase2/rc_vshape_smooth_brake_material_policy_v1/tables/phase2_rc_vshape_smooth_brake_material_policy_v1_selected_summary.csv`
- Event diagnostics: `data/phase2/rc_vshape_smooth_brake_material_policy_v1/tables/phase2_rc_vshape_smooth_brake_material_policy_v1_event_diagnostics.csv`
- OOS summary: `data/phase2/rc_vshape_smooth_brake_material_policy_v1/tables/phase2_rc_vshape_smooth_brake_material_policy_v1_oos_summary.csv`
- Post-2022 summary: `data/phase2/rc_vshape_smooth_brake_material_policy_v1/tables/phase2_rc_vshape_smooth_brake_material_policy_v1_post2022_summary.csv`
