#!/bin/bash
cd /d/repos/ik_llama.cpp
S="C:/temp/claude/s/949873792436/scratchpad/vision"
while [ ! -f "$S/fa_off_done.txt" ]; do sleep 15; done
./build/bin/Release/llama-server.exe -m "/h/07_Modelli_AI/LLM_Models/lm-studio/models/lmstudio-community/GLM-4.6V-Flash-GGUF/GLM-4.6V-Flash-Q4_K_M.gguf" --mmproj "/h/07_Modelli_AI/LLM_Models/lm-studio/models/lmstudio-community/GLM-4.6V-Flash-GGUF/mmproj-GLM-4.6V-Flash-F16.gguf" --no-mmproj-offload -ngl 30 -c 16384 -fa off --jinja --reasoning off --host 127.0.0.1 --port 8093 > "$S/server_glm_cpuproj.log" 2>&1 &
for i in $(seq 1 90); do curl -s -m 3 http://127.0.0.1:8093/health | grep -q ok && break; sleep 10; done
(cd "$S" && VBENCH_URL=http://127.0.0.1:8093/v1/chat/completions timeout 1500 py -3 bench.py glm_cpuproj > bench_glm_cpuproj.out 2>&1)
PID=$(netstat -ano | grep ':8093 ' | grep LISTENING | awk '{print $5}' | head -1); [ -n "$PID" ] && taskkill //PID "$PID" //F >/dev/null
