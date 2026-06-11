# QQQ/SCHD/DIVO Risk-Sleeve Experiment

## Setup

Branch: `experiment-qqq-schd-divo-risk-sleeve`

This experiment keeps the cash-overlay machinery unchanged and replaces only the
static risky-sleeve definition:

```text
G = QQQ
D = 50% SCHD + 50% DIVO
R = 50% G + 50% D
  = 50% QQQ + 25% SCHD + 25% DIVO
```

The cash sleeve remains `c_return_rf`.  The slow-tail, V-shape, walk-forward
selection, transaction-cost convention, and max-cash combination rules are
otherwise unchanged.

DIVO daily returns are built from the last qfq 1-minute close of each trading
day.  The valid three-ETF risk-sleeve return window starts on 2018-05-30.

## Input Audit

Generated risk-sleeve input:

`data/risk_sleeves/qqq_schd_divo_daily_returns.csv`

Audit result:

```text
valid_start = 2018-05-30
valid_end   = 2026-05-15
R formula max absolute error = 1.5e-16
```

## Full-Sample Selected Results

### Slow-Tail Filter

Selected config:

`rcstcmr_rate_path_n63_sm5_acc21_cash0.75_tau1.25_pow3.0_mat0.30_re0.25`

Main window: 2018-06-28 to 2026-04-30.

| Method | CAGR | Max Drawdown | Sharpe | Avg Cash | Final Wealth |
| --- | ---: | ---: | ---: | ---: | ---: |
| Slow-tail selected | 18.63% | -29.62% | 1.04 | 4.29% | 3.80 |
| 100% R | 16.70% | -29.62% | 0.91 | 0.00% | 3.35 |

Slow-tail still behaves as a slow-regime compensation filter: it improves CAGR
and 2022 behavior, but does not fix the full-window maximum drawdown.

Calendar 2022:

| Method | CAGR | Max Drawdown | Avg Cash |
| --- | ---: | ---: | ---: |
| Slow-tail selected | -5.88% | -16.34% | 23.66% |
| 100% R | -18.50% | -24.22% | 0.00% |

### V-Shape Crash Brake

Selected config:

`brake_av0.50_lr0.50_lc0.25_cash1.00_tau1.00_pow5.0_mat0.30_ee1.00_ex0.25`

Main aligned window: 2018-06-18 to 2026-04-30.

| Method | CAGR | Max Drawdown | Sharpe | Avg Cash | Final Wealth |
| --- | ---: | ---: | ---: | ---: | ---: |
| V-shape selected | 16.77% | -24.24% | 1.10 | 5.48% | 3.38 |
| 100% R | 16.15% | -29.62% | 0.89 | 0.00% | 3.24 |

Crash-event diagnostics:

| Event | Strategy Return | 100% R Return | Excess | Avg Cash | Max Cash |
| --- | ---: | ---: | ---: | ---: | ---: |
| COVID 2020 crash | -7.32% | -29.12% | +21.80% | 79.11% | 99.89% |
| April 2025 crash | -7.89% | -13.15% | +5.26% | 25.66% | 98.32% |
| Slow 2022 window | -11.07% | -11.07% | +0.00% | 0.00% | 0.00% |

The V-shape branch remains a fast-crash brake, not a 2022 slow-tail filter.

## Combined Max-Cash Results

Full common window: 2018-06-18 to 2026-04-30.

| Method | CAGR | Max Drawdown | Sharpe | Avg Cash | Max Cash | Final Wealth |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Combined max-cash | 19.11% | -16.37% | 1.32 | 9.74% | 99.89% | 3.95 |
| Slow-tail recomputed | 18.06% | -29.62% | 1.02 | 4.27% | 74.19% | 3.68 |
| V-shape recomputed | 17.18% | -24.24% | 1.12 | 5.48% | 99.89% | 3.47 |
| 100% R | 16.15% | -29.62% | 0.89 | 0.00% | 0.00% | 3.24 |
| 50/50 R-C | 9.77% | -15.42% | 1.04 | 50.00% | 50.00% | 2.08 |

Main window aligned to 2018-06-28:

| Method | CAGR | Max Drawdown | CAGR Diff vs 100% R | MDD Improvement |
| --- | ---: | ---: | ---: | ---: |
| Combined max-cash | 19.57% | -16.37% | +2.87pp | +13.25pp |
| 100% R | 16.70% | -29.62% | 0.00pp | 0.00pp |

Selected-weight wealth curve:

`data/phase2/rc_combined_cash_max_policy_v1/plots/phase2_rc_combined_cash_max_policy_v1_selected_full_common_wealth_curves.png`

Trigger overlap on the full common window:

| Bucket | Days | Share | Avg Combined Cash |
| --- | ---: | ---: | ---: |
| Slow-tail only active | 246 | 12.44% | 32.83% |
| V-shape only active | 357 | 18.05% | 30.17% |
| Both active | 8 | 0.40% | 43.58% |
| Combined active | 611 | 30.89% | 31.42% |

## Walk-Forward OOS Combination

This stricter check combines each sub-strategy's walk-forward OOS weights.

Main OOS window: 2019-07-01 to 2026-04-30.

| Mode | Method | CAGR | Max Drawdown | Avg Cash | CAGR Diff | MDD Improvement |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Expanding | Combined OOS max-cash | 16.68% | -22.03% | 13.47% | -0.74pp | +7.59pp |
| Expanding | 100% R | 17.42% | -29.62% | 0.00% | 0.00pp | 0.00pp |
| Rolling | Combined OOS max-cash | 16.37% | -20.94% | 15.78% | -1.06pp | +8.68pp |
| Rolling | 100% R | 17.42% | -29.62% | 0.00% | 0.00pp | 0.00pp |

Main OOS expanding/rolling wealth curve versus baselines:

`data/phase2/rc_combined_cash_max_policy_v1/plots/phase2_rc_combined_cash_max_policy_v1_main_oos_expanding_rolling_baseline_wealth_curves.png`

Post-2022 OOS window: 2022-01-03 to 2026-04-30.

| Mode | Method | CAGR | Max Drawdown | Avg Cash | CAGR Diff | MDD Improvement |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Expanding | Combined OOS max-cash | 11.81% | -16.09% | 17.54% | +0.18pp | +8.13pp |
| Expanding | 100% R | 11.63% | -24.22% | 0.00% | 0.00pp | 0.00pp |
| Rolling | Combined OOS max-cash | 11.06% | -15.44% | 21.65% | -0.57pp | +8.78pp |
| Rolling | 100% R | 11.63% | -24.22% | 0.00% | 0.00pp | 0.00pp |

Post-2022 OOS expanding/rolling wealth curve versus baselines:

`data/phase2/rc_combined_cash_max_policy_v1/plots/phase2_rc_combined_cash_max_policy_v1_post2022_oos_expanding_rolling_baseline_wealth_curves.png`

## Conclusion

With `R = 50% QQQ + 25% SCHD + 25% DIVO`, the full-sample selected max-cash
combination remains economically useful: it raises CAGR and cuts maximum
drawdown materially versus 100% R.  The stricter walk-forward OOS combination is
more conservative: it improves drawdown, but in the main OOS window it gives up
0.74--1.06pp of CAGR versus 100% R.  Post-2022 expanding OOS is the cleanest
validation result, improving both CAGR and drawdown.

The qualitative role split is unchanged:

- Slow-tail helps most in 2022-style slow deterioration.
- V-shape helps most in fast crash windows such as 2020 and April 2025.
- The max-cash combination inherits both protections, but OOS CAGR depends on
  whether the cash drag after stress is worth the drawdown reduction.
