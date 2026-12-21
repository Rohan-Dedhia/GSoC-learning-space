"""Spatial service catchment & congestion model using VoronoiGrid and Locations."""

import numpy as np

from mesa import Agent, Model
from mesa.datacollection import DataCollector
from mesa.discrete_space import VoronoiGrid
from mesa.exceptions import CellFullException
from mesa.experimental.continuous_space import ContinuousSpace
from mesa.experimental.locations import CellLocation, ContinuousLocation
from mesa.experimental.scenarios import Scenario


class CatchmentScenario(Scenario):
    """Parameters for the Voronoi service catchment model."""

    n_centers: int = 16
    n_citizens: int = 90
    width: float = 100.0
    height: float = 100.0
    capacity_per_area: float = 0.015
    step_size: float = 4.0
    relocation_prob: float = 0.35


class Citizen(Agent):
    """Citizen moving in continuous space with a Voronoi territory follower."""

    position = ContinuousLocation("space")
    territory = CellLocation("territories", follows=position)

    def __init__(self, model: Model, position: np.ndarray, step_size: float, relocation_prob: float) -> None:
        super().__init__(model)
        self.step_size = step_size
        self.relocation_prob = relocation_prob
        self.blocked_moves = 0
        self.total_distance = 0.0
        try:
            self.position = position
        except Exception:
            self.remove()
            raise

    def step(self) -> None:
        """Move toward the least-loaded neighboring Voronoi center or drift randomly."""
        current_cell = self.territory
        neighbors = list(current_cell.neighborhood.cells)

        if neighbors and self.random.random() < self.relocation_prob:
            # Prefer a neighbor with spare capacity and fewest agents.
            target_cell = min(
                neighbors,
                key=lambda c: (c.is_full, len(c.agents), self.random.random()),
            )
            direction = target_cell.position - self.position
            dist = float(np.linalg.norm(direction))
            if dist > 1e-9:
                step_vec = (direction / dist) * min(self.step_size, dist)
            else:
                step_vec = np.zeros(2)
        else:
            angle = self.random.uniform(0.0, 2.0 * np.pi)
            step_vec = np.array([np.cos(angle), np.sin(angle)]) * self.step_size

        candidate = self.position + step_vec
        # Clamp inside bounded space
        candidate[0] = np.clip(candidate[0], 0.0, self.model.width - 1e-6)
        candidate[1] = np.clip(candidate[1], 0.0, self.model.height - 1e-6)

        old_pos = self.position
        try:
            self.position = candidate
            self.total_distance += float(np.linalg.norm(self.position - old_pos))
        except CellFullException:
            self.blocked_moves += 1


class ServiceCatchmentModel(Model):
    """Coupled ContinuousSpace + VoronoiGrid model with area-based capacities."""

    def __init__(self, scenario: CatchmentScenario = CatchmentScenario) -> None:
        super().__init__(scenario=scenario)
        self.width = scenario.width
        self.height = scenario.height

        self.space = ContinuousSpace(
            [[0.0, scenario.width], [0.0, scenario.height]],
            torus=False,
            random=self.random,
        )

        centroids = self.rng.uniform(
            low=[5.0, 5.0],
            high=[scenario.width - 5.0, scenario.height - 5.0],
            size=(scenario.n_centers, 2),
        )
        self.territories = VoronoiGrid(
            centroids_coordinates=centroids,
            capacity=lambda area: max(1, int(round(area * scenario.capacity_per_area))),
            random=self.random,
            bounds=[[0.0, scenario.width], [0.0, scenario.height]],
        )

        placed = 0
        attempts = 0
        while placed < scenario.n_citizens and attempts < scenario.n_citizens * 10:
            attempts += 1
            pos = self.rng.uniform([0.0, 0.0], [scenario.width - 1e-6, scenario.height - 1e-6])
            try:
                Citizen(
                    self,
                    position=pos,
                    step_size=scenario.step_size,
                    relocation_prob=scenario.relocation_prob,
                )
                placed += 1
            except CellFullException:
                # Note: check whether a failed Citizen.__init__ leaves an orphan agent in model.agents!
                continue

        self.datacollector = DataCollector(
            model_reporters={
                "citizens": lambda m: len(m.agents),
                "total_blocked": lambda m: sum(a.blocked_moves for a in m.agents),
                "mean_distance": lambda m: (
                    sum(a.total_distance for a in m.agents) / len(m.agents) if m.agents else 0.0
                ),
                "full_territories": lambda m: sum(1 for c in m.territories.all_cells if c.is_full),
            }
        )
        self.datacollector.collect(self)

    def step(self) -> None:
        self.agents.shuffle_do("step")
        self.datacollector.collect(self)
