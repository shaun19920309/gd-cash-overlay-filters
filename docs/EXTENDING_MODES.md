# Extending Modes

To add a new defensive mode:

1. Create `src/phase2_cash_filters/modes/<mode_name>/run.py`.
2. Build state variables using only data available as of each date.
3. Keep score construction continuous unless a threshold has a direct economic interpretation.
4. Use walk-forward selection for score and position parameters.
5. Write results to `data/phase2/<mode_name>/`.
6. Add a small wrapper in `scripts/`.
7. Add the mode to a combination engine only after the standalone R/C comparison is stable.

A mode should answer one clear economic question.  For example, `slow_tail` protects against prolonged low compensation, while `vshape` protects against fast crash-and-rebound episodes.
