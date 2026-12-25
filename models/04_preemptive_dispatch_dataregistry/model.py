"""Preemptive emergency dispatch model using Actions, Mesa Signals, and DataRegistry."""

from __future__ import annotations

from dataclasses import dataclass

from mesa.experimental.actions import Action, HasActions
from mesa.experimental.data_collection import (
    DataRecorder,
    RecordingPolicy,
    TableDataSet,
)
from mesa.experimental.mesa_signals import HasEmitters, Observable, computed_property
from mesa.experimental.scenarios import Scenario
from mesa.time import Schedule

from mesa import Agent, Model


@dataclass
class Incident:
    """An incoming service request."""

    incident_id: int
    severity: int  # 1=routine, 2=urgent, 3=critical
    service_duration: float
    created_at: float


class RespondAction(Action):
    """Timed service action that can be preempted by higher-severity incidents."""

    def __init__(
        self,
        agent: Responder,
        incident: Incident,
        *,
        allow_preemption: bool,
    ) -> None:
        super().__init__(
            agent,
            duration=incident.service_duration,
            name=f"Respond(sev={incident.severity})",
            priority=float(incident.severity),
            interruptible=allow_preemption,
        )
        self.incident = incident

    def on_progress(self, delta: float) -> None:
        """Consume battery proportional to work completed in this attempt."""
        drain = self.duration * delta * self.model.scenario.battery_drain_per_time
        self.agent.battery = max(0.0, self.agent.battery - drain)

    def on_interrupt(self) -> None:
        """Re-queue the interrupted incident for later resumption or handoff."""
        self.model.preempted_count += 1
        self.model.requeue_action(self)

    def on_complete(self) -> None:
        """Record incident completion and response latency."""
        self.agent.completed_incidents += 1
        self.model.completed_count += 1
        if self.incident.severity == 3:
            self.model.critical_completed += 1
        self.model.incident_table.add_row(
            {
                "incident_id": self.incident.incident_id,
                "severity": self.incident.severity,
                "wait_time": float(self.model.time - self.incident.created_at),
                "outcome": "completed",
            }
        )


class RechargeAction(Action):
    """Non-preemptible recharge cycle triggered when battery drops below threshold."""

    def __init__(self, agent: Responder, duration: float = 4.0) -> None:
        super().__init__(
            agent,
            duration=duration,
            name="Recharge",
            priority=10.0,
            interruptible=False,
        )

    def on_progress(self, delta: float) -> None:
        """Restore battery proportional to recharge progress."""
        gain = 60.0 * delta
        self.agent.battery = min(100.0, self.agent.battery + gain)


class Responder(HasActions, HasEmitters, Agent):
    """Fleet unit that handles incidents, recharges when low, and supports preemption."""

    battery = Observable(fallback_value=100.0)

    def __init__(self, model: DispatchModel) -> None:
        super().__init__(model)
        self.battery = 100.0
        self.completed_incidents = 0

    @computed_property
    def is_low_battery(self) -> bool:
        """Whether battery is below the dispatchable threshold."""
        return self.battery < self.model.scenario.low_battery_threshold

    def should_interrupt(self, current: Action, incoming: Action) -> bool:
        """Preempt only when incoming priority strictly exceeds current and battery allows."""
        if self.is_low_battery:
            return False
        return current.interruptible and incoming.priority > current.priority

    def on_idle(self, previous: Action | None) -> None:
        """Recharge if low on battery; otherwise pick up queued work."""
        if self.is_low_battery:
            self.start_action(RechargeAction(self))
            return
        self.model.assign_next_to(self)


class DispatchScenario(Scenario):
    """Parameters for the preemptive dispatch model."""

    n_responders: int = 4
    arrival_interval: float = 2.0
    allow_preemption: bool = True
    low_battery_threshold: float = 25.0
    battery_drain_per_time: float = 4.0
    max_queue_size: int = 12


class DispatchModel(Model):
    """Event-driven dispatch model with DataRegistry + DataRecorder."""

    def __init__(
        self, scenario: DispatchScenario | type[DispatchScenario] = DispatchScenario
    ):
        super().__init__(scenario=scenario)
        self.next_incident_id = 1
        self.pending_incidents: list[Incident] = []
        self.preempted_actions: list[RespondAction] = []

        self.completed_count = 0
        self.critical_completed = 0
        self.dropped_count = 0
        self.preempted_count = 0

        self.responders = Responder.create_agents(self, self.scenario.n_responders)

        # Register datasets via experimental DataRegistry
        self.model_ds = self.data_registry.track_model(
            self,
            "dispatch_metrics",
            fields=[
                "completed_count",
                "critical_completed",
                "dropped_count",
                "preempted_count",
            ],
        )
        self.agent_ds = self.data_registry.track_agents(
            self.agents,
            "responder_state",
            fields=["battery", "completed_incidents"],
        )
        self.incident_table = self.data_registry.create_dataset(
            TableDataSet,
            "incidents",
            fields=["incident_id", "severity", "wait_time", "outcome"],
            schema={
                "incident_id": int,
                "severity": int,
                "wait_time": float,
                "outcome": str,
            },
        )
        self.data_recorder = DataRecorder(
            self,
            {
                "dispatch_metrics": RecordingPolicy(interval=2.0),
                "responder_state": RecordingPolicy(interval=5.0),
                "incidents": RecordingPolicy(interval=2.0),
            },
        )

        self.schedule_recurring(
            self._spawn_incident,
            Schedule(interval=self._next_arrival_interval, start=0.5),
        )

    def _next_arrival_interval(self, model: Model) -> float:
        """Sample exponential inter-arrival time using model.rng."""
        return max(0.1, float(model.rng.exponential(self.scenario.arrival_interval)))

    def _spawn_incident(self) -> None:
        """Generate an incident and dispatch or preempt a responder if possible."""
        severity = int(self.rng.choice([1, 2, 3], p=[0.55, 0.25, 0.20]))
        base_duration = {1: 4.0, 2: 5.5, 3: 7.0}[severity]
        duration = float(base_duration * self.rng.uniform(0.8, 1.2))
        incident = Incident(
            incident_id=self.next_incident_id,
            severity=severity,
            service_duration=duration,
            created_at=float(self.time),
        )
        self.next_incident_id += 1

        # 1. Try an idle responder with enough battery
        for responder in self.responders:
            if not responder.is_busy and not responder.is_low_battery:
                responder.start_action(
                    RespondAction(
                        responder,
                        incident,
                        allow_preemption=self.scenario.allow_preemption,
                    )
                )
                return

        # 2. Try preempting the lowest-priority busy responder if preemption is enabled
        if self.scenario.allow_preemption:
            busy = [
                r
                for r in self.responders
                if r.current_action is not None
                and isinstance(r.current_action, RespondAction)
                and not r.is_low_battery
            ]
            busy.sort(key=lambda r: r.current_action.priority)
            for responder in busy:
                candidate = RespondAction(
                    responder,
                    incident,
                    allow_preemption=True,
                )
                if responder.interrupt_for(candidate):
                    return

        # 3. Otherwise queue, or drop if queue is full
        if len(self.pending_incidents) < self.scenario.max_queue_size:
            self.pending_incidents.append(incident)
            self.pending_incidents.sort(key=lambda inc: (-inc.severity, inc.created_at))
        else:
            self.dropped_count += 1
            self.incident_table.add_row(
                {
                    "incident_id": incident.incident_id,
                    "severity": incident.severity,
                    "wait_time": float(self.time - incident.created_at),
                    "outcome": "dropped",
                }
            )

    def requeue_action(self, action: RespondAction) -> None:
        """Hold an interrupted RespondAction so its owner can resume it when idle."""
        self.preempted_actions.append(action)

    def assign_next_to(self, responder: Responder) -> None:
        """Assign highest-priority pending incident or resume responder's interrupted work."""
        # Prefer highest-severity pending incident over an interrupted lower-priority call
        own_interrupted = [
            act
            for act in self.preempted_actions
            if act.agent is responder and act.is_resumable
        ]
        top_pending_sev = (
            self.pending_incidents[0].severity if self.pending_incidents else 0
        )
        top_interrupted_sev = max(
            (a.incident.severity for a in own_interrupted), default=0
        )

        if top_pending_sev > top_interrupted_sev and self.pending_incidents:
            inc = self.pending_incidents.pop(0)
            responder.start_action(
                RespondAction(
                    responder,
                    inc,
                    allow_preemption=self.scenario.allow_preemption,
                )
            )
        elif own_interrupted:
            own_interrupted.sort(
                key=lambda a: (-a.incident.severity, a.incident.created_at)
            )
            act = own_interrupted[0]
            self.preempted_actions.remove(act)
            act.resume()
        elif self.pending_incidents:
            inc = self.pending_incidents.pop(0)
            responder.start_action(
                RespondAction(
                    responder,
                    inc,
                    allow_preemption=self.scenario.allow_preemption,
                )
            )
