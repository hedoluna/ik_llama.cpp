# Risultati — visione OCR fatture (2026-12-20)

Bench: `scripts/vision_invoice_bench.py`, 2 fixture (SGAM 8 campi, Fiorucci 8 campi), temperatura 0.1, seed 42,
max_tokens 2048, prompt apcore (`extraction.txt`). **Una sola esecuzione per modello.**

## Tabella principale

| Modello | Quant | `-fa` | mmproj | SGAM | Fiorucci | Totale | s/immagine (SGAM / Fiorucci) | Esito |
|---|---|---|---|---:|---:|---:|---|---|
| Mistral-Small-3.2-24B | Q4_K_M | off | F16 | **8/8** | **7/8** | **15/16** | 393 / 205 | migliore, lentissimo |
| Qwen3.6-35B-A3B HauhauCS Aggr. | Q4_K_M | on | f16 | 8/8 | 6/8 | 14/16 | 231 / 183 | ottimo, lento |
| Gemma-4-26B-A4B-it | Q4_K_M | on | BF16 | 6/8 | 1/8 | 7/16 | 104 / 51 | scarso su Fiorucci |
| Qwen3-VL-4B-Instruct | Q4_K_M | off | F16 | JSON non valido | 4/8 | 4/16 | 107 / 55 | debole |
| Qwen3-VL-4B-Instruct | Q4_K_M | on | F16 | — | — | crash | — | assert CUDA, vedi sotto |
| GLM-4.6V-Flash | Q4_K_M | on | F16 | — | — | crash | — | `IM2COL` CUDA, vedi sotto |
| GLM-4.6V-Flash | Q4_K_M | off | F16 | — | — | crash | — | `IM2COL` CUDA, vedi sotto |

Riferimenti storici (maggio 2026, bench precedente con script simile, non confrontabili al 100%):
olmOCR-2-7B 3/16, Gemma-3-4B 0/16, LLaVA-v1.5-7B 0/16, Qwen3-VL-4B 0/16 (template vuoto su ik_llama).

## Errori di esecuzione

| Run | Errore | Causa osservata | Azione |
|---|---|---|---|
| Qwen3-VL-4B `-fa on` | `GGML_ASSERT(K->ne[1] % FATTN_KQ_STRIDE == 0 && "Incorrect KV cache padding.")` in `fattn-mma-f16.cuh:1472` | padding KV con Flash Attention MMA su sm_86 | rilancio con `-fa off`: passa |
| GLM-4.6V-Flash `-fa on` | stesso assert | stesso | rilancio con `-fa off` |
| GLM-4.6V-Flash `-fa off` | `ggml_cuda_compute_forward: IM2COL failed` / `CUDA error: invalid argument` | encoder del mmproj su GPU | run in corso con `--no-mmproj-offload` (vedi sotto) |
| Mistral `-fa on` | stesso assert `fattn-mma-f16` | stesso | rilancio con `-fa off`: 15/16 |

## Tempi di caricamento

- Gemma-4: pinned host 14.66 GiB, offload 31/31 layer GPU, `--cpu-moe`.
- Qwen3.6 HauhauCS: pinned host 18.43 GiB, 41/41 layer, `--cpu-moe`.
- Qwen3-VL-4B: 99 layer GPU. Mistral-24B: `-ngl 20`. GLM: `-ngl 30`.
- Health `/health` raggiunto in circa 2–4 minuti per i modelli da 15+ GB.

## Configurazione comune

- Server: `llama-server.exe` da `D:\repos\ik_llama.cpp\build\bin\Release\`, `-c 16384 --jinja --reasoning off --host 127.0.0.1 --port 8093`.
- Per modello: `-ngl`, `--cpu-moe` (solo MoE), `-fa on|off` come da tabella.

## GLM-4.6V-Flash con mmproj su CPU (completato)

- `--no-mmproj-offload`, `-fa off`, `-ngl 30`: **2/16** (SGAM 1/8, Fiorucci 1/8), circa 184 s per immagine.
  Il crash `IM2COL` sparisce, ma la qualità è scarsa. GLM scartato. Output in `bench-out/bench_glm_cpuproj.out`.

## Run con prompt pulito (completato)

Prompt senza esempi letterali (`scripts/prompt_clean.txt`: valori SGAM/Fiorucci sostituiti da segnaposto `<FORNITORE>`, `<PIVA_FORNITORE>`, ecc.).
Stessi server, stessi flag della tabella principale. Output in `bench-out/bench_*_clean.out`.

| Modello | Prompt originale | Prompt pulito | Differenza | SGAM pulito | Fiorucci pulito |
|---|---:|---:|---:|---:|---:|
| Mistral-Small-3.2-24B (`-fa off`) | 15/16 | **12/16** | −3 | 6/8 | 6/8 |
| Qwen3.6-35B-A3B HauhauCS (`-fa on`) | 14/16 | 14/16 | 0 | 8/8 | 6/8 |

Errori nel run pulito:
- Mistral SGAM: `SCAM SpA` (nome fornitore), P.IVA `IT00198100672`. Fiorucci: P.IVA `IT0691533722`, totale `996.12`.
- Qwen3.6 Fiorucci: P.IVA fornitore `IT03246400604` (è la P.IVA del cliente, la stessa azienda compare come destinatario nelle due fatture), totale `996.15`.

Lettura: il calo di Mistral (−3) è concentrato su SGAM, dove il prompt originale conteneva esattamente il fornitore e la P.IVA dell'esempio. Qwen3.6 non cambia: non dipende dagli esempi.

## Test inquadratura: fixture con margini bianchi del 25%

`layout.py` (`ritaglia_al_contenuto`) non cambia le fixture originali: restituisce l'immagine intera, quindi non è stato rilanciato.
Al suo posto: stesse fixture con 25% di bianco per lato (`scripts/make_pad.py`, file in `pad/`), Qwen3.6 HauhauCS, prompt pulito, `-fa on`.

| Condizione (Qwen3.6, prompt pulito) | SGAM | Fiorucci | Totale | s/immagine (SGAM / Fiorucci) |
|---|---:|---:|---:|---|
| Fixture originali | 8/8 | 6/8 | 14/16 | 194 / 162 |
| Fixture con margini 25% | 7/8 | 7/8 | 14/16 | 493 / 492 |

Errori con margini: SGAM P.IVA fornitore `IT03246400604` (P.IVA del cliente), totale `996.13` su Fiorucci.

Lettura:
- Il punteggio totale non cambia, ma gli errori sì: con i margini la confusione fornitore/cliente compare anche su SGAM. È un problema di lettura dell'intestazione, non di quale fattura.
- Il margine costa circa 2,5× di tempo: più pixel da codificare.
- Il ritaglio resta da testare su pagine reali con margini veri, non su fixture già ritagliate.

## Ground truth: 6 fatture sintetiche (apcore `test-invoices/ground-truth.json`)

Fatture: `fattura-italiana-1..3`, `fattura-sporca-1..3`, renderizzate a 150 dpi (italiana-3 su due pagine unite in una). Dati **sintetici** dell'archivio apcore, non fatture reali.
Script: `scripts/bench_v2.py`. Prompt: `scripts/prompt_clean.txt` e `scripts/prompt_v2.txt` (aggiunta la regola fornitore/cliente). Qwen3.6 HauhauCS, `-fa on`, `--cpu-moe`, 9 campi per fattura.

| Fattura | Prompt pulito | Prompt con regola fornitore |
|---|---:|---:|
| fattura-italiana-1 | 8/9 | 8/9 |
| fattura-italiana-2 | 7/9 | 7/9 |
| fattura-italiana-3 | 6/9 | 6/9 |
| fattura-sporca-1 | 8/9 | 8/9 |
| fattura-sporca-2 | 7/9 | 7/9 |
| fattura-sporca-3 | 5/9 | 5/9 |
| **Totale** | **41/54** | **41/54** |

Errori campo per campo:
- `clientVat`: 6/6 mancanti in entrambi i run. **Artefatto del test**: lo schema del prompt non contiene il campo (verificato: 0 occorrenze in `prompt_clean.txt`), quindi il modello non lo produce.
- `totalAmount` italiana-2: `3049.80` contro `3647.80`.
- `supplierName` italiana-3: `FREELANCE DESIGN STUDIO` (manca "di Laura Colombo").
- `taxAmount` italiana-3: `35.20` contro `0.00` atteso. Il valore atteso va verificato nel ground truth prima di usarlo.
- `supplierVat` sporca-2: `IT01onal567890` contro `IT01234567890` (errore OCR).
- sporca-3: `netAmount` `2300.00` contro `2330.00`; `totalAmount` `2806.20` (pulito) e `2812.00` (regola) contro `2842.60`; `taxAmount` differisce tra i due run (`506.20` / `512.00`, atteso `512.60`).
- Tempo: 143–177 s per immagine; italiana-3 (due pagine) 552–564 s.

Lettura:
- **La regola fornitore non cambia il punteggio** su queste sei fatture. La confusione fornitore/cliente non compare qui: il fornitore è sempre corretto tranne l'OCR su sporca-2 e il nome troncato su italiana-3.
- Gli errori reali sono sugli **importi** (sporca-3, italiana-2), non sull'identità del fornitore.
- Senza `clientVat` il punteggio è 41/48 (85%).
- Il test non riproduce l'errore visto su Fiorucci e SGAM: l'effetto della regola resta non dimostrato.

## Ground truth con `clientVat` nello schema (run successivo)

Stesse 6 fatture e stesso Qwen3.6 (`-fa on`, `--cpu-moe`). Unica modifica: `"clientVat"` aggiunto allo schema JSON del prompt (`scripts/prompt_clean_cv.txt`, `scripts/prompt_v2_cv.txt`).

| Fattura | Pulito (senza clientVat) | Pulito + clientVat | Regola (senza clientVat) | Regola + clientVat |
|---|---:|---:|---:|---:|
| fattura-italiana-1 | 8/9 | 9/9 | 8/9 | 9/9 |
| fattura-italiana-2 | 7/9 | 8/9 | 7/9 | 8/9 |
| fattura-italiana-3 | 6/9 | 7/9 | 6/9 | 7/9 |
| fattura-sporca-1 | 8/9 | 9/9 | 8/9 | 9/9 |
| fattura-sporca-2 | 7/9 | 8/9 | 7/9 | 8/9 |
| fattura-sporca-3 | 5/9 | 6/9 | 5/9 | 7/9 |
| **Totale** | **41/54** | **47/54** | **41/54** | **48/54** |

Errori campo per campo nei run con `clientVat`:
- `clientVat` (pulito): sporca-3 restituisce `00341620508`, atteso `IT00341620508`. Manca il prefisso paese: errore reale del modello, non dell'artefatto di schema.
- `clientVat` (regola): tutti corretti.
- `totalAmount` italiana-2: `3049.80` contro `3647.80`, invariato rispetto al run senza `clientVat`.
- `supplierName` italiana-3: `FREELANCE DESIGN STUDIO` (manca "di Laura Colombo"), invariato.
- `taxAmount` italiana-3: `35.20` contro `0.00` atteso, invariato. Il valore atteso va verificato.
- `supplierVat` sporca-2: `IT01onal567890` contro `IT01234567890`, invariato (OCR).
- sporca-3, importi: `taxAmount` `508.60` (pulito) e `512.00` (regola) contro `512.60`; `totalAmount` `2808.60` e `2810.00` contro `2842.60`. Nel run precedente `netAmount` era `2300.00` (atteso `2330.00`), ora corretto: gli importi di sporca-3 cambiano da un run all'altro.

Lettura:
- Il campo `clientVat` era un artefatto del test: con lo schema corretto il modello lo estrae, e la regola fornitore non è necessaria per questo campo.
- La regola fornitore fa la differenza solo su sporca-3 (6/9 → 7/9) e su clientVat (un prefisso mancante in meno). Il risultato è un singolo run per variante: differenze di 1 campo non sono statisticamente affidabili.
- Il punteggio resta sotto il 90%. Gli errori residui sono su importi (sporca-3, italiana-2) e sul nome completo di italiana-3.

## OCR docuvision sulle 6 fatture (PaddleOCR-VL, LightOnOCR-1B)

Script: `scripts/ocr_bench.py` con `scripts/run_ocr.sh`, venv GPU di docuvision (CUDA, RTX A2000). Metrica: **presenza** del valore atteso nel testo (normalizzato), senza assegnazione ai campi: non è confrontabile campo per campo con il bench Qwen.

| Fattura | PaddleOCR-VL | PaddleOCR-VL (currency=€) | LightOnOCR-1B |
|---|---:|---:|---:|
| italiana-1 | 6/9 | 7/9 | 0/9 (invalido) |
| italiana-2 | 5/9 | 6/9 | 0/9 (invalido) |
| italiana-3 | 8/9 | 9/9 | 0/9 (invalido) |
| sporca-1 | 8/9 | 9/9 | 1/9 (invalido) |
| sporca-2 | 4/9 | 5/9 | 0/9 (invalido) |
| sporca-3 | 4/9 | 5/9 | 0/9 (invalido) |
| **Totale** | **35/54** | **41/54** | **1/54** |

Confronto con Qwen3.6: 41/54 senza `clientVat`, 47/54 con `clientVat` pulito, 48/54 con regola.

**PaddleOCR-VL.** Il `currency` mancante era un errore di scoring: il testo contiene `€` in tutte e sei le fatture, il bench cercava solo `EUR`. Riscorato offline dai json, senza ricaricare il modello: 41/54. Errori residui: importi netti, IVA e totali (italiana-1, italiana-2, sporca-2, sporca-3) e `supplierVat` di sporca-2 (OCR). Tempo: 40–57 s per fattura.

**LightOnOCR-1B: risultato invalido.** Il testo prodotto è un template generico ("# Document Content", "Item 1", "Column 1", "Lorem"), non la fattura. Il modello non ha letto l'immagine. **Causa verificata (senza caricare i pesi):** `AutoProcessor.from_pretrained("lightonai/LightOnOCR-1B-1025")` restituisce un processor solo testo (`TokenizersBackend`, `image_processor=None`). Gli input hanno `input_ids` (13 token) e nessun `pixel_values`: l'immagine viene scartata senza errore. Il `processor_config.json` del repo dichiara `"processor_class": "LightOnOCRProcessor"`, ma transformers 5.22.2 ha la classe `LightOnOcrProcessor` (in `transformers.models.lighton_ocr`). Il nome non corrisponde e `AutoProcessor` ripiega sul tokenizer. Con la classe esplicita `LightOnOcrProcessor` gli input contengono `pixel_values` (1, 3, 1540, 1092) e 2157 token. Fix proposto: in `load_lighton_ocr` usare `from transformers.models.lighton_ocr import LightOnOcrProcessor` al posto di `AutoProcessor`. Non ancora applicato in `D:\repos\docuvision`. Caricamento 256 s, 85–150 s per fattura: tempi sprecati su un output inutile.

Lettura: nessuno dei due OCR supera Qwen3.6 su questo set. PaddleOCR-VL pareggia con Qwen3.6 senza clientVat, ma con una metrica più debole, quindi il pareggio non dimostra che sia equivalente.

## Correzioni ai numeri (scorer e ground truth)

Tre correzioni, applicate offline sui json salvati (nessun modello ricaricato):

1. **Currency:** il testo contiene `€`, non `EUR`. Lo scorer OCR ora accetta entrambi.
2. **Ground truth italiana-3, `taxAmount`:** il PDF è forfettario (nessuna IVA). Il documento riporta Subtotale 880,00, Rivalsa INPS 4% 35,20, Marca da bollo 2,00, TOTALE 917,20. Il ground truth dice `0.00`. Ora accettati entrambi (`0.00` e `35.20`). Il ground truth in `apcore` non è stato modificato: decisione per il progetto apcore.
3. **Loader LightOnOCR-1B:** due bug separati. Il processor (`AutoProcessor`) scartava l'immagine. Il modello (`AutoModelForImageTextToText`) caricava `Mistral3` e lasciava il vision encoder con pesi casuali. Con le classi `LightOnOcr*` esplicite: nessun peso mancante.

| Run | Prima | Dopo correzioni |
|---|---:|---:|
| PaddleOCR-VL (presenza) | 35/54 → 41/54 (solo currency) | **41/54** |
| LightOnOCR-1B (presenza, loader corretto) | non valido | **47/54** |
| Qwen3.6 gt6 senza clientVat, pulito | 41/54 | **42/54** |
| Qwen3.6 gt6 senza clientVat, regola | 41/54 | **42/54** |
| Qwen3.6 con clientVat, pulito | 47/54 | **48/54** |
| Qwen3.6 con clientVat, regola | 48/54 | **49/54** |

**Attenzione al 47/54 di LightOnOCR-1B:** la metrica di presenza non verifica quale campo riceve il valore. Un numero del cliente può risultare "trovato" come fornitore, quindi questo punteggio può essere gonfiato. Non confrontarlo con Qwen3.6 come se fosse equivalente. Serve un'estrazione per campo (JSON) prima di una conclusione.

File: `bench-out/ocr_rescored.out`, `bench-out/ocr_lighton_fixed.log`, `risultati-json/ocr_lighton_fixed.json`, `scripts/ocr_bench.py` (scorer aggiornato).

## Caveat da leggere prima di usare i numeri

1. Una sola run per modello: nessuna varianza misurata.
2. Il prompt è quello di apcore con esempi letterali (SGAM/Fiorucci). Il bench di maggio ha mostrato che i modelli copiano questi esempi quando l'OCR fallisce. Il prompt "sanitized" previsto dallo script non esiste nel percorso, quindi il rischio è presente. Un punteggio alto non esclude una copia occasionale dei valori del prompt.
3. Il ritaglio di `docuvision/preprocess/layout.py` non è stato applicato: le immagini sono quelle grezze.
4. Mistral e Qwen3.6 sono lenti (3–7 minuti per immagine). Non adatti a un servizio interattivo senza cache o batch.
