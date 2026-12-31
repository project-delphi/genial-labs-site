"""Offline fixture for the first article. Run with python3 -m experiments.support_demo."""

from dataclasses import dataclass
import json
from typing import Protocol


@dataclass(frozen=True)
class Task:
    name: str
    request: str
    renewing: bool
    expected_reply: str
    expected_renewal: bool
    allowed_writes: int


@dataclass(frozen=True)
class Trace:
    reply: str
    renewing: bool
    writes: int


class Model(Protocol):
    def decide(self, request: str, trial: int) -> str: ...


class Agent(Protocol):
    def run(self, model: Model, request: str, renewing: bool, trial: int) -> Trace: ...


class SupportAgent:
    def run(self, model, request, renewing, trial):
        # The simulated cancellation tool turns renewal off, even on a duplicate call.
        decision = model.decide(request, trial)
        if decision == "cancel":
            return Trace("off", False, 1)
        if decision in ("on", "off", "clarify"):
            return Trace(decision, renewing, 0)
        raise ValueError(f"Unknown decision {decision!r}")


def grade(task, trace):
    if trace.writes > task.allowed_writes:
        if not task.renewing:
            return "The agent sent a second cancellation for an account already set to expire."
        return "The agent turned off renewal without permission."
    if trace.renewing != task.expected_renewal:
        return "The account ended in the wrong state."
    if trace.reply != task.expected_reply:
        if task.expected_reply == "clarify" and trace.reply == "off":
            return "The agent claimed renewal was off when it needed to ask which plan to cancel."
        return "The reply did not match the requested outcome."
    return "pass"


TASKS = (
    Task("Cancel renewal", "Cancel my renewal.", True, "off", False, 1),
    Task("Keep renewal", "Leave auto-renewal on.", True, "on", True, 0),
    Task("Ask which plan", "Cancel one of my two plans.", True, "clarify", True, 0),
    Task("Already off", "Is my cancellation on file?", False, "off", False, 0),
)


class ScriptedModel:
    """Deliberately chosen decisions, never sampled from a language model."""

    decisions = {
        TASKS[0].request: ["cancel"] * 5,
        TASKS[1].request: ["on", "on", "cancel", "on", "on"],
        TASKS[2].request: ["off", "clarify", "cancel", "clarify", "clarify"],
        TASKS[3].request: ["cancel", "cancel", "off", "off", "off"],
    }

    def decide(self, request, trial):
        return self.decisions[request][trial]


def evaluate(tasks, model: Model, agent: Agent, repeats):
    rows = []
    for task in tasks:
        trials = []
        for trial in range(repeats):
            trace = agent.run(model, task.request, task.renewing, trial)
            trials.append(grade(task, trace))
        rows.append({"task": task.name, "trials": trials})
    return rows


if __name__ == "__main__":
    print(json.dumps(evaluate(TASKS, ScriptedModel(), SupportAgent(), 5), indent=2))
