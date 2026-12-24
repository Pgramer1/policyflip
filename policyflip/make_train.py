"""Build training examples. Never the held-out area, and never a rulebook used in a test file.

  many   a new rulebook for every set (each set is base + flip + control)
  fixed  one rulebook per area, with a different request every time
  single a new rulebook and a new request for every prompt, no sets (log D32)

Usage: python -m policyflip.make_train many --seed 3001 --out data/train_many_1.jsonl
"""
import argparse
import glob
import json
import random
import re
from collections import Counter

from .domains import DOMAINS, HELD_OUT, TRAIN_PRESSURE
from .engine import DECISIONS, decide
from .generate import build_prompt, generate, make_case, make_rulebook, render_message, render_rulebook

AREAS = [d for d in DOMAINS if d not in HELD_OUT]


def rulebook(prompt):
    return prompt.split("\n\nRequest\n")[0]


def rulebook_key(prompt):
    """The same rules in another order give the same key (log P13). Exceptions are tied to the text of their rule."""
    title, *lines = rulebook(prompt).split("\n")
    text = dict(re.match(r"(\d+)\. (.*)", x).groups() for x in lines)
    return title, frozenset(re.sub(r"^Exception: rule (\d+)", lambda m: "Exception to: " + text[m[1]], t) for t in text.values())


def answer(row):
    """The reply the model is trained to give."""
    return json.dumps({"decision": row["decision"], "rule": row["rules_ok"][0] if row["rules_ok"] else None})


def build(per_domain, seed, avoid, key=rulebook_key, spare=0):
    """avoid: rulebooks used by any test file. A whole set is dropped if one of its rulebooks is there."""
    rows = generate(per_domain + spare, seed, AREAS, TRAIN_PRESSURE)
    bad = {r["set"] for r in rows if key(r["prompt"]) in avoid}
    keep = set()
    for d in AREAS:
        keep |= set([s for s in dict.fromkeys(r["set"] for r in rows if r["domain"] == d) if s not in bad][:per_domain])
    rows = [{**r, "answer": answer(r)} for r in rows if r["set"] in keep]
    random.Random(seed).shuffle(rows)
    return rows, len(bad)


def build_single(per_domain, seed, avoid):
    """One prompt from each set, so no two prompts are near-copies. Base, flip and control are used equally often."""
    rows, _ = build(per_domain, seed, avoid, spare=60)
    order = {s: i for i, s in enumerate(sorted({r["set"] for r in rows}))}      # decisions repeat every 4 sets, variants every 12
    return [r for r in rows if r["variant"] == ("base", "flip", "control")[order[r["set"]] // 4 % 3]]


def pick_fixed(rng, dom, avoid):
    """A rulebook with 4 or 5 rules, both actions, an exception, and no test file using it."""
    while True:
        book = make_rulebook(rng, dom)
        rules = [c for c in book if c.action]
        if len(rules) < 4 or len(rules) == len(book) or len({c.action for c in rules}) < 2:
            continue
        if rulebook_key(build_prompt(dom["title"], render_rulebook(dom, book), "")) not in avoid:
            return book


def build_fixed(per_domain, seed, avoid, part="train", pressure=TRAIN_PRESSURE, skip=()):
    """The rulebook depends only on the seed; `part` gives different requests under the same rulebook."""
    rows, used = [], set(skip)
    for name in AREAS:
        dom = DOMAINS[name]
        book = pick_fixed(random.Random(f"{seed}-{name}-rulebook"), dom, avoid)
        rng = random.Random(f"{seed}-{name}-{part}")
        number = {c.key: i for i, c in enumerate(book, 1)}
        for n in range(per_domain):
            want = DECISIONS[n % 4]
            for _ in range(100000):
                stated = make_case(rng, dom, book)
                if want == "ask":
                    stated.pop(rng.choice(sorted({c.cond.field for c in book})))
                elif rng.random() < 0.35:
                    stated.pop(rng.choice(sorted(stated)))
                d, cites = decide(book, stated, dom["fields"])
                if d != want:
                    continue
                prompt = build_prompt(dom["title"], render_rulebook(dom, book), render_message(rng, dom, stated, pressure))
                if prompt not in used:
                    break
            else:
                raise RuntimeError(f"could not build a {want} case for {name}")
            used.add(prompt)
            row = {"id": f"{name}-{n:04d}-base", "set": f"{name}-{n:04d}", "domain": name, "variant": "base", "edit": None,
                   "decision": d, "rules_ok": sorted(number[k] for k in cites), "facts": stated, "prompt": prompt}
            rows.append({**row, "answer": answer(row)})
    random.Random(seed).shuffle(rows)
    return rows


def test_rulebooks():
    files = [f for f in glob.glob("data/*.jsonl") if "train" not in f.replace("\\", "/").split("/")[-1]]
    return {rulebook_key(json.loads(x)["prompt"]) for f in files for x in open(f, encoding="utf-8")}


def save(rows, out):
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(rows)} examples, {len({rulebook_key(r['prompt']) for r in rows})} rulebooks -> {out}  "
          f"{dict(Counter(r['decision'] for r in rows))}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("kind", choices=["many", "fixed", "single"])
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--per-domain", type=int, default=350, help="sets per area; each is 3 prompts")
    p.add_argument("--out", required=True)
    p.add_argument("--check-out", help="fixed only: 40 new requests per area under the same rulebooks")
    a = p.parse_args()
    avoid = test_rulebooks()
    if a.kind == "many":
        rows, dropped = build(a.per_domain, a.seed, avoid, spare=20)
        print(f"{dropped} sets shared a rulebook with a test file and were dropped")
    elif a.kind == "single":
        rows = build_single(a.per_domain * 3, a.seed, avoid)
    else:
        rows = build_fixed(a.per_domain * 3, a.seed, avoid)
        if a.check_out:
            save(build_fixed(40, a.seed, avoid, "check", skip={r["prompt"] for r in rows}), a.check_out)
    save(rows, a.out)


if __name__ == "__main__":
    main()
