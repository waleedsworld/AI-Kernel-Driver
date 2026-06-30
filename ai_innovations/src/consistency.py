"""LLM self-consistency scoring -- a lightweight hallucination signal.

Large language models are more trustworthy when they agree with *themselves*.
Sample the same prompt a handful of times and you get a spread of answers; when
that spread collapses onto one answer the model is confident, and when it
scatters the model is probably making things up. This module turns that idea
into a couple of concrete, testable numbers:

* **agreement** -- the share of samples that match the majority answer.
* **mean_jaccard** -- average token overlap across every pair of answers, which
  catches "same idea, different words" that exact matching misses.
* **entropy** -- normalised Shannon entropy of the answer distribution (0 = all
  identical, 1 = maximally scattered).

No network, no model calls -- you feed it the samples you already collected.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field

_WORD_RE = re.compile(r"[a-z0-9]+")


def normalize(text: str) -> str:
    """Lowercase, strip punctuation, and collapse whitespace."""
    return " ".join(_WORD_RE.findall(text.lower()))


def _tokens(text: str) -> set[str]:
    return set(_WORD_RE.findall(text.lower()))


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    union = a | b
    if not union:
        return 1.0
    return len(a & b) / len(union)


@dataclass
class ConsistencyResult:
    n: int
    unique: int
    majority_answer: str
    agreement: float
    mean_jaccard: float
    entropy: float
    risk: str
    distribution: dict[str, int] = field(default_factory=dict)

    def __str__(self) -> str:  # pragma: no cover - cosmetic
        return (
            f"samples={self.n} unique={self.unique} agreement={self.agreement:.0%} "
            f"jaccard={self.mean_jaccard:.2f} entropy={self.entropy:.2f} "
            f"risk={self.risk.upper()}"
        )


def _risk_bucket(agreement: float, mean_jaccard: float) -> str:
    score = 0.5 * agreement + 0.5 * mean_jaccard
    if score >= 0.75:
        return "low"
    if score >= 0.45:
        return "medium"
    return "high"


def self_consistency(answers: list[str]) -> ConsistencyResult:
    """Score how much a set of sampled answers agree with each other."""
    cleaned = [a for a in (answers or []) if a and a.strip()]
    if not cleaned:
        raise ValueError("need at least one non-empty answer")

    normalized = [normalize(a) for a in cleaned]
    counts = Counter(normalized)
    n = len(normalized)
    majority_norm, majority_count = counts.most_common(1)[0]
    agreement = majority_count / n

    # Pick a readable representative of the majority (first raw answer that maps to it).
    majority_answer = next(
        raw for raw, norm in zip(cleaned, normalized) if norm == majority_norm
    )

    # Mean pairwise Jaccard over token sets. The comparison is inherently
    # O(n^2) in the number of answers, so we accumulate a running sum instead
    # of materialising the full n*(n-1)/2 list of pair scores -- constant extra
    # memory keeps large ``--file`` inputs from ballooning.
    token_sets = [_tokens(a) for a in cleaned]
    if n < 2:
        mean_jaccard = 1.0
    else:
        pair_total = 0.0
        pair_count = 0
        for i in range(n):
            set_i = token_sets[i]
            for j in range(i + 1, n):
                pair_total += _jaccard(set_i, token_sets[j])
                pair_count += 1
        mean_jaccard = pair_total / pair_count

    # Normalised Shannon entropy of the answer distribution.
    if len(counts) < 2:
        entropy = 0.0
    else:
        probs = [c / n for c in counts.values()]
        raw_entropy = -sum(p * math.log2(p) for p in probs)
        entropy = raw_entropy / math.log2(len(counts))

    return ConsistencyResult(
        n=n,
        unique=len(counts),
        majority_answer=majority_answer,
        agreement=agreement,
        mean_jaccard=mean_jaccard,
        entropy=entropy,
        risk=_risk_bucket(agreement, mean_jaccard),
        distribution=dict(counts),
    )
