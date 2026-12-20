#!/bin/bash
cd /d/repos/ik_llama.cpp
S="/c/temp/claude/s/949873792436/scratchpad/vision"
export PROMPT_FILE="$S/prompt_clean.txt"
run() {
  local label=$1; shift
  ./build/bin/Release/llama-server.exe "$@" -c 16384 --jinja --reasoning off --host 127.0.0.1 --port 8093 > "$S/server_${label}.log" 2>&1 &
  for i in $(seq 1 90); do curl -s -m 3 http://127.0.0.1:8093/health | grep -q ok && break; sleep 10; done
  (cd "$S" && VBENCH_URL=http://127.0.0.1:8093/v1/chat/completions timeout 1800 py -3 bench.py "$label" > "bench_${label}.out" 2>&1)
  PID=$(netstat -ano | grep ':8093 ' | grep LISTENING | awk '{print $5}' | head -1); [ -n "$PID" ] && taskkill //PID "$PID" //F >/dev/null; sleep 5
}
Q="/h/07_Modelli_AI/LLM_Models/lm-studio/models/HauhauCS/Qwen3.6-35B-A3B-Uncensored-HauhauCS-Aggressive"
M="/h/07_Modelli_AI/LLM_Models/lm-studio/models/lmstudio-community/Mistral-Small-3.2-24B-Instruct-2506-GGUF"
run qwen36_clean -m "$Q/Qwen3.6-35B-A3B-Uncensored-HauhauCS-Aggressive-Q4_K_M.gguf" --mmproj "$Q/mmproj-Qwen3.6-35B-A3B-Uncensored-HauhauCS-Aggressive-f16.gguf" -ngl 99 --cpu-moe -fa on
run mistral32_clean -m "$M/Mistral-Small-3.2-24B-Instruct-2506-Q4_K_M.gguf" --mmproj "$M/mmproj-Mistral-Small-3.2-24B-Instruct-2506-F16.gguf" -ngl 20 -fa off
echo CLEANDONE > "$S/clean_done.txt"
