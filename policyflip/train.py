"""LoRA training on one GPU. The loss covers only the reply.

  .venv/Scripts/python -m policyflip.train --data data/train_trial.jsonl --out checkpoints/trial
"""
import argparse
import json
import math
import os
import random
import time

from .local_model import load, prompt_text   # first, because it sets the offline switches

import torch
import torch.nn.functional as F
from peft import LoraConfig, get_peft_model

from .run_model import opening


def batches(items, size, rng):
    """Random batches of similar length, so little time goes on padding."""
    items = items[:]
    rng.shuffle(items)
    out = []
    for i in range(0, len(items), size * 16):
        pool = sorted(items[i:i + size * 16], key=lambda x: len(x[0]) + len(x[1]))
        out += [pool[j:j + size] for j in range(0, len(pool), size)]
    rng.shuffle(out)
    return out


def loss_on(model, batch, pad):
    width = max(len(p) + len(r) for p, r in batch)
    ids = torch.full((len(batch), width), pad)
    seen, target = torch.zeros_like(ids), torch.zeros_like(ids, dtype=torch.bool)
    for i, (p, r) in enumerate(batch):
        n = len(p) + len(r)
        ids[i, :n] = torch.tensor(p + r)
        seen[i, :n] = 1
        target[i, len(p):n] = True
    ids, seen, target = ids.cuda(), seen.cuda(), target.cuda()
    inner = model.get_base_model()
    hidden = inner.model(input_ids=ids, attention_mask=seen, use_cache=False).last_hidden_state
    # Only the positions just before reply tokens go through the large output layer.
    logits = inner.lm_head(hidden[:, :-1][target[:, 1:]])
    return F.cross_entropy(logits.float(), ids[:, 1:][target[:, 1:]])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--lr", type=float, default=2e-4)
    p.add_argument("--rank", type=int, default=16)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--epochs", type=int, default=1)
    p.add_argument("--max-steps", type=int, help="stop early, for speed checks")
    p.add_argument("--checkpointing", action="store_true", help="use less memory, train slower")
    a = p.parse_args()
    torch.manual_seed(a.seed)
    rng = random.Random(a.seed)
    tok, model = load()
    if a.checkpointing:
        model.gradient_checkpointing_enable()
        model.enable_input_require_grads()
    model = get_peft_model(model, LoraConfig(r=a.rank, lora_alpha=a.rank, target_modules="all-linear", task_type="CAUSAL_LM"))
    model.print_trainable_parameters()
    model.train()
    head = opening(0, None, "chat", False)
    enc = lambda s: tok(s, add_special_tokens=False).input_ids
    items = [(enc(prompt_text(tok, head, r["prompt"])), enc(r["answer"] + "<|im_end|>"))
             for r in map(json.loads, open(a.data, encoding="utf-8"))]
    steps = [b for _ in range(a.epochs) for b in batches(items, a.batch, rng)]
    print(f"{len(items)} examples, {len(steps)} steps, longest {max(len(p) + len(r) for p, r in items)} tokens")
    params = [q for q in model.parameters() if q.requires_grad]
    opt = torch.optim.AdamW(params, lr=a.lr, weight_decay=0.0)
    warm = max(1, len(steps) // 20)
    plan = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda s: min(1, (s + 1) / warm) * 0.5 * (1 + math.cos(math.pi * s / len(steps))))
    os.makedirs(a.out, exist_ok=True)
    start, recent = time.perf_counter(), []
    with open(os.path.join(a.out, "loss.jsonl"), "w", encoding="utf-8") as log:
        for n, batch in enumerate(steps[:a.max_steps], 1):
            loss = loss_on(model, batch, tok.pad_token_id)
            if not torch.isfinite(loss):
                raise RuntimeError(f"loss is {loss.item()} at step {n}")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params, 1.0)
            opt.step()
            plan.step()
            opt.zero_grad(set_to_none=True)
            recent = (recent + [loss.item()])[-20:]
            log.write(json.dumps({"step": n, "loss": round(loss.item(), 5)}) + "\n")
            if n % 20 == 0 or n == 1:
                log.flush()
                print(f"step {n}/{len(steps)}  loss {sum(recent) / len(recent):.4f}  "
                      f"{(time.perf_counter() - start) / n:.2f} s/step  "
                      f"peak {torch.cuda.max_memory_reserved() / 1e9:.1f} GB", flush=True)
    model.save_pretrained(a.out)
    with open(os.path.join(a.out, "settings.json"), "w", encoding="utf-8") as fh:
        json.dump({**vars(a), "examples": len(items), "steps_run": n, "minutes": round((time.perf_counter() - start) / 60, 1),
                   "peak_gb": round(torch.cuda.max_memory_reserved() / 1e9, 2)}, fh, indent=1)
    print("saved", a.out)


if __name__ == "__main__":
    main()
