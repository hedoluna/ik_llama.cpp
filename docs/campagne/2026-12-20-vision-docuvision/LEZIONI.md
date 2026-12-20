# Lezioni — visione OCR fatture (2026-12-20)

## Ha funzionato

1. **Mistral-Small-3.2-24B con `-fa off`: 15/16 con prompt originale, 12/16 con prompt pulito.** Il punteggio alto era in parte copia degli esempi. Il dato onesto è 12/16. Lentezza come costo (393 s SGAM).
2. **Qwen3.6-35B-A3B HauhauCS con `-fa on`: 14/16 in entrambi i prompt.** Non dipende dagli esempi, quindi è il candidato più affidabile. Più veloce di Mistral (231 s).
3. **`-fa off` risolve l'assert CUDA** `fattn-mma-f16.cuh:1472` (padding KV) su Qwen3-VL e Mistral, con RTX A2000 sm_86.
4. **Gemma-4 e Qwen3.6 con `-fa on` non danno l'assert.** Il problema è specifico del modello, non di tutto il server.
5. **Il bench di maggio si può riusare.** Lo script legge l'URL da `VBENCH_URL` (copia in `scripts/`), quindi basta cambiare porta/modello.

## Non ha funzionato

1. **Qwen3-VL-4B: 4/16.** SGAM dà JSON non valido. È troppo piccolo per questo compito.
2. **Gemma-4-26B-A4B: 7/16.** Fiorucci 1/8.
3. **GLM-4.6V-Flash: crash in entrambe le modalità `-fa`.** `IM2COL failed` / `CUDA error: invalid argument` nell'encoder del mmproj su GPU. Retry in corso con mmproj su CPU.
4. **Qwen3.6-27B: non testato.** Su disco c'è solo `Q2_K_P`, quindi il confronto non era valido.

## Decisioni

- **Non usare modelli sotto ~8B per fatture**: confermato anche da Qwen3-VL-4B.
- **Prompt pulito obbligatorio per tutti i confronti.** Il bench con esempi letterali gonfia i punteggi (Mistral −3 con prompt pulito). Il prompt originale va abbandonato per le decisioni.
- **Candidato attuale: Qwen3.6 HauhauCS.** Stesso punteggio con entrambi i prompt, più veloce. Mistral scende a 12/16 e viene declassato.
- **Errore ricorrente di Qwen3.6: confonde fornitore e cliente (P.IVA del cliente letta come fornitore).** Compare su Fiorucci col prompt pulito e su SGAM con i margini. Non è causato dagli esempi né dalla sola inquadratura: va corretto con un'istruzione esplicita sul fornitore (intestazione in alto a sinistra) e verificato su più fatture.
- **Margini bianchi: punteggio invariato (14/16) ma tempo ×2,5.** Non sono un problema di accuratezza, ma costano. Il ritaglio resta da verificare su pagine reali con margini veri, non sulle fixture già ritagliate.
- **`layout.py` non cambia le fixture di test:** `ritaglia_al_contenuto` restituisce l'immagine intera. Un test di ritaglio su queste fatture non è informativo.
- **Ground truth sintetico (6 fatture apcore):** Qwen3.6 41/54 con prompt pulito e 41/54 con regola fornitore. La regola non cambia il punteggio, e la confusione fornitore/cliente non compare su questo set: l'effetto della regola resta non dimostrato.
- **Bug del test corretto:** `clientVat` non era nello schema del prompt, quindi 6/6 misse erano artefatti. Con il campo nello schema: 47/54 (pulito) e 48/54 (regola), contro 41/54. Il campo estratto è corretto su 5 fatture su 6 nel run pulito e su 6 su 6 nel run con regola.
- **PaddleOCR-VL su fatture sintetiche: 41/54 (metrica di presenza, dopo fix `€`).** Pareggio con Qwen3.6 senza clientVat, ma con metrica più debole. È 40–57 s per fattura contro 150–500 s di Qwen3.6. Da confrontare sullo stesso scorer prima di concludere.
- **LightOnOCR-1B: output invalido per bug del loader (verificato).** `AutoProcessor` non trova la classe per il nome `LightOnOCRProcessor` (transformers ha `LightOnOcrProcessor`) e ripiega su un processor solo testo: nessun `pixel_values`, immagine scartata senza errore. Con la classe esplicita l'immagine arriva (1540×1092, 2157 token). Non è un giudizio sul modello. Fix: usare `LightOnOcrProcessor` nel loader, poi rifare il bench.
- **Lezione generale:** un processor che ripiega senza errore sul tokenizer produce output plausibile ma senza immagine. Controllare sempre `pixel_values` negli input prima di giudicare un VLM.
- **Lezione di scoring:** un campo come `currency` va verificato nel testo reale prima di concludere che il modello lo perde.
- **Secondo bug di LightOnOCR-1B: classe modello.** `AutoModelForImageTextToText` caricava `Mistral3` e lasciava il vision encoder con pesi casuali. Il primo run valido dava 2 s e 0/9; ora 47/54 con presenza (non confrontabile per campo).
- **Ground truth italiana-3 ambiguo:** fattura forfettaria, con rivalsa INPS 35,20 e bollo 2,00. `taxAmount` è `0.00` (IVA) o `35.20` (rivalsa): ora accettati entrambi. Decisione per apcore.
- **La regola fornitore aiuta di poco:** +1 punto (48 contro 47), su un singolo run. Non è dimostrata una differenza reale.
- **Ground truth da verificare:** `taxAmount` di fattura-italiana-3 (atteso `0.00`) sembra sospetto.
- **Prima di servire in LAN:** aggiungere `clientVat` allo schema, verificare il ground truth, poi ripetere il bench su fatture reali o almeno 5 nuove.

## Rischi aperti

- Prompt con esempi letterali: rischio di copia nei punteggi. Da correggere prima di qualunque decisione.
- Una sola esecuzione per modello: serve almeno una ripetizione sui due finalisti.
- Latenza di 3–7 minuti per fattura: non accettabile per un servizio interattivo senza cache, batch o modello più piccolo.

## Prossimi passi

1. Completare il run GLM-4.6V-Flash con mmproj su CPU (in corso). Se passa, aggiungerlo alla tabella.
2. Scegliere i due finalisti.
3. Per ciascun finalista: prompt pulito (senza esempi letterali), ritaglio `layout.py`, una ripetizione.
4. Solo dopo: decidere come servire il modello in LAN (vedi `RUNBOOK_VISION.md`, sezione server LAN).
