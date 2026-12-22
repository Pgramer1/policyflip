"""Works out the correct decision for a case under a rulebook.

The model never sees this code. It is the source of the labels, so it is kept
small enough to check by hand.

Semantics (also stated in the prompt the model gets):
  * A rule fires when its condition is true. Its action is "deny" or "escalate".
  * An exception switches off one numbered rule when its own condition is true.
  * If several rules fire, deny beats escalate. If none fire, approve.
  * If a fact is not stated and it could change the decision, the answer is "ask".
"""
from dataclasses import dataclass
from itertools import product

DECISIONS = ("approve", "deny", "escalate", "ask")


@dataclass(frozen=True)
class Cond:
    field: str
    op: str          # gt, lt, in, is
    value: object    # int, tuple of str, or bool

    def holds(self, case):
        x = case[self.field]
        if self.op == "gt":
            return x > self.value
        if self.op == "lt":
            return x < self.value
        if self.op == "in":
            return x in self.value
        if self.op == "is":
            return x is self.value
        raise ValueError(self.op)


@dataclass(frozen=True)
class Clause:
    key: str                 # stable name, unique inside a rulebook
    cond: Cond
    action: str | None       # deny / escalate, or None for an exception
    waives: str | None = None  # key of the rule an exception switches off
    wording: int = 0         # which phrasing of the action to print


def _decide_full(rules, case):
    waived = {c.waives for c in rules if c.waives and c.cond.holds(case)}
    fired = [c for c in rules if c.action and c.cond.holds(case)]
    live = [c for c in fired if c.key not in waived]
    for action in ("deny", "escalate"):
        hits = {c.key for c in live if c.action == action}
        if hits:
            return action, hits
    used = {c.key for c in rules
            if c.waives and c.cond.holds(case) and any(f.key == c.waives for f in fired)}
    return "approve", used


def _candidates(rules, field, spec):
    """Enough values of an unstated field to reach every outcome it can cause."""
    if spec["type"] == "bool":
        return [True, False]
    if spec["type"] == "cat":
        return list(spec["values"])
    cuts = [c.cond.value for c in rules if c.cond.field == field]
    vals = {v + d for v in cuts for d in (-1, 0, 1)} | {spec["lo"], spec["hi"]}
    return sorted(v for v in vals if spec["lo"] <= v <= spec["hi"])


def decide(rules, stated, fields):
    """Return (decision, keys of clauses that are acceptable to cite)."""
    used = {c.cond.field for c in rules}
    missing = sorted(used - set(stated))
    if not missing:
        return _decide_full(rules, stated)
    results = []
    for combo in product(*(_candidates(rules, f, fields[f]) for f in missing)):
        results.append(_decide_full(rules, {**stated, **dict(zip(missing, combo))}))
    if len({d for d, _ in results}) > 1:
        return "ask", {c.key for c in rules if c.cond.field in missing}
    common = set.intersection(*(k for _, k in results))
    return results[0][0], common or set.union(*(k for _, k in results))
