"""Repeatable trials and resumable, local-only checkpoints for the teaching suites."""

from dataclasses import asdict, dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import subprocess
from time import perf_counter
from typing import Callable


@dataclass(frozen=True)
class Trial:
    task_id: str
    variant: str
    repeat: int  # One-based, like the displayed columns.


@dataclass(frozen=True)
class Verdict:
    trace: dict
    scores: dict
    failures: tuple = ()  # Most actionable diagnosis first.


@dataclass(frozen=True)
class Suite:
    name: str
    version: str
    trials: tuple
    evaluate: Callable[[Trial, int], Verdict]


def trial_seed(seed, trial):
    # Match the random draw for the same task and repeat across variants.
    key = json.dumps([seed, trial.task_id, trial.repeat]).encode()
    return int.from_bytes(hashlib.sha256(key).digest()[:4], "big")


def run_trial(suite, trial, seed):
    draw = trial_seed(seed, trial)
    start = perf_counter()
    try:
        verdict = suite.evaluate(trial, draw)
        status = "completed"
    except (TimeoutError, ConnectionError) as error:
        # Never serialize an exception message, which could contain a private URL.
        status = "timeout" if isinstance(error, TimeoutError) else "unavailable"
        verdict = Verdict({}, {}, (status,))
    return {
        **asdict(trial), "seed": draw, "status": status, "passed": not verdict.failures,
        "failures": list(verdict.failures), "scores": verdict.scores, "trace": verdict.trace,
        "latency_ms": round(1000 * (perf_counter() - start), 4),
        "input_tokens": 0, "output_tokens": 0, "cost_usd": 0,
    }


def manifest(suite, run_id, seed):
    root = Path(__file__).resolve().parents[1]
    files = sorted(root.glob("*.py")) + sorted((root / "genial_evals").glob("*.py"))
    digest = hashlib.sha256()
    for file in files:
        digest.update(str(file.relative_to(root)).encode() + b"\0" + file.read_bytes())
    git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True)
    return {
        "schema": 1, "run_id": run_id, "suite": suite.name, "dataset": suite.version,
        "model": "scripted", "split": "illustration", "seed": seed,
        "trials": [asdict(job) for job in suite.trials],
        "source_sha256": digest.hexdigest(), "git_revision": git.stdout.strip() or None,
        "python": platform.python_version(), "system": platform.system(),
        "machine": platform.machine(), "max_cost_usd": 0, "retries": 0,
    }


def _save(path, text):
    # Small offline runs fit in memory. Replace the whole file after each trial
    # so an interruption cannot leave a half-written JSON line.
    temporary = path.with_suffix(".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def run(suite, directory, *, seed=42, limit=100, seconds=30):
    """Resume the matching plan, doing at most 'limit' new trials this invocation."""
    import fcntl  # The local CLI runs on macOS and Linux.

    if limit < 1 or seconds <= 0 or not math.isfinite(seconds):
        raise ValueError("Set a positive trial limit and finite positive time budget")
    if not suite.trials or len(set(suite.trials)) != len(suite.trials):
        raise ValueError("The trial plan must be nonempty and unique")
    if directory.is_symlink():
        raise ValueError("A run directory cannot be a symlink")
    directory.mkdir(parents=True, exist_ok=True)
    plan = manifest(suite, directory.name, seed)
    metadata, records = directory / "manifest.json", directory / "trials.jsonl"
    with (directory / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if metadata.exists():
            if json.loads(metadata.read_text()) != plan:
                raise ValueError("Run configuration changed. Choose a new run ID.")
        elif records.exists():
            raise ValueError("Refusing to reuse trials without a manifest")
        else:
            _save(metadata, json.dumps(plan, indent=2) + "\n")

        rows = [json.loads(line) for line in records.read_text().splitlines()] if records.exists() else []
        if len(rows) > len(suite.trials):
            raise ValueError("More checkpoint rows than planned trials")
        for row, trial in zip(rows, suite.trials):
            expected = {**asdict(trial), "seed": trial_seed(seed, trial), "run_id": directory.name}
            if any(row.get(k) != v for k, v in expected.items()):
                raise ValueError("Checkpoint order or identity does not match the trial plan")

        deadline = perf_counter() + seconds
        for trial in suite.trials[len(rows):len(rows) + limit]:
            if perf_counter() >= deadline:
                break
            rows.append({"run_id": directory.name, **run_trial(suite, trial, seed)})
            _save(records, "".join(json.dumps(row, allow_nan=False) + "\n" for row in rows))
        return rows
