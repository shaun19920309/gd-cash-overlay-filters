# Extending Modes

To add a new cash-filter mode:

1. Create a new folder under `src/phase2_cash_filters/modes/<mode_name>/`.
2. Write a `run.py` that produces a selected daily table with:

```text
date
r_return
c_return_rf
r_weight
c_weight or cash_weight
net_return
daily_turnover
```

3. Add a wrapper under `scripts/`.
4. Extend `src/phase2_cash_filters/combined/max_cash/run.py` or add a new
   combination layer.

Mode-level scripts should own feature construction, score construction, and
walk-forward parameter selection. Combination layers should stay thin and avoid
introducing new fitted parameters unless the experiment explicitly tests model
selection.
