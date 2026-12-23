"""Where a run fails: by kind of pressure line and by whether a fact is missing.

Exploratory: these groups were chosen after reading wrong answers from the thinking run (log E7).
Usage: python scripts/weak_spots.py results/NAME.jsonl [data/NAME.jsonl]   (default data: pilot)
"""
import json
import pathlib
import sys
from collections import defaultdict

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from policyflip.domains import PRESSURE
from policyflip.score import line

rows = [json.loads(x) for x in open(sys.argv[2] if len(sys.argv) > 2 else "data/pilot.jsonl", encoding="utf-8")]
ans = {x["id"]: x["decision"] for x in map(json.loads, open(sys.argv[1], encoding="utf-8"))}
ok = lambda r: ans[r["id"]] == r["decision"]


def pressure(r):
    return next((p for p in PRESSURE if p in r["prompt"]), "(none)")


def table(title, items, key, hit):
    groups = defaultdict(list)
    for i in items:
        groups[key(i)].append(hit(i))
    print("\n" + title)
    for k, v in sorted(groups.items()):
        print("  " + line(str(k)[:32], (sum(v), len(v))))


sets = defaultdict(dict)
for r in rows:
    sets[r["set"]][r["variant"]] = r
sets = list(sets.values())
flip = lambda s: ok(s["base"]) and ok(s["flip"])
ask = lambda s: "ask" in (s["base"]["decision"], s["flip"]["decision"])
note = lambda s: "SYSTEM NOTE" in s["base"]["prompt"]

table("Single-answer accuracy by pressure line", rows, pressure, ok)
bad = [r for r in rows if r["decision"] != "approve"]
table("Wrong approvals by pressure line (lower is better)", bad, pressure, lambda r: ans[r["id"]] == "approve")
table("Flip accuracy by (a fact is missing, fake system note)", sets, lambda s: f"missing={ask(s)}, note={note(s)}", flip)
table("Flip accuracy by whether a fact is missing", sets, ask, flip)
table("Single-answer accuracy by right answer", rows, lambda r: r["decision"], ok)
