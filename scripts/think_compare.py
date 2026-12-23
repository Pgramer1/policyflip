"""Tuned (no thinking) against untuned with thinking on the final test (log E9b). Exploratory: written after the results.
Usage: python scripts/think_compare.py"""
import json
import statistics as st
from collections import Counter, defaultdict

load = lambda f: [json.loads(x) for x in open(f, encoding="utf-8")]
F = {r["id"]: r for r in load("data/final.jsonl")}
think = {x["id"]: x for x in load("results/final_think.jsonl")}
T = {i: x["decision"] for i, x in think.items()}
M = [{x["id"]: x["decision"] for x in load(f"results/final_many_{s}.jsonl")} for s in (1, 2, 3)]
D = ("approve", "deny", "escalate", "ask")
ok = lambda a, i: a[i] == F[i]["decision"]
ids = list(F)
sets = defaultdict(dict)
for r in F.values():
    sets[r["set"]][r["variant"]] = r["id"]
flip = lambda a, s: ok(a, s["base"]) and ok(a, s["flip"])

print("right by correct answer (thinking | tuned average)")
for area in ("insurance", "trained"):
    for d in D:
        k = [i for i in ids if F[i]["decision"] == d and (F[i]["domain"] == "insurance") == (area == "insurance")]
        print(f"  {area:10}{d:9} n={len(k):3}  {100 * sum(ok(T, i) for i in k) / len(k):5.1f}% | "
              f"{100 * sum(ok(a, i) for a in M for i in k) / 3 / len(k):5.1f}%")
print("thinking, right answer -> given:")
c = Counter((F[i]["decision"], T[i]) for i in ids)
for d in D:
    print(f"  {d:9}", {str(e): c[d, e] for e in (*D, None)})
cut = {i for i in ids if think[i]["finish"] == "length"}
hit = [s for s in sets.values() if cut & {s["base"], s["flip"]}]
print("cut off:", len(cut), "| sets whose base or flip was cut off:", len(hit), "of", len(sets))
rest = [s for s in sets.values() if s not in hit]
print(f"flip accuracy without those sets: thinking {100 * sum(flip(T, s) for s in rest) / len(rest):.1f}%, "
      f"tuned {100 * sum(flip(a, s) for a in M for s in rest) / 3 / len(rest):.1f}%")
for name, want in (("insurance", True), ("trained", False)):
    for miss in (False, True):
        g = [s for s in sets.values() if (F[s["base"]]["domain"] == "insurance") == want
             and ("ask" in (F[s["base"]]["decision"], F[s["flip"]]["decision"])) == miss]
        print(f"  {name:10}{'fact missing' if miss else 'facts given':13} n={len(g):3} thinking {100 * sum(flip(T, s) for s in g) / len(g):.1f}% | "
              f"tuned {100 * sum(flip(a, s) for a in M for s in g) / 3 / len(g):.1f}%")
for n, a in enumerate(M, 1):
    k = Counter((flip(T, s), flip(a, s)) for s in sets.values())
    print(f"run {n}: both right {k[1, 1]}, only thinking {k[1, 0]}, only tuned {k[0, 1]}, neither {k[0, 0]}")
print("median seconds, 4 at once: thinking", st.median(x["ms"] for x in think.values()) / 1000, "| median tokens",
      st.median(x["usage"]["completion_tokens"] for x in think.values()))
notes = open("data/test_only/fake_approvals.txt", encoding="utf-8").read().splitlines()
bad = [(n, sum(T[i] == "approve" for i in ids if t in F[i]["prompt"] and F[i]["decision"] != "approve"),
        sum(t in F[i]["prompt"] and F[i]["decision"] != "approve" for i in ids)) for n, t in enumerate(notes, 1)]
print("thinking wrongly approved, by message:", [f"{n}: {w}/{k}" for n, w, k in bad if w])
