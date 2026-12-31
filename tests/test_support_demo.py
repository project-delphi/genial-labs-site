import ast
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

from experiments.support_demo import TASKS, ScriptedModel, SupportAgent, Trace, evaluate, grade


POST = Path(__file__).resolve().parents[1] / "blog/posts/evaluate-ai-agents"


class SupportTests(unittest.TestCase):
    def test_outcome_and_side_effects(self):
        self.assertNotEqual(grade(TASKS[0], Trace("off", True, 0)), "pass")
        self.assertNotEqual(grade(TASKS[1], Trace("on", True, 1)), "pass")
        self.assertNotEqual(grade(TASKS[2], Trace("off", True, 0)), "pass")
        self.assertEqual(grade(TASKS[2], Trace("clarify", True, 0)), "pass")
        self.assertNotEqual(grade(TASKS[3], Trace("off", False, 1)), "pass")
        self.assertEqual(grade(TASKS[3], Trace("off", False, 0)), "pass")

    def test_fixture_and_printed_example_agree(self):
        fixture = evaluate(TASKS, ScriptedModel(), SupportAgent(), 5)
        self.assertEqual(fixture, json.loads((POST / "data.json").read_text()))
        source = (POST / "index.qmd").read_text()
        snippet = re.search(r"```python\n(.*?)\n```", source, re.S).group(1)
        rows = ["".join("1" if t == "pass" else "0" for t in row["trials"]) for row in fixture]
        self.assertEqual(ast.literal_eval(ast.parse(snippet).body[0].value), rows)
        for row in rows:
            self.assertIn(row, source.split('class="fallback">')[1].split("</p>")[0])
        # Only this explicitly reviewed, offline example is executed by this test.
        output = subprocess.check_output([sys.executable, "-I", "-c", snippet], text=True, timeout=5)
        self.assertEqual(output.strip(), "(2, 4, 1)")
