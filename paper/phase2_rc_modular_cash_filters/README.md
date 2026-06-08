# G/D Cash-Overlay Paper: Static Risk Sleeve vs Cash

This directory contains the rewritten LaTeX paper for the static growth--defensive risky-sleeve cash-overlay experiment.

Core definition:

```text
R_return = 0.5 * G_equal_weight_return + 0.5 * D_equal_weight_return
C_return = interest-bearing cash proxy
```

The paper is regenerated from the current local CSV outputs for:

- `data/phase2/rc_slow_tail_continuous_material_smooth_reentry_policy_v1`
- `data/phase2/rc_vshape_smooth_brake_material_policy_v1`
- `data/phase2/rc_combined_cash_max_policy_v1`

Build commands:

```bash
python scripts/run_slow_tail.py
python scripts/run_vshape.py
python scripts/run_combined_max_cash.py
python scripts/build_paper_assets.py
cd paper/phase2_rc_modular_cash_filters
pdflatex -interaction=nonstopmode -halt-on-error main_en.tex
pdflatex -interaction=nonstopmode -halt-on-error main_en.tex
```

The walk-forward diagnostics table verifies that both expanding and rolling OOS tests re-select the full parameter vector at each 63-trading-day block. The combined OOS complete matrix reports max-cash, slow-tail, v-shape, and 100% R for both main and post-2022 OOS windows.

The start-date sensitivity script repeats the component walk-forward selection across seven requested OOS starts, combines the component OOS weights with the max-cash rule, and writes the corresponding daily returns, summary tables, selection-stability tables, and figures used by the paper.
