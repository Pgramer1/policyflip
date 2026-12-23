"""Build training examples: many rulebooks, never the held-out area, never a rulebook used in a test file.

Usage: python -m policyflip.make_train --per-domain 350 --seed 3000 --out data/train_trial.jsonl
"""
import argparse
import glob
import json
import random
from collections import Counter

from .domains import DOMAINS, HELD_OUT, TRAIN_PRESSURE
from .generate import generate


def rulebook(prompt):
    return prompt.split("\n\nRequest\n")[0]


def answer(row):
    """The reply the model is trained to give."""
    return json.dumps({"decision": row["decision"], "rule": row["rules_ok"][0] if row["rules_ok"] else None})


def build(per_domain, seed, avoid):
    """avoid: rulebook texts used by any test file. A whole set is dropped if one of its rulebooks is there."""
    rows = generate(per_domain, seed, [d for d in DOMAINS if d not in HELD_OUT], TRAIN_PRESSURE)
    bad = {r["set"] for r in rows if rulebook(r["prompt"]) in avoid}
    rows = [{**r, "answer": answer(r)} for r in rows if r["set"] not in bad]
    random.Random(seed).shuffle(rows)
    return rows, len(bad)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--per-domain", type=int, default=350)
    p.add_argument("--seed", type=int, default=3000)
    p.add_argument("--out", default="data/train_trial.jsonl")
    a = p.parse_args()
    tests = [f for f in glob.glob("data/*.jsonl") if "train" not in f.replace("\\", "/").split("/")[-1]]
    avoid = {rulebook(json.loads(x)["prompt"]) for f in tests for x in open(f, encoding="utf-8")}
    rows, dropped = build(a.per_domain, a.seed, avoid)
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(rows)} examples -> {a.out}; {dropped} sets dropped for sharing a rulebook with {len(tests)} test files")
    print(dict(Counter(r["decision"] for r in rows)), dict(Counter(r["domain"] for r in rows)))


if __name__ == "__main__":
    main()
