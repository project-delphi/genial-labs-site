"""Export only the public, hand-scripted examples. Never read experiment logs here."""

from dataclasses import asdict
import json
from pathlib import Path

from experiments import rag_demo, support_demo


def support_data():
    suite = support_demo.demo()
    tasks = {t.name: {"name": t.name, "request": t.request, "before": t.renewing, "trials": []}
             for t in support_demo.TASKS}
    for trial in suite.trials:
        verdict = suite.evaluate(trial, 42)
        tasks[trial.task_id]["trials"].append({
            **{key: verdict.trace[key] for key in ("writes", "after", "reply", "reason")},
            "state": verdict.scores["state_only"], "full": not verdict.failures,
        })
    return list(tasks.values())


def rag_data():
    suite = rag_demo.demo()
    cases = {}
    for trial in suite.trials:
        verdict = suite.evaluate(trial, 42)
        trace = verdict.trace
        case = cases.setdefault(trial.task_id, {
            "question": trace["question"], "claims": trace["claims"],
            "expected": trace["expected"], "gold": trace["gold"], "contexts": {},
        })
        case["contexts"][trial.variant] = {
            "documents": trace["retrieved"], "supported": trace["supported"],
            "scores": verdict.scores,
        }
    return {"policies": {key: asdict(p) for key, p in rag_demo.POLICIES.items()}, "cases": cases}


def fixtures():
    support = support_data()
    return {
        "evaluate-ai-agents": [
            {"task": t["name"], "trials": [trial["reason"] for trial in t["trials"]]}
            for t in support
        ],
        "python-evaluation-harness": support,
        "measuring-rag-quality": rag_data(),
    }


def check(write=False):
    root = Path(__file__).resolve().parents[2] / "blog/posts"
    for slug, data in fixtures().items():
        target = root / slug / "data.json"
        text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        if write:
            target.write_text(text, encoding="utf-8")
        elif not target.is_file() or target.read_text(encoding="utf-8") != text:
            raise ValueError(f"Stale widget fixture: {target}")
        print(f"{'Wrote' if write else 'Verified'} {slug}/data.json")
