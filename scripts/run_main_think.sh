# Main experiment, part 2 (log E9): untuned model with thinking on the final test, same settings as E7. About 9 hours.
# Needs: OLLAMA_NUM_PARALLEL=4 OLLAMA_CONTEXT_LENGTH=20480 ollama serve. Restarting skips answered prompts.
out=results/final_think.jsonl
for try in 1 2 3 4 5; do
  python -m policyflip.run_model --data data/final.jsonl --model qwen3.5:2b-bf16 --workers 4 --max-tokens 16000 --shots 0 --interleave \
    --extra '{"reasoning_effort":"high","seed":1,"temperature":1.0,"top_p":0.95,"presence_penalty":1.5}' --out $out && exit 0
  echo "attempt $try stopped early, resuming"; sleep 20
done
exit 1
