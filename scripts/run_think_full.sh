# Full thinking run on the pilot: no examples, up to 16,000 tokens. Safe to restart.
# Needs: OLLAMA_NUM_PARALLEL=4 OLLAMA_CONTEXT_LENGTH=20480 ollama serve
out=results/qwen3.5-2b-bf16_think-on_shots0_16k.jsonl
for try in 1 2 3 4 5; do
  python -m policyflip.run_model --model qwen3.5:2b-bf16 --workers 4 --max-tokens 16000 --shots 0 --interleave \
    --extra '{"reasoning_effort":"high","seed":1,"temperature":1.0,"top_p":0.95,"presence_penalty":1.5}' --out $out && break
  echo "attempt $try stopped early, resuming"; sleep 20
done
python -m policyflip.score $out; python -m policyflip.errors $out; python -m policyflip.budget $out
