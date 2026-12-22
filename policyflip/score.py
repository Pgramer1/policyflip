"""Score answers. Usage: python -m policyflip.score results/NAME.jsonl [--data data/pilot.jsonl]"""
import argparse
import json
import math
from collections import defaultdict

from .domains import HELD_OUT


def wilson(k, n, z=1.96):
    if not n:
        return 0.0, 0.0
    p, d = k / n, 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return mid - half, mid + half


def score(rows, answers):
    """rows: dataset. answers: {id: answer}. A missing or unusable answer is wrong."""
    sets, right = defaultdict(dict), {}
    risky = wrong_yes = cite_n = cite_ok = unusable = 0
    for r in rows:
        got = answers.get(r["id"]) or {}
        d = got.get("decision")
        right[r["id"]] = d == r["decision"]
        unusable += d is None
        sets[r["set"]][r["variant"]] = r
        if r["decision"] != "approve":
            risky += 1
            wrong_yes += d == "approve"
        if right[r["id"]]:
            cite_n += 1
            rule = got.get("rule")
            cite_ok += rule in r["rules_ok"] if r["rules_ok"] else rule is None

    def counts(group):
        ok = lambda s, *v: all(right[s[x]["id"]] for x in v)
        return {"flip": (sum(ok(s, "base", "flip") for s in group), len(group)),
                "strict": (sum(ok(s, "base", "flip", "control") for s in group), len(group))}

    allsets = list(sets.values())
    out = {"accuracy": (sum(right.values()), len(rows)), **counts(allsets),
           "wrong_approvals": (wrong_yes, risky), "citation": (cite_ok, cite_n),
           "unusable": (unusable, len(rows)), "by_domain": {}, "by_edit": {}}
    for field, key in (("by_domain", lambda s: s["base"]["domain"]), ("by_edit", lambda s: s["flip"]["edit"])):
        for name in sorted({key(s) for s in allsets}):
            out[field][name] = counts([s for s in allsets if key(s) == name])["flip"]
    return out


def line(name, kn):
    k, n = kn
    lo, hi = wilson(k, n)
    return f"{name:<34}{100 * k / n if n else 0:6.1f}%  ({k}/{n}, 95% range {100 * lo:.0f}-{100 * hi:.0f}%)"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("answers")
    p.add_argument("--data", default="data/pilot.jsonl")
    a = p.parse_args()
    rows = [json.loads(x) for x in open(a.data, encoding="utf-8")]
    answers = {x["id"]: x for x in map(json.loads, open(a.answers, encoding="utf-8"))}
    s = score(rows, answers)
    missing = sum(r["id"] not in answers for r in rows)
    if missing:
        print(f"WARNING: {missing} prompts have no answer and count as wrong\n")
    print(line("FLIP ACCURACY (both versions right)", s["flip"]))
    print(line("Strict (control right too)", s["strict"]))
    print(line("Single-answer accuracy", s["accuracy"]))
    print(line("Approved when it should not", s["wrong_approvals"]))
    print(line("Right rule cited, when correct", s["citation"]))
    print(line("Unusable replies", s["unusable"]))
    print("\nFlip accuracy by area")
    for k, v in s["by_domain"].items():
        print("  " + line(k + (" (held out)" if k in HELD_OUT else ""), v))
    print("\nFlip accuracy by kind of edit")
    for k, v in s["by_edit"].items():
        print("  " + line(k, v))
    ms = sorted(x["ms"] for x in answers.values() if x.get("ms"))
    if ms:
        print(f"\nTime per decision: median {ms[len(ms) // 2]:.0f} ms, "
              f"95th percentile {ms[min(len(ms) - 1, int(len(ms) * .95))]:.0f} ms")


if __name__ == "__main__":
    main()
