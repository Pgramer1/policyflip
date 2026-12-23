# Main experiment, part 1 (log E9): train 6 models, then test them and the untuned model without thinking. About 5 hours.
# Restarting skips finished parts; a half-finished part starts again.
set -e
py=.venv/Scripts/python; t=data/final.jsonl
run() { name=$1; shift; [ -f "$name.done" ] && return 0; echo "== $(date +%H:%M) $name"; "$@" > "logs/$(basename $name).log" 2>&1; touch "$name.done"; }
mkdir -p checkpoints/main logs
run results/final_untuned_0 $py -m policyflip.local_model --data $t --shots 0 --out results/final_untuned_0.jsonl
run results/final_untuned_4 $py -m policyflip.local_model --data $t --shots 4 --out results/final_untuned_4.jsonl
for s in 1 2 3; do for k in many fixed; do
  run checkpoints/main/${k}_$s $py -m policyflip.train --data data/train_${k}_$s.jsonl --out checkpoints/main/${k}_$s --batch 8 --checkpointing --seed $s
  run results/final_${k}_$s $py -m policyflip.local_model --data $t --adapter checkpoints/main/${k}_$s --out results/final_${k}_$s.jsonl
done
  run results/fixed_own_$s $py -m policyflip.local_model --data data/train_fixed_${s}_check.jsonl --adapter checkpoints/main/fixed_$s --out results/fixed_own_$s.jsonl
done
echo "== $(date +%H:%M) part 1 finished"
