# Runbook — visione OCR (llama-server + bench)

Tutti i comandi si lanciano da `D:\repos\ik_llama.cpp` (bash/Git Bash). Porta di lavoro: **8093** (sotto la soglia
9211 del Windows reserved-port, vedi `CLAUDE.md`).

## 1. Avviare un modello con mmproj

Esempio Mistral, con `-fa off` (obbligatorio per Mistral e Qwen3-VL su questa macchina):

```bash
cd /d/repos/ik_llama.cpp
L="/h/07_Modelli_AI/LLM_Models/lm-studio/models/lmstudio-community"
./build/bin/Release/llama-server.exe \
  -m "$L/Mistral-Small-3.2-24B-Instruct-2506-GGUF/Mistral-Small-3.2-24B-Instruct-2506-Q4_K_M.gguf" \
  --mmproj "$L/Mistral-Small-3.2-24B-Instruct-2506-GGUF/mmproj-Mistral-Small-3.2-24B-Instruct-2506-F16.gguf" \
  -ngl 20 -c 16384 -fa off --jinja --reasoning off --host 127.0.0.1 --port 8093
```

Parametri per modello (quelli usati nei run):

| Modello | `-ngl` | `--cpu-moe` | `-fa` | Note |
|---|---:|---|---|---|
| Mistral-Small-3.2-24B | 20 | no (denso) | off | 15/16 |
| Qwen3.6-35B-A3B HauhauCS | 99 | sì | on | 14/16 |
| Gemma-4-26B-A4B-it | 99 | sì | on | 7/16 |
| Qwen3-VL-4B-Instruct | 99 | no | off | 4/16; con on crasha |
| GLM-4.6V-Flash | 30 | no | off | crash con mmproj su GPU; testare `--no-mmproj-offload` |

Il server va lanciato in background (`&`) o con `Start-Process`: il caricamento richiede 2–4 minuti per i modelli da 15+ GB.

## 2. Attendere che il server sia pronto

```bash
for i in $(seq 1 90); do curl -s -m 3 http://127.0.0.1:8093/health | grep -q ok && { echo READY; break; }; sleep 10; done
```

Se non risponde dopo 15 minuti, controllare il log del server (vedi sezione 5).

## 3. Lanciare il bench

Lo script è in `scripts/vision_invoice_bench.py`. Il primo argomento è l'etichetta (usata per i file di output).

```bash
cd /d/repos/ik_llama.cpp/docs/campagne/2026-12-20-vision-docuvision/scripts
VBENCH_URL=http://127.0.0.1:8093/v1/chat/completions py -3 vision_invoice_bench.py mistral32_24b_q4km_faoff
```

Il risultato va in `sweep_bench_vision_invoice_<label>.json` nella cartella corrente. Copiarlo in `risultati-json/`.
Attenzione: il bench impiega 5–10 minuti per modello. Lanciarlo in background e non fare polling stretto.

## 4. Arrestare il server (solo il proprio PID)

Non usare `taskkill /IM llama-server.exe` (regola `CLAUDE.md`: fermare solo i processi avviati da sé).

```bash
PID=$(netstat -ano | grep ':8093 ' | grep LISTENING | awk '{print $5}' | head -1)
[ -n "$PID" ] && taskkill //PID "$PID" //F
```

## 5. Diagnostica

| Sintomo | Causa | Comando/azione |
|---|---|---|
| `GGML_ASSERT ... Incorrect KV cache padding` | Flash Attention MMA su sm_86 con mmproj | ripartire con `-fa off` |
| `IM2COL failed` / `CUDA error: invalid argument` | encoder mmproj su GPU (GLM) | ripartire con `--no-mmproj-offload` |
| `ConnectionResetError 10054` nel bench | il server è morto (vedi log) | leggere `logs/server_<label>.log` |
| bench `JSON_PARSE_FAIL` | output non JSON | leggere `raw_preview` nel JSON |
| health non risponde | caricamento lento | attendere, poi `tail` del log |

Log server: `logs/server_<label>.log` (ogni run ha il suo file). Per leggere un log con caratteri non UTF-8:
`tr -cd '[:print:]\n' < file.log | tail -n 20`.

## 6. Server LAN (da decidere, non ancora fatto)

Per servire il modello ad altri PC della LAN, servono:
- `--host 0.0.0.0` (invece di `127.0.0.1`) **e** `--api-key <chiave>`: senza chiave il server risponde a chiunque sulla rete.
- Porta sotto 9211 (es. 8093), regola firewall limitata alla subnet locale.
- Un solo modello per porta. Non esporre su Internet.

Questo passo è rimandato finché non si sceglie il modello finale.
