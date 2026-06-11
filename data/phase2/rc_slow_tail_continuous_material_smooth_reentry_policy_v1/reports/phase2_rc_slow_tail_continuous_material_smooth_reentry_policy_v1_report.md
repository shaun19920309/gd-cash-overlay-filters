# Phase 2 R-C Slow Tail Continuous Material Smooth-Reentry Policy v1

## 1. Rule definition

- Risky sleeve definition: `R_return = 0.5 * G_equal_weight_return + 0.5 * D_equal_weight_return`; this is independent of Phase 1 dynamic G/D weights.
- No Phase 1 state variable or Phase 1 weight interaction is used in this rerun.
- Main effects and interactions are continuous softplus transforms; there is no hard positive-part max cutoff in feature construction.
- Base state variables use expanding z-score normalization. No rolling/expanding score window is selected inside the main config.
- Every day estimates forward 63d R-C mean from historical observations with continuous bad score at least as high as today.
- The training set excludes the most recent 63 trading days, so only fully realized labels are used.
- The main grid selects score parameters and position-mapping parameters. Expanding/Rolling windows are used only in OOS walk-forward parameter re-selection.
- The smoothed R-C estimate, its recent change, and its acceleration are converted into continuous cash_raw.
- The only hard strategy gate is material_cash_threshold = 30%: cash_raw >= 30% activates C; cash_raw < 30% starts re-entry to R.
- Entry to C is immediate: active cash weight equals cash_raw. Re-entry to R is smoothed with eta_exit; execution is shifted by one day.

## 2. Direct conclusion

- Configs tested: `2916`.
- Configs with CAGR >= 100% R after `10` bps turnover cost: `1294`.
- Selected config: `rcstcmr_rate_path_n63_sm5_acc21_cash0.75_tau1.25_pow3.0_mat0.30_re0.25`; it passes the 100% R CAGR gate.
- Selected CAGR `18.63%`, difference versus 100% R `1.93%`.
- Selected max drawdown `-29.62%`, drawdown difference versus 100% R `0.00%`.
- Calendar 2022 is the target check: strategy max drawdown `-16.34%` versus 100% R `-24.22%`, improvement `7.88%`.
- Calendar 2022 CAGR `-5.88%` versus 100% R `-18.50%`; average cash `23.66%`, entries `5`.
- Average cash weight `4.29%`, max cash_raw `74.19%`, material-active share `7.41%`, entries `10`.

## 3. Benchmarks

| config_id | cagr | sharpe | max_drawdown | annual_turnover | avg_cash_weight | final_wealth |
| --- | --- | --- | --- | --- | --- | --- |
| benchmark_100_r | 16.70% | 0.91 | -29.62% | 0.00% | 0.00% | 3.35 |
| benchmark_50_50_rc | 10.03% | 1.06 | -15.42% | 0.00% | 50.00% | 2.11 |
| benchmark_100_c | 2.82% | 21.12 | 0.00% | 0.00% | 100.00% | 1.24 |

## 4. Top selected-score configs

| config_id | component_set | min_tail_n | smooth_span | accel_lookback | max_cash_tilt | cash_tau | cash_convexity | material_cash_threshold | eta_exit | cagr | cagr_diff_vs_100_r | sharpe | max_drawdown | max_dd_diff_vs_100_r | annual_turnover | avg_cash_weight | avg_cash_raw | max_cash_raw | cash_state_share | entry_count | selection_score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| rcstcmr_rate_path_n63_sm5_acc21_cash0.75_tau1.25_pow3.0_mat0.30_re0.25 | rate_path | 63.00 | 5.00 | 21.00 | 75.00% | 1.25 | 3.00 | 30.00% | 0.25 | 18.63% | 1.93% | 1.04 | -29.62% | 0.00% | 136.15% | 4.29% | 17.22% | 74.19% | 7.41% | 10.00 | 0.94 |
| rcstcmr_compact_n63_sm21_acc21_cash1.00_tau1.25_pow4.0_mat0.30_re0.25 | compact | 63.00 | 21.00 | 21.00 | 100.00% | 1.25 | 4.00 | 30.00% | 0.25 | 18.51% | 1.80% | 1.03 | -29.62% | 0.00% | 123.74% | 5.54% | 19.68% | 97.10% | 7.87% | 8.00 | 0.94 |
| rcstcmr_rate_path_n63_sm21_acc21_cash0.75_tau1.25_pow4.0_mat0.30_re0.25 | rate_path | 63.00 | 21.00 | 21.00 | 75.00% | 1.25 | 4.00 | 30.00% | 0.25 | 18.26% | 1.55% | 1.02 | -29.62% | 0.00% | 53.34% | 2.99% | 12.08% | 72.99% | 5.03% | 3.00 | 0.94 |
| rcstcmr_compact_n63_sm21_acc21_cash0.75_tau1.00_pow4.0_mat0.30_re0.25 | compact | 63.00 | 21.00 | 21.00 | 75.00% | 1.00 | 4.00 | 30.00% | 0.25 | 18.31% | 1.61% | 1.02 | -29.62% | 0.00% | 94.44% | 4.61% | 16.92% | 74.35% | 7.51% | 6.00 | 0.94 |
| rcstcmr_rate_path_n63_sm10_acc21_cash1.00_tau1.25_pow4.0_mat0.30_re0.25 | rate_path | 63.00 | 10.00 | 21.00 | 100.00% | 1.25 | 4.00 | 30.00% | 0.25 | 18.41% | 1.70% | 1.03 | -29.62% | 0.00% | 133.24% | 4.77% | 16.04% | 98.10% | 6.75% | 8.00 | 0.94 |
| rcstcmr_rate_path_n63_sm21_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25 | rate_path | 63.00 | 21.00 | 21.00 | 100.00% | 1.00 | 4.00 | 30.00% | 0.25 | 18.28% | 1.58% | 1.03 | -29.62% | 0.00% | 111.18% | 5.60% | 18.15% | 99.22% | 7.66% | 6.00 | 0.94 |
| rcstcmr_rate_path_n63_sm5_acc21_cash0.50_tau0.75_pow3.0_mat0.30_re0.25 | rate_path | 63.00 | 5.00 | 21.00 | 50.00% | 0.75 | 3.00 | 30.00% | 0.25 | 18.30% | 1.59% | 1.02 | -29.62% | 0.00% | 108.81% | 3.68% | 14.04% | 49.99% | 7.46% | 10.00 | 0.93 |
| rcstcmr_rate_path_n63_sm5_acc21_cash1.00_tau1.25_pow4.0_mat0.30_re0.25 | rate_path | 63.00 | 5.00 | 21.00 | 100.00% | 1.25 | 4.00 | 30.00% | 0.25 | 19.01% | 2.31% | 1.07 | -29.62% | 0.00% | 167.75% | 5.05% | 16.14% | 98.57% | 7.41% | 10.00 | 0.93 |
| rcstcmr_rate_path_n63_sm5_acc21_cash0.75_tau1.00_pow4.0_mat0.30_re0.25 | rate_path | 63.00 | 5.00 | 21.00 | 75.00% | 1.00 | 4.00 | 30.00% | 0.25 | 18.35% | 1.64% | 1.03 | -29.62% | 0.00% | 135.53% | 4.33% | 13.75% | 74.73% | 7.21% | 9.00 | 0.93 |
| rcstcmr_compact_n63_sm21_acc21_cash0.75_tau1.25_pow4.0_mat0.30_re0.25 | compact | 63.00 | 21.00 | 21.00 | 75.00% | 1.25 | 4.00 | 30.00% | 0.25 | 18.26% | 1.56% | 1.01 | -29.62% | 0.00% | 77.94% | 3.71% | 14.76% | 72.82% | 6.19% | 5.00 | 0.93 |
| rcstcmr_rate_path_n63_sm10_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25 | rate_path | 63.00 | 10.00 | 21.00 | 100.00% | 1.00 | 4.00 | 30.00% | 0.25 | 18.61% | 1.90% | 1.05 | -29.62% | 0.00% | 167.84% | 5.99% | 18.16% | 99.49% | 8.22% | 10.00 | 0.93 |
| rcstcmr_rate_path_n63_sm21_acc21_cash1.00_tau1.25_pow4.0_mat0.30_re0.25 | rate_path | 63.00 | 21.00 | 21.00 | 100.00% | 1.25 | 4.00 | 30.00% | 0.25 | 18.19% | 1.49% | 1.02 | -29.62% | 0.00% | 99.72% | 4.63% | 16.11% | 97.32% | 6.60% | 6.00 | 0.93 |

## 5. Top CAGR configs

| config_id | component_set | min_tail_n | smooth_span | accel_lookback | max_cash_tilt | cash_tau | cash_convexity | material_cash_threshold | eta_exit | cagr | cagr_diff_vs_100_r | sharpe | max_drawdown | max_dd_diff_vs_100_r | annual_turnover | avg_cash_weight | avg_cash_raw | max_cash_raw | cash_state_share | entry_count | selection_score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| rcstcmr_rate_path_n63_sm5_acc21_cash1.00_tau1.25_pow4.0_mat0.30_re0.25 | rate_path | 63.00 | 5.00 | 21.00 | 100.00% | 1.25 | 4.00 | 30.00% | 0.25 | 19.01% | 2.31% | 1.07 | -29.62% | 0.00% | 167.75% | 5.05% | 16.14% | 98.57% | 7.41% | 10.00 | 0.93 |
| rcstcmr_rate_path_n63_sm5_acc21_cash1.00_tau1.25_pow3.0_mat0.30_re0.25 | rate_path | 63.00 | 5.00 | 21.00 | 100.00% | 1.25 | 3.00 | 30.00% | 0.25 | 18.90% | 2.20% | 1.07 | -29.62% | 0.00% | 221.75% | 6.60% | 22.96% | 98.92% | 9.75% | 15.00 | 0.93 |
| rcstcmr_rate_path_n63_sm5_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25 | rate_path | 63.00 | 5.00 | 21.00 | 100.00% | 1.00 | 4.00 | 30.00% | 0.25 | 18.83% | 2.13% | 1.07 | -29.62% | 0.00% | 213.04% | 6.36% | 18.34% | 99.65% | 8.73% | 12.00 | 0.93 |
| rcstcmr_rate_path_n63_sm5_acc21_cash1.00_tau0.75_pow4.0_mat0.30_re0.25 | rate_path | 63.00 | 5.00 | 21.00 | 100.00% | 0.75 | 4.00 | 30.00% | 0.25 | 18.75% | 2.05% | 1.07 | -29.62% | 0.00% | 287.67% | 8.30% | 21.51% | 99.97% | 10.61% | 19.00 | 0.92 |
| rcstcmr_rate_path_n63_sm5_acc21_cash0.75_tau1.25_pow3.0_mat0.30_re0.25 | rate_path | 63.00 | 5.00 | 21.00 | 75.00% | 1.25 | 3.00 | 30.00% | 0.25 | 18.63% | 1.93% | 1.04 | -29.62% | 0.00% | 136.15% | 4.29% | 17.22% | 74.19% | 7.41% | 10.00 | 0.94 |
| rcstcmr_rate_path_n63_sm10_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25 | rate_path | 63.00 | 10.00 | 21.00 | 100.00% | 1.00 | 4.00 | 30.00% | 0.25 | 18.61% | 1.90% | 1.05 | -29.62% | 0.00% | 167.84% | 5.99% | 18.16% | 99.49% | 8.22% | 10.00 | 0.93 |
| rcstcmr_compact_n63_sm21_acc21_cash1.00_tau1.25_pow4.0_mat0.30_re0.25 | compact | 63.00 | 21.00 | 21.00 | 100.00% | 1.25 | 4.00 | 30.00% | 0.25 | 18.51% | 1.80% | 1.03 | -29.62% | 0.00% | 123.74% | 5.54% | 19.68% | 97.10% | 7.87% | 8.00 | 0.94 |
| rcstcmr_rate_path_n63_sm5_acc21_cash0.75_tau0.75_pow4.0_mat0.30_re0.25 | rate_path | 63.00 | 5.00 | 21.00 | 75.00% | 0.75 | 4.00 | 30.00% | 0.25 | 18.46% | 1.75% | 1.05 | -29.62% | 0.00% | 182.90% | 5.77% | 16.13% | 74.97% | 9.09% | 12.00 | 0.93 |
| rcstcmr_rate_path_n63_sm5_acc21_cash0.75_tau1.00_pow3.0_mat0.30_re0.25 | rate_path | 63.00 | 5.00 | 21.00 | 75.00% | 1.00 | 3.00 | 30.00% | 0.25 | 18.45% | 1.75% | 1.04 | -29.62% | 0.00% | 172.16% | 5.37% | 18.80% | 74.80% | 8.88% | 12.00 | 0.93 |
| rcstcmr_rate_path_n20_sm5_acc21_cash1.00_tau1.25_pow4.0_mat0.30_re0.25 | rate_path | 20.00 | 5.00 | 21.00 | 100.00% | 1.25 | 4.00 | 30.00% | 0.25 | 18.44% | 1.74% | 1.03 | -29.62% | 0.00% | 161.87% | 4.51% | 15.08% | 97.25% | 6.50% | 9.00 | 0.93 |
| rcstcmr_rate_path_n63_sm10_acc21_cash1.00_tau1.25_pow4.0_mat0.30_re0.25 | rate_path | 63.00 | 10.00 | 21.00 | 100.00% | 1.25 | 4.00 | 30.00% | 0.25 | 18.41% | 1.70% | 1.03 | -29.62% | 0.00% | 133.24% | 4.77% | 16.04% | 98.10% | 6.75% | 8.00 | 0.94 |
| rcstcmr_rate_path_n63_sm10_acc21_cash1.00_tau0.75_pow4.0_mat0.30_re0.25 | rate_path | 63.00 | 10.00 | 21.00 | 100.00% | 0.75 | 4.00 | 30.00% | 0.25 | 18.39% | 1.69% | 1.05 | -29.62% | 0.00% | 218.93% | 7.67% | 21.22% | 99.95% | 9.95% | 13.00 | 0.92 |

## 6. Selected period checks

| period | config_id | cagr | cagr_diff_vs_100_r | sharpe | max_drawdown | max_dd_diff_vs_100_r | annual_turnover | avg_cash_weight | avg_cash_raw | entry_count |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| main_from_2018_06_28 | rcstcmr_rate_path_n63_sm5_acc21_cash0.75_tau1.25_pow3.0_mat0.30_re0.25 | 18.63% | 1.93% | 1.04 | -29.62% | 0.00% | 136.15% | 4.29% | 17.22% | 10.00 |
| main_from_2018_06_28 | benchmark_100_r | 16.70% | 0.00% | 0.91 | -29.62% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| post_2020 | rcstcmr_rate_path_n63_sm5_acc21_cash0.75_tau1.25_pow3.0_mat0.30_re0.25 | 19.27% | 2.40% | 1.04 | -29.62% | 0.00% | 168.69% | 5.32% | 17.22% | 10.00 |
| post_2020 | benchmark_100_r | 16.87% | 0.00% | 0.89 | -29.62% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| calendar_2022 | rcstcmr_rate_path_n63_sm5_acc21_cash0.75_tau1.25_pow3.0_mat0.30_re0.25 | -5.88% | 12.61% | -0.24 | -16.34% | 7.88% | 527.70% | 23.66% | 32.65% | 5.00 |
| calendar_2022 | benchmark_100_r | -18.50% | 0.00% | -0.74 | -24.22% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| post_2022 | rcstcmr_rate_path_n63_sm5_acc21_cash0.75_tau1.25_pow3.0_mat0.30_re0.25 | 15.01% | 3.38% | 1.01 | -17.68% | 6.53% | 247.21% | 7.79% | 17.22% | 10.00 |
| post_2022 | benchmark_100_r | 11.63% | 0.00% | 0.74 | -24.22% | 0.00% | 0.00% | 0.00% |  | 0.00 |

## 7. Fixed holdout check

| period | selection_role | config_id | cagr | cagr_diff_vs_100_r | sharpe | max_drawdown | max_dd_diff_vs_100_r | annual_turnover | avg_cash_weight | avg_cash_raw | entry_count |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train_2018_2021 | selected_on_train | rcstcmr_compact_n20_sm5_acc5_cash0.50_tau0.75_pow2.0_mat0.30_re0.25 | 23.24% | 0.00% | 1.10 | -29.62% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| holdout_post_2022 | fixed_from_train | rcstcmr_compact_n20_sm5_acc5_cash0.50_tau0.75_pow2.0_mat0.30_re0.25 | 11.68% | 0.05% | 0.85 | -18.12% | 6.10% | 640.75% | 13.10% | 25.26% | 36.00 |
| train_2018_2021 | benchmark | benchmark_100_r | 23.24% | 0.00% | 1.10 | -29.62% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| holdout_post_2022 | benchmark | benchmark_100_r | 11.63% | 0.00% | 0.74 | -24.22% | 0.00% | 0.00% | 0.00% |  | 0.00 |

## 8. OOS validation: expanding / rolling parameter re-selection

Each test block re-selects the full parameter set from past data only. `WF Expanding` uses all past data; `WF Rolling` uses the most recent 756 trading days.

| validation_label | cagr | cagr_diff_vs_100_r | sharpe | max_drawdown | max_dd_diff_vs_100_r | annual_turnover | avg_cash_weight | final_wealth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WF Expanding | 16.31% | -0.40% | 0.94 | -29.62% | 0.00% | 179.90% | 7.77% | 3.26 |
| WF Rolling | 16.14% | -0.56% | 0.94 | -29.62% | 0.00% | 204.32% | 8.40% | 3.22 |
| 100% R | 16.70% | 0.00% | 0.91 | -29.62% | 0.00% | 0.00% | 0.00% | 3.35 |
| 50/50 R-C | 10.03% | -6.67% | 1.06 | -15.42% | 14.20% | 0.00% | 50.00% | 2.11 |
| 100% C | 2.82% | -13.88% | 21.12 | 0.00% | 29.62% | 0.00% | 100.00% | 1.24 |

## 9. Post-2022 OOS validation

| validation_label | cagr | cagr_diff_vs_100_r | sharpe | max_drawdown | max_dd_diff_vs_100_r | annual_turnover | avg_cash_weight | final_wealth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WF Expanding | 13.45% | 1.82% | 0.98 | -17.97% | 6.24% | 387.00% | 15.49% | 1.72 |
| WF Rolling | 13.52% | 1.89% | 0.99 | -17.97% | 6.24% | 430.22% | 16.93% | 1.73 |
| 100% R | 11.63% | 0.00% | 0.74 | -24.22% | 0.00% | 0.00% | 0.00% | 1.61 |
| 50/50 R-C | 8.19% | -3.44% | 0.97 | -12.24% | 11.98% | 0.00% | 50.00% | 1.40 |
| 100% C | 4.11% | -7.52% | 35.67 | 0.00% | 24.22% | 0.00% | 100.00% | 1.19 |

## 10. Selected cost sensitivity

| cost_bps | config_id | cagr | cagr_diff_vs_100_r | sharpe | max_drawdown | max_dd_diff_vs_100_r | annual_turnover | avg_cash_weight | avg_cash_raw | entry_count |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | benchmark_100_r | 16.70% | 0.00% | 0.91 | -29.62% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| 0 | rcstcmr_rate_path_n63_sm5_acc21_cash0.75_tau1.25_pow3.0_mat0.30_re0.25 | 18.80% | 2.09% | 1.05 | -29.62% | 0.00% | 136.15% | 4.29% | 17.22% | 10.00 |
| 5 | benchmark_100_r | 16.70% | 0.00% | 0.91 | -29.62% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| 5 | rcstcmr_rate_path_n63_sm5_acc21_cash0.75_tau1.25_pow3.0_mat0.30_re0.25 | 18.71% | 2.01% | 1.05 | -29.62% | 0.00% | 136.15% | 4.29% | 17.22% | 10.00 |
| 10 | benchmark_100_r | 16.70% | 0.00% | 0.91 | -29.62% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| 10 | rcstcmr_rate_path_n63_sm5_acc21_cash0.75_tau1.25_pow3.0_mat0.30_re0.25 | 18.63% | 1.93% | 1.04 | -29.62% | 0.00% | 136.15% | 4.29% | 17.22% | 10.00 |
| 20 | benchmark_100_r | 16.70% | 0.00% | 0.91 | -29.62% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| 20 | rcstcmr_rate_path_n63_sm5_acc21_cash0.75_tau1.25_pow3.0_mat0.30_re0.25 | 18.47% | 1.77% | 1.04 | -29.62% | 0.00% | 136.15% | 4.29% | 17.22% | 10.00 |

## 11. Selected signal diagnostics

| bucket | n | mean_future_rc_21d | mean_future_rc_63d | mean_future_rc_126d | win_rate_63d | avg_rc_mean_smooth_63d | avg_cash_raw | avg_cash_weight |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| entry_days | 10 | 0.19% | -2.18% | 1.74% | 30.00% | 4.05% | 33.64% | 2.36% |
| material_active_days | 146 | -0.34% | 1.22% | 2.55% | 55.48% | 2.36% | 51.44% | 49.29% |
| cash_raw_above_30pct | 146 | -0.34% | 1.22% | 2.55% | 55.48% | 2.36% | 51.44% | 49.29% |
| actual_cash_weight_days | 254 | 0.85% | 1.24% | 4.21% | 54.33% | 2.82% | 34.23% | 33.16% |

## 12. Output files

- Feature panel: `data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/inputs/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_feature_panel.csv`
- Config grid: `data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_config_grid.csv`
- Metrics: `data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_metrics.csv`
- Selected daily returns and signals: `data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_selected_daily_returns.csv`
- Selected cost sensitivity: `data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_cost_sensitivity.csv`
- Selected period checks: `data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_period_summary.csv`
- Selected diagnostics: `data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_entry_diagnostics.csv`
- Fixed holdout validation: `data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_fixed_holdout.csv`
- OOS validation returns: `data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_oos_returns.csv`
- OOS validation summary: `data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_oos_summary.csv`
- OOS validation selections: `data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_oos_selections.csv`
- Post-2022 OOS returns: `data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_post2022_oos_returns.csv`
- Post-2022 OOS summary: `data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_post2022_oos_summary.csv`
- Post-2022 OOS selections: `data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1/tables/phase2_rc_slow_tail_continuous_material_smooth_reentry_policy_v1_post2022_oos_selections.csv`
