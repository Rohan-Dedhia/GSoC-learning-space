# 03: Voronoi Service Catchment & Congestion Paradox

## What this model does
Couples a bounded `ContinuousSpace` with a `VoronoiGrid` whose cell capacities are proportional to each Voronoi polygon's area (`capacity=lambda area: max(1, int(round(area * capacity_per_area)))`). Each `Citizen` uses `ContinuousLocation` as its primary position and a `CellLocation(..., follows=position)` follower to stay synced with its Voronoi territory.

When `relocation_prob > 0`, citizens steer toward the least-loaded neighboring Voronoi center; otherwise they take a random walk step.

## Mesa features used
- `mesa.discrete_space.VoronoiGrid` with area-based callable `capacity`
- `mesa.experimental.continuous_space.ContinuousSpace`
- `mesa.experimental.locations.ContinuousLocation` & `CellLocation(..., follows=...)`
- `mesa.experimental.scenarios.Scenario` and `mesa.datacollection.DataCollector`

## How to run
```bash
python models/03_voronoi_service_locations/run_experiment.py
```

## Observed Results (3 seeds, 30 steps, 90 citizens, 16 centers)
| `capacity_per_area` | `relocation_prob` | Total Blocked Moves | Mean Distance | Full Territories |
| :---: | :---: | :---: | :---: | :---: |
| `0.010` | `0.0` | 261.33 | 105.26 | 9.00 |
| `0.010` | `0.5` | 414.00 | 101.41 | 11.33 |
| `0.015` | `0.0` | 30.67 | 116.08 | 1.33 |
| `0.015` | `0.5` | 137.67 | 113.64 | 3.33 |
| `0.025` | `0.0` | 0.00 | 117.59 | 0.00 |
| `0.025` | `0.5` | 38.00 | 117.98 | 0.33 |

## What I learned
- **Atomic follower rollback works:** When `self.position = candidate` crosses into a full Voronoi cell, `CellLocation` raises `CellFullException` and leaves both `position` and `territory` at the previous valid state.
- **Gotcha during `__init__`:** Because `Agent.__init__` registers the agent in `model.agents` before `self.position = position` runs, if initial placement can fail with `CellFullException`, the caller must call `self.remove()` on exception so an unplaced `position=None` agent is not left in `model.agents`.
- **Congestion paradox:** Greedy relocation toward the currently least-loaded neighbor increases blocked moves across every capacity regime because multiple citizens converge on the same target territory at once.
