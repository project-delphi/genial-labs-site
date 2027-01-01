# Genial Labs editorial roadmap

The first four articles share a fictional subscription support agent. Readers
should be able to move from a release decision, through the implementation and
a diagnosis of a retrieval failure, to the choice of test cases. Keep each
article independently readable.
Use [the authoring guide](../CLAUDE.md) and [post template](post-template.qmd).

## Flagships

| Order | Article and folder | Evidence and review gate |
|---|---|---|
| 1 | [How to Evaluate an AI Agent Reliably](../blog/posts/evaluate-ai-agents/index.qmd) · live January 1, 2027 | Compare first, any and every run on the four scripted tasks. Confirm the example, widget and fallback all agree. |
| 2 | [Building an LLM Evaluation Harness in Python](../blog/posts/python-evaluation-harness/index.qmd) · scheduled for January 5, 2027 | Reproduce the three false passes and inspect the proposed write restrictions. |
| 3 | [Measuring RAG Quality: Retrieval, Grounding, and Failure Modes](../blog/posts/measuring-rag-quality/index.qmd) · scheduled for January 8, 2027 | Hold six scripted replies fixed and swap the evidence. Reproduce the outdated-policy result. Check the cases with missing denominators separately. |
| – | [Tabular Foundation Models vs. Gradient-Boosted Trees: The 2027 Landscape](../blog/posts/tabular-ai-landscape-2027/index.qmd) · scheduled for January 15, 2027 | Change only the test set and watch the better of two fixed models change. Recheck every leaderboard, license and company fact against its source before release. |

Articles 1–4 form the launch batch. On January 1, 2027 Ravi approved a
staggered release, one article every three or four days. Each is `draft: false`
with its release date, and the daily Pages build publishes it on that day. To
hold one back, set `draft: true` or move its date and merge before then.

Ravi assigned the tabular landscape separately, at up to 3,000 words. On
January 1, 2027 he approved it for release on January 15. Its leaderboard
figures come from the public boards of December 23, 2026, and its company facts
were checked on January 1, 2027.

Reproduce the exercises using the [offline guide](../experiments/README.md).
Article 3 separates source recall, claim support, correctness and the decision
to abstain. The toy grader uses exact matches against hand-written claims.
Start with [RAGAS](https://arxiv.org/abs/2309.15217) for background and verify
how its definitions and methods differ before citing it.

## Supporting articles in priority order

| # | Working question | Experiment or control |
|---|---|---|
| 4 | [What Belongs in an Agent Evaluation Dataset?](../blog/posts/agent-evaluation-dataset/index.qmd) · scheduled for January 12, 2027 | Add an ambiguous request and a read-only request to two routine ones. Hold the scripted runs and the full grader fixed. |
| 5 | Can two tool traces both be right? | Compare alternative paths under the same state constraints. |
| 6 | When can you trust an LLM judge? | Compare false acceptance and rejection against held-out human judgments. |
| 7 | When does one successful attempt count? | Compare retry policies with the cost of verification. |
| 8 | More tasks or more runs? | Allocate a fixed budget and resample whole tasks. |
| 9 | When should the agent ask for help? | Vary an escalation threshold on calibrated scores. |
| 10 | What does a correct answer cost? | Include retries, failures, latency and review time. |
| 11 | How large should a document chunk be? | Vary chunk size and overlap on one corpus. |
| 12 | Is reranking worth the delay? | Measure evidence recall and latency together. |
| 13 | What if retrieved documents disagree? | Swap current, obsolete and conflicting policies. |
| 14 | Does more context help? | Move the supporting sentence through irrelevant text. |
| 15 | What fits on a 16 GB M1 Pro? | Measure MLX memory, time to first token and decode speed. |
| 16 | How does tokenization affect the bill? | Compare prose, code and identifiers across tokenizers. |
| 17 | What do temperature and top-p change? | Sample a controlled token distribution. |
| 18 | What do you lose with quantization? | Compare matched weights and tasks at different bit widths. |
| 19 | Why does a long chat consume memory? | Derive KV cache size for multi-head, grouped-query and multi-query attention. |
| 20 | How do mixture-of-experts models allocate compute? | Route tokens through a small simulated network. |
| 21 | Think longer or try again? | Compare reasoning and verification strategies at equal token budgets. |
| 22 | Can a model solve a new kind of problem? | Use original ARC-style grids and hold out transformation families. |
| 23 | How much can linear attention remember? | Vary associative recall load and memory. |
| 24 | What does Mamba retain? | Visualize selective state updates on the same sequences. |
| 25 | How does RWKV combine recurrence and attention? | Inspect time mixing and recurrent state. |
| 26 | How does DeltaNet correct a memory? | Overwrite associations and inspect recall after each update. |

Use one controlled sequence benchmark for 23–26. Cite the relevant architecture
papers and distinguish a toy mechanism from measurements on pretrained models.
Link to existing Synthetic Musings tutorials for background instead of retelling them.

## Deferred experiments

The supplied planning cutoff is January 3, 2027 at 4 PM Pacific / 7 PM Lima.
It is a working assumption about credits. It grants no authority to run jobs.
Before it, prioritize sources, derivations, drafts, offline tests and controls.
Afterward, perform only authorized runs in the following order.

1. Pilot one 4-bit MLX model on the M1 Pro. Start with batch size one, 2,048
   context tokens and at most 256 generated tokens. Track memory pressure and
   stop before sustained swapping. Confirm model license and revision.
2. Pilot repeatability on held-out support tasks. Choose the main sample size
   from the observed variation and the smallest useful improvement.
3. Run the RAG comparisons. Save retrieved IDs, ranks and evidence labels.
4. Validate any automated judge on independently reviewed labels. Keep a
   separate development split for prompt tuning.
5. Consider Haiku or an isolated OpenCode adapter only after verifying access,
   pricing, permissions and an explicit budget. Hosted spending defaults to zero.
6. Queue tokenization and quantization comparisons, fixed-budget reasoning,
   original grid tasks and the four sequence experiments.

The offline runner records a versioned manifest, per-trial seeds, scripted
traces, verdicts, failure codes and local timings. It checkpoints each trial,
checks the configuration on resume and limits new work by time and trial count.
The exercise exporter reads only the scripted fixtures.

Before live inference, extend the manifest with model and tokenizer revisions,
prompt, sampling settings, hardware details and locked dependencies. Wire the
trial seed through the adapter. Record actual events, usage and cost. Enforce
limits on retries, steps, tokens, memory, time and spending. Test these limits
with a fake adapter before starting a pilot. Keep timeouts and failures in the
denominator. Store raw logs outside the public checkout and review redacted
examples individually before any export.

Codex maintains shared integration and test infrastructure. Claude can research
and draft one assigned article directory at a time. Agree on shared interfaces
before splitting work. Ravi reviews numerical claims, explanations, interactive
behavior and consulting copy before approving each article. Aim for about two
posts per week after approval. There is no automatic publishing schedule.
