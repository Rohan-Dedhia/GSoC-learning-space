# 04: Preemptive Emergency Dispatch with Actions & DataRegistry

## What this model does
Simulates a 4-unit fleet (`Responder`) handling an exponential stream of incoming incidents (`severity` 1 = routine, 2 = urgent, 3 = critical) scheduled via `model.schedule_recurring` with a callable interval. Each unit tracks its `battery` via `Observable` and exposes a reactive `is_low_battery` `@computed_property`.

When all units are busy and `allow_preemption=True`, incoming higher-severity incidents preempt the lowest-priority running `RespondAction` via `responder.interrupt_for(...)` (gated by `should_interrupt`), unless the unit's battery has dropped below `low_battery_threshold`. Interrupted actions are held and resumed when a unit goes idle (`on_idle`), after any non-preemptible `RechargeAction` completes.

## Mesa features used
- `mesa.experimental.actions.Action` & `HasActions` (`start_action`, `interrupt_for`, `should_interrupt`, `on_progress`, `on_interrupt`, `on_complete`, `on_idle`)
- `mesa.experimental.mesa_signals` (`HasEmitters`, `Observable`, `@computed_property`)
- `mesa.experimental.data_collection` (`DataRegistry`, `ModelDataSet`, `AgentDataSet`, `TableDataSet`, `DataRecorder`, `RecordingPolicy`)
- `mesa.time.Schedule` with callable `interval=self._next_arrival_interval`
- `mesa.experimental.scenarios` (`Scenario`, `RunConfiguration`, `run_scenarios`)

## How to run
```bash
python models/04_preemptive_dispatch_dataregistry/run_experiment.py
```

## Observed Results (3 seeds, `until=80.0`, 4 responders)
| `arrival_interval` | `allow_preemption` | Completed | Critical Completed | Dropped | Preemptions | Mean Critical Wait |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `1.2` | `False` | 48.67 | 13.67 | 12.67 | 0.00 | 8.66 |
| `1.2` | `True` | 44.00 | 14.33 | 12.67 | 22.33 | 7.14 |
| `1.8` | `False` | 44.33 | 9.33 | 0.00 | 0.00 | 7.97 |
| `1.8` | `True` | 42.67 | 9.33 | 0.00 | 12.33 | 7.15 |

## What I learned
- **Preemption speeds up critical calls at a throughput cost:** Enabling preemption cuts mean critical wait time under both load regimes (`8.66 -> 7.14` at `1.2`, `7.97 -> 7.15` at `1.8`), but total completions dip slightly (`48.67 -> 44.00`) because interrupted low-priority work sits in `preempted_actions` while units handle higher-priority arrivals and recharge cycles.
- **`on_progress(delta)` makes battery accounting exact across interruptions:** Draining and recharging proportional to `delta` (rather than in `on_complete`) ensures an interrupted `RespondAction` still deducts the battery consumed before preemption, and `act.resume()` finishes only the remaining duration.
- **No-step event-driven models work cleanly with `DataRegistry` + `run_scenarios`:** Because `DispatchModel` never overrides `step()` and relies purely on `schedule_recurring` and `Action` completion events, `DataRecorder` + `RecordingPolicy(interval=...)` snapshots state cleanly on the policy grid without forcing discrete ticks, and `TableDataSet` captures every completed/dropped incident row including those added right before `model.stop()`.
- **Lifecycle ordering gotcha in `on_idle`:** `on_idle` fires via a `Priority.LOW` deferred event at the same simulation time rather than synchronously inside `on_interrupt`/`on_complete`, which avoids re-entrant slot contention when multiple actions finish at the same timestamp.
