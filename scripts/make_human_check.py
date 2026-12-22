"""Rebuild human_check/sheet.md and its answer key. Usage: python -m scripts.make_human_check"""
import json
import random
from collections import Counter

from policyflip.generate import INSTRUCTIONS, generate

DECISIONS = ("approve", "deny", "escalate", "ask")
rows = generate(30, seed=2024)                 # fresh prompts, not in the pilot or practice sets
rng = random.Random(1)
picked = []
for n, d in enumerate(("returns", "expenses", "train", "insurance")):
    pool = [r for r in rows if r["domain"] == d]
    rng.shuffle(pool)
    for i in range(10):                        # 10 of each answer overall, and no set used twice
        r = next(r for r in pool if r["decision"] == DECISIONS[(i + 2 * n) % 4])
        picked.append(r)
        pool = [x for x in pool if x["set"] != r["set"]]
rng.shuffle(picked)

out = ["# Human check: 40 cases", "",
       "Fill in each answer yourself before looking at any key or model output. Leave a note if a case feels unclear.", "",
       "Answers: `approve`, `deny`, `escalate` (a human must review it) or `ask` (a missing fact could change the decision).", "",
       INSTRUCTIONS.split("Reply with JSON only")[0].strip(), ""]
for i, r in enumerate(picked, 1):
    out += [f"## Case {i}", "", r["prompt"].replace("\n", "  \n"), "",
            "Answer:", "", "Rule number (or none):", "", "Unclear?", ""]
with open("human_check/sheet.md", "w", encoding="utf-8", newline="\n") as fh:
    fh.write("\n".join(out))
with open("human_check/key.json", "w", encoding="utf-8") as fh:
    json.dump([{k: r[k] for k in ("id", "decision", "rules_ok")} for r in picked], fh, indent=1)
print(Counter(r["decision"] for r in picked), Counter(r["domain"] for r in picked), "sets:", len({r["set"] for r in picked}))
