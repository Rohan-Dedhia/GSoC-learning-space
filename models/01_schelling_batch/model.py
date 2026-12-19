"""Schelling segregation model using Mesa's DiscreteSpace and DataCollector."""

from mesa import Model
from mesa.datacollection import DataCollector
from mesa.discrete_space import CellAgent, OrthogonalMooreGrid
from mesa.exceptions import SpaceException


class SchellingAgent(CellAgent):
    """Agent that moves to a random empty cell when its neighborhood is below homophily."""

    def __init__(self, model: Model, cell, agent_type: int, homophily: float) -> None:
        super().__init__(model)
        self.cell = cell
        self.type = agent_type
        self.homophily = homophily
        self.happy = False
        self.similarity = 0.0

    def update_state(self) -> None:
        neighbors = list(self.cell.neighborhood.agents)
        if not neighbors:
            self.similarity = 0.0
            self.happy = True
        else:
            same = sum(1 for n in neighbors if n.type == self.type)
            self.similarity = same / len(neighbors)
            self.happy = self.similarity >= self.homophily

        if self.happy:
            self.model.happy += 1

    def step(self) -> None:
        if not self.happy:
            try:
                self.cell = self.model.grid.select_random_empty_cell()
            except SpaceException:
                return


class SchellingModel(Model):
    """2D Schelling segregation model on an OrthogonalMooreGrid."""

    def __init__(
        self,
        width: int = 20,
        height: int = 20,
        density: float = 0.8,
        minority_pc: float = 0.5,
        homophily: float = 0.4,
        rng: int | None = None,
    ) -> None:
        super().__init__(rng=rng)
        self.density = density
        self.minority_pc = minority_pc
        self.homophily = homophily
        self.happy = 0

        self.grid = OrthogonalMooreGrid((width, height), torus=True, random=self.random, capacity=1)

        for cell in self.grid.all_cells:
            if self.random.random() < self.density:
                agent_type = 1 if self.random.random() < self.minority_pc else 0
                SchellingAgent(self, cell, agent_type, homophily=self.homophily)

        self.datacollector = DataCollector(
            model_reporters={
                "pct_happy": lambda m: (m.happy / len(m.agents) * 100.0) if m.agents else 0.0,
                "mean_similarity": lambda m: (
                    sum(a.similarity for a in m.agents) / len(m.agents) if m.agents else 0.0
                ),
                "population": lambda m: len(m.agents),
            }
        )

        self.agents.do("update_state")
        self.datacollector.collect(self)

    def step(self) -> None:
        self.happy = 0
        self.agents.shuffle_do("step")
        self.agents.do("update_state")
        self.datacollector.collect(self)
        self.running = self.happy < len(self.agents)
