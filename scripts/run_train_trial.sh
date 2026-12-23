# Training trial (log E8): untuned model on the practice sets, then train, then the tuned model on the same sets.
# About 45 minutes on an RTX 4060 laptop. A finished part is skipped if this is restarted; a half-finished one starts again.
set -e
py=.venv/Scripts/python; d=data/practice.jsonl
run() { [ -f "$1.done" ] || { shift_out=$1; shift; "$@" && touch "$shift_out.done"; }; }
run results/practice_untuned_0 $py -m policyflip.local_model --data $d --shots 0 --out results/practice_untuned_0.jsonl
run results/practice_untuned_4 $py -m policyflip.local_model --data $d --shots 4 --out results/practice_untuned_4.jsonl
run checkpoints/trial $py -m policyflip.train --data data/train_trial.jsonl --out checkpoints/trial --batch 8 --checkpointing
run results/practice_trial $py -m policyflip.local_model --data $d --adapter checkpoints/trial --out results/practice_trial.jsonl
for r in practice_untuned_0 practice_untuned_4 practice_trial; do
  echo "######## $r"; python -m policyflip.score results/$r.jsonl --data $d; python scripts/weak_spots.py results/$r.jsonl $d
done
