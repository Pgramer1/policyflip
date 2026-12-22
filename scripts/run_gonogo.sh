# usage: run_gonogo.sh none|high   Waits for the trial (and the earlier run), checks it, then runs all 600 prompts.
mode=$1; tok=64; out=results/qwen3.5-2b-bf16_shots4_think-off.jsonl
[ $mode = high ] && { tok=4096; out=results/qwen3.5-2b-bf16_shots4_think-on.jsonl; }
lines(){ [ -f "$1" ] && wc -l < "$1" || echo 0; }
until [ "$(lines results/smoke_qwen3.5_high.jsonl)" -ge 24 ]; do sleep 5; done
[ $mode = high ] && until [ "$(lines results/qwen3.5-2b-bf16_shots4_think-off.jsonl)" -ge 600 ]; do sleep 5; done
python - $mode <<'PY' || exit 1
import json, sys
mode = sys.argv[1]
r = [json.loads(l) for l in open(f'results/smoke_qwen3.5_{mode}.jsonl', encoding='utf-8')]
bad = sum(x['decision'] is None for x in r); cut = sum(x['finish'] == 'length' for x in r); th = sum(bool(x['thoughts']) for x in r)
print(f'trial {mode}: {bad}/24 unusable, {cut}/24 cut off, {th}/24 with reasoning text')
ok = bad <= 2 and cut <= 2 and (th >= 20 if mode == 'high' else th == 0)
print('trial OK, starting full run' if ok else 'STOPPED: trial does not look right'); sys.exit(not ok)
PY
time python -m policyflip.run_model --model qwen3.5:2b-bf16 --shots 4 --workers 4 --max-tokens $tok \
  --extra "{\"reasoning_effort\":\"$mode\",\"presence_penalty\":0}" --out $out || exit 1
python -m policyflip.score $out; python -m policyflip.errors $out
