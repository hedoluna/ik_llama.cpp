# Build sm_61 (Tesla P40 / Pascal) — 2026-12-20

Obiettivo: verificare che ik_llama.cpp compili per `sm_61` (Pascal, P40) oltre che per `sm_86` (A2000), in previsione
di una Tesla P40 ordinata ma non ancora arrivata (consegna stimata fino a fine febbraio 2027).

## Esito

- **Compila.** `llama-bench.exe` prodotto con `CMAKE_CUDA_ARCHITECTURES="61;86"`, toolkit CUDA 12.6.77, Visual Studio 2022 BuildTools, MSVC 19.44.
- Nessun errore `error C` nel log (il log completo di 20 MB è ridotto a `logs/build17-tail40.log`).
- **Non provato sulla scheda**: la P40 non è ancora nel sistema. Il test di esecuzione reale è da fare all'arrivo.

## Cosa non ha funzionato (e perché)

| Tentativo | Esito | Causa |
|---|---|---|
| `-DCMAKE_CUDA_COMPILER=...v12.6\bin\nvcc.exe` con generatore VS | fallisce: "compiler ... v13.1 broken" | il generatore Visual Studio usa l'integrazione MSBuild CUDA 13.1 (`CUDA 13.1.props`) per il test del compilatore, ignorando la variabile |
| `CUDA_PATH`, `CUDACXX`, PATH con v12.6 prima | stesso errore | come sopra |
| `CMAKE_TOOLCHAIN_FILE` con `set(CMAKE_CUDA_COMPILER ...)` | file non trovato (argomento troncato in PowerShell), poi stesso errore v13.1 | come sopra: il toolchain file non basta con il generatore VS |
| Ninja | non provato | richiede l'ambiente MSVC (`vcvars`) per `cl`: rimandato |

## Comando che funziona

```bash
cd /d/repos/ik_llama_sm61
cmake -S . -B build17 -G "Visual Studio 17 2022" \
  -T "cuda=C:/Program Files/NVIDIA GPU Computing Toolkit/CUDA/v12.6" \
  -DCMAKE_CUDA_ARCHITECTURES="61;86" -DGGML_CUDA=ON -DLLAMA_CURL=OFF -DGGML_RPC=ON
cmake --build build17 --config Release --target llama-bench -j 16
```

Il flag `-T "cuda=<percorso>"` seleziona il toolset CUDA per il generatore Visual Studio: è questo che cambia la versione.
Verifica nel log di configurazione: `Check for working CUDA compiler: ...v12.6\bin\nvcc.exe - skipped` e `Using CUDA architectures: 61;86`.

## Copia di test

La build è in `D:\repos\ik_llama_sm61` (copia di `git archive HEAD`, non il repo di lavoro). Il repo principale
`D:\repos\ik_llama.cpp` non è stato modificato. Dopo il test di esecuzione, la cartella può essere eliminata.

## Note sul driver

- Driver sulla A2000: 595.79. Nell'articolo XDA la P40 richiede il ramo **580** per Pascal; il 595 potrebbe non riconoscere la P40.
  Da verificare all'arrivo della scheda, senza downgrade preventivo.

## Prossimi passi (alla consegna della P40)

1. BIOS: "Above 4G Decoding" attivo.
2. Verificare il riconoscimento con `nvidia-smi` (compute capability 6.1).
3. `llama-bench` con `build17` su un modello daily (`-ngl 99 --n-cpu-moe 30`) e confronto con la A2000.
4. Test di visione con `-fa off` per verificare i kernel Pascal.
