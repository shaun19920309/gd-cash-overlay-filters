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
| benchmark_100_c | 2017-07-19 | 2026-04-30 | 2208.00 | 2.66% | -13.96% | 0.00% | 33.59% | 0.00% | 100.00% | 100.00% | 1.26 |
| benchmark_100_r | 2017-07-19 | 2026-04-30 | 2208.00 | 16.62% | 0.00% | -33.59% | 0.00% | 0.00% | 0.00% | 0.00% | 3.85 |
| benchmark_50_50_rc | 2017-07-19 | 2026-04-30 | 2208.00 | 9.94% | -6.68% | -17.76% | 15.83% | 0.00% | 50.00% | 50.00% | 2.29 |
| combined_max_cash | 2017-07-19 | 2026-04-30 | 2208.00 | 20.45% | 3.83% | -16.77% | 16.81% | 352.95% | 6.85% | 91.65% | 5.10 |
| slow_tail_recomputed | 2017-07-19 | 2026-04-30 | 2208.00 | 19.41% | 2.79% | -33.59% | 0.00% | 86.75% | 3.20% | 91.65% | 4.73 |
| vshape_recomputed | 2017-07-19 | 2026-04-30 | 2208.00 | 17.63% | 1.01% | -23.77% | 9.81% | 266.20% | 3.65% | 74.88% | 4.15 |

## 3. Key Period Checks

| period | method | cagr | cagr_diff_vs_100_r | max_drawdown | mdd_improvement_vs_100_r | total_return | avg_cash_weight |
| --- | --- | --- | --- | --- | --- | --- | --- |
| full_common | combined_max_cash | 20.45% | 3.83% | -16.77% | 16.81% | 410.36% | 6.85% |
| full_common | slow_tail_recomputed | 19.41% | 2.79% | -33.59% | 0.00% | 373.24% | 3.20% |
| full_common | vshape_recomputed | 17.63% | 1.01% | -23.77% | 9.81% | 314.79% | 3.65% |
| full_common | benchmark_100_r | 16.62% | 0.00% | -33.59% | 0.00% | 284.62% | 0.00% |
| main_from_2018_06_28 | combined_max_cash | 20.92% | 4.23% | -16.77% | 16.81% | 341.45% | 6.86% |
| main_from_2018_06_28 | slow_tail_recomputed | 19.83% | 3.14% | -33.59% | 0.00% | 311.28% | 3.58% |
| main_from_2018_06_28 | vshape_recomputed | 17.75% | 1.06% | -23.77% | 9.81% | 258.78% | 3.28% |
| main_from_2018_06_28 | benchmark_100_r | 16.69% | 0.00% | -33.59% | 0.00% | 234.26% | 0.00% |
| covid_2020_crash | combined_max_cash | -80.89% | 17.66% | -15.11% | 18.48% | -14.58% | 58.64% |
| covid_2020_crash | slow_tail_recomputed | -98.55% | 0.00% | -33.59% | 0.00% | -33.17% | 0.00% |
| covid_2020_crash | vshape_recomputed | -80.89% | 17.66% | -15.11% | 18.48% | -14.58% | 58.64% |
| covid_2020_crash | benchmark_100_r | -98.55% | 0.00% | -33.59% | 0.00% | -33.17% | 0.00% |
| calendar_2022 | combined_max_cash | 2.42% | 19.55% | -13.55% | 10.22% | 2.41% | 24.29% |
| calendar_2022 | slow_tail_recomputed | 2.42% | 19.55% | -13.55% | 10.22% | 2.41% | 24.29% |
| calendar_2022 | vshape_recomputed | -17.12% | 0.00% | -23.77% | 0.00% | -17.06% | 0.00% |
| calendar_2022 | benchmark_100_r | -17.12% | 0.00% | -23.78% | 0.00% | -17.06% | 0.00% |
| slow_2022_window | combined_max_cash | -39.03% | 39.11% | -4.78% | 8.96% | -4.23% | 72.19% |
| slow_2022_window | slow_tail_recomputed | -39.03% | 39.11% | -4.78% | 8.96% | -4.23% | 72.19% |
| slow_2022_window | vshape_recomputed | -78.13% | 0.00% | -13.75% | 0.00% | -12.43% | 0.00% |
| slow_2022_window | benchmark_100_r | -78.13% | 0.00% | -13.75% | 0.00% | -12.43% | 0.00% |
| apr_2025_crash | combined_max_cash | -91.27% | 5.89% | -10.11% | 4.30% | -10.10% | 19.33% |
| apr_2025_crash | slow_tail_recomputed | -97.16% | 0.00% | -14.41% | 0.00% | -14.40% | 0.00% |
| apr_2025_crash | vshape_recomputed | -91.27% | 5.89% | -10.11% | 4.30% | -10.10% | 19.33% |
| apr_2025_crash | benchmark_100_r | -97.16% | 0.00% | -14.41% | 0.00% | -14.40% | 0.00% |

## 4. Trigger Overlap

| bucket | n_days | share | avg_combined_cash |
| --- | --- | --- | --- |
| slow_only_active | 179.00 | 8.11% | 39.32% |
| vshape_only_active | 360.00 | 16.30% | 22.25% |
| both_active | 0.00 | 0.00% |  |
| combined_active | 539.00 | 24.41% | 27.92% |

## 5. Combined From Substrategy OOS Weights

This check combines each sub-strategy's walk-forward OOS weights, not the full-sample selected weights.

| oos_window | validation_mode | method | start_date | end_date | n_days | cagr | cagr_diff_vs_100_r | max_drawdown | mdd_improvement_vs_100_r | annual_turnover | avg_cash_weight | max_cash_weight | final_wealth |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| main_oos | expanding | combined_oos_max_cash | 2018-09-27 | 2026-04-30 | 1907.00 | 18.05% | 1.96% | -22.05% | 11.53% | 460.07% | 10.23% | 99.98% | 3.51 |
| main_oos | expanding | slow_tail_oos_recomputed | 2018-09-27 | 2026-04-30 | 1907.00 | 18.24% | 2.15% | -33.59% | 0.00% | 209.27% | 6.36% | 99.98% | 3.55 |
| main_oos | expanding | vshape_oos_recomputed | 2018-09-27 | 2026-04-30 | 1907.00 | 15.88% | -0.21% | -25.82% | 7.77% | 259.69% | 3.92% | 89.41% | 3.05 |
| main_oos | expanding | benchmark_100_r | 2018-09-27 | 2026-04-30 | 1907.00 | 16.09% | 0.00% | -33.59% | 0.00% | 0.00% | 0.00% | 0.00% | 3.09 |
| main_oos | rolling | combined_oos_max_cash | 2018-09-27 | 2026-04-30 | 1907.00 | 17.07% | 0.98% | -22.05% | 11.53% | 542.31% | 12.28% | 99.98% | 3.30 |
| main_oos | rolling | slow_tail_oos_recomputed | 2018-09-27 | 2026-04-30 | 1907.00 | 17.76% | 1.68% | -33.59% | 0.00% | 261.53% | 7.74% | 99.98% | 3.45 |
| main_oos | rolling | vshape_oos_recomputed | 2018-09-27 | 2026-04-30 | 1907.00 | 15.21% | -0.88% | -26.18% | 7.40% | 299.16% | 4.65% | 89.41% | 2.92 |
| main_oos | rolling | benchmark_100_r | 2018-09-27 | 2026-04-30 | 1907.00 | 16.09% | 0.00% | -33.59% | 0.00% | 0.00% | 0.00% | 0.00% | 3.09 |
| post2022_oos | expanding | combined_oos_max_cash | 2022-01-03 | 2026-04-30 | 1085.00 | 14.29% | 1.82% | -14.75% | 9.03% | 608.53% | 15.11% | 99.98% | 1.78 |
| post2022_oos | expanding | slow_tail_oos_recomputed | 2022-01-03 | 2026-04-30 | 1085.00 | 16.19% | 3.72% | -19.66% | 4.11% | 363.27% | 12.06% | 99.98% | 1.91 |
| post2022_oos | expanding | vshape_oos_recomputed | 2022-01-03 | 2026-04-30 | 1085.00 | 10.61% | -1.87% | -25.81% | -2.03% | 260.88% | 3.15% | 74.54% | 1.54 |
| post2022_oos | expanding | benchmark_100_r | 2022-01-03 | 2026-04-30 | 1085.00 | 12.47% | 0.00% | -23.78% | 0.00% | 0.00% | 0.00% | 0.00% | 1.66 |
| post2022_oos | rolling | combined_oos_max_cash | 2022-01-03 | 2026-04-30 | 1085.00 | 11.87% | -0.60% | -16.88% | 6.89% | 740.85% | 17.57% | 99.98% | 1.62 |
| post2022_oos | rolling | slow_tail_oos_recomputed | 2022-01-03 | 2026-04-30 | 1085.00 | 15.38% | 2.90% | -19.66% | 4.11% | 429.99% | 13.11% | 99.98% | 1.85 |
| post2022_oos | rolling | vshape_oos_recomputed | 2022-01-03 | 2026-04-30 | 1085.00 | 8.70% | -3.78% | -26.18% | -2.40% | 343.15% | 4.67% | 98.18% | 1.43 |
| post2022_oos | rolling | benchmark_100_r | 2022-01-03 | 2026-04-30 | 1085.00 | 12.47% | 0.00% | -23.78% | 0.00% | 0.00% | 0.00% | 0.00% | 1.66 |

## 6. Output Files

- Daily returns: `data/phase2/rc_combined_cash_max_policy_v1/tables/phase2_rc_combined_cash_max_policy_v1_daily_returns.csv`
- Common signal panel: `data/phase2/rc_combined_cash_max_policy_v1/tables/phase2_rc_combined_cash_max_policy_v1_signal_panel.csv`
- Summary: `data/phase2/rc_combined_cash_max_policy_v1/tables/phase2_rc_combined_cash_max_policy_v1_summary.csv`
- Period summary: `data/phase2/rc_combined_cash_max_policy_v1/tables/phase2_rc_combined_cash_max_policy_v1_period_summary.csv`
- Trigger overlap: `data/phase2/rc_combined_cash_max_policy_v1/tables/phase2_rc_combined_cash_max_policy_v1_trigger_overlap.csv`
- OOS combined daily returns: `data/phase2/rc_combined_cash_max_policy_v1/tables/phase2_rc_combined_cash_max_policy_v1_oos_from_substrategy_oos_weights_daily_returns.csv`
- OOS combined summary: `data/phase2/rc_combined_cash_max_policy_v1/tables/phase2_rc_combined_cash_max_policy_v1_oos_from_substrategy_oos_weights_summary.csv`
