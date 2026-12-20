# Runbook comandi — ik_llama.cpp su Windows

Eseguire da D:/repos/ik_llama.cpp in PowerShell. Le misure, gli hash e le tracce delle prove del 4–5 dicembre 2026 sono nel [dossier di ripresa](campagne/2026-12-04-05-build-5399-ralph-qwen4/RIPRESA-2026-12-05.md).

## Sincronizzare e capire se ricompilare

```powershell
rtk git status -sb
rtk git remote -v
$prima = rtk git rev-parse HEAD
rtk git fetch --multiple hedoluna upstream
rtk git rev-list --left-right --count HEAD...upstream/main
rtk git pull --no-rebase upstream main
rtk git status -sb
rtk git diff --stat $prima HEAD
rtk git diff --name-only $prima HEAD
```

Per gli aggiornamenti di questo fork, il remoto sorgente è upstream di ikawrakow. Il tracking di main può puntare a hedoluna/main, perciò specificare il remoto sorgente nel pull. Se ci sono modifiche locali o conflitti, individuarli prima di continuare. Se il delta tocca motore, CUDA, codice comune o server, ricompilare ik_llama.cpp. Il checkout separato D:/repos/llama ha una propria cronologia e va valutato rispetto al suo delta.

## Rebuild Release e smoke test

```powershell
rtk proxy rg '^(CMAKE_GENERATOR|CMAKE_HOME_DIRECTORY|GGML_CUDA|GGML_RPC|LLAMA_CURL|CMAKE_CUDA_ARCHITECTURES):' build/CMakeCache.txt
rtk cmake --build build --config Release --parallel 8
rtk proxy ./build/bin/Release/llama-server.exe --version
rtk proxy ./build/bin/Release/llama-cli.exe --version
rtk proxy ./build/bin/Release/llama-cli.exe -m models/MiniCPM5-2B-Q4_K_M.gguf -ngl 99 -c 256 -n 4 -p Hello --simple-io
Get-FileHash build/bin/Release/llama-server.exe,build/bin/Release/llama-cli.exe -Algorithm SHA256
```

Aspettare il codice di uscita del rebuild e controllare che il commit nell'output dei due binari coincida con HEAD. Gli avvisi MSVC e CUDA sono compatibili con una build conclusa con codice 0. Il server di questa build ha rifiutato --list-devices. Il log di un'inferenza verifica rilevamento CUDA, offload e generazione.

## Riprendere Qwen4 IQ4_KS

```powershell
Get-PSDrive C,D,E | Select-Object Name,Free
Get-ChildItem E:/models/Qwen4-35B-A3B -Force
rtk proxy py -3 -u E:/models/Qwen4-35B-A3B/resume-download.py
Get-FileHash E:/models/Qwen4-35B-A3B/Qwen4-35B-A3B-ik_llama-IQ4_KS.gguf -Algorithm SHA256
```

Lo script convalida le risposte HTTP 206, conserva i segmenti riprendibili e pubblica il nome finale sul disco solo a dimensione e hash verificati. Durante la ricomposizione coesistono temporaneamente i segmenti e il file assemblato, quindi lasciare spazio per entrambi. Se la copia operativa manca, usare la [copia archiviata dello script](campagne/2026-12-04-05-build-5399-ralph-qwen4/download-qwen4/resume-download.py). Prima di spegnere, conservare anche i frammenti in corso con i relativi header. I segmenti completi e il prefisso restano su E:. Il [checkpoint](campagne/2026-12-04-05-build-5399-ralph-qwen4/download-qwen4/checkpoint-byte-2026-12-05.json) riporta i byte consolidati alla pausa.

## Avviare il server Qwen4 per Ralph

Proposta da verificare dopo avere il modello completo. Il port supporta una sequenza come base riproducibile. Validare prima la compatibilità binaria, l'avvio, il tool calling e l'allocazione a 65.536 token sulla RTX A2000. Per la prima prova tenere MTP disattivato e usare --defer-ple per leggere la tabella PLE da disco. Il timeout della prima richiesta lunga rimane una misura da registrare.

```powershell
$modello = 'E:/models/Qwen4-35B-A3B/Qwen4-35B-A3B-ik_llama-IQ4_KS.gguf'
$porta = 8292
Get-NetTCPConnection -LocalPort $porta -State Listen -ErrorAction SilentlyContinue
rtk proxy ./build/bin/Release/llama-server.exe -m $modello --alias qwen4-iq4-ks --host 127.0.0.1 --port $porta -c 65536 -np 1 --no-context-shift -ngl 95 --cpu-moe --defer-ple --jinja --reasoning off -ctk q4_0 -ctv q8_0 -b 1024 -ub 256 -fa on --webui none
```

Da un secondo terminale, con la stessa porta.

```powershell
$base = 'http://127.0.0.1:8292'
Invoke-RestMethod "$base/health"
Invoke-RestMethod "$base/v1/models"
$body = @{
  model = 'qwen4-iq4-ks'
  messages = @(@{role='user';content='Rispondi con OK.'})
  max_tokens = 128
  temperature = 0
} | ConvertTo-Json -Depth 6
Invoke-RestMethod "$base/v1/chat/completions" -Method Post -ContentType 'application/json' -Body $body
```

A fine prova arrestare il server dal terminale in cui è stato avviato. Se il port rifiuta i parametri del template, conservare il corpo dell'errore prima di correggere la configurazione.

## Prove Ralph con fixture verificabili

- Il runner usato per le prove qui è D:/repos/ralph-local/ralph_agent.py, invocato tramite il worker di D:/repos/ik-llama-bench/scripts/agent_top5.py. invoice, dag e cache provengono da agent_fixtures.py. Usare workspace temporanei distinti per modello e scenario.
- I tre script run.py archiviati sono quelli eseguiti. Per riprodurre la campagna, usare una copia del [runner top five](campagne/2026-12-04-05-build-5399-ralph-qwen4/evidenze/05-ralph-top5-b5303-20-prove/run.py), ricollegare long_source al [prompt conservato](campagne/2026-12-04-05-build-5399-ralph-qwen4/evidenze/02-mellum2-patch-repository-51428-token/prompt.txt) se C:/temp è stato pulito e scegliere una cartella di output nuova. Per Qwen4, impostare esplicitamente il suo file su E: e i parametri del server sopra. Conservare il baseline Qwen3.6 daily e il run Qwen4 con etichette diverse.
- Eseguire il verificatore originale con node verify.cjs prima di Ralph, poi dopo. Un PASS richiede exit Ralph 0, verificatore 0 e hash invariati per specifica, verificatore e dipendenze fuori dal file bersaglio. Un dag verde con graph.cjs modificato resta FAIL. Per isolare il motivo, rieseguire la verifica su una copia integra con la sola patch al bersaglio.
- Per la prova lunga, calibrare il prompt con /tokenize e verificare usage.prompt_tokens nella risposta effettiva. Lo stesso testo ha contato 43.817 token per LFM2.5 su una prova interrotta. Il replay calibrato oltre 53k ha risolto il problema di misura.
- Conservare seed, quantizzazione, configurazione runtime, prompt effettivo, numero di richieste, timeout, codice di uscita, hash della build e durata. A 180 s alcune prime richieste a freddo sono scadute e le successive sono riuscite sfruttando la cache. Registrare un replay con timeout più alto come condizione distinta. Otto iterazioni e 2.048 token per risposta sono il budget del retest di riferimento.
- Usare il PASS a contesto lungo per la decisione sul caso d'uso. Le prove sintetiche misurano il recupero sul prompt scelto. Gli smoke test del server verificano la disponibilità tecnica. Ripetere le prove di Qwen4 e Qwen3.6 daily prima di cambiare il modello di lavoro.

Comando del worker, da eseguire dopo aver predisposto fixture, server, cartella di output e variabili di ambiente come nel runner.

```powershell
rtk proxy py -3 D:/repos/ik-llama-bench/scripts/agent_top5.py --worker --output $cartellaRisultati --repeat 1
```

## Visione OCR su fatture (campagna 2026-12-20)

Procedura completa, parametri per modello e diagnostica: [RUNBOOK_VISION.md](campagne/2026-12-20-vision-docuvision/RUNBOOK_VISION.md). Risultati e lezioni: [RISULTATI.md](campagne/2026-12-20-vision-docuvision/RISULTATI.md), [LEZIONI.md](campagne/2026-12-20-vision-docuvision/LEZIONI.md).

- Flash Attention **off** (`-fa off`) per Mistral-Small-3.2 e Qwen3-VL: con `-fa on` crashano con `GGML_ASSERT ... Incorrect KV cache padding`.
- GLM-4.6V-Flash crasha con `IM2COL failed` quando il mmproj è su GPU: provare `--no-mmproj-offload`.
- Porta 8093 per il bench. Chiudere il server solo per PID (non `taskkill /IM`).

## Build sm_61 per una futura Tesla P40

Dettagli e log: [README](campagne/2026-12-20-sm61-p40-build/README.md).

```bash
cmake -S . -B build17 -G "Visual Studio 17 2022" \
  -T "cuda=C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.6" \
  -DCMAKE_CUDA_ARCHITECTURES="61;86" -DGGML_CUDA=ON -DLLAMA_CURL=OFF -DGGML_RPC=ON
cmake --build build17 --config Release --target llama-bench -j 16
```

- Con il generatore Visual Studio, `CMAKE_CUDA_COMPILER` e `CUDA_PATH` **non bastano**: il test del compilatore usa comunque CUDA 13.1 (integrazione MSBuild). Usare `-T "cuda=..."`.
- Compilazione verificata; esecuzione su P40 ancora da provare.
