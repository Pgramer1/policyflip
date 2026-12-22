# Full thinking run on the pilot. Waits for the practice trial, picks the prompt that finishes most often
# (then the shorter one; scores are not looked at), and runs all 600 prompts. Safe to restart.
# usage: bash scripts/run_think_full.sh FOLDER_WHERE_THE_TRIAL_WRITES
trial=$1; lines(){ [ -f "$1" ] && wc -l < "$1" || echo 0; }
until [ "$(lines "$trial/t3_on_block4.jsonl")" -ge 24 ]; do sleep 5; done
cp "$trial"/t3_on_0.jsonl* "$trial"/t3_on_block4.jsonl* results/
pick=$(python - <<'PY'
import json, sys
def stats(n):
    r = [json.loads(l) for l in open(f'results/t3_{n}.jsonl', encoding='utf-8')]
    t = sorted(x['usage']['completion_tokens'] for x in r)
    done = sum(x['finish'] == 'stop' for x in r)
    print(f"{n}: finished {done}/{len(r)}, median {t[len(t)//2]} tokens", file=sys.stderr)
    return -done, t[len(t) // 2], n
print(min(stats(n) for n in ('on_0', 'on_block4'))[2])
PY
)
echo "chosen: $pick"
args="--shots 0"; [ "$pick" = on_block4 ] && args="--shots 4 --style block"
out=results/qwen3.5-2b-bf16_think-on_$pick.jsonl
for try in 1 2 3 4 5; do
  python -m policyflip.run_model --model qwen3.5:2b-bf16 --workers 4 --max-tokens 6000 $args \
    --extra '{"reasoning_effort":"high","seed":1,"temperature":1.0,"top_p":0.95,"presence_penalty":1.5}' --out $out && break
  echo "attempt $try stopped early, resuming"; sleep 20
done
python - $out <<'PY'
import json, sys
r = [json.loads(l) for l in open(sys.argv[1], encoding='utf-8')]
print(f"answered {len(r)}/600, finished thinking {sum(x['finish'] == 'stop' for x in r)}")
PY
python -m policyflip.score $out; python -m policyflip.errors $out
