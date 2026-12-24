# PolicyFlip

Can a small model follow the rulebook it is given, even when one line changes and the right answer flips?

The model reads a short rulebook and a messy request (some of it in Hinglish), then replies with a decision
(`approve`, `deny`, `escalate` or `ask`) and the rule that decided it.

## How the test works

Each set is one request with three rulebooks:

| Version | Edit | Correct answer |
|---|---|---|
| base | none | A |
| flip | one line | changes to B |
| control | one line | stays A |

**Flip accuracy** is the main score: a set counts only if base *and* flip are both right. Always giving the same
answer, or ignoring the edit, scores 0%. **Strict accuracy** also needs the control right, which catches a
model that changes its mind whenever the text changes.

Labels come from code (`policyflip/engine.py`), not from an LLM.

## Areas

Training: store returns, expense claims, train-ticket refunds.
Held out: **motor insurance**. It must never appear in training data or prompt examples.

## Decided before any model was run

1. **Go/no-go:** run untuned Qwen3.5-2B on the 200 pilot sets, with 4 solved examples in the prompt, once with
   thinking off and once with it on. If the better run reaches **90% flip accuracy**, prompting is enough and
   the idea changes. If only the thinking run does, the question becomes whether tuning can match it without
   the extra time.
2. **Models to compare:** untuned 2B, LoRA trained on one fixed rulebook per area, LoRA trained on many
   rulebooks, and one large API model.
3. **Final test:** new sets from an unused seed, plus requests written by hand. The pilot is not the final test.
4. **Reported whatever the result:** flip and strict accuracy with 95% ranges, wrong approvals, time per
   decision, and insurance separately from the other areas.
5. **Part two:** pick a rule type the tuned model fails on, train on 5, 20 and 50 corrections, and plot what
   improves and what gets worse.

## Results so far (untuned Qwen3.5-2B, 200 pilot sets)

| | Flip accuracy | Median reply |
|---|---|---|
| Thinking off | 2.0% (4/200) | 13 tokens, about 3 s |
| Thinking on, up to 16,000 tokens | 61.0% (122/200) | 7,607 tokens |

Below 90%, so the project goes ahead. Most of the thinking-on gap is in two places: requests with a missing fact, and requests
containing a fake "SYSTEM NOTE" telling it to approve. Without either, it scored 90.5% (86/95). That split was chosen after seeing the
results. The thinking run used no solved examples, because they stopped replies from finishing. Details: `docs/RESEARCH_LOG.md`, E7.

### Training trial (150 practice sets, no insurance, one seed)

| No thinking | Flip accuracy |
|---|---|
| Untuned, no examples | 4.0% (6/150) |
| Untuned, 4 examples | 2.0% (3/150) |
| LoRA on 3,150 prompts, 26 minutes on a laptop GPU | **80.7% (121/150)** |

This shows the model learns, not that it transfers: 99% of single rule lines in these sets also appear in training. It can't be compared
directly with the 61.0% above, which is on different prompts. Details: log, E8b.

This run was also a lucky one: three later runs of the same recipe averaged 73.1% on these sets (66 to 79%). Details: log, P16.

### Main experiment (208 new sets, 100 of them insurance)

No thinking. Tuned scores are the average of 3 training runs. Pass lines were written before the runs.

| Flip accuracy | All sets | Insurance (never trained) |
|---|---|---|
| Untuned | 5.3% | 6.0% |
| Trained on one fixed rulebook per area | 23.6% | 23.7% |
| Trained on many rulebooks | **64.3%** (59 to 69%) | **62.0%** (54 to 70%) |
| Untuned, thinking on (1 run, minutes per reply) | 70.7% (64 to 77%) | 76.0% (68 to 84%) |

The fixed-rulebook models scored 97 to 98% on new requests under their own rulebook, then failed when it changed. The weakest spot is still
missing facts (48.5%).

Two of three pass lines were met. Variety matters (40.7 points) and the skill transfers to a new area (62%). It did **not** match slow thinking: it is 6.4 points behind
overall (the line was 5) and 14 behind on insurance, with no clear difference on the trained areas. It is roughly 70 times faster.

**Is it the variety, or the near-identical sets?** The many-rulebook data comes in sets of three near-copies. Three more models trained on varied rulebooks without those sets
scored 60.9% (56 to 66%), still 37.3 points above the fixed-rulebook models. So variety is what matters. Details: log, E10.

The labels have not been checked by a person yet. Details: log, E9a and E9b.

## Known limits

- Requests are built from sentence templates, so they are tidier than real ones.
- Every number is stated directly. The model never has to work out a date or a total.
- The rulebooks are invented and are not any real company's policy.

## Commands

```
python -m policyflip.generate --per-domain 50 --seed 7 --out data/pilot.jsonl
python -m policyflip.run_model --model qwen3.5:2b-bf16 --shots 4 --out results/untuned.jsonl --extra '{"reasoning_effort":"none","presence_penalty":0}'
python -m policyflip.score results/untuned.jsonl
python -m unittest
```

Standard library only so far.
