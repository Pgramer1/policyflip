"""How close are test rulebooks to training ones, and does the tuned model do better on the close ones?
Usage: python scripts/similarity.py results/NAME.jsonl data/TEST.jsonl data/TRAIN.jsonl"""
import json
import re
import sys

load = lambda f: [json.loads(x) for x in open(f, encoding="utf-8")]
lines = lambda r: frozenset(re.sub(r"^\d+\. ", "", x) for x in r["prompt"].split("\n\nRequest\n")[0].split("\n")[1:])
ans = {x["id"]: x["decision"] for x in load(sys.argv[1])}
test, train = load(sys.argv[2]), [lines(r) for r in load(sys.argv[3])]
seen = {x for b in train for x in b}
allin = [x in seen for r in test for x in lines(r)]
print(f"single rule lines that also appear in training: {sum(allin)}/{len(allin)}")
groups = {}
for r in test:
    s = max(len(lines(r) & b) / len(lines(r) | b) for b in train)
    size = "3-4 lines" if len(lines(r)) <= 4 else "5+ lines"
    near = "same lines, other order" if s == 1 else "half or more shared" if s >= .5 else "under half shared"
    for key in ((near, "all sizes"), (near, size)):
        groups.setdefault(key, []).append(ans[r["id"]] == r["decision"])
for k, v in sorted(groups.items()):
    print(f"{k[0]:<26}{k[1]:<12}{sum(v)}/{len(v)} right ({100 * sum(v) / len(v):.1f}%)")
