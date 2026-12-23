"""Why did the trial score higher than the main experiment? (log P16). Usage: python scripts/practice_check.py"""
import json
import random
from collections import defaultdict

load = lambda f: [json.loads(x) for x in open(f, encoding="utf-8")]


def sets(f):
    s = defaultdict(dict)
    for r in load(f):
        if r["domain"] != "insurance":
            s[r["set"]][r["variant"]] = r
    return list(s.values())


missing = lambda s: "ask" in (s["base"]["decision"], s["flip"]["decision"])


def flips(ss, files):
    runs = [{x["id"]: x["decision"] for x in load(f)} for f in files]
    return [[all(a[s[v]["id"]] == s[v]["decision"] for v in ("base", "flip")) for a in runs] for s in ss]


def show(name, ss, files):
    f = flips(ss, files)
    m = [sum(x) / len(x) for x in f]
    rng = random.Random(0)
    b = sorted(sum(rng.choices(m, k=len(m))) / len(m) for _ in range(10000))
    part = lambda want: [x for x, s in zip(m, ss) if missing(s) == want]
    print(f"{name:32} n={len(ss)} {100 * sum(m) / len(m):.1f}% ({100 * b[250]:.1f} to {100 * b[9750]:.1f}) runs "
          + " ".join(f"{100 * sum(r[i] for r in f) / len(f):.1f}" for i in range(len(files)))
          + "".join(f" | {t} {100 * sum(p) / len(p):.1f}% n={len(p)}" for t, p in (("facts given", part(False)), ("fact missing", part(True)))))
    return m


P, F = sets("data/practice.jsonl"), sets("data/final.jsonl")
t = show("trial model, practice", P, ["results/practice_trial.jsonl"])
m = show("many models, practice", P, [f"results/practice_many_{s}.jsonl" for s in (1, 2, 3)])
f = show("many models, final trained areas", F, [f"results/final_many_{s}.jsonl" for s in (1, 2, 3)])
rng = random.Random(0)
mean = lambda x: sum(x) / len(x)
d = [a - b for a, b in zip(t, m)]
b = sorted(mean(rng.choices(d, k=len(d))) for _ in range(10000))
print(f"trial minus many, same practice sets: {100 * mean(d):+.1f} ({100 * b[250]:+.1f} to {100 * b[9750]:+.1f})")
b = sorted(mean(rng.choices(m, k=len(m))) - mean(rng.choices(f, k=len(f))) for _ in range(10000))
print(f"many models, practice minus final: {100 * (mean(m) - mean(f)):+.1f} ({100 * b[250]:+.1f} to {100 * b[9750]:+.1f})")
