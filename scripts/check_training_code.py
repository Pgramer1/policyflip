"""Checks on the training code with a tiny random model. Needs the GPU, takes seconds.
Run: .venv/Scripts/python scripts/check_training_code.py"""
import pathlib
import random
import sys

import torch
import torch.nn.functional as F
from peft import LoraConfig, get_peft_model
from transformers import Qwen3_5ForCausalLM, Qwen3_5TextConfig

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from policyflip.train import batches, loss_on

torch.manual_seed(0)
cfg = Qwen3_5TextConfig(vocab_size=200, hidden_size=64, intermediate_size=128, num_hidden_layers=4, num_attention_heads=4,
                        num_key_value_heads=2, head_dim=16, linear_num_key_heads=4, linear_num_value_heads=4,
                        linear_key_head_dim=16, linear_value_head_dim=16, pad_token_id=0,
                        layer_types=["linear_attention", "full_attention"] * 2)
net = Qwen3_5ForCausalLM(cfg).cuda().float()
with torch.no_grad():    # random output weights are tiny, which caps how low the loss can go
    net.lm_head.weight.mul_(20)
model = get_peft_model(net, LoraConfig(r=4, target_modules="all-linear", task_type="CAUSAL_LM"))
print("LoRA on:", sorted({n.split(".")[-1] for n, m in model.named_modules() if hasattr(m, "lora_A")}))
rng = random.Random(0)
seq = lambda n: [rng.randrange(1, 200) for _ in range(n)]
batch = [(seq(30), seq(5)), (seq(70), seq(9)), (seq(12), seq(3))]

# 1. The batched loss equals the reply-only loss worked out one example at a time, with no padding.
total = count = 0
for p, r in batch:
    ids = torch.tensor([p + r]).cuda()
    logits = model(input_ids=ids).logits[0, len(p) - 1:-1]
    total += F.cross_entropy(logits, torch.tensor(r).cuda(), reduction="sum").item()
    count += len(r)
got = loss_on(model, batch, 0).item()
print(f"loss batched {got:.6f}, one by one {total / count:.6f}")
assert abs(got - total / count) < 1e-4

# 2. Left padding, as used for answering, gives the same next-token scores as no padding.
short, long = batch[2][0], batch[1][0]
ids = torch.tensor([[0] * (len(long) - len(short)) + short, long]).cuda()
mask = torch.tensor([[0] * (len(long) - len(short)) + [1] * len(short), [1] * len(long)]).cuda()
gap = (model(input_ids=ids, attention_mask=mask).logits[0, -1] - model(input_ids=torch.tensor([short]).cuda()).logits[0, -1]).abs().max().item()
print(f"left padding: largest score difference {gap:.2e}")
assert gap < 1e-3

# 3. Every example is used once per pass, and a few steps can fit one batch.
items = [(seq(rng.randrange(5, 40)), seq(3)) for _ in range(101)]
used = [x for b in batches(items, 8, rng) for x in b]
assert sorted(map(str, used)) == sorted(map(str, items))
opt = torch.optim.AdamW([q for q in model.parameters() if q.requires_grad], lr=1e-2)
for _ in range(150):
    loss = loss_on(model, batch, 0)
    loss.backward(); opt.step(); opt.zero_grad()
print(f"after 150 steps on one batch: {loss.item():.3f}")
assert loss.item() < got / 2
print("ok")
