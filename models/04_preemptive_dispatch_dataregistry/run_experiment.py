"""Run parameter sweep comparing FIFO vs preemptive dispatch under load."""

from __future__ import annotations

from mesa.experimental.scenarios import RunConfiguration, run_scenarios
from model import DispatchModel, DispatchScenario

import pandas as pd


def main() -> None:
    df = pd.DataFrame(
        [
            {"arrival_interval": 1.2, "allow_preemption": False},
            {"arrival_interval": 1.2, "allow_preemption": True},
            {"arrival_interval": 1.8, "allow_preemption": False},
            {"arrival_interval": 1.8, "allow_preemption": True},
        ]
    )
    scenarios = DispatchScenario.from_dataframe(df, replications=3, rng=42)
    config = RunConfiguration(DispatchModel, until=80.0)
    store = run_scenarios(scenarios, config, progress=False)

    rows = []
    for scenario in scenarios:
        run_id = (scenario.scenario_id, scenario.replication_id)
        from mesa.experimental.scenarios.store import RunId

        out = store.retrieve_output(RunId(*run_id))
        metrics = out["dispatch_metrics"]
        incidents = out["incidents"]
        last = metrics.iloc[-1]
        crit = incidents[
            (incidents["severity"] == 3) & (incidents["outcome"] == "completed")
        ]
        rows.append(
            {
                "arrival_interval": scenario.arrival_interval,
                "allow_preemption": scenario.allow_preemption,
                "completed": int(last["completed_count"]),
                "critical_completed": int(last["critical_completed"]),
                "dropped": int(last["dropped_count"]),
                "preemptions": int(last["preempted_count"]),
                "mean_crit_wait": float(crit["wait_time"].mean())
                if len(crit)
                else float("nan"),
            }
        )

    summary = (
        pd.DataFrame(rows)
        .groupby(["arrival_interval", "allow_preemption"], as_index=False)
        .mean()
        .round(2)
    )
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
