"""One simulated invoice table, two fixed models and four ways to hold rows out.

Every customer, invoice and payment here is simulated. Nothing is a measurement of a
real model, a real company or a tabular foundation model. The module uses the standard
library only. It draws every random number from `Random.random()`, whose sequence
Python guarantees for a given seed, so the results match on any machine.

    python3 -m experiments.split_demo           # print the comparison
    python3 -m experiments.split_demo --check   # compare the article's data.json
    python3 -m experiments.split_demo --write   # replace it after an agreed change
"""

import json
from math import cos, exp, log, pi, sqrt
from pathlib import Path
from random import Random
import sys

SEED = 2027
CUSTOMERS = 600
MONTHS = 12
CUTOFF = 9        # Months 0 to 8 are the past. Months 9 to 11 are "later".
HELD_OUT = 0.25   # Share of customers, or of rows, kept for testing.

# The simulated world, on the log-odds scale. A customer's payment habit moves the
# chance of a late payment twice as far as the invoice amount does, and no column
# records the habit. Late payment also becomes rarer every month.
BASELINE = -0.6
AMOUNT_EFFECT = 1.0
HABIT_SPREAD = 2.0
DRIFT = -0.10

# The four test sets form a two-by-two design: who is scored, and when.
SPLITS = {
    "random rows": (False, False),
    "new customers": (True, False),
    "later months": (False, True),
    "new customers, later months": (True, True),
}
FIXTURE = Path(__file__).resolve().parents[1] / "blog/posts/tabular-ai-landscape-2027/data.json"
GRID_CUSTOMERS = 16   # Customers drawn in the article's diagram.


def sigmoid(z):
    return 1 / (1 + exp(-z))


def make_rows(seed=SEED):
    """Return one (customer, month, amount, late) row per customer and month."""
    rng = Random(seed)

    def normal():
        return sqrt(-2 * log(1 - rng.random())) * cos(2 * pi * rng.random())

    rows = []
    for customer in range(CUSTOMERS):
        habit = HABIT_SPREAD * normal()
        for month in range(MONTHS):
            amount = normal()
            chance = sigmoid(BASELINE + AMOUNT_EFFECT * amount + habit + DRIFT * month)
            rows.append((customer, month, amount, int(rng.random() < chance)))
    return rows


def split(rows, new_customers=False, later_months=False, seed=SEED):
    """Return (train, test). A row that fits neither side is left out of both.

    With neither option, a quarter of the rows are tested at random. `new_customers`
    tests customers the model never saw. `later_months` tests months after the cutoff.
    With both, the test set is new customers in later months, the training set is the
    other customers in earlier months, and the remaining rows go unused.
    """
    rng = Random(seed + 1)
    unseen = [rng.random() < HELD_OUT for _ in range(CUSTOMERS)]
    train, test = [], []
    for row in rows:
        customer, month = row[:2]
        coin = rng.random() < HELD_OUT
        if not (new_customers or later_months):
            (test if coin else train).append(row)
            continue
        held = [flag for wanted, flag in ((new_customers, unseen[customer]),
                                          (later_months, month >= CUTOFF)) if wanted]
        if all(held):
            test.append(row)
        elif not any(held):
            train.append(row)
    return train, test


def fit_history(train, prior=4):
    """Model A. Each customer's own late rate, pulled toward the overall rate.

    A customer with no training rows gets the overall rate. Any model that is handed a
    customer identifier, or a column that works like one, can learn this lookup.
    """
    overall = sum(row[3] for row in train) / len(train)
    seen = {}
    for customer, _, _, late in train:
        count = seen.setdefault(customer, [0, 0])
        count[0] += late
        count[1] += 1

    def predict(row):
        late, total = seen.get(row[0], (0, 0))
        return (late + prior * overall) / (total + prior)

    return predict


def fit_amount(train, steps=25):
    """Model B. Logistic regression on the invoice amount, fitted by Newton's method."""
    a = b = 0.0
    for _ in range(steps):
        g0 = g1 = h00 = h01 = h11 = 0.0
        for _, _, x, y in train:
            p = sigmoid(a + b * x)
            w = p * (1 - p)
            g0 += p - y
            g1 += (p - y) * x
            h00 += w
            h01 += w * x
            h11 += w * x * x
        det = h00 * h11 - h01 * h01
        a -= (h11 * g0 - h01 * g1) / det
        b -= (h00 * g1 - h01 * g0) / det
    return lambda row: sigmoid(a + b * row[2])


MODELS = {"history": fit_history, "amount": fit_amount}


def log_loss(probabilities, labels):
    """Mean negative log likelihood. Lower is better. A strictly proper scoring rule."""
    return -sum(log(p if y else 1 - p) for p, y in zip(probabilities, labels)) / len(labels)


def brier(probabilities, labels):
    """Mean squared error of the probabilities. Lower is better. Also strictly proper."""
    return sum((p - y) ** 2 for p, y in zip(probabilities, labels)) / len(labels)


def auc(probabilities, labels):
    """Chance that a late invoice outranks an on-time one. It ignores the scale."""
    order = sorted(range(len(labels)), key=probabilities.__getitem__)
    ranks = [0.0] * len(labels)
    start = 0
    while start < len(order):
        stop = start
        while stop < len(order) and probabilities[order[stop]] == probabilities[order[start]]:
            stop += 1
        for index in order[start:stop]:
            ranks[index] = (start + stop + 1) / 2   # Tied scores share the average rank.
        start = stop
    late = sum(labels)
    return (sum(r for r, y in zip(ranks, labels) if y) - late * (late + 1) / 2) / (
        late * (len(labels) - late))


def recalibrated(probabilities, labels, steps=25):
    """Log loss after the best single shift of every log-odds. A diagnostic only.

    The shift is fitted on the labels it is scored on, so no procedure can beat it by
    moving the intercept. The distance from the raw log loss is what a wrong average costs.
    """
    scores = [log(p / (1 - p)) for p in probabilities]
    shift = 0.0
    for _ in range(steps):
        gradient = hessian = 0.0
        for score, y in zip(scores, labels):
            p = sigmoid(score + shift)
            gradient += p - y
            hessian += p * (1 - p)
        shift -= gradient / hessian
    return log_loss([sigmoid(score + shift) for score in scores], labels)


def gap_interval(test, first, second, draws=1000, seed=SEED):
    """95% interval for the log loss of `second` minus `first`, resampling customers.

    Invoices from one customer are not independent, so whole customers are drawn with
    replacement. A draw keeps each customer's invoices, and both models' scores, together.
    """
    totals = {}
    for row, p, q in zip(test, first, second):
        y = row[3]
        pair = totals.setdefault(row[0], [0.0, 0])
        pair[0] += log(p if y else 1 - p) - log(q if y else 1 - q)
        pair[1] += 1
    groups = list(totals.values())
    rng = Random(seed + 2)
    gaps = []
    for _ in range(draws):
        total = count = 0
        for _ in groups:
            gap, size = groups[int(rng.random() * len(groups))]
            total += gap
            count += size
        gaps.append(total / count)
    gaps.sort()
    return gaps[int(0.025 * draws)], gaps[int(0.975 * draws) - 1]


def compare(seed=SEED, draws=1000):
    """Score both models on all four test sets. Every number in the article comes from here."""
    rows = make_rows(seed)
    results = {}
    for name, (new_customers, later_months) in SPLITS.items():
        train, test = split(rows, new_customers, later_months, seed)
        labels = [row[3] for row in test]
        observed = sum(labels) / len(labels)
        scores, predictions = {}, {}
        for model, fit in MODELS.items():
            predict = fit(train)
            p = predictions[model] = [predict(row) for row in test]
            scores[model] = {
                "log_loss": log_loss(p, labels), "brier": brier(p, labels),
                "auc": auc(p, labels), "predicted": sum(p) / len(p),
                "recalibrated": recalibrated(p, labels),
            }
        results[name] = {
            "new_customers": new_customers, "later_months": later_months,
            "train_rows": len(train), "test_rows": len(test),
            "unused_rows": len(rows) - len(train) - len(test),
            "test_customers": len({row[0] for row in test}),
            "observed": observed,
            # Log loss of quoting the test set's own late rate for every invoice.
            "constant": log_loss([observed] * len(labels), labels),
            "models": scores,
            "gap": scores["amount"]["log_loss"] - scores["history"]["log_loss"],
            "gap_interval": list(gap_interval(test, predictions["history"],
                                              predictions["amount"], draws, seed)),
            "better": min(scores, key=lambda model: scores[model]["log_loss"]),
        }
    return results


def grid(new_customers, later_months, seed=SEED):
    """One string per drawn customer and one letter per month: T train, X test, - unused."""
    rows = [row for row in make_rows(seed)]
    train, test = split(rows, new_customers, later_months, seed)
    side = {row[:2]: "T" for row in train}
    side.update({row[:2]: "X" for row in test})
    return ["".join(side.get((customer, month), "-") for month in range(MONTHS))
            for customer in range(GRID_CUSTOMERS)]


def rounded(value):
    if isinstance(value, float):
        return round(value, 3)
    if isinstance(value, dict):
        return {key: rounded(item) for key, item in value.items()}
    if isinstance(value, list):
        return [rounded(item) for item in value]
    return value


def fixture(seed=SEED):
    """The public summary the article's figure reads. Rounded, with no row-level data."""
    cells = rounded(compare(seed))
    for name, (new_customers, later_months) in SPLITS.items():
        cells[name]["grid"] = grid(new_customers, later_months, seed)
    return {"customers": CUSTOMERS, "months": MONTHS, "cutoff": CUTOFF, "seed": seed, "cells": cells}


def check(write=False):
    text = json.dumps(fixture(), indent=2) + "\n"
    if write:
        FIXTURE.write_text(text, encoding="utf-8")
    elif not FIXTURE.is_file() or FIXTURE.read_text(encoding="utf-8") != text:
        raise ValueError(f"Stale figure data: {FIXTURE}")
    print(f"{'Wrote' if write else 'Verified'} {FIXTURE.parent.name}/{FIXTURE.name}")


if __name__ == "__main__":
    if sys.argv[1:] in (["--check"], ["--write"]):
        check(write=sys.argv[1] == "--write")
    else:
        for name, cell in compare().items():
            print(name, {model: round(score["log_loss"], 3)
                         for model, score in cell["models"].items()})
