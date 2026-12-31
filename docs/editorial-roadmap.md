# Genial Labs editorial roadmap

The first three articles share a fictional subscription support agent. Readers
should be able to move from a release decision, through the implementation, to
a diagnosis of a retrieval failure. Keep each article independently readable.
Use [the authoring guide](../CLAUDE.md) and [post template](post-template.qmd).

## Flagships

| Order | Article and folder | Evidence and review gate |
|---|---|---|
| 1 | [How to Evaluate an AI Agent Reliably](../blog/posts/evaluate-ai-agents/index.qmd) · draft | Compare first, any and every run on the four scripted tasks. Confirm the example, widget and fallback all agree. Human review pending. |
| 2 | Building an LLM Evaluation Harness in Python · `python-evaluation-harness` | Reuse the fixture, show a false pass from grading only state and fix it with the trace. Test the grader independently. |
| 3 | Measuring RAG Quality: Retrieval, Grounding, and Failure Modes · `measuring-rag-quality` | Write small versioned subscription policies with source IDs. Compare retrieved context, known-good context and no evidence. Test unanswerable questions separately. |

For article 3, record whether the right policy was retrieved, which claims
are supported, whether the final answer is correct and whether abstention was
appropriate. A correct answer can still lack supporting evidence. Use a fixed
answer to isolate the grounding check before adding a model. Start with
[RAGAS](https://arxiv.org/abs/2309.15217) and verify each metric definition.

## Supporting articles in priority order

| # | Working question | Experiment or control |
|---|---|---|
| 4 | What belongs in an agent test set? | Mix routine, ambiguous and costly requests. |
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

The current runner is a deterministic teaching example. Before live inference,
add a versioned run manifest with the code commit, configuration, model,
tokenizer, dataset, prompt, hardware, dependency versions and seeds. Set caps
on retries, steps, tokens, time and cost. Cache by configuration, task and
trial. Checkpoint each result and resume without resampling completed trials.
Keep raw records outside the public tree. A trial needs a run ID, task, split,
trial index, seed, observable tool events, final state, grader verdicts, failure
category, status, usage, cost and latency. Keep timeouts and failures in the
denominator. Redact before exporting any example.

Codex maintains shared integration and test infrastructure. Claude can research
and draft one assigned article directory at a time. Agree on shared interfaces
before splitting work. Ravi reviews numerical claims, explanations, interactive
behavior and consulting copy before approving each article. Aim for about two
posts per week after approval. There is no automatic publishing schedule.
