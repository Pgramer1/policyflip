# Extra experiment (log D32, E10): many rulebooks without sets, 3 models. About 2 hours. Restarting skips finished parts.
# Each part waits until the laptop is on mains power.
set -e
py=.venv/Scripts/python; t=data/final.jsonl
plugged() { [ "$(powershell -NoProfile -Command '(Get-CimInstance Win32_Battery).BatteryStatus' | tr -d '\r')" != 1 ]; }
run() { name=$1; shift; [ -f "$name.done" ] && return 0; until plugged; do sleep 20; done
  echo "== $(date +%H:%M) $name"; "$@" > "logs/$(basename $name).log" 2>&1; touch "$name.done"; }
for s in 1 2 3; do
  run checkpoints/main/single_$s $py -m policyflip.train --data data/train_single_$s.jsonl --out checkpoints/main/single_$s --batch 8 --checkpointing --seed $s
  run results/final_single_$s $py -m policyflip.local_model --data $t --adapter checkpoints/main/single_$s --out results/final_single_$s.jsonl
done
echo "== $(date +%H:%M) finished"
