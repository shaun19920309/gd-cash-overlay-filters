# Architecture

The package separates mode-level signal construction from the final combination
rule.

## Components

`src/phase2_cash_filters/modes/slow_tail/run.py`

- Builds the independent risky sleeve from `g_return` and `d_return`.
- Constructs slow compensation and rate-path components from the state panel.
- Runs selected full-sample, expanding OOS, rolling OOS, and post-2022 OOS
  tests.

`src/phase2_cash_filters/modes/vshape/run.py`

- Builds continuous V-shape brake and re-entry components.
- Runs full-sample selection and walk-forward validation.
- Produces selected daily weights, OOS weights, event diagnostics, and plots.

`src/phase2_cash_filters/combined/max_cash/run.py`

- Reads the selected/OOS weights from both modes.
- Recomputes returns on common trading windows.
- Uses `combined_cash_weight = max(slow_cash_weight, vshape_cash_weight)`.

## Design Rule

The combined layer does not screen features or fit a new score. It only
aggregates cash weights produced by independent modules. This keeps future
extensions simple: a new mode can be added by writing selected daily weights
with the same basic schema.
