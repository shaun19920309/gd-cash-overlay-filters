# Phase 2 R-C V-Shape Smooth Brake Material Policy v1

## 1. Direct conclusion

- Selected config: `brake_av0.50_lr0.25_lc0.25_cash0.75_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25`.
- Main aligned CAGR `17.32%` vs 100% R `16.62%`; delta `+0.70pp`.
- Main aligned max drawdown `-23.77%` vs 100% R `-33.59%`; improvement `+9.81pp`.
- Main aligned Calmar `0.73` vs 100% R `0.49`.
- Average cash weight `3.65%`, annual turnover `532.41%`.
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
| brake_av0.50_lr0.25_lc0.25_cash0.75_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25 | 0.50 | 0.25 | 0.25 | 75.00% | 1.00 | 5.00 | 0.30 | 17.32% | -23.77% | 0.73 | 3.65% | 532.41% | 9.81% | 0.77 |
| brake_av0.50_lr0.50_lc0.25_cash1.00_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25 | 0.50 | 0.50 | 0.25 | 100.00% | 1.00 | 5.00 | 0.30 | 17.07% | -23.77% | 0.72 | 5.24% | 715.48% | 9.81% | 0.76 |
| brake_av0.50_lr0.50_lc0.25_cash0.75_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25 | 0.50 | 0.50 | 0.25 | 75.00% | 1.00 | 5.00 | 0.30 | 17.44% | -23.78% | 0.73 | 3.44% | 474.17% | 9.81% | 0.76 |
| brake_av0.67_lr0.25_lc0.25_cash0.75_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25 | 0.67 | 0.25 | 0.25 | 75.00% | 1.00 | 5.00 | 0.30 | 17.64% | -23.78% | 0.74 | 3.39% | 474.94% | 9.81% | 0.76 |
| brake_av0.50_lr0.25_lc0.25_cash0.50_tau1.00_pow4.0_mat0.30_ee1.00_ex0.25 | 0.50 | 0.25 | 0.25 | 50.00% | 1.00 | 4.00 | 0.30 | 17.67% | -23.78% | 0.74 | 1.97% | 295.21% | 9.81% | 0.75 |
| brake_av0.50_lr0.25_lc0.25_cash0.50_tau0.75_pow5.0_mat0.30_ee1.00_ex0.25 | 0.50 | 0.25 | 0.25 | 50.00% | 0.75 | 5.00 | 0.30 | 17.29% | -23.77% | 0.73 | 2.78% | 398.76% | 9.81% | 0.75 |
| brake_av0.67_lr0.50_lc0.25_cash0.75_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25 | 0.67 | 0.50 | 0.25 | 75.00% | 1.00 | 5.00 | 0.30 | 17.57% | -23.78% | 0.74 | 3.14% | 415.67% | 9.81% | 0.74 |
| brake_av0.50_lr0.25_lc0.25_cash0.50_tau1.00_pow3.0_mat0.30_ee1.00_ex0.25 | 0.50 | 0.25 | 0.25 | 50.00% | 1.00 | 3.00 | 0.30 | 17.27% | -23.77% | 0.73 | 2.68% | 385.80% | 9.81% | 0.74 |
| brake_av0.67_lr0.50_lc0.25_cash1.00_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25 | 0.67 | 0.50 | 0.25 | 100.00% | 1.00 | 5.00 | 0.30 | 17.20% | -23.78% | 0.72 | 5.03% | 657.55% | 9.81% | 0.74 |
| brake_av0.50_lr0.25_lc0.25_cash0.50_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25 | 0.50 | 0.25 | 0.25 | 50.00% | 1.00 | 5.00 | 0.30 | 17.75% | -23.78% | 0.75 | 1.58% | 229.76% | 9.81% | 0.74 |

## 4. Main aligned comparison

| display_name | start_date | end_date | n_days | cagr | ann_vol | sharpe | max_drawdown | calmar | annual_turnover | avg_cash_weight | final_wealth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| V-Shape Smooth Brake Material Selected | 2017-07-19 | 2026-04-30 | 2208.00 | 17.32% | 16.24% | 1.07 | -23.77% | 0.73 | 532.41% | 3.65% | 4.05 |
| 100% R | 2017-07-19 | 2026-04-30 | 2208.00 | 16.62% | 19.42% | 0.89 | -33.59% | 0.49 | 0.00% | 0.00% | 3.85 |
| 75/25 R-C | 2017-07-19 | 2026-04-30 | 2208.00 | 13.36% | 14.56% | 0.93 | -25.94% | 0.52 | 0.00% | 25.00% | 3.00 |
| 50/50 R-C | 2017-07-19 | 2026-04-30 | 2208.00 | 9.94% | 9.71% | 1.02 | -17.76% | 0.56 | 0.00% | 50.00% | 2.29 |
| 100% C | 2017-07-19 | 2026-04-30 | 2208.00 | 2.66% | 0.13% | 20.11 | 0.00% |  | 0.00% | 100.00% | 1.26 |

### 4.1 Incremental comparison

| comparison | annualized_excess_return | tracking_error | information_ratio | max_dd_diff | turnover_diff |
| --- | --- | --- | --- | --- | --- |
| Selected - 100% R | 0.03% | 7.35% | 0.00 | 9.81% | 532.41% |
| Selected - 75/25 R-C | 3.69% | 5.98% | 0.62 | 2.17% | 532.41% |
| Selected - 50/50 R-C | 7.35% | 8.04% | 0.91 | -6.02% | 532.41% |
| Selected - 100% C | 14.67% | 16.24% | 0.90 | -23.77% | 532.41% |

## 5. Event diagnostics

| event_group | event | strategy_cum_return | r_cum_return | cash_cum_return | excess_vs_100r | avg_r_weight | avg_cash_weight | max_cash_weight |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| crash | covid_2020 | -14.66% | -33.17% | 0.24% | 18.50% | 41.36% | 58.64% | 74.88% |
| crash | apr_2025 | -10.17% | -14.40% | 0.22% | 4.23% | 80.67% | 19.33% | 74.32% |
| crash | slow_2022 | -12.43% | -12.43% | 0.22% | 0.00% | 100.00% | 0.00% | 0.00% |
| recovery | covid_2020_recovery | 19.75% | 27.21% | 0.07% | -7.46% | 87.50% | 12.50% | 67.54% |
| recovery | apr_2025_recovery | 5.49% | 9.90% | 0.32% | -4.41% | 58.09% | 41.91% | 74.54% |

## 6. Cost sensitivity

| cost_bps | cagr | sharpe | max_drawdown | calmar | annual_turnover | final_wealth |
| --- | --- | --- | --- | --- | --- | --- |
| 0.00 | 17.94% | 1.10 | -23.77% | 0.75 | 532.41% | 4.25 |
| 5.00 | 17.63% | 1.08 | -23.77% | 0.74 | 532.41% | 4.15 |
| 10.00 | 17.32% | 1.07 | -23.77% | 0.73 | 532.41% | 4.05 |
| 20.00 | 16.69% | 1.03 | -23.78% | 0.70 | 532.41% | 3.87 |

## 7. OOS validation

Each test block re-selects the full parameter set from past data only. `WF Expanding` uses all past data; `WF Rolling` uses the most recent 756 trading days.

| validation_label | start_date | end_date | n_days | cagr | sharpe | max_drawdown | calmar | annual_turnover | avg_cash_weight | final_wealth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WF Expanding | 2018-09-27 | 2026-04-30 | 1907.00 | 15.59% | 0.93 | -25.98% | 0.60 | 513.18% | 3.92% | 2.99 |
| WF Rolling | 2018-09-27 | 2026-04-30 | 1907.00 | 14.88% | 0.89 | -26.37% | 0.56 | 585.82% | 4.65% | 2.86 |
| 100% R | 2018-09-27 | 2026-04-30 | 1907.00 | 16.09% | 0.84 | -33.59% | 0.48 | 0.00% | 0.00% | 3.09 |
| 50/50 R-C | 2018-09-27 | 2026-04-30 | 1907.00 | 9.83% | 0.97 | -17.76% | 0.55 | 0.00% | 50.00% | 2.03 |
| 100% C | 2018-09-27 | 2026-04-30 | 1907.00 | 2.83% | 20.85 | 0.00% |  | 0.00% | 100.00% | 1.24 |

## 8. Post-2022 validation

| validation_label | start_date | end_date | n_days | cagr | sharpe | max_drawdown | calmar | annual_turnover | avg_cash_weight | final_wealth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WF Expanding | 2022-01-03 | 2026-04-30 | 1085.00 | 10.32% | 0.67 | -25.97% | 0.40 | 521.66% | 3.15% | 1.53 |
| WF Rolling | 2022-01-03 | 2026-04-30 | 1085.00 | 8.35% | 0.57 | -26.36% | 0.32 | 661.05% | 4.67% | 1.41 |
| 100% R | 2022-01-03 | 2026-04-30 | 1085.00 | 12.47% | 0.74 | -23.78% | 0.52 | 0.00% | 0.00% | 1.66 |
| 50/50 R-C | 2022-01-03 | 2026-04-30 | 1085.00 | 8.65% | 0.96 | -12.00% | 0.72 | 0.00% | 50.00% | 1.43 |
| 100% C | 2022-01-03 | 2026-04-30 | 1085.00 | 4.11% | 35.67 | 0.00% |  | 0.00% | 100.00% | 1.19 |

## 9. Score diagnostics

| score | bucket | n | mean_future_rc_21d | mean_future_rc_63d | win_rate_63d |
| --- | --- | --- | --- | --- | --- |
| brake_z | Q1 | 430.00 | 0.91% | 2.31% | 68.37% |
| brake_z | Q2 | 429.00 | 0.85% | 2.69% | 75.06% |
| brake_z | Q3 | 429.00 | 1.06% | 2.80% | 71.33% |
| brake_z | Q4 | 429.00 | 1.36% | 5.04% | 80.89% |
| brake_z | Q5 | 429.00 | 1.66% | 4.19% | 71.33% |
| reentry_z | Q1 | 431.00 | 1.23% | 4.46% | 81.67% |
| reentry_z | Q2 | 430.00 | 1.54% | 2.79% | 72.09% |
| reentry_z | Q3 | 430.00 | 0.67% | 2.25% | 68.37% |
| reentry_z | Q4 | 430.00 | 0.53% | 1.96% | 64.42% |
| reentry_z | Q5 | 430.00 | 1.87% | 5.58% | 80.70% |

## 10. Yearly performance

| display_name | year | cagr | sharpe | max_drawdown | annual_turnover | avg_cash_weight |
| --- | --- | --- | --- | --- | --- | --- |
| 100% R | 2017.00 | 27.03% | 3.35 | -2.08% | 0.00% | 0.00% |
| 100% R | 2018.00 | -3.03% | -0.08 | -19.71% | 0.00% | 0.00% |
| 100% R | 2019.00 | 32.90% | 2.19 | -8.03% | 0.00% | 0.00% |
| 100% R | 2020.00 | 23.71% | 0.79 | -33.59% | 0.00% | 0.00% |
| 100% R | 2021.00 | 31.04% | 2.08 | -4.92% | 0.00% | 0.00% |
| 100% R | 2022.00 | -17.12% | -0.62 | -23.78% | 0.00% | 0.00% |
| 100% R | 2023.00 | 28.40% | 1.93 | -9.73% | 0.00% | 0.00% |
| 100% R | 2024.00 | 22.51% | 1.60 | -8.88% | 0.00% | 0.00% |
| 100% R | 2025.00 | 17.46% | 0.94 | -19.66% | 0.00% | 0.00% |
| 100% R | 2026.00 | 28.88% | 1.91 | -7.95% | 0.00% | 0.00% |
| V-Shape Smooth Brake Material Selected | 2017.00 | 23.08% | 3.51 | -1.88% | 1077.24% | 5.59% |
| V-Shape Smooth Brake Material Selected | 2018.00 | -2.96% | -0.13 | -17.00% | 1303.28% | 7.68% |
| V-Shape Smooth Brake Material Selected | 2019.00 | 32.32% | 2.22 | -8.03% | 96.27% | 0.57% |
| V-Shape Smooth Brake Material Selected | 2020.00 | 43.96% | 1.72 | -15.19% | 521.62% | 7.64% |
| V-Shape Smooth Brake Material Selected | 2021.00 | 29.24% | 2.00 | -4.92% | 179.90% | 0.84% |
| V-Shape Smooth Brake Material Selected | 2022.00 | -17.12% | -0.62 | -23.77% | 0.39% | 0.00% |
| V-Shape Smooth Brake Material Selected | 2023.00 | 28.40% | 1.93 | -9.73% | 0.00% | 0.00% |
| V-Shape Smooth Brake Material Selected | 2024.00 | 18.21% | 1.40 | -8.00% | 643.05% | 3.28% |
| V-Shape Smooth Brake Material Selected | 2025.00 | 15.37% | 1.10 | -14.82% | 960.34% | 7.02% |
| V-Shape Smooth Brake Material Selected | 2026.00 | 20.94% | 1.62 | -8.02% | 1472.55% | 7.61% |

## 11. Output files

- Feature panel: `data/phase2/rc_vshape_smooth_brake_material_policy_v1/inputs/phase2_rc_vshape_smooth_brake_material_policy_v1_feature_panel.csv`
- Config grid: `data/phase2/rc_vshape_smooth_brake_material_policy_v1/tables/phase2_rc_vshape_smooth_brake_material_policy_v1_config_grid.csv`
- Grid metrics: `data/phase2/rc_vshape_smooth_brake_material_policy_v1/tables/phase2_rc_vshape_smooth_brake_material_policy_v1_grid_metrics.csv`
- Selected daily returns and weights: `data/phase2/rc_vshape_smooth_brake_material_policy_v1/tables/phase2_rc_vshape_smooth_brake_material_policy_v1_selected_daily_returns.csv`
- Main comparison: `data/phase2/rc_vshape_smooth_brake_material_policy_v1/tables/phase2_rc_vshape_smooth_brake_material_policy_v1_selected_summary.csv`
- Event diagnostics: `data/phase2/rc_vshape_smooth_brake_material_policy_v1/tables/phase2_rc_vshape_smooth_brake_material_policy_v1_event_diagnostics.csv`
- OOS summary: `data/phase2/rc_vshape_smooth_brake_material_policy_v1/tables/phase2_rc_vshape_smooth_brake_material_policy_v1_oos_summary.csv`
- Post-2022 summary: `data/phase2/rc_vshape_smooth_brake_material_policy_v1/tables/phase2_rc_vshape_smooth_brake_material_policy_v1_post2022_summary.csv`
