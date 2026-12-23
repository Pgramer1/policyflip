"""Load Qwen3.5 with `transformers` and answer prompts in no-thinking mode. Saves the same format as run_model.

  .venv/Scripts/python -m policyflip.local_model --data data/practice.jsonl --out results/NAME.jsonl [--adapter checkpoints/NAME] [--shots 4]
"""
import argparse
import json
import os
import time

# Set before importing transformers: by default it downloads and runs extra speed-up code when a model loads (log P11).
os.environ["USE_HUB_KERNELS"] = "NO"
os.environ["HF_HUB_OFFLINE"] = "1"

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from .run_model import opening, parse

MODEL = "models/Qwen3.5-2B"


def load(adapter=None):
    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.bfloat16, device_map={"": 0}, use_kernels=False)
    if adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, adapter)
    return tok, model


def prompt_text(tok, head, prompt):
    return tok.apply_chat_template(head + [{"role": "user", "content": prompt}], tokenize=False,
                                   add_generation_prompt=True, enable_thinking=False)


@torch.inference_mode()
def answer(tok, model, texts, max_tokens=48):
    """Greedy replies for one batch. Padding goes on the left so every prompt ends at the same place."""
    tok.padding_side = "left"
    x = tok(texts, return_tensors="pt", padding=True, add_special_tokens=False).to(model.device)
    out = model.generate(**x, max_new_tokens=max_tokens, do_sample=False, temperature=None, top_p=None, top_k=None,
                         eos_token_id=tok.convert_tokens_to_ids("<|im_end|>"), pad_token_id=tok.pad_token_id)
    return tok.batch_decode(out[:, x.input_ids.shape[1]:], skip_special_tokens=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--adapter")
    p.add_argument("--shots", type=int, default=0)
    p.add_argument("--batch", type=int, default=4)
    p.add_argument("--limit", type=int)
    a = p.parse_args()
    rows = [json.loads(x) for x in open(a.data, encoding="utf-8")][:a.limit]
    tok, model = load(a.adapter)
    model.eval()
    head = opening(a.shots, None, "chat", False)
    todo = sorted(((prompt_text(tok, head, r["prompt"]), r["id"]) for r in rows), key=lambda t: len(t[0]))
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out + ".config.json", "w", encoding="utf-8") as fh:
        json.dump({**vars(a), "model": MODEL, "messages_before_request": head}, fh, indent=1, ensure_ascii=False)
    start = time.perf_counter()
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        for i in range(0, len(todo), a.batch):
            part = todo[i:i + a.batch]
            for (_, id_), raw in zip(part, answer(tok, model, [t for t, _ in part])):
                d, rule = parse(raw)
                fh.write(json.dumps({"id": id_, "decision": d, "rule": rule, "raw": raw}, ensure_ascii=False) + "\n")
            fh.flush()
    print(f"{len(todo)} answered in {time.perf_counter() - start:.0f} s (batch {a.batch}), "
          f"peak GPU memory {torch.cuda.max_memory_reserved() / 1e9:.1f} GB")


if __name__ == "__main__":
    main()
