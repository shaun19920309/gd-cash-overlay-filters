# Phase 2 R-C Combined Cash-Max Policy v1

## 1. Rule

- Risky sleeve definition: `R_return = 0.5 * G_equal_weight_return + 0.5 * D_equal_weight_return`; no Phase 1 dynamic G/D weight is used.
- This branch combines the already selected slow-tail and V-shape Phase 2 R-C filters.
- It does not rescreen variables or reselect parameters.
- Daily combined cash is `max(slow_tail_cash, vshape_cash)`.
- Daily combined R weight is `min(slow_tail_R, vshape_R)`.
- Returns for all compared methods are recomputed on the common date window using one-way R/C turnover: `abs(delta R)`.

## 2. Full Common Window

| method | start_date | end_date | n_days | cagr | cagr_diff_vs_100_r | max_drawdown | mdd_improvement_vs_100_r | annual_turnover | avg_cash_weight | max_cash_weight | final_wealth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| benchmark_100_c | 2018-06-18 | 2026-04-30 | 1978.00 | 2.82% | -13.33% | 0.00% | 29.62% | 0.00% | 100.00% | 100.00% | 1.24 |
| benchmark_100_r | 2018-06-18 | 2026-04-30 | 1978.00 | 16.15% | 0.00% | -29.62% | 0.00% | 0.00% | 0.00% | 0.00% | 3.24 |
| benchmark_50_50_rc | 2018-06-18 | 2026-04-30 | 1978.00 | 9.77% | -6.38% | -15.42% | 14.20% | 0.00% | 50.00% | 50.00% | 2.08 |
| combined_max_cash | 2018-06-18 | 2026-04-30 | 1978.00 | 19.11% | 2.96% | -16.37% | 13.25% | 478.79% | 9.74% | 99.89% | 3.95 |
| slow_tail_recomputed | 2018-06-18 | 2026-04-30 | 1978.00 | 18.06% | 1.91% | -29.62% | 0.00% | 135.60% | 4.27% | 74.19% | 3.68 |
| vshape_recomputed | 2018-06-18 | 2026-04-30 | 1978.00 | 17.18% | 1.03% | -24.24% | 5.38% | 345.13% | 5.48% | 99.89% | 3.47 |

## 3. Key Period Checks

| period | method | cagr | cagr_diff_vs_100_r | max_drawdown | mdd_improvement_vs_100_r | total_return | avg_cash_weight |
| --- | --- | --- | --- | --- | --- | --- | --- |
| full_common | combined_max_cash | 19.11% | 2.96% | -16.37% | 13.25% | 294.67% | 9.74% |
| full_common | slow_tail_recomputed | 18.06% | 1.91% | -29.62% | 0.00% | 268.19% | 4.27% |
| full_common | vshape_recomputed | 17.18% | 1.03% | -24.24% | 5.38% | 247.05% | 5.48% |
| full_common | benchmark_100_r | 16.15% | 0.00% | -29.62% | 0.00% | 223.86% | 0.00% |
| main_from_2018_06_28 | combined_max_cash | 19.57% | 2.87% | -16.37% | 13.25% | 304.46% | 9.66% |
| main_from_2018_06_28 | slow_tail_recomputed | 18.63% | 1.93% | -29.62% | 0.00% | 280.30% | 4.29% |
| main_from_2018_06_28 | vshape_recomputed | 17.62% | 0.92% | -24.24% | 5.38% | 255.67% | 5.39% |
| main_from_2018_06_28 | benchmark_100_r | 16.70% | 0.00% | -29.62% | 0.00% | 234.51% | 0.00% |
| covid_2020_crash | combined_max_cash | -54.36% | 42.94% | -7.84% | 21.79% | -7.20% | 79.11% |
| covid_2020_crash | slow_tail_recomputed | -97.30% | 0.00% | -29.62% | 0.00% | -29.12% | 0.00% |
| covid_2020_crash | vshape_recomputed | -54.36% | 42.94% | -7.84% | 21.79% | -7.20% | 79.11% |
| covid_2020_crash | benchmark_100_r | -97.30% | 0.00% | -29.62% | 0.00% | -29.12% | 0.00% |
| calendar_2022 | combined_max_cash | -5.88% | 12.62% | -16.34% | 7.88% | -5.86% | 23.67% |
| calendar_2022 | slow_tail_recomputed | -5.88% | 12.61% | -16.34% | 7.88% | -5.86% | 23.66% |
| calendar_2022 | vshape_recomputed | -18.50% | 0.00% | -24.21% | 0.00% | -18.43% | 0.00% |
| calendar_2022 | benchmark_100_r | -18.50% | 0.00% | -24.22% | 0.00% | -18.43% | 0.00% |
| slow_2022_window | combined_max_cash | -34.51% | 39.42% | -4.29% | 7.96% | -3.63% | 70.24% |
| slow_2022_window | slow_tail_recomputed | -34.51% | 39.42% | -4.29% | 7.96% | -3.63% | 70.24% |
| slow_2022_window | vshape_recomputed | -73.93% | 0.00% | -12.25% | 0.00% | -11.07% | 0.00% |
| slow_2022_window | benchmark_100_r | -73.93% | 0.00% | -12.25% | 0.00% | -11.07% | 0.00% |
| apr_2025_crash | combined_max_cash | -84.40% | 11.64% | -7.87% | 5.36% | -7.79% | 25.66% |
| apr_2025_crash | slow_tail_recomputed | -96.05% | 0.00% | -13.23% | 0.00% | -13.15% | 0.00% |
| apr_2025_crash | vshape_recomputed | -84.40% | 11.64% | -7.87% | 5.36% | -7.79% | 25.66% |
| apr_2025_crash | benchmark_100_r | -96.05% | 0.00% | -13.23% | 0.00% | -13.15% | 0.00% |

## 4. Trigger Overlap

| bucket | n_days | share | avg_combined_cash |
| --- | --- | --- | --- |
| slow_only_active | 246.00 | 12.44% | 32.83% |
| vshape_only_active | 357.00 | 18.05% | 30.17% |
| both_active | 8.00 | 0.40% | 43.58% |
| combined_active | 611.00 | 30.89% | 31.42% |

## 5. Combined From Substrategy OOS Weights

This check combines each sub-strategy's walk-forward OOS weights, not the full-sample selected weights.

Wealth-curve figures compare the selected full-common result and the stricter OOS expanding/rolling combinations against the same baselines.

- Selected full common window: `data/phase2/rc_combined_cash_max_policy_v1/plots/phase2_rc_combined_cash_max_policy_v1_selected_full_common_wealth_curves.png`
- Main OOS expanding/rolling versus baselines: `data/phase2/rc_combined_cash_max_policy_v1/plots/phase2_rc_combined_cash_max_policy_v1_main_oos_expanding_rolling_baseline_wealth_curves.png`
- Post-2022 OOS expanding/rolling versus baselines: `data/phase2/rc_combined_cash_max_policy_v1/plots/phase2_rc_combined_cash_max_policy_v1_post2022_oos_expanding_rolling_baseline_wealth_curves.png`

| oos_window | validation_mode | method | start_date | end_date | n_days | cagr | cagr_diff_vs_100_r | max_drawdown | mdd_improvement_vs_100_r | annual_turnover | avg_cash_weight | max_cash_weight | final_wealth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| main_oos | expanding | combined_oos_max_cash | 2019-07-01 | 2026-04-30 | 1718.00 | 16.68% | -0.74% | -22.03% | 7.59% | 494.62% | 13.47% | 99.98% | 2.86 |
| main_oos | expanding | slow_tail_oos_recomputed | 2019-07-01 | 2026-04-30 | 1718.00 | 16.94% | -0.49% | -29.62% | 0.00% | 231.42% | 8.91% | 99.98% | 2.91 |
| main_oos | expanding | vshape_oos_recomputed | 2019-07-01 | 2026-04-30 | 1718.00 | 17.12% | -0.30% | -25.46% | 4.17% | 283.91% | 4.71% | 75.00% | 2.94 |
| main_oos | expanding | benchmark_100_r | 2019-07-01 | 2026-04-30 | 1718.00 | 17.42% | 0.00% | -29.62% | 0.00% | 0.00% | 0.00% | 0.00% | 2.99 |
| main_oos | rolling | combined_oos_max_cash | 2019-07-01 | 2026-04-30 | 1718.00 | 16.37% | -1.06% | -20.94% | 8.68% | 600.40% | 15.78% | 99.98% | 2.81 |
| main_oos | rolling | slow_tail_oos_recomputed | 2019-07-01 | 2026-04-30 | 1718.00 | 16.73% | -0.69% | -29.62% | 0.00% | 267.38% | 9.64% | 99.98% | 2.87 |
| main_oos | rolling | vshape_oos_recomputed | 2019-07-01 | 2026-04-30 | 1718.00 | 16.75% | -0.68% | -24.24% | 5.38% | 356.11% | 6.39% | 78.94% | 2.87 |
| main_oos | rolling | benchmark_100_r | 2019-07-01 | 2026-04-30 | 1718.00 | 17.42% | 0.00% | -29.62% | 0.00% | 0.00% | 0.00% | 0.00% | 2.99 |
| post2022_oos | expanding | combined_oos_max_cash | 2022-01-03 | 2026-04-30 | 1085.00 | 11.81% | 0.18% | -16.09% | 8.13% | 538.78% | 17.54% | 99.98% | 1.62 |
| post2022_oos | expanding | slow_tail_oos_recomputed | 2022-01-03 | 2026-04-30 | 1085.00 | 13.43% | 1.80% | -17.97% | 6.24% | 405.43% | 15.49% | 99.98% | 1.72 |
| post2022_oos | expanding | vshape_oos_recomputed | 2022-01-03 | 2026-04-30 | 1085.00 | 9.97% | -1.66% | -25.42% | -1.21% | 166.16% | 2.29% | 74.50% | 1.51 |
| post2022_oos | expanding | benchmark_100_r | 2022-01-03 | 2026-04-30 | 1085.00 | 11.63% | 0.00% | -24.22% | 0.00% | 0.00% | 0.00% | 0.00% | 1.61 |
| post2022_oos | rolling | combined_oos_max_cash | 2022-01-03 | 2026-04-30 | 1085.00 | 11.06% | -0.57% | -15.44% | 8.78% | 720.84% | 21.65% | 99.98% | 1.57 |
| post2022_oos | rolling | slow_tail_oos_recomputed | 2022-01-03 | 2026-04-30 | 1085.00 | 13.50% | 1.87% | -17.97% | 6.24% | 447.99% | 16.93% | 99.98% | 1.72 |
| post2022_oos | rolling | vshape_oos_recomputed | 2022-01-03 | 2026-04-30 | 1085.00 | 8.99% | -2.64% | -24.22% | 0.00% | 294.91% | 5.06% | 99.18% | 1.45 |
| post2022_oos | rolling | benchmark_100_r | 2022-01-03 | 2026-04-30 | 1085.00 | 11.63% | 0.00% | -24.22% | 0.00% | 0.00% | 0.00% | 0.00% | 1.61 |

## 6. Output Files

- Daily returns: `data/phase2/rc_combined_cash_max_policy_v1/tables/phase2_rc_combined_cash_max_policy_v1_daily_returns.csv`
- Common signal panel: `data/phase2/rc_combined_cash_max_policy_v1/tables/phase2_rc_combined_cash_max_policy_v1_signal_panel.csv`
- Summary: `data/phase2/rc_combined_cash_max_policy_v1/tables/phase2_rc_combined_cash_max_policy_v1_summary.csv`
- Period summary: `data/phase2/rc_combined_cash_max_policy_v1/tables/phase2_rc_combined_cash_max_policy_v1_period_summary.csv`
- Trigger overlap: `data/phase2/rc_combined_cash_max_policy_v1/tables/phase2_rc_combined_cash_max_policy_v1_trigger_overlap.csv`
- OOS combined daily returns: `data/phase2/rc_combined_cash_max_policy_v1/tables/phase2_rc_combined_cash_max_policy_v1_oos_from_substrategy_oos_weights_daily_returns.csv`
- OOS combined summary: `data/phase2/rc_combined_cash_max_policy_v1/tables/phase2_rc_combined_cash_max_policy_v1_oos_from_substrategy_oos_weights_summary.csv`
- Selected full-common wealth curves: `data/phase2/rc_combined_cash_max_policy_v1/plots/phase2_rc_combined_cash_max_policy_v1_selected_full_common_wealth_curves.png`
- Main OOS expanding/rolling wealth curves: `data/phase2/rc_combined_cash_max_policy_v1/plots/phase2_rc_combined_cash_max_policy_v1_main_oos_expanding_rolling_baseline_wealth_curves.png`
- Post-2022 OOS expanding/rolling wealth curves: `data/phase2/rc_combined_cash_max_policy_v1/plots/phase2_rc_combined_cash_max_policy_v1_post2022_oos_expanding_rolling_baseline_wealth_curves.png`
