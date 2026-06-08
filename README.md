# Phase 2 Modular R/C Cash Filters

This repository packages the Phase 2 empirical method for a second-layer allocation problem:

```text
R = 50% G + 50% D
C = cash proxy with contemporaneous cash return
Decision = allocate between R and C
```

The code is organized so each defensive mode is independent, and a separate combination layer can aggregate mode outputs.  This keeps the architecture extensible: a new mode can be added without rewriting the existing slow-tail, V-shape, or max-cash combination logic.

## Repository Layout

```text
src/phase2_cash_filters/
  modes/
    slow_tail/       # slow 2022-style tail cash-compensation filter
    vshape/          # fast V-shape crash-brake filter
  combined/
    max_cash/        # takes the larger cash weight across modes

data/
  phase1/            # minimal Phase 1 input needed to rebuild equal-weight G/D R
  phase2/            # packaged Phase 2 results and reproducibility outputs

paper/
  phase2_rc_modular_cash_filters/
    main_en.tex
    main_en.pdf
    figures/
    tables/

scripts/
  run_slow_tail.py
  run_vshape.py
  run_combined_max_cash.py
  build_paper_assets.py
```

## Method Summary

The project tests cash filters for an independent equal-weight G/D risky sleeve, not a Phase 1 dynamic G/D allocation.  Both modes use expanding state construction and walk-forward parameter selection.

- **Slow-tail mode**: targets slow deterioration in R-C compensation, especially long low-compensation regimes like 2022.  It estimates historical forward R-C compensation using only realized past labels, then maps the estimate and its deterioration path into a continuous cash weight.  Cash activates only when the continuous target exceeds the economically material 30% threshold.  Entry into cash is immediate; re-entry into R is smoothed.
- **V-shape mode**: targets fast crash-and-recovery episodes such as 2020 and 2025.  It uses continuous expanding z-score crash and re-entry components, maps the brake score into a continuous cash target, applies the same material 30% threshold, enters cash immediately, and restores R smoothly.
- **Max-cash combination layer**: reads the selected daily weights from both modes and sets combined cash to the maximum cash weight on each common trading day.  It does not rescreen variables or reselect parameters.

## Result Snapshot

Packaged common-window comparison, net of the 10 bps one-way R/C turnover cost convention:

| Method | Window | CAGR | Max drawdown | Avg cash | Max cash |
| --- | --- | ---: | ---: | ---: | ---: |
| 100% R | 2017-07-19 to 2026-04-30 | 16.62% | -33.59% | 0.00% | 0.00% |
| Slow-tail recomputed | 2017-07-19 to 2026-04-30 | 19.41% | -33.59% | 3.20% | 91.65% |
| V-shape recomputed | 2017-07-19 to 2026-04-30 | 17.63% | -23.77% | 3.65% | 74.88% |
| Combined max-cash | 2017-07-19 to 2026-04-30 | 20.45% | -16.77% | 6.85% | 91.65% |

The packaged paper contains the full screening, walk-forward, start-date sensitivity, event diagnostics, and figure/table appendix.

## Reproduce

Create an environment and install dependencies:

```bash
python -m pip install -r requirements.txt
```

Run individual modes:

```bash
python scripts/run_slow_tail.py
python scripts/run_vshape.py
```

Run the combination layer after both mode outputs exist:

```bash
python scripts/run_combined_max_cash.py
```

Rebuild paper figures and tables:

```bash
python scripts/build_paper_assets.py
```

The compiled paper is included at:

```text
paper/phase2_rc_modular_cash_filters/main_en.pdf
```

## Extending With A New Mode

Add a new folder under `src/phase2_cash_filters/modes/<mode_name>/` that writes a selected daily output table with:

```text
date
r_return
cash_return
r_weight
cash_weight
net_return
```

Then add a combination adapter under `src/phase2_cash_filters/combined/` or extend `max_cash` to read the new mode.  The combined layer should stay separate from feature screening and mode-level parameter selection.

## Research Use

This is empirical research code.  It is not investment advice, and results are sensitive to data definitions, transaction costs, parameter-selection windows, and sample period choices.
