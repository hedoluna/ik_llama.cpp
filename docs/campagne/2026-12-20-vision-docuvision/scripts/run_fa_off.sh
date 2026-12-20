#!/bin/bash
cd /d/repos/ik_llama.cpp
L="/h/07_Modelli_AI/LLM_Models/lm-studio/models/lmstudio-community"
S="C:/temp/claude/s/949873792436/scratchpad/vision"
run() {
  local label=$1 dir=$2 gg=$3 mm=$4 ngl=$5
  ./build/bin/Release/llama-server.exe -m "$L/$dir/$gg" --mmproj "$L/$dir/$mm" -ngl $ngl -c 16384 -fa off --jinja --reasoning off --host 127.0.0.1 --port 8093 > "$S/server_${label}_faoff.log" 2>&1 &
  for i in $(seq 1 90); do curl -s -m 3 http://127.0.0.1:8093/health | grep -q ok && break; sleep 10; done
  (cd "$S" && VBENCH_URL=http://127.0.0.1:8093/v1/chat/completions timeout 1500 py -3 bench.py "${label}_faoff" > "bench_${label}_faoff.out" 2>&1)
  PID=$(netstat -ano | grep ':8093 ' | grep LISTENING | awk '{print $5}' | head -1)
  [ -n "$PID" ] && taskkill //PID "$PID" //F >/dev/null
  sleep 5
}
run qwen3vl4b_q4km Qwen3-VL-4B-Instruct-GGUF Qwen3-VL-4B-Instruct-Q4_K_M.gguf mmproj-Qwen3-VL-4B-Instruct-F16.gguf 99
run glm46vflash_q4km GLM-4.6V-Flash-GGUF GLM-4.6V-Flash-Q4_K_M.gguf mmproj-GLM-4.6V-Flash-F16.gguf 30
run mistral32_24b_q4km Mistral-Small-3.2-24B-Instruct-2506-GGUF Mistral-Small-3.2-24B-Instruct-2506-Q4_K_M.gguf mmproj-Mistral-Small-3.2-24B-Instruct-2506-F16.gguf 20
echo ALLDONE > "$S/fa_off_done.txt"
