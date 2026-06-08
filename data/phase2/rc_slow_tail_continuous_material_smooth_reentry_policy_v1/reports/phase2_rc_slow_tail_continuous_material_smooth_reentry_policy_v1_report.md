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
- Configs with CAGR >= 100% R after `10` bps turnover cost: `2033`.
- Selected config: `rcstcmr_all_v4_n40_sm21_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25`; it passes the 100% R CAGR gate.
- Selected CAGR `19.83%`, difference versus 100% R `3.14%`.
- Selected max drawdown `-33.59%`, drawdown difference versus 100% R `0.00%`.
- Calendar 2022 is the target check: strategy max drawdown `-13.55%` versus 100% R `-23.78%`, improvement `10.22%`.
- Calendar 2022 CAGR `2.42%` versus 100% R `-17.12%`; average cash `24.29%`, entries `4`.
- Average cash weight `3.58%`, max cash_raw `91.65%`, material-active share `5.58%`, entries `6`.

## 3. Benchmarks

| config_id | cagr | sharpe | max_drawdown | annual_turnover | avg_cash_weight | final_wealth |
| --- | --- | --- | --- | --- | --- | --- |
| benchmark_100_r | 16.69% | 0.87 | -33.59% | 0.00% | 0.00% | 3.34 |
| benchmark_50_50_rc | 10.09% | 1.01 | -17.76% | 0.00% | 50.00% | 2.12 |
| benchmark_100_c | 2.82% | 21.12 | 0.00% | 0.00% | 100.00% | 1.24 |

## 4. Top selected-score configs

| config_id | component_set | min_tail_n | smooth_span | accel_lookback | max_cash_tilt | cash_tau | cash_convexity | material_cash_threshold | eta_exit | cagr | cagr_diff_vs_100_r | sharpe | max_drawdown | max_dd_diff_vs_100_r | annual_turnover | avg_cash_weight | avg_cash_raw | max_cash_raw | cash_state_share | entry_count | selection_score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| rcstcmr_all_v4_n40_sm21_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25 | all_v4 | 40.00 | 21.00 | 21.00 | 100.00% | 1.00 | 4.00 | 30.00% | 0.25 | 19.83% | 3.14% | 1.03 | -33.59% | 0.00% | 97.23% | 3.58% | 11.00% | 91.65% | 5.58% | 6.00 | 0.93 |
| rcstcmr_all_v4_n40_sm21_acc21_cash0.75_tau0.75_pow4.0_mat0.30_re0.25 | all_v4 | 40.00 | 21.00 | 21.00 | 75.00% | 0.75 | 4.00 | 30.00% | 0.25 | 19.49% | 2.80% | 1.02 | -33.59% | 0.00% | 102.46% | 3.46% | 10.08% | 73.17% | 5.74% | 8.00 | 0.93 |
| rcstcmr_all_v4_n20_sm21_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25 | all_v4 | 20.00 | 21.00 | 21.00 | 100.00% | 1.00 | 4.00 | 30.00% | 0.25 | 19.42% | 2.73% | 1.01 | -33.59% | 0.00% | 88.02% | 3.18% | 10.23% | 91.84% | 5.03% | 6.00 | 0.93 |
| rcstcmr_all_v4_n20_sm21_acc21_cash1.00_tau0.75_pow4.0_mat0.30_re0.25 | all_v4 | 20.00 | 21.00 | 21.00 | 100.00% | 0.75 | 4.00 | 30.00% | 0.25 | 19.76% | 3.07% | 1.04 | -33.59% | 0.00% | 152.52% | 5.15% | 12.44% | 97.64% | 8.07% | 12.00 | 0.92 |
| rcstcmr_all_v4_n40_sm21_acc21_cash1.00_tau1.25_pow4.0_mat0.30_re0.25 | all_v4 | 40.00 | 21.00 | 21.00 | 100.00% | 1.25 | 4.00 | 30.00% | 0.25 | 19.19% | 2.50% | 1.00 | -33.59% | 0.00% | 75.30% | 2.62% | 9.45% | 83.13% | 4.26% | 5.00 | 0.92 |
| rcstcmr_all_v4_n40_sm21_acc21_cash0.75_tau1.00_pow3.0_mat0.30_re0.25 | all_v4 | 40.00 | 21.00 | 21.00 | 75.00% | 1.00 | 3.00 | 30.00% | 0.25 | 19.24% | 2.54% | 1.01 | -33.59% | 0.00% | 88.50% | 3.15% | 11.32% | 70.25% | 5.69% | 7.00 | 0.92 |
| rcstcmr_all_v4_n40_sm21_acc21_cash1.00_tau0.75_pow4.0_mat0.30_re0.25 | all_v4 | 40.00 | 21.00 | 21.00 | 100.00% | 0.75 | 4.00 | 30.00% | 0.25 | 19.72% | 3.03% | 1.04 | -33.59% | 0.00% | 156.74% | 5.81% | 13.44% | 97.56% | 9.34% | 11.00 | 0.92 |
| rcstcmr_all_v4_n20_sm21_acc21_cash0.75_tau0.75_pow4.0_mat0.30_re0.25 | all_v4 | 20.00 | 21.00 | 21.00 | 75.00% | 0.75 | 4.00 | 30.00% | 0.25 | 19.18% | 2.49% | 1.00 | -33.59% | 0.00% | 84.37% | 3.05% | 9.33% | 73.23% | 5.28% | 6.00 | 0.92 |
| rcstcmr_all_v4_n20_sm21_acc21_cash1.00_tau1.25_pow3.0_mat0.30_re0.25 | all_v4 | 20.00 | 21.00 | 21.00 | 100.00% | 1.25 | 3.00 | 30.00% | 0.25 | 19.42% | 2.72% | 1.02 | -33.59% | 0.00% | 123.33% | 3.81% | 13.29% | 87.29% | 6.50% | 10.00 | 0.92 |
| rcstcmr_all_v4_n63_sm21_acc21_cash1.00_tau0.75_pow4.0_mat0.30_re0.25 | all_v4 | 63.00 | 21.00 | 21.00 | 100.00% | 0.75 | 4.00 | 30.00% | 0.25 | 19.56% | 2.87% | 1.04 | -33.59% | 0.00% | 159.51% | 6.20% | 14.14% | 97.19% | 10.05% | 9.00 | 0.92 |
| rcstcmr_all_v4_n63_sm21_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25 | all_v4 | 63.00 | 21.00 | 21.00 | 100.00% | 1.00 | 4.00 | 30.00% | 0.25 | 19.35% | 2.66% | 1.02 | -33.59% | 0.00% | 124.71% | 4.12% | 11.44% | 90.74% | 6.85% | 10.00 | 0.92 |
| rcstcmr_all_v4_n40_sm21_acc21_cash1.00_tau1.00_pow3.0_mat0.30_re0.25 | all_v4 | 40.00 | 21.00 | 21.00 | 100.00% | 1.00 | 3.00 | 30.00% | 0.25 | 19.46% | 2.76% | 1.03 | -33.59% | 0.00% | 149.51% | 5.89% | 15.10% | 93.67% | 10.41% | 11.00 | 0.92 |

## 5. Top CAGR configs

| config_id | component_set | min_tail_n | smooth_span | accel_lookback | max_cash_tilt | cash_tau | cash_convexity | material_cash_threshold | eta_exit | cagr | cagr_diff_vs_100_r | sharpe | max_drawdown | max_dd_diff_vs_100_r | annual_turnover | avg_cash_weight | avg_cash_raw | max_cash_raw | cash_state_share | entry_count | selection_score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| rcstcmr_compact_n40_sm5_acc5_cash1.00_tau0.75_pow2.0_mat0.30_re0.25 | compact | 40.00 | 5.00 | 5.00 | 100.00% | 0.75 | 2.00 | 30.00% | 0.25 | 20.02% | 3.33% | 1.07 | -33.59% | 0.00% | 548.10% | 9.40% | 26.81% | 100.00% | 11.22% | 34.00 | 0.90 |
| rcstcmr_compact_n63_sm5_acc5_cash1.00_tau0.75_pow2.0_mat0.30_re0.25 | compact | 63.00 | 5.00 | 5.00 | 100.00% | 0.75 | 2.00 | 30.00% | 0.25 | 20.02% | 3.32% | 1.07 | -33.59% | 0.00% | 576.53% | 10.10% | 27.75% | 99.99% | 12.08% | 35.00 | 0.90 |
| rcstcmr_compact_n40_sm5_acc5_cash1.00_tau0.75_pow3.0_mat0.30_re0.25 | compact | 40.00 | 5.00 | 5.00 | 100.00% | 0.75 | 3.00 | 30.00% | 0.25 | 20.00% | 3.31% | 1.05 | -33.59% | 0.00% | 425.71% | 7.24% | 17.33% | 100.00% | 8.22% | 25.00 | 0.90 |
| rcstcmr_compact_n20_sm5_acc5_cash1.00_tau0.75_pow2.0_mat0.30_re0.25 | compact | 20.00 | 5.00 | 5.00 | 100.00% | 0.75 | 2.00 | 30.00% | 0.25 | 19.89% | 3.20% | 1.06 | -33.59% | 0.00% | 515.55% | 8.80% | 25.98% | 100.00% | 10.76% | 32.00 | 0.90 |
| rcstcmr_all_v4_n40_sm21_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25 | all_v4 | 40.00 | 21.00 | 21.00 | 100.00% | 1.00 | 4.00 | 30.00% | 0.25 | 19.83% | 3.14% | 1.03 | -33.59% | 0.00% | 97.23% | 3.58% | 11.00% | 91.65% | 5.58% | 6.00 | 0.93 |
| rcstcmr_compact_n63_sm5_acc5_cash1.00_tau0.75_pow3.0_mat0.30_re0.25 | compact | 63.00 | 5.00 | 5.00 | 100.00% | 0.75 | 3.00 | 30.00% | 0.25 | 19.81% | 3.12% | 1.05 | -33.59% | 0.00% | 467.69% | 7.90% | 18.30% | 99.98% | 9.14% | 26.00 | 0.90 |
| rcstcmr_all_v4_n20_sm21_acc21_cash1.00_tau0.75_pow4.0_mat0.30_re0.25 | all_v4 | 20.00 | 21.00 | 21.00 | 100.00% | 0.75 | 4.00 | 30.00% | 0.25 | 19.76% | 3.07% | 1.04 | -33.59% | 0.00% | 152.52% | 5.15% | 12.44% | 97.64% | 8.07% | 12.00 | 0.92 |
| rcstcmr_compact_n20_sm5_acc5_cash1.00_tau0.75_pow3.0_mat0.30_re0.25 | compact | 20.00 | 5.00 | 5.00 | 100.00% | 0.75 | 3.00 | 30.00% | 0.25 | 19.75% | 3.06% | 1.04 | -33.59% | 0.00% | 400.34% | 6.69% | 16.48% | 100.00% | 7.77% | 25.00 | 0.90 |
| rcstcmr_compact_n40_sm5_acc5_cash1.00_tau1.00_pow2.0_mat0.30_re0.25 | compact | 40.00 | 5.00 | 5.00 | 100.00% | 1.00 | 2.00 | 30.00% | 0.25 | 19.74% | 3.05% | 1.05 | -33.59% | 0.00% | 491.65% | 8.31% | 26.82% | 99.98% | 10.76% | 32.00 | 0.90 |
| rcstcmr_all_v4_n40_sm21_acc21_cash1.00_tau0.75_pow4.0_mat0.30_re0.25 | all_v4 | 40.00 | 21.00 | 21.00 | 100.00% | 0.75 | 4.00 | 30.00% | 0.25 | 19.72% | 3.03% | 1.04 | -33.59% | 0.00% | 156.74% | 5.81% | 13.44% | 97.56% | 9.34% | 11.00 | 0.92 |
| rcstcmr_compact_n20_sm5_acc5_cash1.00_tau1.00_pow2.0_mat0.30_re0.25 | compact | 20.00 | 5.00 | 5.00 | 100.00% | 1.00 | 2.00 | 30.00% | 0.25 | 19.70% | 3.01% | 1.05 | -33.59% | 0.00% | 469.90% | 7.98% | 26.14% | 99.98% | 10.41% | 32.00 | 0.90 |
| rcstcmr_compact_n63_sm5_acc5_cash1.00_tau1.00_pow2.0_mat0.30_re0.25 | compact | 63.00 | 5.00 | 5.00 | 100.00% | 1.00 | 2.00 | 30.00% | 0.25 | 19.70% | 3.01% | 1.05 | -33.59% | 0.00% | 520.81% | 8.91% | 27.58% | 99.88% | 11.37% | 33.00 | 0.90 |

## 6. Selected period checks

| period | config_id | cagr | cagr_diff_vs_100_r | sharpe | max_drawdown | max_dd_diff_vs_100_r | annual_turnover | avg_cash_weight | avg_cash_raw | entry_count |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| main_from_2018_06_28 | rcstcmr_all_v4_n40_sm21_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25 | 19.83% | 3.14% | 1.03 | -33.59% | 0.00% | 97.23% | 3.58% | 11.00% | 6.00 |
| main_from_2018_06_28 | benchmark_100_r | 16.69% | 0.00% | 0.87 | -33.59% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| post_2020 | rcstcmr_all_v4_n40_sm21_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25 | 20.90% | 3.91% | 1.04 | -33.59% | 0.00% | 120.46% | 4.44% | 11.00% | 6.00 |
| post_2020 | benchmark_100_r | 16.99% | 0.00% | 0.85 | -33.59% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| calendar_2022 | rcstcmr_all_v4_n40_sm21_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25 | 2.42% | 19.55% | 0.22 | -13.55% | 10.22% | 554.39% | 24.29% | 33.89% | 4.00 |
| calendar_2022 | benchmark_100_r | -17.12% | 0.00% | -0.62 | -23.78% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| post_2022 | rcstcmr_all_v4_n40_sm21_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25 | 18.02% | 5.55% | 1.08 | -19.66% | 4.11% | 176.53% | 6.51% | 11.00% | 6.00 |
| post_2022 | benchmark_100_r | 12.47% | 0.00% | 0.74 | -23.78% | 0.00% | 0.00% | 0.00% |  | 0.00 |

## 7. Fixed holdout check

| period | selection_role | config_id | cagr | cagr_diff_vs_100_r | sharpe | max_drawdown | max_dd_diff_vs_100_r | annual_turnover | avg_cash_weight | avg_cash_raw | entry_count |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train_2018_2021 | selected_on_train | rcstcmr_compact_n20_sm5_acc5_cash0.50_tau0.75_pow2.0_mat0.30_re0.25 | 22.08% | 0.00% | 1.01 | -33.59% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| holdout_post_2022 | fixed_from_train | rcstcmr_compact_n20_sm5_acc5_cash0.50_tau0.75_pow2.0_mat0.30_re0.25 | 15.34% | 2.87% | 0.93 | -19.66% | 4.11% | 350.58% | 6.18% | 12.99% | 19.00 |
| train_2018_2021 | benchmark | benchmark_100_r | 22.08% | 0.00% | 1.01 | -33.59% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| holdout_post_2022 | benchmark | benchmark_100_r | 12.47% | 0.00% | 0.74 | -23.78% | 0.00% | 0.00% | 0.00% |  | 0.00 |

## 8. OOS validation: expanding / rolling parameter re-selection

Each test block re-selects the full parameter set from past data only. `WF Expanding` uses all past data; `WF Rolling` uses the most recent 756 trading days.

| validation_label | cagr | cagr_diff_vs_100_r | sharpe | max_drawdown | max_dd_diff_vs_100_r | annual_turnover | avg_cash_weight | final_wealth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WF Expanding | 18.81% | 2.12% | 1.00 | -33.59% | 0.00% | 179.87% | 6.16% | 3.85 |
| WF Rolling | 18.36% | 1.67% | 0.99 | -33.59% | 0.00% | 224.37% | 7.49% | 3.73 |
| 100% R | 16.69% | 0.00% | 0.87 | -33.59% | 0.00% | 0.00% | 0.00% | 3.34 |
| 50/50 R-C | 10.09% | -6.60% | 1.01 | -17.76% | 15.83% | 0.00% | 50.00% | 2.12 |
| 100% C | 2.82% | -13.87% | 21.12 | 0.00% | 33.59% | 0.00% | 100.00% | 1.24 |

## 9. Post-2022 OOS validation

| validation_label | cagr | cagr_diff_vs_100_r | sharpe | max_drawdown | max_dd_diff_vs_100_r | annual_turnover | avg_cash_weight | final_wealth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| WF Expanding | 16.22% | 3.75% | 1.04 | -19.66% | 4.11% | 337.84% | 12.06% | 1.91 |
| WF Rolling | 15.42% | 2.95% | 0.99 | -19.66% | 4.11% | 390.92% | 13.11% | 1.85 |
| 100% R | 12.47% | 0.00% | 0.74 | -23.78% | 0.00% | 0.00% | 0.00% | 1.66 |
| 50/50 R-C | 8.65% | -3.82% | 0.96 | -12.00% | 11.78% | 0.00% | 50.00% | 1.43 |
| 100% C | 4.11% | -8.37% | 35.67 | 0.00% | 23.78% | 0.00% | 100.00% | 1.19 |

## 10. Selected cost sensitivity

| cost_bps | config_id | cagr | cagr_diff_vs_100_r | sharpe | max_drawdown | max_dd_diff_vs_100_r | annual_turnover | avg_cash_weight | avg_cash_raw | entry_count |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | benchmark_100_r | 16.69% | 0.00% | 0.87 | -33.59% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| 0 | rcstcmr_all_v4_n40_sm21_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25 | 19.94% | 3.25% | 1.04 | -33.59% | 0.00% | 97.23% | 3.58% | 11.00% | 6.00 |
| 5 | benchmark_100_r | 16.69% | 0.00% | 0.87 | -33.59% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| 5 | rcstcmr_all_v4_n40_sm21_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25 | 19.89% | 3.19% | 1.04 | -33.59% | 0.00% | 97.23% | 3.58% | 11.00% | 6.00 |
| 10 | benchmark_100_r | 16.69% | 0.00% | 0.87 | -33.59% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| 10 | rcstcmr_all_v4_n40_sm21_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25 | 19.83% | 3.14% | 1.03 | -33.59% | 0.00% | 97.23% | 3.58% | 11.00% | 6.00 |
| 20 | benchmark_100_r | 16.69% | 0.00% | 0.87 | -33.59% | 0.00% | 0.00% | 0.00% |  | 0.00 |
| 20 | rcstcmr_all_v4_n40_sm21_acc21_cash1.00_tau1.00_pow4.0_mat0.30_re0.25 | 19.71% | 3.02% | 1.03 | -33.59% | 0.00% | 97.23% | 3.58% | 11.00% | 6.00 |

## 11. Selected signal diagnostics

| bucket | n | mean_future_rc_21d | mean_future_rc_63d | mean_future_rc_126d | win_rate_63d | avg_rc_mean_smooth_63d | avg_cash_raw | avg_cash_weight |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| entry_days | 6 | -1.76% | -3.35% | -0.52% | 33.33% | -0.19% | 31.56% | 0.02% |
| material_active_days | 110 | -1.71% | -1.21% | -0.77% | 47.27% | -2.29% | 58.77% | 56.97% |
| cash_raw_above_30pct | 110 | -1.71% | -1.21% | -0.77% | 47.27% | -2.29% | 58.77% | 56.97% |
| actual_cash_weight_days | 179 | 0.09% | 0.90% | 2.08% | 60.34% | -1.62% | 40.70% | 39.32% |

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
