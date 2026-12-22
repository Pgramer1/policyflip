"""Score one thinking run as if replies had been cut at smaller token limits.

A reply that ended within N tokens would have been the same under a limit of N, so one long run gives the whole curve.
Only complete sets are scored. Usage: python -m policyflip.budget results/NAME.jsonl
"""
import argparse
import json
from collections import Counter

from .score import line, score


def main():
    p = argparse.ArgumentParser()
    p.add_argument("answers")
    p.add_argument("--data", default="data/pilot.jsonl")
    a = p.parse_args()
    ans = {x["id"]: x for x in map(json.loads, open(a.answers, encoding="utf-8"))}
    rows = [r for r in map(json.loads, open(a.data, encoding="utf-8")) if r["id"] in ans]
    full = {k for k, n in Counter(r["set"] for r in rows).items() if n == 3}
    rows = [r for r in rows if r["set"] in full]
    print(f"{len(full)} complete sets")
    for limit in (2000, 4000, 6000, 8000, 12000, 16000):
        kept = {k: x for k, x in ans.items()
                if x["finish"] == "stop" and x["usage"]["completion_tokens"] <= limit}
        done = [r for r in rows if r["id"] in kept]
        right = sum(kept[r["id"]]["decision"] == r["decision"] for r in done)
        s = score(rows, kept)
        print(f"\nLimit {limit}: finished {len(done)}/{len(rows)}, right when finished {right}/{len(done)}")
        print("  " + line("flip accuracy", s["flip"]))
        print("  " + line("strict accuracy", s["strict"]))


if __name__ == "__main__":
    main()
