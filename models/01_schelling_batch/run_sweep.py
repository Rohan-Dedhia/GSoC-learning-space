"""Parameter sweep for the Schelling model across density, homophily, and seeds."""

import itertools

import pandas as pd

from model import SchellingModel


def run_single(density: float, homophily: float, seed: int, max_steps: int = 100) -> dict:
    model = SchellingModel(width=20, height=20, density=density, homophily=homophily, rng=seed)
    steps = 0
    while model.running and steps < max_steps:
        model.step()
        steps += 1
    df = model.datacollector.get_model_vars_dataframe()
    last = df.iloc[-1]
    return {
        "density": density,
        "homophily": homophily,
        "seed": seed,
        "steps": steps,
        "pct_happy": float(last["pct_happy"]),
        "mean_similarity": float(last["mean_similarity"]),
    }


def main() -> None:
    densities = [0.7, 0.85]
    homophilies = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]
    seeds = [1, 2, 3, 4, 5]

    rows = [
        run_single(density, homophily, seed)
        for density, homophily, seed in itertools.product(densities, homophilies, seeds)
    ]

    df = pd.DataFrame(rows)
    summary = (
        df.groupby(["density", "homophily"], as_index=False)
        .agg(
            mean_similarity=("mean_similarity", "mean"),
            std_similarity=("mean_similarity", "std"),
            pct_happy=("pct_happy", "mean"),
            avg_steps=("steps", "mean"),
        )
        .round(3)
    )
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
