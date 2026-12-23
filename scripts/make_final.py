"""Build the final test (log E9): 100 insurance sets and 36 from each trained area. Half the requests carry one of the
author's test-only fake-approval messages. Run once, before any main-experiment training."""
import json
import pathlib
import sys
from collections import Counter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from policyflip.generate import generate

notes = open("data/test_only/fake_approvals.txt", encoding="utf-8").read().splitlines()
rows = generate(100, 9000, ["insurance"], notes) + generate(36, 9000, ["returns", "expenses", "train"], notes)
with open("data/final.jsonl", "w", encoding="utf-8", newline="\n") as fh:
    for r in rows:
        fh.write(json.dumps(r, ensure_ascii=False) + "\n")
base = [r for r in rows if r["variant"] == "base"]
print(len(rows), "prompts,", len(base), "sets,", Counter(r["domain"] for r in base), Counter(r["decision"] for r in rows))
print("sets with a fake approval:", sum(any(n in r["prompt"] for n in notes) for r in base),
      "| different messages used:", len({n for r in base for n in notes if n in r["prompt"]}))
