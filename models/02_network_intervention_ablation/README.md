# 02: Network Contagion & Targeted Intervention Ablation

## What this model does
Compares how **random**, **degree-targeted**, and **betweenness-centrality-targeted** vaccination (`15%` budget) perform across **Erdős–Rényi** vs. **Barabási–Albert** contact networks matched on `n_nodes=120` and `mean_degree=4` over 5 seeds.

Unlike a single-run SIR demo, it runs synchronous two-phase updates (`step_spread` -> `advance_state`) and tracks:
- `peak_infected_pct` and `attack_rate_pct`
- `infected_auc` (total infected-step burden)
- `superspreader_gini` (Gini inequality of per-agent `secondary_infections` from `DataCollector` agent records)

## Mesa features used
- `mesa.discrete_space.Network` and `FixedAgent`
- `mesa.experimental.scenarios.Scenario` (`ContagionScenario`)
- `mesa.datacollection.DataCollector` (both `model_reporters` and `agent_reporters`)

## How to run
```bash
python models/02_network_intervention_ablation/run_ablation.py
```

## Observed Results (5 seeds, 15% vaccination)
| Topology | Strategy | Peak Infected (%) | Attack Rate (%) | Infected AUC | Superspreader Gini |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `erdos_renyi` | `none` | 50.00 | 92.67 | 750.8 | 0.65 |
| `erdos_renyi` | `random` | 38.17 | 74.83 | 615.6 | 0.71 |
| `erdos_renyi` | `degree` | 21.00 | 57.83 | 471.6 | 0.73 |
| `erdos_renyi` | `betweenness` | 26.33 | 64.17 | 494.2 | 0.70 |
| `barabasi_albert` | `none` | 52.67 | 92.33 | 714.6 | 0.79 |
| `barabasi_albert` | `random` | 42.17 | 75.00 | 609.0 | 0.81 |
| `barabasi_albert` | `degree` | 4.83 | 8.67 | 59.2 | 0.96 |
| `barabasi_albert` | `betweenness` | 6.83 | 12.00 | 102.0 | 0.96 |

## What I learned
- **Two-phase synchronous updates matter:** Without separating `step_spread` and `advance_state` (or tracking `next_state`), `shuffle_do` lets newly infected agents infect their neighbors within the same tick, inflating early growth.
- **Topology dominates intervention effectiveness:** With a `15%` budget, random vaccination barely dents either network (`~75%` attack rate), whereas degree-targeted vaccination collapses the Barabási–Albert outbreak (`92.33%` -> `8.67%` attack rate, `714.6` -> `59.2` AUC) because hubs drive most transmission (`gini = 0.79` vs `0.65`).
- **`Network` + `Scenario` ergonomics:** `Network(graph, ...)` exposes `space.G` directly for NetworkX centrality queries (`degree`, `betweenness_centrality`), and `Scenario` handles `rng` cleanly. Note that `DataCollector.get_agent_vars_dataframe()` indexes by `["Step", "AgentID"]` using `model.time`, so `adf.xs(last_step, level="Step")` works cleanly for end-of-run agent distributions.
