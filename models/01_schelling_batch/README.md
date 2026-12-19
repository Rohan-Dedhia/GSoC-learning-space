# 01: Schelling Segregation Parameter Sweep

## What this model does
Implements the classic 2D Schelling segregation model on a `20x20` toroidal Moore grid and sweeps `homophily` (`0.2` to `0.8`) and `density` (`0.7`, `0.85`) across 5 random seeds.

## Mesa features used
- `mesa.discrete_space.OrthogonalMooreGrid` and `CellAgent`
- `mesa.datacollection.DataCollector` (model-level `pct_happy` and `mean_similarity`)

## How to run
```bash
python models/01_schelling_batch/run_sweep.py
```

## What I learned
- Using `OrthogonalMooreGrid` + `CellAgent` is much cleaner than legacy `MultiGrid` + `RandomActivation`: `self.cell.neighborhood.agents` and `grid.select_random_empty_cell()` handle neighbor lookup and empty-cell selection directly.
- On `main` (`4.0.0a2.dev`), `mesa.batchrunner.batch_run` has been removed ahead of the next-gen batch runner (#2321) and `Model.steps` is no longer present, so `run_sweep.py` tracks steps explicitly and aggregates `DataCollector.get_model_vars_dataframe()` into `pandas`.
- Around `homophily >= 0.4`, `mean_similarity` jumps sharply even though individual agents only ask for a modest fraction of same-type neighbors; at `homophily = 0.8` on a dense grid (`0.85`), the model hits `max_steps=100` without full convergence because too few empty cells satisfy the threshold.
