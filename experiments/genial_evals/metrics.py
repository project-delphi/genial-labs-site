"""Summaries give each request equal weight and keep repeated trials together."""

from collections import Counter, defaultdict
from math import ceil
from random import Random
from statistics import mean, median


def _group(rows, score):
    if len({row["variant"] for row in rows}) > 1:
        raise ValueError("Select one variant before summarizing trials")
    groups = defaultdict(dict)
    for row in rows:
        key = row["task_id"]
        repeat = row["repeat"]
        if repeat in groups[key]:
            raise ValueError("Select one variant with one result per task and repeat")
        result = row["passed"] if score == "passed" else row["scores"].get(score)
        if row["status"] != "completed":
            result = False
        if type(result) is not bool:
            raise ValueError(f"{score} must be a Boolean outcome for every trial")
        groups[key][repeat] = result
    if not groups:
        raise ValueError("A summary requires trials")
    repeats = set(range(1, len(next(iter(groups.values()))) + 1))
    if any(set(group) != repeats for group in groups.values()):
        raise ValueError("Cannot compare unequal or incomplete repeat sets")
    return groups


def summarize(rows, score="passed"):
    groups = _group(rows, score)
    outcomes = list(groups.values())
    latencies = sorted(row["latency_ms"] for row in rows)
    cost = sum(row["cost_usd"] for row in rows)
    successes = sum(sum(group.values()) for group in outcomes)
    return {
        "tasks": len(groups), "trials": len(rows), "k": len(outcomes[0]),
        "successes": successes, "success_rate": mean(mean(g.values()) for g in outcomes),
        "first": mean(g[1] for g in outcomes),
        "any": mean(any(g.values()) for g in outcomes),
        "all": mean(all(g.values()) for g in outcomes),
        "status": dict(Counter(row["status"] for row in rows)),
        "median_ms": median(latencies), "p95_ms": latencies[ceil(0.95 * len(rows)) - 1],
        "cost_usd": cost, "cost_per_success_usd": cost / successes if successes else None,
    }


def paired_change(before, after, *, before_score="passed", after_score="passed",
                  seed=42, draws=2000):
    """Percentile interval for the mean change in success, resampling paired tasks."""
    left, right = _group(before, before_score), _group(after, after_score)
    if left.keys() != right.keys() or any(left[t].keys() != right[t].keys() for t in left):
        raise ValueError("A paired comparison requires matching task and repeat IDs")
    if len(left) < 2 or draws < 40:
        raise ValueError("Use at least two tasks and 40 bootstrap samples")
    changes = [mean(right[t].values()) - mean(left[t].values()) for t in sorted(left)]
    rng = Random(seed)
    estimates = sorted(mean(rng.choices(changes, k=len(changes))) for _ in range(draws))
    return {"delta": round(mean(changes), 12), "tasks": len(changes),
            "interval_95": [round(estimates[ceil(q * draws) - 1], 12) for q in (0.025, 0.975)]}
