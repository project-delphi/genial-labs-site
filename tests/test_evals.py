"""Offline contracts for all three articles. No model downloads or API calls."""

from dataclasses import replace
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from experiments import rag_demo as rag
from experiments import support_demo as support
from experiments.genial_evals import fixtures, metrics, runner
from experiments.genial_evals.__main__ import report

ROOT = Path(__file__).resolve().parents[1]


def play(suite):
    return [runner.run_trial(suite, trial, 42) for trial in suite.trials]


class Checkpoints(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "local"
        self.suite = support.demo()

    def test_pause_resume_and_replay(self):
        evaluate = Mock(wraps=self.suite.evaluate)
        suite = replace(self.suite, evaluate=evaluate)
        part = runner.run(suite, self.folder, limit=6)
        self.assertEqual(len(part), 6)
        complete = runner.run(suite, self.folder)
        self.assertEqual(complete[:6], part)
        self.assertEqual(len(complete), 20)
        self.assertEqual(runner.run(suite, self.folder), complete)
        self.assertEqual(evaluate.call_count, 20)
        self.assertEqual(len({r["seed"] for r in complete}), 20)
        self.assertEqual(sum(r["cost_usd"] for r in complete), 0)
        self.assertEqual(json.loads((self.folder / "manifest.json").read_text())["split"], "illustration")

    def test_reject_mismatched_seed_suite_and_damaged_cache(self):
        runner.run(self.suite, self.folder, limit=2)
        for suite, seed in [(self.suite, 17), (rag.demo(), 42)]:
            with self.assertRaisesRegex(ValueError, "configuration changed"):
                runner.run(suite, self.folder, seed=seed)
        checkpoint = self.folder / "trials.jsonl"
        lines = checkpoint.read_text().splitlines(keepends=True)
        checkpoint.write_text(lines[1] + lines[0])
        with self.assertRaisesRegex(ValueError, "identity"):
            runner.run(self.suite, self.folder)

    def test_time_limit_stops_before_new_trial(self):
        with patch.object(runner, "perf_counter", side_effect=[0, 2]):
            self.assertEqual(runner.run(self.suite, self.folder, seconds=1), [])
        for bad in (0, -1, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                runner.run(self.suite, self.folder, seconds=bad)
        with self.assertRaises(ValueError):
            runner.run(self.suite, self.folder, limit=0)

    def test_timeout_cannot_disappear_from_denominator_or_leak_message(self):
        def timeout(trial, seed):
            raise TimeoutError("private provider details")

        rows = play(replace(self.suite, evaluate=timeout))
        self.assertNotIn("private", json.dumps(rows))
        for grader in ("state_only", "passed"):
            result = metrics.summarize(rows, grader)
            self.assertEqual(result["status"], {"timeout": 20})
            self.assertEqual(result["success_rate"], 0)
            self.assertIsNone(result["cost_per_success_usd"])


class Statistics(unittest.TestCase):
    def test_state_only_false_passes_and_consistency(self):
        rows = play(support.demo())
        misses = [(r["task_id"], r["repeat"]) for r in rows
                  if r["scores"]["state_only"] and not r["passed"]]
        self.assertEqual(misses, [("Ask which plan", 1), ("Already off", 1), ("Already off", 2)])
        self.assertEqual(metrics.summarize(rows, "state_only")["successes"], 18)
        result = metrics.summarize(rows)
        self.assertEqual(result["successes"], 15)
        self.assertEqual([result[k] for k in ("first", "any", "all")], [0.5, 1.0, 0.25])
        self.assertEqual(rows[7]["failures"], ["unauthorized_write", "wrong_state", "wrong_reply"])

    def test_paired_resampling_preserves_tasks_and_repeat_ids(self):
        rows = play(support.demo())
        change = metrics.paired_change(rows, rows[::-1], before_score="state_only")
        self.assertEqual(change["tasks"], 4)
        self.assertAlmostEqual(change["delta"], -3/20)
        self.assertEqual(change, metrics.paired_change(rows, rows, before_score="state_only"))
        # Repeating all five trials identically must not narrow a task-level interval.
        doubled = rows + [dict(r, repeat=r["repeat"] + 5) for r in rows]
        self.assertEqual(change, metrics.paired_change(doubled, doubled, before_score="state_only"))
        self.assertEqual(metrics.paired_change(rows, rows)["interval_95"], [0, 0])
        for invalid in ([], rows[1:], rows[5:], rows + rows[:1]):
            with self.assertRaises(ValueError):
                metrics.paired_change(rows, invalid)

    def test_latency_and_cost_include_failures(self):
        rows = play(support.demo())
        for i, row in enumerate(rows):
            row.update(latency_ms=i+1, cost_usd=1)
        result = metrics.summarize(rows)
        self.assertEqual(result["median_ms"], 10.5)
        self.assertEqual(result["p95_ms"], 19)
        self.assertAlmostEqual(result["cost_per_success_usd"], 20/15)

    def test_mixed_contexts_cannot_be_pooled_even_for_distinct_tasks(self):
        rows = play(rag.demo())
        with self.assertRaisesRegex(ValueError, "one variant"):
            metrics.summarize([rows[0], rows[4]])


class Retrieval(unittest.TestCase):
    def test_stale_source_can_support_a_wrong_claim(self):
        question = rag.QUESTIONS["outdated-policy"]
        found = rag.retrieve(question.text)
        self.assertEqual(found, ("access-v1",))
        grade = rag.assess(question, found, question.proposed)
        self.assertTrue(grade.scores["stale_source"])
        self.assertEqual(grade.scores["recall"], 0)
        self.assertEqual(grade.scores["grounding"], 1)
        self.assertEqual(grade.failures, ("wrong_answer",))

    def test_right_answer_and_partial_support(self):
        q = rag.QUESTIONS["two-claims"]
        for variant, expected in [("retrieved", 0.5), ("oracle", 1), ("empty", 0)]:
            result = rag.assess(q, rag.context(q, variant), q.proposed)
            self.assertTrue(result.scores["correct"])
            self.assertEqual(result.scores["grounding"], expected)
            self.assertEqual(result.scores["recall"], expected)
        self.assertEqual(set(rag.retrieve(q.text, k=2)), set(q.gold_ids))
        self.assertFalse(rag.retrieve("unrelated"))
        with self.assertRaises(ValueError):
            rag.retrieve(q.text, k=0)

    def test_abstentions_and_conditional_denominators(self):
        outside = rag.QUESTIONS["outside-policy"]
        result = rag.assess(outside, (), ())
        for key in ("recall", "correct", "grounding"):
            self.assertIsNone(result.scores[key])
        self.assertTrue(result.scores["abstention_ok"])
        self.assertIn("should_abstain", rag.assess(outside, (), ("Yes",)).failures)
        self.assertIn("unnecessary_abstention", rag.assess(rag.QUESTIONS["two-claims"], (), ()).failures)
        rows = play(rag.demo())
        self.assertEqual(len(rows), 18)
        for summary in report("rag", rows, 42).values():
            self.assertEqual(summary["recall"]["eligible"], 5)
            self.assertEqual(summary["grounding"]["eligible"], 4)
            self.assertEqual(summary["correct"], {"mean": 0.5, "eligible": 4})
            self.assertEqual(summary["abstention_ok"]["eligible"], 6)


class Articles(unittest.TestCase):
    def test_widget_inputs_match_fixtures(self):
        fixtures.check()

    def test_reviewed_exercises_reproduce_displayed_outputs(self):
        for slug, count, lines in [
            ("python-evaluation-harness", 3, [
                "True", "The agent sent a second cancellation for an account already set to expire.",
                "18 15",
            ]),
            ("measuring-rag-quality", 1, ["['access-v1']", "1.0 False"]),
        ]:
            qmd = (ROOT / "blog/posts" / slug / "index.qmd").read_text()
            blocks = re.findall(r"```python\n(.*?)\n```", qmd, re.S)
            self.assertEqual(len(blocks), count, f"Review the Python examples in {slug}")
            # The write-count assertions reuse the trace from the preceding block.
            actual = subprocess.check_output([sys.executable, "-c", "\n\n".join(blocks)], cwd=ROOT,
                                             text=True, timeout=5)
            self.assertEqual(actual.splitlines(), lines)
