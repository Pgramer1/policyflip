"""Time per decision, one request at a time, for a tuned model. Usage: python scripts/latency.py checkpoints/NAME data/FILE.jsonl [count]"""
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from policyflip.local_model import answer, load, prompt_text
from policyflip.run_model import opening

tok, model = load(sys.argv[1])
model.eval()
rows = [json.loads(x) for x in open(sys.argv[2], encoding="utf-8")]
n = int(sys.argv[3]) if len(sys.argv) > 3 else 20
head, times = opening(0, None, "chat", False), []
for r in rows[::max(1, len(rows) // (n + 1))][:n + 1]:
    t = time.perf_counter()
    answer(tok, model, [prompt_text(tok, head, r["prompt"])])
    times.append(time.perf_counter() - t)
times = sorted(times[1:])    # the first one includes warm-up
print(f"{len(times)} decisions, one at a time: median {times[len(times) // 2]:.2f} s, slowest {times[-1]:.2f} s", flush=True)
