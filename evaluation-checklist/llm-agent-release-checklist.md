# Release checklist for AI agents

24 checks to make before an agent acts on a real account. Work through them with the
people who built the system and the person who will answer for it.

By Ravi Kalia, [Genial Labs](https://genial-labs.com/?utm_source=checklist&utm_medium=download&utm_campaign=agent-release-checklist&utm_content=md).
The latest version is at https://genial-labs.com/evaluation-checklist/

## 1. The decision

- [ ] **Write down the decision.** What will you do if the agent passes: launch, widen access, or take a reviewer out?
- [ ] **List the mistakes that stop a release.** For example, a cancellation nobody asked for. Agree on the list before anyone sees a result.
- [ ] **Set the bar first.** Fix the pass mark and the number of runs before you start. Don't move them afterwards.

## 2. The cases

- [ ] **Start from real requests.** Use what customers ask, with personal data removed. Before launch, use the checks you already do by hand.
- [ ] **Keep a separate set of rare, costly failures.** Test them every time, even if none turn up in your sample.
- [ ] **Test both directions.** Include requests the agent should act on, and requests where it should ask, refuse or do nothing.
- [ ] **Check that two people would mark each case the same way.** If they wouldn't, rewrite the case before you blame the agent.
- [ ] **Hold some cases back.** Cases you tuned the prompt on can't tell you how it does on new ones.

## 3. The grading

- [ ] **Check the system of record.** Look at what changed in the account. A polite confirmation proves nothing.
- [ ] **Check the reply as well.** It should describe what really happened.
- [ ] **Count the side effects.** A repeated call can leave the account right and still send the customer a second email.
- [ ] **Test the grader.** Give it a run you know is good and one you know is bad. It should tell them apart.
- [ ] **If a model does the grading, check it against people.** Label a sample by hand and look at where they disagree.

## 4. The runs

- [ ] **Start every run from a clean copy.** Leftovers from the last run change the test.
- [ ] **Run each case several times.** Report how many pass on the first try, and how many pass every time.
- [ ] **Don't count repeats as new evidence.** Twenty runs of four requests tell you about four requests.
- [ ] **Keep timeouts and crashes in the total.** Your customers will meet them too.
- [ ] **Save the full record.** Keep the request, tool calls, final state, and the model and prompt versions, so that a failure can be replayed.

## 5. The scores and the handover

- [ ] **Check what “confident” means.** Of the cases the system scored near 90%, about nine in ten should be right.
- [ ] **Set the threshold from your costs.** Compare what a mistake costs with what it costs to ask a person.
- [ ] **Decide when it must stop and ask.** Unclear requests, no document to support an answer, or two policies that disagree.
- [ ] **Limit what it may change.** Allow only the changes the request calls for, and have the tool refuse the rest.

## 6. The release, and after

- [ ] **Compare old and new on the same cases.** List what the change fixed and what it broke. An average can hide both.
- [ ] **Run it again after every change.** That means a new model, prompt, tool or policy. Turn each failure you meet in production into a new case.

## If you would rather have it done for you

I work through sections 1 to 5 on your system as a fixed-scope audit, in 2–3 weeks. You get the failing cases, the tests your team needs for section 6, and a written recommendation. [What the audit covers](https://genial-labs.com/services/evaluation/?utm_source=checklist&utm_medium=download&utm_campaign=agent-release-checklist&utm_content=md)

## Sources

- Anthropic, [Demystifying evals for AI agents](https://www.anthropic.com/research/demystifying-evals-for-ai-agents), 2026. Tasks, graders, clean runs and human checks of model graders.
- Yao and others, [τ-bench](https://arxiv.org/abs/2406.12045), 2024. Checking the final database state, and passing every one of several runs.
- Zheng and others, [Judging LLM-as-a-judge](https://arxiv.org/abs/2306.05685), 2023. Known biases of models used as graders.
- Guo and others, [On calibration of modern neural networks](https://arxiv.org/abs/1706.04599), 2017. Scores that do not match outcomes.
