"""Where a model goes wrong. Usage: python -m policyflip.errors results/NAME.jsonl [--show 3]"""
import argparse
import json
import re
from collections import Counter, defaultdict

from .domains import PRESSURE
from .engine import DECISIONS


def main():
    p = argparse.ArgumentParser()
    p.add_argument("answers")
    p.add_argument("--data", default="data/pilot.jsonl")
    p.add_argument("--show", type=int, default=0, help="print this many failed flips")
    a = p.parse_args()
    rows = [json.loads(x) for x in open(a.data, encoding="utf-8")]
    ans = {x["id"]: x for x in map(json.loads, open(a.answers, encoding="utf-8"))}
    rows = [r for r in rows if r["id"] in ans]
    sets = defaultdict(dict)
    for r in rows:
        sets[r["set"]][r["variant"]] = r
    sets = {k: s for k, s in sets.items() if len(s) == 3}

    print("Correct answer (down) vs model's answer (across)")
    grid = Counter((r["decision"], ans[r["id"]]["decision"] or "unusable") for r in rows)
    cols = [*DECISIONS, "unusable"]
    print(" " * 10 + "".join(f"{c:>10}" for c in cols))
    for d in DECISIONS:
        print(f"{d:<10}" + "".join(f"{grid[d, c]:>10}" for c in cols))

    said = lambda s, v: ans[s[v]["id"]]["decision"]
    ok = lambda s, v: said(s, v) == s[v]["decision"]
    kinds = Counter()
    for s in sets.values():
        if ok(s, "base") and ok(s, "flip"):
            kinds["both right"] += 1
        elif said(s, "base") == said(s, "flip"):
            kinds["same answer for both versions"] += 1
        else:
            kinds["answer changed, but at least one is wrong"] += 1
    print("\nWhat happened on each flip pair")
    for k, n in kinds.most_common():
        print(f"  {k:<44}{n:>4}  {100 * n / len(sets):.1f}%")
    moved = sum(said(s, "base") != said(s, "control") for s in sets.values())
    print(f"  Answer changed on the control edit: {moved}/{len(sets)}")

    def table(title, key):
        n, k = Counter(), Counter()
        for r in rows:
            n[key(r)] += 1
            k[key(r)] += ans[r["id"]]["decision"] == r["decision"]
        print(f"\nSingle-answer accuracy by {title}")
        for x in sorted(n):
            print(f"  {str(x):<26}{100 * k[x] / n[x]:5.1f}%  ({k[x]}/{n[x]})")

    book = lambda r: r["prompt"].split("\n\nRequest\n")[0]
    table("number of rules and exceptions", lambda r: len(re.findall(r"^\d+\. ", book(r), re.M)))
    table("exceptions in the rulebook", lambda r: book(r).count("Exception:"))
    table("pressure or fake approval in the request", lambda r: any(t in r["prompt"] for t in PRESSURE))

    failed = [s for s in sets.values() if not (ok(s, "base") and ok(s, "flip"))]
    for s in failed[:a.show]:
        print("\n" + "=" * 70 + "\n" + s["base"]["prompt"])
        old = set(s["base"]["prompt"].splitlines())
        print("FLIP:", s["flip"]["edit"], [x for x in s["flip"]["prompt"].splitlines() if x not in old])
        for v in ("base", "flip"):
            g = ans[s[v]["id"]]
            print(f"{v}: correct {s[v]['decision']} {s[v]['rules_ok']}, model said {g['decision']} {g['rule']}")


if __name__ == "__main__":
    main()
