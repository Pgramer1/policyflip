# Waits for the comparison run, then tries 24 prompts in each mode.
until [ "$(wc -l < results/qwen2.5-3b-q4_shots4.jsonl)" -ge 600 ]; do sleep 5; done
head -24 data/pilot.jsonl > results/smoke24.jsonl
for mode in none high; do
  tok=64; [ $mode = high ] && tok=4096
  echo "=== reasoning_effort=$mode"
  time python -m policyflip.run_model --data results/smoke24.jsonl --model qwen3.5:2b-bf16 --shots 4 --workers 4 \
    --max-tokens $tok --extra "{\"reasoning_effort\":\"$mode\",\"presence_penalty\":0}" --out results/smoke_qwen3.5_$mode.jsonl
  python -m policyflip.score results/smoke_qwen3.5_$mode.jsonl --data results/smoke24.jsonl | head -6
  python - $mode <<'PY'
import json,sys
r=[json.loads(l) for l in open(f'results/smoke_qwen3.5_{sys.argv[1]}.jsonl',encoding='utf-8')]
t=sorted(x['usage']['completion_tokens'] for x in r)
print('completion tokens: median',t[len(t)//2],'max',t[-1],'| finish',{x['finish'] for x in r},'| with thoughts',sum(bool(x['thoughts']) for x in r))
print(r[0]['raw'][:200])
PY
  ollama ps
done
