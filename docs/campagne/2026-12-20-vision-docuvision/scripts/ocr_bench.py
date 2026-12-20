"""Bench OCR/VLM docuvision (PaddleOCR-VL, LightOnOCR-1B) sulle 6 fatture con ground truth.

Uso (venv GPU di docuvision, CUDA):
  D:\\repos\\docuvision\\.venv-gpu\\Scripts\\python.exe ocr_bench.py paddle
  D:\\repos\\docuvision\\.venv-gpu\\Scripts\\python.exe ocr_bench.py lighton

Metrica: presenza del valore atteso nel testo prodotto (normalizzato).
NON e' la metrica campo-per-campo del bench Qwen (bench_v2.py): un OCR non
assegna campi, quindi non rileva la confusione fornitore/cliente.
"""
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, r"D:\repos\docuvision\src")
from PIL import Image  # noqa: E402

from docuvision.engines import vlm  # noqa: E402

OUT_DIR = Path(r"C:\temp\claude\s\949873792436\scratchpad\vision")
DS = OUT_DIR / "ds"
GT = json.loads(Path(r"D:\repos\apcore\test-invoices\ground-truth.json").read_text(encoding="utf-8"))
FIELDS = ["supplierName", "supplierVat", "invoiceNumber", "invoiceDate",
          "netAmount", "taxAmount", "totalAmount", "currency", "clientVat"]
AMOUNTS = {"netAmount", "taxAmount", "totalAmount"}


def squash(s: str) -> str:
    return re.sub(r"\s+", "", s).lower()


def variants(field: str, value: str) -> list[str]:
    v = str(value).strip()
    if field == "currency":
        return ["EUR", "€"]
    if field in AMOUNTS:
        try:
            x = float(v)
        except ValueError:
            return [v]
        it = f"{x:.2f}".replace(".", ",")
        th = f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return [f"{x:.2f}", it, th]
    if field == "invoiceDate":
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})", v)
        if m:
            y, mo, d = m.groups()
            return [v, f"{d}/{mo}/{y}", f"{d}.{mo}.{y}"]
    return [v]


def score(text: str, expected: dict, inv_id: str = "") -> tuple[int, int, dict]:
    hay = squash(text)
    ok, total, detail = 0, 0, {}
    for f in FIELDS:
        if f not in expected:
            continue
        total += 1
        opts = variants(f, expected[f])
        # fattura-italiana-3 e' forfettaria: la rivalsa INPS (35,20) e' l'imposta leggibile,
        # il ground truth dice 0,00 (IVA). Entrambi accettati.
        if inv_id == "fattura-italiana-3" and f == "taxAmount":
            opts = opts + ["35,20", "35.20"]
        found = any(squash(x) in hay for x in opts)
        ok += found
        detail[f] = found
    return ok, total, detail


def build(engine: str):
    if engine == "paddle":
        return vlm.load_paddleocr_vl(max_new_tokens=2048)
    if engine == "lighton":
        return vlm.load_lighton_ocr(max_new_tokens=2048)
    raise SystemExit(f"engine sconosciuto: {engine}")


def main() -> None:
    engine = sys.argv[1]
    t0 = time.time()
    model = build(engine)
    print(f"load {time.time() - t0:.1f}s", flush=True)
    results, lines = [], []
    grand_ok = grand_tot = 0
    for inv in GT["invoices"]:
        img = Image.open(DS / f"{inv['id']}.jpg").convert("RGB")
        t1 = time.time()
        text = model(img)
        dt = time.time() - t1
        ok, tot, det = score(text, inv["expected"], inv["id"])
        grand_ok += ok
        grand_tot += tot
        lines.append(f"{inv['id']} {ok}/{tot} ({dt:.1f}s)")
        lines += [f"   x {f}" for f, good in det.items() if not good]
        results.append({"id": inv["id"], "score": ok, "of": tot, "dt": round(dt, 1), "text": text})
        print(f"done {inv['id']} {ok}/{tot} ({dt:.1f}s)", flush=True)
    lines.append(f"TOTAL {grand_ok}/{grand_tot}")
    out = OUT_DIR / f"ocr_{engine}.out"
    out.write_text("\n".join(lines), encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
