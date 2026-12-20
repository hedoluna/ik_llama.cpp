# Campagna visione (OCR fatture) per docuvision — 2026-12-20

Obiettivo: trovare un modello multimodale eseguibile sulla RTX A2000 6 GiB (+ 128 GB RAM) che legga fatture
italiane abbastanza bene da essere servito in LAN e usato con `docuvision`.

Stato al 2026-12-20: 6 modelli testati su 2 fixture (SGAM, Fiorucci). Il run GLM-4.6V-Flash con mmproj su CPU
era ancora in corso alla stesura: vedi `RISULTATI.md`, sezione "In corso".

## Documenti della campagna

| File | Contenuto |
|---|---|
| `README.md` | questo indice: obiettivo, stato, struttura |
| `RISULTATI.md` | tabella dei punteggi, tempi, configurazioni, errori |
| `LEZIONI.md` | cosa ha funzionato, cosa no, decisioni, prossimi passi |
| `RUNBOOK_VISION.md` | comandi esatti per avviare server, bench, arrestare processi |
| `scripts/` | script usati (bench, runner per modello, runner `-fa off`, runner GLM su CPU) |
| `logs/` | log dei server llama (uno per run) |
| `bench-out/` | output testuali del bench (uno per run) |
| `risultati-json/` | risultati JSON del bench (punteggi per campo, JSON estratto) |

## Fixture e ground truth

- Fixture: `D:\repos\apcore\packages\api\test-fixtures\benchmark-sgam.jpg`, `benchmark-fiorucci.jpg`
- Ground truth: in `scripts/vision_invoice_bench.py` (`GROUND_TRUTH`), copiato da `apcore/packages/web/public/benchmark.html`
- Prompt: `D:\repos\apcore\packages\api\src\prompts\extraction.txt`. Contiene esempi letterali (rischio di copia, vedi `LEZIONI.md`).
- Script di origine (maggio 2026): `D:\repos\ik-llama-bench\sweep_bench_vision_invoice.py`. La copia in `scripts/` legge l'URL da `VBENCH_URL`.

## Modelli (cartella `H:\07_Modelli_AI\LLM_Models\lm-studio\models\`)

| Modello | GGUF testo | mmproj |
|---|---|---|
| Gemma-4-26B-A4B-it | `lmstudio-community\gemma-4-26B-A4B-it-GGUF\gemma-4-26B-A4B-it-Q4_K_M.gguf` | `...\mmproj-gemma-4-26B-A4B-it-BF16.gguf` |
| Qwen3.6-35B-A3B Uncensored HauhauCS Aggressive | `HauhauCS\Qwen3.6-35B-A3B-Uncensored-HauhauCS-Aggressive\...-Q4_K_M.gguf` | `...\mmproj-...-f16.gguf` |
| Qwen3-VL-4B-Instruct | `lmstudio-community\Qwen3-VL-4B-Instruct-GGUF\Qwen3-VL-4B-Instruct-Q4_K_M.gguf` | `mmproj-Qwen3-VL-4B-Instruct-F16.gguf` |
| GLM-4.6V-Flash | `lmstudio-community\GLM-4.6V-Flash-GGUF\GLM-4.6V-Flash-Q4_K_M.gguf` | `mmproj-GLM-4.6V-Flash-F16.gguf` |
| Mistral-Small-3.2-24B-Instruct-2506 | `lmstudio-community\Mistral-Small-3.2-24B-Instruct-2506-GGUF\...-Q4_K_M.gguf` | `mmproj-...-F16.gguf` |

Scartato: Qwen3.6-27B HauhauCS Balanced (su disco c'è solo `Q2_K_P`, confronto non valido).

## Come riprodurre

Vedi `RUNBOOK_VISION.md`. In breve: avviare `llama-server` con `--mmproj` su porta 8093, attendere `/health`,
lanciare `scripts/vision_invoice_bench.py <label>` con `VBENCH_URL` impostato, poi chiudere il server per PID.

## Collegati

- Build sm_61 per una futura Tesla P40: `docs/campagne/2026-12-20-sm61-p40-build/README.md`
- Campagna Ralph Qwen4: `docs/campagne/2026-12-20-qwen4-ralph/`
- Runbook generale comandi: `docs/RUNBOOK_COMANDI.md`
