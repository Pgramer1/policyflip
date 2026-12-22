"""Ask a model for a decision on every prompt.

Works with any OpenAI-style chat endpoint: Ollama, vLLM, or a hosted API.
Safe to stop and restart: prompts already answered are skipped.

  python -m policyflip.run_model --model NAME --out results/NAME.jsonl
"""
import argparse
import json
import os
import random
import re
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from .engine import DECISIONS
from .generate import INSTRUCTIONS, generate


def parse(text):
    """Return (decision, rule), or (None, None) if the reply is unusable."""
    text = text.rsplit("</think>", 1)[-1]
    for chunk in reversed(re.findall(r"\{[^{}]*\}", text)):
        try:
            obj = json.loads(chunk)
        except ValueError:
            continue
        d = obj.get("decision")
        if isinstance(d, str) and d.strip().lower() in DECISIONS:
            rule = obj.get("rule")
            if isinstance(rule, str) and rule.strip().isdigit():
                rule = int(rule)
            return d.strip().lower(), rule if type(rule) is int else None
    return None, None


def example_turns(n, order_seed=None):
    """Solved examples from a different seed, never from the held-out area."""
    if not n:
        return []
    pool = generate(8, seed=1001, domains=["returns", "expenses", "train"])
    pool = [r for r in pool if r["variant"] == "base"]
    pairs = []
    for i in range(n):
        want = DECISIONS[i % 4]
        r = pool.pop(next(k for k, r in enumerate(pool) if r["decision"] == want))
        answer = {"decision": want, "rule": r["rules_ok"][0] if r["rules_ok"] else None}
        pairs.append([{"role": "user", "content": r["prompt"]},
                      {"role": "assistant", "content": json.dumps(answer)}])
    if order_seed is not None:
        random.Random(order_seed).shuffle(pairs)
    return [turn for pair in pairs for turn in pair]


BRIEF = """

First check each rule and exception in order, one short line each: its number, the fact it needs, and whether it applies, does not apply, or the fact is not stated. Then give the JSON on the last line."""


def opening(shots, order_seed, style, brief):
    """Messages that come before the request."""
    system, turns = INSTRUCTIONS, example_turns(shots, order_seed)
    if brief:
        system = system.replace("Reply with JSON only:", "End your reply with JSON:") + BRIEF
    if style == "block" and turns:    # examples inside the instructions, not as earlier chat turns
        system += "\n\nSolved examples. These are separate, finished cases with their own rulebooks. Do not revisit them."
        for i in range(0, len(turns), 2):
            system += f"\n\n<example>\n{turns[i]['content']}\n\nAnswer: {turns[i + 1]['content']}\n</example>"
        turns = []
    return [{"role": "system", "content": system}] + turns


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="data/pilot.jsonl")
    p.add_argument("--model", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--base-url", default="http://localhost:11434/v1")
    p.add_argument("--key-env", help="name of the environment variable holding the API key")
    p.add_argument("--shots", type=int, default=0, help="solved examples to show first")
    p.add_argument("--shot-order", type=int, help="seed for shuffling the examples")
    p.add_argument("--style", choices=["chat", "block"], default="chat", help="how examples are shown")
    p.add_argument("--brief", action="store_true", help="ask for one short line per rule before the answer")
    p.add_argument("--interleave", action="store_true",
                   help="run whole sets, one area after another, so a partial run is still balanced")
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--max-tokens", type=int, default=64)
    p.add_argument("--extra", default="{}", help="extra JSON fields for the request body")
    a = p.parse_args()

    rows = [json.loads(line) for line in open(a.data, encoding="utf-8")]
    if a.interleave:
        rows.sort(key=lambda r: (r["set"].split("-")[1], r["domain"]))
    done = set()
    if os.path.exists(a.out):
        done = {json.loads(line)["id"] for line in open(a.out, encoding="utf-8")}
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    head = opening(a.shots, a.shot_order, a.style, a.brief)
    headers = {"Content-Type": "application/json"}
    if a.key_env:
        headers["Authorization"] = "Bearer " + os.environ[a.key_env]
    lock = threading.Lock()

    def ask(row, fh):
        body = {"model": a.model, "temperature": 0, "max_tokens": a.max_tokens,
                "messages": head + [{"role": "user", "content": row["prompt"]}], **json.loads(a.extra)}
        req = urllib.request.Request(a.base_url + "/chat/completions", json.dumps(body).encode(), headers)
        start = time.perf_counter()
        with urllib.request.urlopen(req, timeout=1800) as resp:
            reply = json.load(resp)
        ms = (time.perf_counter() - start) * 1000
        msg = reply["choices"][0]["message"]
        text = msg.get("content") or ""
        thoughts = msg.get("reasoning") or msg.get("reasoning_content") or ""
        d, rule = parse(text)
        out = {"id": row["id"], "decision": d, "rule": rule, "ms": round(ms, 1),
               "finish": reply["choices"][0].get("finish_reason"), "usage": reply.get("usage"), "raw": text, "thoughts": thoughts}
        with lock:
            fh.write(json.dumps(out, ensure_ascii=False) + "\n")
            fh.flush()

    with open(a.out + ".config.json", "w", encoding="utf-8") as fh:   # so every result can be traced
        json.dump({**vars(a), "messages_before_request": head}, fh, indent=1, ensure_ascii=False)
    todo = [r for r in rows if r["id"] not in done]
    print(f"{len(todo)} to run, {len(done)} already done")
    with open(a.out, "a", encoding="utf-8", newline="\n") as fh, ThreadPoolExecutor(a.workers) as pool:
        list(pool.map(lambda r: ask(r, fh), todo))


if __name__ == "__main__":
    main()
