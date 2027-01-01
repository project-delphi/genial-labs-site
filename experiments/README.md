# Reproduce the Genial Labs exercises

The first four articles on the [Genial Labs blog](https://genial-labs.com/blog/)
use the same offline runner. Every answer, policy and support request is
fictional. The examples test how the graders behave. They cannot estimate a
model’s reliability, latency or cost. The tabular landscape article has
[its own simulation](#tabular-landscape--choice-of-test-set).

## Run from the repository root

Use Python 3.9+ on macOS or Linux and Git. The runner uses the standard library.
Use `.venv/bin/python` in place of `python3` if the project has a virtual environment.

```sh
python3 -m experiments.genial_evals fixtures
python3 -m experiments.genial_evals run support --id support-review --seed 42 --limit 6
python3 -m experiments.genial_evals run support --id support-review --seed 42
python3 -m experiments.genial_evals run rag --id rag-review --seed 42
```

The first command compares all three `data.json` files with regenerated examples.
The next two demonstrate a pause after six trials and a resume to twenty. A
completed run reuses its records. For a fresh run, choose a new lowercase ID.
A change to the suite, seed, Python environment recorded in the manifest,
experiment source or Git revision requires a new ID.

Each directory under `experiments/runs/` stays out of Git and both site builds.

| File | Contents |
|---|---|
| `manifest.json` | Schema version, ordered trial plan, dataset, model, split, seed, source digest, commit, platform and Python version |
| `trials.jsonl` | One row per task, variant and repeat with seed, trace, scores, failure codes, status, elapsed time, token counts and cost |
| `summary.json` | Aggregates written by the CLI after the last trial |

The [runner](genial_evals/runner.py) locks the directory and atomically replaces
the small checkpoint after each trial. Resume checks the row order and identity
against the plan. `--limit` caps new trials per invocation (default 100).
`--seconds` stops starting new trials after the budget (default 30 seconds).
It cannot interrupt a call in progress. A task and repeat share a seed across
variants. The scripted answers ignore that seed. Timings measure local Python
work. Both suites make zero model calls and use zero tokens and retries.

## Articles 1, 2 and 4 · Support

[support_demo.py](support_demo.py) defines the four tasks. `Model.decide` picks
an action. `Agent.run` applies it to a fresh account and records the reply,
renewal state and write count. `assess` keeps every violation. `grade` returns
the first explanation for display. The full grader checks all three fields.

Five decisions per task produce 20 traces. Checking only the resulting account
state accepts 18. The full grader accepts 15. Inspect “Already off” runs 1 and 2
for duplicate cancellations, then “Ask which plan” run 1 for the missing question.
These three disagreements come from rescoring identical traces.

Under the full grader, two tasks pass on the first attempt, four pass at least
once and one passes every time. [metrics.py](genial_evals/metrics.py) gives each
task equal weight and counts timeouts and connection failures as failed attempts.
The paired change subtracts each task’s state-only pass rate from its full pass
rate, then averages the differences. The illustrative 95% percentile interval
resamples whole task pairs 2,000 times. Four hand-picked tasks provide no basis
for a population claim. Never treat the 20 attempts as independent tasks.

Article 4 changes only the list of tasks. The first two pass 9 of their 10 runs.
All four pass 15 of 20, with 5, 4, 3 and 3 passes per task. The first ten runs
are identical in both lists, so the pooled rate falls from 90% to 75% because
of the added tasks. `allowed_writes` is an upper limit. A trace with fewer
writes satisfies it, and the state check catches a missing cancellation.

## Article 3 · Retrieval

[rag_demo.py](rag_demo.py) holds each of six proposed answers fixed while
varying the evidence. `retrieved` selects the top match by distinct shared words,
including obsolete documents. `oracle` supplies the manually chosen current
sources. `empty` supplies none. The obsolete `access-v1` supports an answer that
contradicts `access-v2`. The two-claim case shows why one source may be insufficient.

| Check | Definition | Eligible cases per condition |
|---|---|---|
| Source recall | Fraction of required document IDs present | 5 with reference documents |
| Grounding | Fraction of proposed claims present verbatim in the supplied text | 4 with an answer |
| Correctness | Proposed claim set equals the current reference answer | 4 with an answer |
| Answer or abstain | Agent answers exactly when the current policy covers the question | All 6 |

The summary averages each check over its own eligible cases. A missing denominator
appears as `null` in the data and a dash in the exercise. A pass requires an
appropriate abstention or a correct, fully supported answer. Recall and source
age are diagnostic. Exact matching misses paraphrases. Changing the evidence here
tests the grader. Testing the generator would require new answers for each condition.

## Tabular landscape · Choice of test set

[split_demo.py](split_demo.py) simulates 600 customers with 12 monthly invoices
each. One fixed model memorizes each customer’s late rate. The other is a
logistic regression on the invoice amount. The same pair is scored on random
rows, on new customers, on later months, and on new customers in later months.

```sh
python3 -m experiments.split_demo
python3 -m experiments.split_demo --check
```

The first command prints both log losses for each test set. The second compares
the article’s `data.json` with a fresh run. After an agreed change, `--write`
replaces that file. The 95% interval on the gap resamples whole customers 1,000
times, because invoices from one customer are not independent.

Payment habits and a monthly drift are built into the data, so the result shows
what a split can hide. It cannot say how often that happens in real tables. No
tabular foundation model is measured. The leaderboard figures in the article are
quoted from public files at the revision named in its
[bibliography](../blog/posts/tabular-ai-landscape-2027/references.bib) and were
not reproduced here.

## Editing or extending the examples

For an agreed fixture change, edit the Python source and bump the dataset
version. Run `python3 -m experiments.genial_evals fixtures --write` to replace
all three public examples. Review the JSON diff, prose, fallbacks and expected
test outcomes together. [The exporter](genial_evals/fixtures.py) reads only
the scripted suites. Never copy run logs into the blog.

Use the [author checks](../CLAUDE.md#check-and-hand-back) before handoff.
The runner currently labels every job scripted and fixes usage and cost at zero.
Live adapters need separate accounting, deadlines, privacy review and approval.
See the [deferred experiments](../docs/editorial-roadmap.md#deferred-experiments).
