"""Run one of the two fixed offline suites, or verify the three article datasets."""

import argparse
import json
from pathlib import Path
import re
from statistics import mean

from experiments import rag_demo, support_demo
from . import fixtures, metrics, runner


def report(name, rows, seed):
    if name == "support":
        return {
            "full_trace": metrics.summarize(rows),
            "state_only": metrics.summarize(rows, "state_only"),
            "illustrative_paired_change": metrics.paired_change(
                rows, rows, before_score="state_only", seed=seed),
        }
    results = {}
    for variant in rag_demo.CONTEXTS:
        group = [r for r in rows if r["variant"] == variant]
        summary = metrics.summarize(group)
        for metric in ("recall", "grounding", "correct", "abstention_ok"):
            values = [r["scores"][metric] for r in group if r["scores"].get(metric) is not None]
            summary[metric] = {"mean": mean(values) if values else None, "eligible": len(values)}
        results[variant] = summary
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    data = commands.add_parser("fixtures", help="Check the scripted Quarto data")
    data.add_argument("--write", action="store_true", help="Regenerate the three data.json files")
    runs = commands.add_parser("run", help="Run or resume a zero-cost scripted experiment")
    runs.add_argument("suite", choices=["support", "rag"])
    runs.add_argument("--id", required=True, help="Local run folder name")
    runs.add_argument("--seed", type=int, default=42)
    runs.add_argument("--limit", type=int, default=100, help="Maximum new trials per invocation")
    runs.add_argument("--seconds", type=float, default=30, help="Stop starting trials past this time")
    args = parser.parse_args()
    if args.command == "fixtures":
        return fixtures.check(args.write)
    if not re.fullmatch("[a-z0-9][a-z0-9_-]{0,63}", args.id):
        parser.error("Choose a short lowercase run ID without path separators")
    suite = {"support": support_demo.demo, "rag": rag_demo.demo}[args.suite]()
    directory = Path(__file__).resolve().parents[1] / "runs" / args.id
    rows = runner.run(suite, directory, seed=args.seed, limit=args.limit, seconds=args.seconds)
    print(f"Scripted {args.suite} · {len(rows)}/{len(suite.trials)} trials · {directory}")
    if len(rows) != len(suite.trials):
        print("Partial run. Resume with the same suite, ID and seed to report results.")
        return
    summary = report(args.suite, rows, args.seed)
    text = json.dumps(summary, indent=2, allow_nan=False)
    (directory / "summary.json").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
