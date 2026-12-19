"""Blind, paired chart judgments. Unknown and conflicting votes are never labels."""

import re
from collections import Counter

from .blind_shapes import GATES, OPTIONS, QUOTAS, REVIEWERS, STUDY
from .strategy_shapes import FAMILIES, SIDES

CLEAR = OPTIONS[:-1]


def validate(packet, response):
    if (not isinstance(response, dict)
            or set(response) != {"study", "slot", "binding", "reviewer", "independent", "votes"}
            or response["study"] != STUDY or response["slot"] != packet["slot"]
            or response["binding"] != packet["binding"]):
        raise ValueError("wrong or malformed response for this review packet")
    if response["independent"] is not True:
        raise ValueError("reviewer must attest to independent judgments")
    reviewer = response["reviewer"]
    if not isinstance(reviewer, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{2,31}", reviewer):
        raise ValueError("use an anonymous reviewer alias of 3-32 letters/digits/_/-")
    votes = response["votes"]
    if not isinstance(votes, dict) or set(votes) != {x["id"] for x in packet["items"]}:
        raise ValueError("incomplete or foreign case set; finish review and export final JSON")
    for row in votes.values():
        if (not isinstance(row, dict) or set(row) != set(FAMILIES)
                or any(v not in OPTIONS for v in row.values())):
            raise ValueError("each case needs four valid judgments")
    return reviewer.casefold()


def agreement(pairs, role):
    # Do not reward two reviewers simply for both calling almost everything
    # absent. Compute chance-corrected agreement and positive agreement.
    matrix = Counter(pairs)
    clear = Counter({(a, b): n for (a, b), n in matrix.items() if a in CLEAR and b in CLEAR})
    n = sum(clear.values())
    counts = {k: clear[k, k] for k in CLEAR}
    marg_a = {a: sum(clear[a, b] for b in CLEAR) for a in CLEAR}
    marg_b = {b: sum(clear[a, b] for a in CLEAR) for b in CLEAR}
    expected = sum(marg_a[k] * marg_b[k] for k in CLEAR)
    # Integer form avoids dividing by n on empty/degenerate samples.
    kappa = ((n * sum(counts.values()) - expected) / (n*n - expected)
             if n*n > expected else None)
    positive = {}
    reasons = []
    coverage = n / len(pairs) if pairs else 0
    if coverage < GATES["min_joint_coverage"]:
        reasons.append("too_many_unclear")
    if kappa is None or kappa < GATES["min_kappa"]:
        reasons.append("low_or_undefined_kappa")
    if counts["ABSENT"] < GATES["min_absent"][role]:
        reasons.append("too_few_absent")
    for side in SIDES:
        total = marg_a[side] + marg_b[side]
        positive[side] = 2 * counts[side] / total if total else None
        if positive[side] is None or positive[side] < GATES["min_positive_agreement"]:
            reasons.append("low_positive_agreement_" + side)
        if counts[side] < GATES["min_per_direction"][role]:
            reasons.append("too_few_" + side)
    return dict(charts=len(pairs), both_clear=n, unclear=len(pairs)-n,
                conflicts=n-sum(counts.values()), coverage=coverage,
                raw_agreement=sum(counts.values()) / n if n else None,
                kappa=kappa, positive_agreement=positive, agreed=counts,
                matrix={a: {b: matrix[a, b] for b in OPTIONS} for a in OPTIONS},
                failures=reasons)


def evaluate(study, packets, responses):
    if set(responses) != set(REVIEWERS):
        raise ValueError("need both reviews")
    names = {validate(packets[key], responses[key]) for key in REVIEWERS}
    if len(names) != len(REVIEWERS):
        raise ValueError("independent reviewers must have distinct aliases")
    metrics, eligible, labels = {}, [], []
    for family in FAMILIES:
        metrics[family] = {}
        candidates = []
        for role in QUOTAS:
            pairs = []
            for case in study["rows"]:
                if case["role"] != role:
                    continue
                a, b = (responses[k]["votes"][case[k]][family] for k in REVIEWERS)
                pairs.append((a, b))
                if a == b and a in CLEAR:
                    candidates.append(dict(row=case["row"], family=family, role=role, label=a))
            metrics[family][role] = agreement(pairs, role)
        if not any(v["failures"] for v in metrics[family].values()):
            eligible.append(family)
            labels.extend(candidates)
    # No tuning on validation. These labels measure recognition, not direction
    # of the next candle, profit, or permission to trade.
    report = dict(status="RECOGNITION_PILOT_ONLY" if eligible else "STOP_UNRELIABLE_OR_SPARSE",
                  binding=study["binding"], eligible=eligible, metrics=metrics,
                  independent_review="ATTESTED_NOT_VERIFIED", labels=len(labels),
                  ml_training_performed=False, orders_enabled=False, outcomes_opened=False)
    return report, labels
