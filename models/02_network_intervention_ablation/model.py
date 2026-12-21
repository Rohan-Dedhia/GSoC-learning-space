"""Network contagion model with targeted vaccination strategies on Mesa 4.0."""

from enum import Enum

import networkx as nx

from mesa import Model
from mesa.datacollection import DataCollector
from mesa.discrete_space import FixedAgent, Network
from mesa.experimental.scenarios import Scenario


class HealthState(Enum):
    SUSCEPTIBLE = 0
    INFECTED = 1
    RECOVERED = 2
    VACCINATED = 3


class ContagionScenario(Scenario):
    """Parameters for the network contagion and intervention model."""

    topology: str = "barabasi_albert"  # "erdos_renyi" or "barabasi_albert"
    n_nodes: int = 120
    mean_degree: int = 4
    transmission_prob: float = 0.25
    recovery_prob: float = 0.15
    initial_infected: int = 3
    vaccination_rate: float = 0.15
    strategy: str = "none"  # "none", "random", "degree", "betweenness"


class NodeAgent(FixedAgent):
    """Node-bound agent tracking infection state and secondary transmissions."""

    def __init__(
        self,
        model: Model,
        cell,
        transmission_prob: float,
        recovery_prob: float,
    ) -> None:
        super().__init__(model)
        self.cell = cell
        self.state = HealthState.SUSCEPTIBLE
        self.next_state: HealthState | None = None
        self.transmission_prob = transmission_prob
        self.recovery_prob = recovery_prob
        self.secondary_infections = 0

    def step_spread(self) -> None:
        """Attempt to infect susceptible neighbors synchronously."""
        if self.state is not HealthState.INFECTED:
            return
        for neighbor in self.cell.neighborhood.agents:
            if (
                neighbor.state is HealthState.SUSCEPTIBLE
                and neighbor.next_state is None
                and self.random.random() < self.transmission_prob
            ):
                neighbor.next_state = HealthState.INFECTED
                self.secondary_infections += 1

        if self.random.random() < self.recovery_prob:
            self.next_state = HealthState.RECOVERED

    def advance_state(self) -> None:
        """Commit synchronous state transitions."""
        if self.next_state is not None:
            self.state = self.next_state
            self.next_state = None


class NetworkContagionModel(Model):
    """SIR contagion over ER or BA networks with centrality-based vaccination."""

    def __init__(self, scenario: ContagionScenario = ContagionScenario) -> None:
        super().__init__(scenario=scenario)

        n = scenario.n_nodes
        k = scenario.mean_degree
        if scenario.topology == "erdos_renyi":
            p = k / max(1, n - 1)
            graph = nx.erdos_renyi_graph(n=n, p=p, seed=self.random)
        elif scenario.topology == "barabasi_albert":
            m = max(1, k // 2)
            graph = nx.barabasi_albert_graph(n=n, m=m, seed=self.random)
        else:
            raise ValueError(f"Unknown topology: {scenario.topology}")

        self.space = Network(graph, capacity=1, random=self.random)

        for cell in self.space.all_cells:
            NodeAgent(
                self,
                cell=cell,
                transmission_prob=scenario.transmission_prob,
                recovery_prob=scenario.recovery_prob,
            )

        self._apply_vaccination(scenario.strategy, scenario.vaccination_rate)
        self._seed_outbreak(scenario.initial_infected)

        self.datacollector = DataCollector(
            model_reporters={
                "susceptible": lambda m: self._count(HealthState.SUSCEPTIBLE),
                "infected": lambda m: self._count(HealthState.INFECTED),
                "recovered": lambda m: self._count(HealthState.RECOVERED),
                "vaccinated": lambda m: self._count(HealthState.VACCINATED),
            },
            agent_reporters={
                "secondary_infections": "secondary_infections",
            },
        )
        self.datacollector.collect(self)

    def _count(self, state: HealthState) -> int:
        return sum(1 for a in self.agents if a.state is state)

    def _apply_vaccination(self, strategy: str, rate: float) -> None:
        n_vaccinate = int(round(len(self.agents) * rate))
        if n_vaccinate <= 0 or strategy == "none":
            return

        if strategy == "random":
            chosen = self.random.sample(list(self.agents), n_vaccinate)
        elif strategy == "degree":
            degrees = dict(self.space.G.degree())
            ordered = sorted(
                self.agents,
                key=lambda a: (degrees[a.cell.coordinate], a.unique_id),
                reverse=True,
            )
            chosen = ordered[:n_vaccinate]
        elif strategy == "betweenness":
            centrality = nx.betweenness_centrality(self.space.G)
            ordered = sorted(
                self.agents,
                key=lambda a: (centrality[a.cell.coordinate], a.unique_id),
                reverse=True,
            )
            chosen = ordered[:n_vaccinate]
        else:
            raise ValueError(f"Unknown strategy: {strategy}")

        for agent in chosen:
            agent.state = HealthState.VACCINATED

    def _seed_outbreak(self, initial_infected: int) -> None:
        candidates = [a for a in self.agents if a.state is HealthState.SUSCEPTIBLE]
        n_seed = min(initial_infected, len(candidates))
        for agent in self.random.sample(candidates, n_seed):
            agent.state = HealthState.INFECTED

    def step(self) -> None:
        self.agents.shuffle_do("step_spread")
        self.agents.do("advance_state")
        self.datacollector.collect(self)
        self.running = self._count(HealthState.INFECTED) > 0
