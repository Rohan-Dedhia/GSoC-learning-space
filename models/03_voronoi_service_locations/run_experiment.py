"""Run congestion ablation across capacity_per_area and relocation_prob."""

import itertools

import pandas as pd

from model import CatchmentScenario, ServiceCatchmentModel


def run_once(capacity_per_area: float, relocation_prob: float, seed: int, steps: int = 30) -> dict:
    scenario = CatchmentScenario(
        capacity_per_area=capacity_per_area,
        relocation_prob=relocation_prob,
        rng=seed,
    )
    model = ServiceCatchmentModel(scenario=scenario)
    for _ in range(steps):
        model.step()

    df = model.datacollector.get_model_vars_dataframe()
    last = df.iloc[-1]
    return {
        "capacity_per_area": capacity_per_area,
        "relocation_prob": relocation_prob,
        "seed": seed,
        "citizens": int(last["citizens"]),
        "total_blocked": int(last["total_blocked"]),
        "mean_distance": float(last["mean_distance"]),
        "full_territories": int(last["full_territories"]),
    }


def main() -> None:
    rows = [
        run_once(cap, reloc, seed)
        for cap, reloc, seed in itertools.product(
            [0.010, 0.015, 0.025],
            [0.0, 0.5],
            [1, 2, 3],
        )
    ]
    df = pd.DataFrame(rows)
    summary = (
        df.groupby(["capacity_per_area", "relocation_prob"], as_index=False)
        .agg(
            citizens=("citizens", "mean"),
            total_blocked=("total_blocked", "mean"),
            mean_distance=("mean_distance", "mean"),
            full_territories=("full_territories", "mean"),
        )
        .round(2)
    )
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
