"""Run topology x intervention strategy ablation on NetworkContagionModel."""

import itertools

import numpy as np
import pandas as pd

from model import ContagionScenario, NetworkContagionModel


def gini(values: np.ndarray) -> float:
    """Compute Gini coefficient of secondary infections to measure superspreading."""
    if len(values) == 0 or np.all(values == 0):
        return 0.0
    sorted_vals = np.sort(values.astype(float))
    n = len(sorted_vals)
    idx = np.arange(1, n + 1)
    return float((2.0 * np.sum(idx * sorted_vals)) / (n * np.sum(sorted_vals)) - (n + 1) / n)


def run_once(topology: str, strategy: str, seed: int, max_steps: int = 80) -> dict:
    scenario = ContagionScenario(
        topology=topology,
        strategy=strategy,
        n_nodes=120,
        mean_degree=4,
        transmission_prob=0.25,
        recovery_prob=0.15,
        initial_infected=3,
        vaccination_rate=0.15,
        rng=seed,
    )
    model = NetworkContagionModel(scenario=scenario)
    steps = 0
    while model.running and steps < max_steps:
        model.step()
        steps += 1

    mdf = model.datacollector.get_model_vars_dataframe()
    adf = model.datacollector.get_agent_vars_dataframe()
    last_step = mdf.index[-1]
    final_sec = adf.xs(last_step, level="Step")["secondary_infections"].to_numpy()

    n = scenario.n_nodes
    return {
        "topology": topology,
        "strategy": strategy,
        "seed": seed,
        "steps": steps,
        "peak_infected_pct": float(mdf["infected"].max() / n * 100.0),
        "attack_rate_pct": float(mdf["recovered"].iloc[-1] / n * 100.0),
        "infected_auc": int(mdf["infected"].sum()),
        "superspreader_gini": gini(final_sec),
    }


def main() -> None:
    topologies = ["erdos_renyi", "barabasi_albert"]
    strategies = ["none", "random", "degree", "betweenness"]
    seeds = [10, 11, 12, 13, 14]

    rows = [
        run_once(topology, strategy, seed)
        for topology, strategy, seed in itertools.product(topologies, strategies, seeds)
    ]
    df = pd.DataFrame(rows)
    summary = (
        df.groupby(["topology", "strategy"], as_index=False, sort=False)
        .agg(
            peak_infected_pct=("peak_infected_pct", "mean"),
            attack_rate_pct=("attack_rate_pct", "mean"),
            infected_auc=("infected_auc", "mean"),
            superspreader_gini=("superspreader_gini", "mean"),
            avg_steps=("steps", "mean"),
        )
        .round(2)
    )
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
