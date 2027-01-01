"""The 2027 landscape article. Its simulation, tables, chart and prose must agree."""

from contextlib import redirect_stdout
import io
from pathlib import Path
import re
import subprocess
import sys
import unittest

from experiments import split_demo

ROOT = Path(__file__).resolve().parents[1]
QMD = (ROOT / "blog/posts/tabular-ai-landscape-2027/index.qmd").read_text(encoding="utf-8")
PROSE = " ".join(QMD.split())


def figure(name):
    """The raw HTML of one figure, found by the last class in its tag."""
    return re.search(rf'<figure class="[^"]*{name}"[^>]*>(.*?)</figure>', QMD, re.S)[1]


def plain(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def rows(html):
    """Each table row as the text of its cells."""
    return [[plain(cell) for cell in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)]
            for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)]


class Simulation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = split_demo.compare()

    def test_figure_data_is_current(self):
        with redirect_stdout(io.StringIO()):
            split_demo.check()

    def test_displayed_code_prints_the_displayed_output(self):
        code, = re.findall(r"```python\n(.*?)\n```", QMD, re.S)
        shown, = re.findall(r"```text\n(.*?)\n```", QMD, re.S)
        actual = subprocess.check_output([sys.executable, "-c", code], cwd=ROOT, text=True, timeout=60)
        self.assertEqual(actual.splitlines(), shown.splitlines())

    def test_each_split_holds_out_what_it_names(self):
        everything = split_demo.make_rows()
        for name, (new_customers, later_months) in split_demo.SPLITS.items():
            train, test = split_demo.split(everything, new_customers, later_months)
            self.assertFalse(set(train) & set(test), name)
            if new_customers:
                self.assertFalse({row[0] for row in train} & {row[0] for row in test}, name)
            if later_months:
                self.assertLess(max(row[1] for row in train), min(row[1] for row in test), name)
            # Only the strictest split has to leave rows out of both sides.
            self.assertEqual(len(train) + len(test) < len(everything), new_customers and later_months, name)

    def test_lab_table_quotes_the_simulation(self):
        def signed(value):
            return f"{value:+.3f}".replace("-", "−")

        table = figure("split-lab")
        expected = []
        for name, cell in self.results.items():
            a, b = (cell["models"][model]["log_loss"] for model in ("history", "amount"))
            low, high = cell["gap_interval"]
            expected.append([f"{name.capitalize()} {cell['test_rows']:,} invoices", f"{a:.3f}", f"{b:.3f}",
                             f"{signed(cell['gap'])} {signed(low)} to {signed(high)}"])
            # Bold marks the lower loss in each row.
            row = re.search(rf'<tr data-split="{name}">(.*?)</tr>', table, re.S)[1]
            self.assertEqual(re.findall(r"<strong>(.*?)</strong>", row), [f"{min(a, b):.3f}"])
        self.assertEqual(rows(table)[1:], expected)

    def test_prose_quotes_the_simulation(self):
        random, new, later, both = self.results.values()
        for claim in (
            f"{split_demo.CUSTOMERS} customers with {split_demo.MONTHS} monthly invoices each",
            f"Model A leads by {random['gap']:.3f} and the interval excludes zero",
            f"its AUC falls to {new['models']['history']['auc']:.2f}",
            "both AUCs hold, at {:.2f} and {:.2f}".format(*(m["auc"] for m in later["models"].values())),
            "forecast {:.1%} and {:.1%} of invoices late, and {:.1%} were".format(
                *(m["predicted"] for m in later["models"].values()), later["observed"]),
            "cuts its loss from {log_loss:.3f} to {recalibrated:.3f}, an eighth of the gap".format(
                **later["models"]["history"]),
            f"better than the {random['models']['history']['log_loss']:.3f} on random rows, because a "
            f"{later['observed']:.0%} event is less uncertain than a {random['observed']:.0%} one",
            f"{both['test_rows']} test invoices from {both['test_customers']} customers. The gap halves, "
            "and its interval nearly doubles and now includes zero",
        ):
            self.assertIn(claim, PROSE)
        self.assertAlmostEqual(both["gap"] / new["gap"], 1 / 2, delta=0.05)
        widths = [high - low for low, high in (new["gap_interval"], both["gap_interval"])]
        self.assertTrue(1.8 < widths[1] / widths[0] < 2, widths)
        drifted = later["models"]["history"]
        self.assertAlmostEqual((drifted["log_loss"] - drifted["recalibrated"]) / later["gap"], 1 / 8, delta=0.01)
        # The lower loss comes from the rarer event. Against a constant forecast of each
        # test set's own late rate, the drifted model gains slightly less.
        gains = [cell["constant"] - cell["models"]["history"]["log_loss"] for cell in (random, later)]
        self.assertGreater(gains[0], gains[1])
        self.assertEqual([cell["better"] for cell in (random, new, later, both)],
                         ["history", "amount", "history", "amount"])
        self.assertEqual([cell["gap_interval"][0] < 0 < cell["gap_interval"][1]
                          for cell in (random, new, later, both)], [False, False, False, True])


class Charts(unittest.TestCase):
    """Leaderboard values are typed in three places: position, tooltip and table."""

    def setUp(self):
        self.html = figure("regimes")
        self.slices = {}
        for block in re.findall(r'<div class="slice">(.*?)</div>\s*<p class="verdict(.*?)</p>', self.html, re.S):
            name, datasets = re.search(r"<strong>(.*?)</strong> <span>(\d+) datasets</span>", block[0]).groups()
            marks = re.findall(r'<i class="(\w+)" style="--lo:(\d+);--at:(\d+);--hi:(\d+)" title="(.*?)"></i>',
                               block[0])
            self.slices[name] = (int(datasets), marks, block[1].split(">")[1])

    def test_positions_tooltips_and_table_agree(self):
        table = {row[0]: row[1:] for row in rows(self.html) if len(row) == 4}
        models = table.pop("Slice")
        self.assertEqual(list(table), list(self.slices))
        self.assertEqual(re.findall(r"</i><strong>(.*?)</strong>", self.html), models)
        for name, (_, marks, _) in self.slices.items():
            self.assertEqual([mark[0] for mark in marks], ["tfm", "mlp", "gbdt"], name)
            for (_, low, at, high, title), model, cell in zip(marks, models, table[name]):
                self.assertEqual(title, f"{model}: {at} ({low} to {high})")
                self.assertEqual(cell, f"{at} {low} to {high}")
                self.assertTrue(1000 <= int(low) <= int(at) <= int(high) <= 1800, title)

    def test_verdicts_follow_the_intervals(self):
        verdicts = {}
        for name, (_, marks, verdict) in self.slices.items():
            (low, high), *others = [(int(mark[1]), int(mark[3])) for mark in marks]
            leads = low > max(top for _, top in others)
            self.assertEqual(verdict, "TFM leads" if leads else "No clear leader", name)
            # Every slice without a leader is one where all three intervals overlap.
            self.assertEqual(max(low, *(bottom for bottom, _ in others))
                             <= min(high, *(top for _, top in others)), not leads, name)
            verdicts[name] = leads
        self.assertEqual([name for name, leads in verdicts.items() if not leads],
                         ["Temporal", "Grouped", "Above 100,000"])

    def test_counts_and_quoted_lead(self):
        counts = [datasets for datasets, _, _ in self.slices.values()]
        self.assertEqual((sum(counts[1:4]), sum(counts[4:])), (counts[0], counts[0]))
        tfm, mlp = (int(mark[2]) for mark in self.slices["Random"][1][:2])
        self.assertIn(f"beats the tuned MLP by {tfm - mlp} points, an expected win on about six datasets in seven",
                      PROSE)
        self.assertAlmostEqual(1 / (1 + 10 ** ((mlp - tfm) / 400)), 6 / 7, delta=0.01)
        bars = re.findall(r"--kept: ([\d.]+)%\">(\d+) kept <span>of ([\d,]+) candidates", figure("funnel"))
        self.assertEqual(len(bars), 2)
        for width, kept, candidates in bars:
            self.assertEqual(width, f"{100 * int(kept) / int(candidates.replace(',', '')):.1f}")


if __name__ == "__main__":
    unittest.main()
