# After the settings trial: is "never approves" caused by the prompt? Thinking off, practice prompts only.
lines(){ [ -f "$1" ] && wc -l < "$1" || echo 0; }
until [ "$(lines results/dev24_off_ours.jsonl)" -ge 24 ]; do sleep 5; done
go(){ # name data shots extra-args
  n=$1; d=$2; k=$3; shift 3
  python -m policyflip.run_model --data $d --model qwen3.5:2b-bf16 --shots $k --workers 4 \
    --extra '{"reasoning_effort":"none","presence_penalty":0}' --out results/check_$n.jsonl "$@" > /dev/null || { echo "$n FAILED"; return; }
  python - $n $d <<'PY'
import json, sys
from collections import Counter
from policyflip.score import score
n, d = sys.argv[1:]; rows = [json.loads(l) for l in open(d, encoding='utf-8')]
a = {x['id']: x for x in map(json.loads, open(f'results/check_{n}.jsonl', encoding='utf-8'))}
acc = sum(a[r['id']]['decision'] == r['decision'] for r in rows)
flip = score(rows, a)['flip'] if 'dev' in d else '-'
yes = sum(r['decision'] == 'approve' and a[r['id']]['decision'] == 'approve' for r in rows)
print(f"{n:<14} right {acc}/{len(rows)}  flips {flip}  approvals found {yes}/{sum(r['decision']=='approve' for r in rows)}  answers {dict(Counter(x['decision'] for x in a.values()))}")
PY
}
go easy_0 data/easy8.jsonl 0;  go easy_4 data/easy8.jsonl 4
go dev_0 data/dev.jsonl 0;     go dev_4 data/dev.jsonl 4
go dev_4_mixA data/dev.jsonl 4 --shot-order 1;  go dev_4_mixB data/dev.jsonl 4 --shot-order 2
go dev_8 data/dev.jsonl 8;     go dev_8_mixA data/dev.jsonl 8 --shot-order 1
