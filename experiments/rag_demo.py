"""Fictional, versioned policies and exact, manually enumerated atomic claims."""

from dataclasses import dataclass
import re

from .genial_evals.runner import Suite, Trial, Verdict


@dataclass(frozen=True)
class Policy:
    title: str
    claims: tuple
    current: bool = True


@dataclass(frozen=True)
class Question:
    text: str
    gold_ids: tuple
    expected: tuple
    proposed: tuple  # Empty means the scripted answer abstains.


ACCESS = "Access continues until the end of the paid month."
OLD_ACCESS = "Access ends immediately."
RENEWAL = "The next renewal charge is canceled."
REFUND = "Unused days are not refunded."
POLICIES = {
    "access-v1": Policy("Cancel a plan and lose access", (OLD_ACCESS,), False),
    "access-v2": Policy("Membership after cancellation", (ACCESS,)),
    "charges-v1": Policy("Plan cancellation and the next renewal charge", (RENEWAL,)),
    "refunds-v1": Policy("Refunds for unused days", (REFUND,)),
}
QUESTIONS = {
    "right-without-support": Question(
        "If I cancel a plan, when do I lose access?", ("access-v2",), (ACCESS,), (ACCESS,)),
    "outdated-policy": Question(
        "If I cancel a plan, when do I lose access?", ("access-v2",), (ACCESS,), (OLD_ACCESS,)),
    "two-claims": Question(
        "What happens to my next renewal charge and unused days?",
        ("charges-v1", "refunds-v1"), (RENEWAL, REFUND), (RENEWAL, REFUND)),
    "invented-refund": Question(
        "Are unused days refunded?", ("refunds-v1",), (REFUND,), ("Unused days are refunded.",)),
    "outside-policy": Question(
        "Can I transfer unused days to a friend?", (), (), ()),
    "unnecessary-abstention": Question(
        "What happens to my next renewal charge?", ("charges-v1",), (RENEWAL,), ()),
}
CONTEXTS = ("retrieved", "oracle", "empty")


def terms(text):
    return set(re.findall(r"[a-z]+", text.lower())) - {
        "a", "and", "are", "can", "do", "i", "if", "my", "the", "to", "what", "when",
    }


def retrieve(query, k=1):
    """Order by distinct shared words. The intentionally naive index includes stale text."""
    if k < 1:
        raise ValueError("k must be positive")
    words = terms(query)
    hits = []
    for doc_id, policy in POLICIES.items():
        overlap = words & terms(" ".join((policy.title, *policy.claims)))
        if overlap:
            hits.append((-len(overlap), doc_id))
    return tuple(doc_id for _, doc_id in sorted(hits)[:k])


def context(question, variant):
    if variant == "retrieved":
        return retrieve(question.text)
    if variant == "oracle":
        return question.gold_ids
    if variant == "empty":
        return ()
    raise ValueError(f"Unknown context {variant!r}")


def assess(question, doc_ids, claims):
    """Grade evidence against the supplied text and correctness against current policy."""
    evidence = {claim for doc_id in doc_ids for claim in POLICIES[doc_id].claims}
    supported = [claim in evidence for claim in claims]
    gold = set(question.gold_ids)
    recall = len(gold.intersection(doc_ids)) / len(gold) if gold else None
    correctness = set(claims) == set(question.expected) if claims else None
    abstention_ok = bool(claims) == bool(question.expected)
    failures = []
    if not abstention_ok:
        failures.append("unnecessary_abstention" if not claims else "should_abstain")
    if correctness is False:
        failures.append("wrong_answer")
    if not all(supported):
        failures.append("unsupported_claim")
    return Verdict(
        trace={"question": question.text, "retrieved": list(doc_ids), "gold": list(question.gold_ids),
               "claims": list(claims), "supported": supported, "expected": list(question.expected)},
        scores={"recall": recall, "grounding": sum(supported) / len(claims) if claims else None,
                "correct": correctness, "abstention_ok": abstention_ok,
                "stale_source": any(not POLICIES[doc].current for doc in doc_ids)},
        failures=tuple(failures),
    )


def evaluate(trial, seed):
    question = QUESTIONS[trial.task_id]
    return assess(question, context(question, trial.variant), question.proposed)


def demo():
    trials = tuple(Trial(key, variant, 1) for key in QUESTIONS for variant in CONTEXTS)
    return Suite("rag", "policies-v1", trials, evaluate)
