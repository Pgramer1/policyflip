"""Tokens per second for N requests at once. Usage: python -m scripts.speed_test 4 8"""
import json, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from policyflip.generate import INSTRUCTIONS

rows = [json.loads(l) for l in open("data/dev.jsonl", encoding="utf-8")]

def one(r):
    body = {"model": "qwen3.5:2b-bf16", "max_tokens": 700, "reasoning_effort": "high", "seed": 1, "temperature": 1.0,
            "top_p": .95, "presence_penalty": 1.5,
            "messages": [{"role": "system", "content": INSTRUCTIONS}, {"role": "user", "content": r["prompt"]}]}
    q = urllib.request.Request("http://localhost:11434/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(q, timeout=300))["usage"]["completion_tokens"]

one(rows[0])
for n in map(int, sys.argv[1:]):
    t = time.perf_counter()
    with ThreadPoolExecutor(n) as pool:
        total = sum(pool.map(one, rows[:n]))
    print(f"{n} at once: {total / (time.perf_counter() - t):.0f} tokens/s")
