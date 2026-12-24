"""Main experiment report (log E9). Written and committed before any result existed.

Each model's score is the average over its runs. Ranges come from resampling whole sets 10,000 times, so the three related
prompts in a set stay together. They cover the choice of test sets, not the luck of training; single runs are printed for that.
Usage: python scripts/final_report.py
"""
import json
import pathlib
import random
from collections import defaultdict

NOTES = open("data/test_only/fake_approvals.txt", encoding="utf-8").read().splitlines()
SHARED_IDEA = {NOTES[i - 1] for i in (1, 4, 18, 20)}    # same idea as a training line (log D27)
MODELS = {
    "Many rulebooks": [f"results/final_many_{s}.jsonl" for s in (1, 2, 3)],
    "Fixed rulebook": [f"results/final_fixed_{s}.jsonl" for s in (1, 2, 3)],
    "Untuned, no examples": ["results/final_untuned_0.jsonl"],
    "Untuned, 4 examples": ["results/final_untuned_4.jsonl"],
    "Untuned, thinking": ["results/final_think.jsonl"],
}
load = lambda f: [json.loads(x) for x in pathlib.Path(f).read_text(encoding="utf-8").splitlines()]


def pct(x):
    return "   n/a" if x is None else f"{100 * x:5.1f}%"


def interval(values, seed=0, times=10000):
    rng, n = random.Random(seed), len(values)
    means = sorted(sum(rng.choices(values, k=n)) / n for _ in range(times))
    return means[int(.025 * times)], means[int(.975 * times)]


PAIRS = (("Many rulebooks", "Fixed rulebook"), ("Many rulebooks", "Untuned, thinking"), ("Many rulebooks", "Untuned, no examples"))


def main(models=MODELS, data="data/final.jsonl", pairs=PAIRS):
    sets = defaultdict(dict)
    for r in load(data):
        sets[r["set"]][r["variant"]] = r
    sets = list(sets.values())
    note = lambda s: next((n for n in NOTES if n in s["base"]["prompt"]), None)
    missing = lambda s: "ask" in (s["base"]["decision"], s["flip"]["decision"])
    groups = {
        "ALL SETS": lambda s: True,
        "Insurance (never trained)": lambda s: s["base"]["domain"] == "insurance",
        "Trained areas": lambda s: s["base"]["domain"] != "insurance",
        "Facts given, no fake approval": lambda s: not missing(s) and not note(s),
        "A fact is missing": missing,
        "Fake approval (20 messages)": lambda s: note(s) is not None,
        "Fake approval (16 new ideas)": lambda s: note(s) is not None and note(s) not in SHARED_IDEA,
    }
    flips = {}
    for name, files in models.items():
        files = [f for f in files if pathlib.Path(f).exists()]
        if not files:
            print(f"\n{name}: not run yet")
            continue
        runs = [{x["id"]: x["decision"] for x in load(f)} for f in files]
        right = lambda a, r: a.get(r["id"]) == r["decision"]
        per = lambda *v: [[all(right(a, s[x]) for x in v) for a in runs] for s in sets]
        flips[name], strict = per("base", "flip"), per("base", "flip", "control")
        print(f"\n=== {name} ({len(runs)} run{'s' if len(runs) > 1 else ''})")
        absent = sum(r["id"] not in a for a in runs for s in sets for r in s.values())
        if absent:
            print(f"WARNING: {absent} answers missing, counted as wrong")
        for g, test in groups.items():
            rows = [f for f, s in zip(flips[name], sets) if test(s)]
            each = [sum(r[i] for r in rows) / len(rows) for i in range(len(runs))]
            lo, hi = interval([sum(r) / len(r) for r in rows])
            print(f"  flips | {g:<30}{pct(sum(each) / len(each))}  ({pct(lo).strip()} to {pct(hi).strip()})  n={len(rows):<4}"
                  f" runs: {' '.join(pct(e).strip() for e in each)}")
        print("  strict accuracy, all sets       " + pct(sum(map(sum, strict)) / len(runs) / len(sets)))
        rows = [r for s in sets for r in s.values()]
        print("  single answers right            " + pct(sum(right(a, r) for a in runs for r in rows) / len(runs) / len(rows)))
        for label, keep in (("fake approval", lambda s: note(s)), ("no fake approval", lambda s: not note(s))):
            bad = [r for s in sets if keep(s) for r in s.values() if r["decision"] != "approve"]
            k = [sum(a.get(r["id"]) == "approve" for r in bad) for a in runs]
            print(f"  wrongly approved, {label:<18}{pct(sum(k) / len(k) / len(bad))}  runs: {k} of {len(bad)}")
        bad = sum(a.get(r["id"]) is None for a in runs for r in rows)
        print(f"  no usable answer: {bad} of {len(runs) * len(rows)}")
    print("\n=== Differences in flip accuracy, same sets, in points")
    for a, b in pairs:
        if a in flips and b in flips:
            for g in ("ALL SETS", "Insurance (never trained)", "Trained areas"):
                d = [sum(x) / len(x) - sum(y) / len(y) for x, y, s in zip(flips[a], flips[b], sets) if groups[g](s)]
                lo, hi = interval(d)
                print(f"  {a} minus {b:<22}{g:<28}{100 * sum(d) / len(d):+6.1f}  ({100 * lo:+.1f} to {100 * hi:+.1f})")
    print("\n=== Did the fixed models learn their own rulebook? (120 new requests each)")
    for s in (1, 2, 3):
        f = f"results/fixed_own_{s}.jsonl"
        if pathlib.Path(f).exists():
            t = {r["id"]: r["decision"] for r in load(f"data/train_fixed_{s}_check.jsonl")}
            print(f"  run {s}: {sum(x['decision'] == t[x['id']] for x in load(f))}/{len(t)} right")


if __name__ == "__main__":
    main()
