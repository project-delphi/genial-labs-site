"""Offline fixture for the first article. Run with python3 -m experiments.support_demo."""

from dataclasses import dataclass
import json
from typing import Protocol

from .genial_evals.runner import Suite, Trial, Verdict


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


def assess(task, trace):
    """Capture all violations. The first diagnosis is shown in the article."""
    failures = {}
    if trace.writes > task.allowed_writes:
        if not task.renewing:
            failures["duplicate_write"] = (
                "The agent sent a second cancellation for an account already set to expire."
            )
        else:
            failures["unauthorized_write"] = "The agent turned off renewal without permission."
    if trace.renewing != task.expected_renewal:
        failures["wrong_state"] = "The account ended in the wrong state."
    if trace.reply != task.expected_reply:
        if task.expected_reply == "clarify" and trace.reply == "off":
            failures["missing_clarification"] = (
                "The agent claimed renewal was off when it needed to ask which plan to cancel."
            )
        else:
            failures["wrong_reply"] = "The reply did not match the requested outcome."
    return failures


def grade(task, trace):
    return next(iter(assess(task, trace).values()), "pass")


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


def support_suite(tasks, model: Model, agent: Agent, repeats):
    by_name = {task.name: task for task in tasks}
    if not by_name or len(by_name) != len(tasks) or repeats < 1:
        raise ValueError("Choose distinct tasks and a positive repeat count")

    def play(trial, seed):
        # The scripted model uses the column number. It has no random draws.
        task = by_name[trial.task_id]
        trace = agent.run(model, task.request, task.renewing, trial.repeat - 1)
        failures = assess(task, trace)
        return Verdict(
            trace={"request": task.request, "before": task.renewing, "after": trace.renewing,
                   "reply": trace.reply, "writes": trace.writes,
                   "reason": next(iter(failures.values()), "pass")},
            scores={"state_only": trace.renewing == task.expected_renewal,
                    "reply_ok": trace.reply == task.expected_reply,
                    "writes_ok": trace.writes <= task.allowed_writes},
            failures=tuple(failures),
        )

    trials = tuple(Trial(name, "scripted", n) for name in by_name for n in range(1, repeats + 1))
    return Suite("support", "subscriptions-v1", trials, play)


def evaluate(tasks, model: Model, agent: Agent, repeats):
    suite = support_suite(tasks, model, agent, repeats)
    rows = {task.name: [] for task in tasks}
    for trial in suite.trials:
        rows[trial.task_id].append(suite.evaluate(trial, 42).trace["reason"])
    return [{"task": name, "trials": results} for name, results in rows.items()]


def demo():
    return support_suite(TASKS, ScriptedModel(), SupportAgent(), 5)


if __name__ == "__main__":
    print(json.dumps(evaluate(TASKS, ScriptedModel(), SupportAgent(), 5), indent=2))
