# After the prompt check: thinking with examples removed or boxed, and thinking off with brief working.
lines(){ [ -f "$1" ] && wc -l < "$1" || echo 0; }
until [ "$(lines results/check_dev_8_mixA.jsonl)" -ge 72 ]; do sleep 3; done
go(){ # name data effort max_tokens extra-json args...
  n=$1; d=$2; e=$3; m=$4; x=$5; shift 5
  python -m policyflip.run_model --data $d --model qwen3.5:2b-bf16 --workers 4 --max-tokens $m \
    --extra "{\"reasoning_effort\":\"$e\",\"seed\":1,$x}" --out results/t3_$n.jsonl "$@" > /dev/null || { echo "$n FAILED"; return; }
  python - $n $d <<'PY'
import json, sys
from collections import Counter
from policyflip.score import score
n, d = sys.argv[1:]; rows = [json.loads(l) for l in open(d, encoding='utf-8')]
a = {x['id']: x for x in map(json.loads, open(f'results/t3_{n}.jsonl', encoding='utf-8'))}
s = score(rows, a); t = sorted(x['usage']['completion_tokens'] for x in a.values())
print(f"{n:<16} finished {sum(x['finish']=='stop' for x in a.values())}/{len(rows)}  right {s['accuracy'][0]}/{len(rows)}  flips {s['flip']}  strict {s['strict']}  tokens median {t[len(t)//2]} max {t[-1]}  answers {dict(Counter(x['decision'] for x in a.values()))}")
PY
}
OFF='"temperature":0,"presence_penalty":0'; ON='"temperature":1.0,"top_p":0.95,"presence_penalty":1.5'
go off_block4   data/dev.jsonl none 64  "$OFF" --shots 4 --style block
go brief_0      data/dev.jsonl none 700 "$OFF" --shots 0 --brief
go on_0         data/dev24mix.jsonl high 6000 "$ON" --shots 0
go on_block4    data/dev24mix.jsonl high 6000 "$ON" --shots 4 --style block
