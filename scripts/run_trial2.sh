# After the thinking-off run: which thinking settings let the model finish? 24 practice prompts each.
until [ -f results/qwen3.5-2b-bf16_shots4_think-off.jsonl ] && [ "$(wc -l < results/qwen3.5-2b-bf16_shots4_think-off.jsonl)" -ge 600 ]; do sleep 5; done
head -24 data/dev.jsonl > results/dev24.jsonl
run(){ # name effort max_tokens extra
  python -m policyflip.run_model --data results/dev24.jsonl --model qwen3.5:2b-bf16 --shots 4 --workers 4 --max-tokens $3 \
    --extra "{\"reasoning_effort\":\"$2\",\"seed\":1,$4}" --out results/dev24_$1.jsonl > /dev/null
  python - $1 <<'PY'
import json, sys
n = sys.argv[1]; r = [json.loads(l) for l in open(f'results/dev24_{n}.jsonl', encoding='utf-8')]
t = sorted(x['usage']['completion_tokens'] for x in r)
print(f"{n:<22} finished {sum(x['finish'] == 'stop' for x in r)}/{len(r)}  usable {sum(x['decision'] is not None for x in r)}/{len(r)}  tokens median {t[len(t)//2]} max {t[-1]}")
PY
}
run on_qwen_text    high 6000 '"temperature":1.0,"top_p":0.95,"presence_penalty":1.5'
run on_qwen_precise high 6000 '"temperature":0.6,"top_p":0.95,"presence_penalty":0'
run off_qwen_text   none 64   '"temperature":1.0,"top_p":1.0,"presence_penalty":2.0'
run off_ours        none 64   '"temperature":0,"presence_penalty":0'
